"""측정 기록의 공통 규칙: 반복 측정, 분포 요약, 측정 조건, 결과 파일 (본문 04, 05, 08, 12, 14절).

이 차시의 Lab 1, 3, 4가 함께 쓴다.
- 분포 요약: 평균, 최솟값, p50, p95, p99, 최댓값, 표준편차.
  백분위수는 nearest-rank 방법이다: 작은 값부터 정렬했을 때 ceil(p/100 x n)번째 값.
  다른 도구(예: NumPy 기본값)는 값 사이를 보간하므로 표본이 적으면 조금 다른 값이 나올 수 있다.
- 측정 기록(MeasurementRecord): 숫자와 함께 "무엇을, 어떤 조건에서, 어디부터 어디까지" 쟀는지 남긴다.
  기록에는 호스트 이름, 시리얼 번호, 사용자 이름 같은 식별 정보를 넣지 않는다.
- 결과 파일은 다른 사람이 만든 파일일 수 있으므로 읽을 때 크기·형식·값의 범위를 검증한다.
"""

from __future__ import annotations

import json
import math
import os
import platform
import re
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Sequence

SCHEMA_VERSION = 1
MAX_RECORD_FILE_BYTES = 5 * 1024 * 1024
MAX_SAMPLE_COUNT = 1_000_000
MAX_SYSTEM_FILE_BYTES = 64 * 1024
NOT_REPORTED = "보고되지 않음"
DEVICE_LABEL_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,40}$")
NANOSECONDS_PER_MILLISECOND = 1_000_000


class MeasurementScope(Enum):
    """시간을 어디부터 어디까지 쟀는가 (본문 04, 07, 16절)."""

    CODE_SECTION = "code_section"      # 함수 하나 또는 코드 구간
    INFERENCE_ONLY = "inference_only"  # 추론 단계만
    END_TO_END = "end_to_end"          # 입력(프레임 도착)부터 결과 전송까지


class PowerScope(Enum):
    """전력을 어느 범위에서 쟀는가 (본문 12절). 범위가 다른 값은 서로 비교하지 않는다."""

    MODULE_SENSOR = "module_sensor"  # 모듈 내부 센서가 보고한 값 (예: Jetson tegrastats의 입력 전력 항목)
    BOARD_INPUT = "board_input"      # 보드 전원 입력을 외부 계측기로 잰 값
    SYSTEM_TOTAL = "system_total"    # 카메라·USB 장치 등을 포함한 시스템 전체


@dataclass(frozen=True)
class LatencySummary:
    sample_count: int
    mean_ms: float
    minimum_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    maximum_ms: float
    standard_deviation_ms: float


@dataclass(frozen=True)
class PowerMeasurement:
    average_watts: float
    scope: PowerScope
    method: str  # 예: "USB-C 전력계 모델명", "tegrastats VDD_IN 평균"

    def __post_init__(self) -> None:
        if not math.isfinite(self.average_watts) or self.average_watts <= 0.0:
            raise ValueError("average_watts는 0보다 큰 유한한 값이어야 한다")
        if not self.method.strip():
            raise ValueError("전력 측정 방법(method)을 적어야 한다")


@dataclass(frozen=True)
class WorkloadDescription:
    """무엇을 쟀는가. 두 장비의 이 값이 다르면 같은 작업을 비교한 것이 아니다 (본문 14절)."""

    name: str
    version: str
    input_description: str
    precision: str          # 예: "int64", "float32", "int8"
    execution_unit: str     # 예: "CPU", "GPU"
    measurement_scope: MeasurementScope
    results_digest: str     # 계산 결과의 해시. 같은 입력이면 같아야 한다

    def __post_init__(self) -> None:
        for field_name in ("name", "version", "input_description", "precision", "execution_unit", "results_digest"):
            if not getattr(self, field_name).strip():
                raise ValueError(f"workload.{field_name}이 비어 있다")


@dataclass(frozen=True)
class MeasurementRecord:
    device_label: str
    recorded_at_utc: str
    environment: dict[str, str]
    workload: WorkloadDescription
    warm_up_count: int
    samples_ms: tuple[float, ...]
    throughput_fps: float | None = None
    power: PowerMeasurement | None = None
    notes: tuple[str, ...] = field(default_factory=tuple)
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if not DEVICE_LABEL_PATTERN.match(self.device_label):
            raise ValueError("device_label은 영문·숫자·. _ - 1~40자여야 한다 (예: pi4-team3)")
        if self.warm_up_count < 0:
            raise ValueError("warm_up_count는 0 이상이어야 한다")
        _validate_samples(self.samples_ms)
        if self.throughput_fps is not None and (not math.isfinite(self.throughput_fps) or self.throughput_fps < 0.0):
            raise ValueError("throughput_fps는 0 이상의 유한한 값이어야 한다")


def _validate_samples(samples_ms: Sequence[float]) -> None:
    if not samples_ms:
        raise ValueError("측정값이 하나 이상 필요하다")
    if len(samples_ms) > MAX_SAMPLE_COUNT:
        raise ValueError(f"측정값은 {MAX_SAMPLE_COUNT}개 이하여야 한다")
    for sample in samples_ms:
        if isinstance(sample, bool) or not isinstance(sample, (int, float)) or not math.isfinite(sample) or sample < 0.0:
            raise ValueError("측정값은 0 이상의 유한한 숫자(ms)여야 한다")


def percentile_nearest_rank(sorted_samples: Sequence[float], percent: float) -> float:
    """정렬된 표본에서 nearest-rank 백분위수. percent는 0 초과 100 이하."""
    if not sorted_samples:
        raise ValueError("표본이 비어 있다")
    if not 0.0 < percent <= 100.0:
        raise ValueError("percent는 0 초과 100 이하여야 한다")
    rank = math.ceil(percent / 100.0 * len(sorted_samples))
    return float(sorted_samples[rank - 1])


def summarize_latencies(samples_ms: Sequence[float]) -> LatencySummary:
    _validate_samples(samples_ms)
    ordered = sorted(float(sample) for sample in samples_ms)
    count = len(ordered)
    mean = math.fsum(ordered) / count
    variance = math.fsum((sample - mean) ** 2 for sample in ordered) / count
    return LatencySummary(
        sample_count=count,
        mean_ms=mean,
        minimum_ms=ordered[0],
        p50_ms=percentile_nearest_rank(ordered, 50.0),
        p95_ms=percentile_nearest_rank(ordered, 95.0),
        p99_ms=percentile_nearest_rank(ordered, 99.0),
        maximum_ms=ordered[-1],
        standard_deviation_ms=math.sqrt(variance),
    )


def format_summary(summary: LatencySummary) -> str:
    return (f"n={summary.sample_count}  mean={summary.mean_ms:.3f}  min={summary.minimum_ms:.3f}  "
            f"p50={summary.p50_ms:.3f}  p95={summary.p95_ms:.3f}  p99={summary.p99_ms:.3f}  "
            f"max={summary.maximum_ms:.3f}  stdev={summary.standard_deviation_ms:.3f}  (ms)")


def format_histogram(samples_ms: Sequence[float], bin_count: int = 10, bar_width: int = 40) -> str:
    """값의 분포를 글자 막대로 보여 준다. 드물게 느린 값이 따로 떨어져 있는지 보는 용도다."""
    _validate_samples(samples_ms)
    if bin_count < 1 or bar_width < 1:
        raise ValueError("bin_count와 bar_width는 1 이상이어야 한다")
    lowest, highest = min(samples_ms), max(samples_ms)
    bin_width = (highest - lowest) / bin_count if highest > lowest else 1.0
    counts = [0] * bin_count
    for sample in samples_ms:
        counts[min(int((sample - lowest) / bin_width), bin_count - 1)] += 1
    largest = max(counts)
    lines = []
    for position, count in enumerate(counts):
        start = lowest + position * bin_width
        bar = "#" * math.ceil(bar_width * count / largest) if count else ""
        lines.append(f"  {start:10.3f} ms ~ | {bar:<{bar_width}} {count}")
    return "\n".join(lines)


def measure_repeatedly(operation: Callable[[], object], repetitions: int, warm_up_count: int,
                       read_clock_ns: Callable[[], int]) -> tuple[list[float], list[float], object]:
    """warm-up 후 반복 측정. (warm-up 측정값, 본 측정값, 마지막 결과)를 돌려준다.

    read_clock_ns는 단조 증가 시계(예: time.perf_counter_ns)를 호출자가 공급한다.
    warm-up도 시간을 재서 돌려준다: 첫 실행이 왜 다른지 보는 것이 이 실습의 일부다.
    """
    if repetitions < 1:
        raise ValueError("repetitions는 1 이상이어야 한다")
    if warm_up_count < 0:
        raise ValueError("warm_up_count는 0 이상이어야 한다")

    def time_once() -> tuple[float, object]:
        start_ns = read_clock_ns()
        operation_result = operation()
        finish_ns = read_clock_ns()
        if finish_ns < start_ns:
            raise RuntimeError("시계가 뒤로 갔다: 단조 시계를 사용해야 한다")
        return (finish_ns - start_ns) / NANOSECONDS_PER_MILLISECOND, operation_result

    warm_up_samples = []
    last_result: object = None
    for _ in range(warm_up_count):
        elapsed_ms, last_result = time_once()
        warm_up_samples.append(elapsed_ms)
    samples = []
    for _ in range(repetitions):
        elapsed_ms, last_result = time_once()
        samples.append(elapsed_ms)
    return warm_up_samples, samples, last_result


def _read_small_text(path: Path) -> str | None:
    try:
        with path.open("rb") as system_file:
            content = system_file.read(MAX_SYSTEM_FILE_BYTES)
    except OSError:
        return None
    return content.decode("utf-8", errors="replace").replace("\0", " ").strip()


def _cpu_model_name(cpuinfo_text: str | None) -> str:
    if cpuinfo_text is None:
        return platform.processor() or NOT_REPORTED
    for key in ("model name", "Model", "Hardware"):
        for line in cpuinfo_text.splitlines():
            line_key, separator, line_value = line.partition(":")
            if separator and line_key.strip() == key:
                return line_value.strip()
    return NOT_REPORTED


def collect_environment(power_mode_label: str, cooling_label: str, root: Path = Path("/")) -> dict[str, str]:
    """측정 조건을 읽는다. 읽을 수 없는 값은 '보고되지 않음'. 식별 정보(호스트 이름, Serial)는 읽지 않는다.

    power_mode_label, cooling_label은 사람이 확인해 적는다(예: nvpmodel -q 결과, "방열판+팬").
    """
    cpuinfo_text = _read_small_text(root / "proc/cpuinfo")
    clock_khz_text = _read_small_text(root / "sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq")
    temperature_text = _read_small_text(root / "sys/class/thermal/thermal_zone0/temp")
    jetson_release = _read_small_text(root / "etc/nv_tegra_release")

    def to_scaled(text: str | None, divisor: float, unit: str) -> str:
        if text is None or not text.isdigit():
            return NOT_REPORTED
        return f"{int(text) / divisor:.1f} {unit}"

    return {
        "os": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "cpu_model": _cpu_model_name(cpuinfo_text),
        "logical_cpus": str(os.cpu_count() or NOT_REPORTED),
        "cpu0_governor": _read_small_text(root / "sys/devices/system/cpu/cpu0/cpufreq/scaling_governor") or NOT_REPORTED,
        "cpu0_clock_at_start": to_scaled(clock_khz_text, 1000.0, "MHz"),
        "thermal_zone0_at_start": to_scaled(temperature_text, 1000.0, "C"),
        "device_model": _read_small_text(root / "proc/device-tree/model") or NOT_REPORTED,
        "jetson_release": jetson_release.splitlines()[0] if jetson_release else NOT_REPORTED,
        "power_mode": power_mode_label.strip() or NOT_REPORTED,
        "cooling": cooling_label.strip() or NOT_REPORTED,
    }


def record_to_json_text(record: MeasurementRecord) -> str:
    document = asdict(record)
    document["workload"]["measurement_scope"] = record.workload.measurement_scope.value
    if record.power is not None:
        document["power"]["scope"] = record.power.scope.value
    document["samples_ms"] = list(record.samples_ms)
    document["notes"] = list(record.notes)
    return json.dumps(document, ensure_ascii=False, indent=2)


def write_record(record: MeasurementRecord, path: Path) -> None:
    path.write_text(record_to_json_text(record) + "\n", encoding="utf-8")


def _require(document: dict, key: str, expected_type: type | tuple[type, ...]) -> object:
    if key not in document:
        raise ValueError(f"필드 없음: {key}")
    field_value = document[key]
    if isinstance(field_value, bool) and expected_type is not bool:
        raise ValueError(f"{key}의 형식이 틀리다")
    if not isinstance(field_value, expected_type):
        raise ValueError(f"{key}의 형식이 틀리다")
    return field_value


def record_from_json_text(json_text: str) -> MeasurementRecord:
    """신뢰할 수 없는 JSON을 검증해 MeasurementRecord로 바꾼다. 형식이 틀리면 ValueError."""
    try:
        document = json.loads(json_text)
    except json.JSONDecodeError as error:
        raise ValueError(f"JSON 형식 오류: {error}") from error
    if not isinstance(document, dict):
        raise ValueError("최상위는 객체여야 한다")
    if _require(document, "schema_version", int) != SCHEMA_VERSION:
        raise ValueError(f"지원하는 schema_version은 {SCHEMA_VERSION}이다")
    environment = _require(document, "environment", dict)
    if not all(isinstance(key, str) and isinstance(text, str) for key, text in environment.items()):
        raise ValueError("environment는 문자열 키·값이어야 한다")
    workload_document = _require(document, "workload", dict)
    try:
        scope = MeasurementScope(_require(workload_document, "measurement_scope", str))
    except ValueError as error:
        raise ValueError(f"알 수 없는 measurement_scope: {error}") from error
    workload = WorkloadDescription(
        name=_require(workload_document, "name", str),
        version=_require(workload_document, "version", str),
        input_description=_require(workload_document, "input_description", str),
        precision=_require(workload_document, "precision", str),
        execution_unit=_require(workload_document, "execution_unit", str),
        measurement_scope=scope,
        results_digest=_require(workload_document, "results_digest", str),
    )
    power = None
    if document.get("power") is not None:
        power_document = _require(document, "power", dict)
        try:
            power_scope = PowerScope(_require(power_document, "scope", str))
        except ValueError as error:
            raise ValueError(f"알 수 없는 power.scope: {error}") from error
        power = PowerMeasurement(float(_require(power_document, "average_watts", (int, float))), power_scope,
                                 _require(power_document, "method", str))
    throughput = document.get("throughput_fps")
    if throughput is not None and (isinstance(throughput, bool) or not isinstance(throughput, (int, float))):
        raise ValueError("throughput_fps의 형식이 틀리다")
    samples = _require(document, "samples_ms", list)
    notes = document.get("notes", [])
    if not isinstance(notes, list) or not all(isinstance(note, str) for note in notes):
        raise ValueError("notes는 문자열 목록이어야 한다")
    return MeasurementRecord(
        device_label=_require(document, "device_label", str),
        recorded_at_utc=_require(document, "recorded_at_utc", str),
        environment=dict(environment),
        workload=workload,
        warm_up_count=_require(document, "warm_up_count", int),
        samples_ms=tuple(samples),
        throughput_fps=float(throughput) if throughput is not None else None,
        power=power,
        notes=tuple(notes),
    )


def read_record(path: Path) -> MeasurementRecord:
    with path.open("rb") as record_file:
        content = record_file.read(MAX_RECORD_FILE_BYTES + 1)
    if len(content) > MAX_RECORD_FILE_BYTES:
        raise ValueError(f"{path}: {MAX_RECORD_FILE_BYTES} 바이트보다 크다")
    return record_from_json_text(content.decode("utf-8"))
