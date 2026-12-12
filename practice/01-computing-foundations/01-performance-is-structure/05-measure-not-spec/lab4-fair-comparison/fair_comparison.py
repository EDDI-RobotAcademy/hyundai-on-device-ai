"""Lab 4: 두 장비의 측정 기록을 비교하기 전에 "같은 질문에 답하는 숫자인가"부터 확인한다 (본문 10, 12, 14, 15절).

입력은 Lab 1(cpu_workloads.py)과 Lab 3(pipeline_benchmark.py)이 만든 측정 기록 JSON이다.
  compare A.json B.json : 작업 조건·환경 차이를 나열하고 비교의 종류를 판정한 뒤 분포와 효율을 나란히 보여 준다
  table A.json B.json … : 본문 15절 형식의 비교표(Markdown). 기록이 없는 칸은 "미측정"으로 남긴다
  lecture-efficiency    : 본문 12절의 가상 FPS/W 예시를 다시 계산한다

비교 종류 판정 (본문 10절):
  - 작업 이름·버전·입력 또는 측정 범위가 다르면: 비교할 수 없다
  - 정밀도나 실행 장치(CPU/GPU)가 다르면: 제품 솔루션 비교. 정확도·전력을 함께 봐야 한다
  - 같은 입력·정밀도인데 결과 해시가 다르면: 비교할 수 없다. 코드·입력이 같은지 먼저 확인한다
  - 그 밖에는: 하드웨어·실행 환경 비교
FPS/W는 두 기록 모두 같은 범위(PowerScope)에서 잰 전력이 있을 때만 계산한다 (본문 12절).
사양표 숫자(TOPS, 코어 수, 클록)는 입력으로 받지 않는다: 측정하지 않은 칸은 채우지 않는다 (본문 15절).
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab1-measure-distribution"))
import measurement  # noqa: E402  (같은 차시 Lab 1의 공통 측정 모듈)
from measurement import MeasurementRecord, MeasurementScope  # noqa: E402

NOT_MEASURED = "미측정"
MAX_TABLE_FILES = 20
FEW_SAMPLES_LIMIT = 20
LECTURE_EFFICIENCY_EXAMPLE = (("장치 A", 20.0, 10.0), ("장치 B", 30.0, 20.0))  # 본문 12절 가상 예시 (FPS, W)

WORKLOAD_IDENTITY_FIELDS = (("name", "작업"), ("version", "코드 버전"), ("input_description", "입력"))
WORKLOAD_EXECUTION_FIELDS = (("precision", "정밀도"), ("execution_unit", "실행 장치"))
ENVIRONMENT_FIELDS = (("device_model", "보드"), ("cpu_model", "CPU"), ("logical_cpus", "논리 CPU 수"), ("os", "OS"),
                      ("python", "Python"), ("jetson_release", "Jetson Linux"), ("cpu0_governor", "governor"),
                      ("cpu0_clock_at_start", "시작 클록"), ("thermal_zone0_at_start", "시작 온도"),
                      ("power_mode", "전력 모드"), ("cooling", "냉각"))
NOT_MEASURED_ROWS = (("최대 메모리 사용량", "이 차시 도구는 재지 않는다"),
                     ("지속 처리량", "4차시 Lab 4-B처럼 장시간 실행해 직접 적는다"))


class ComparisonKind(Enum):
    HARDWARE = "하드웨어·실행 환경 비교 (본문 10절 ①): 같은 작업·정밀도·실행 장치·측정 범위"
    SOLUTION = "제품 솔루션 비교 (본문 10절 ②): 실행 방식이 다르다. 속도와 함께 정확도·전력을 비교해야 한다"
    NOT_COMPARABLE = "비교할 수 없음: 다른 질문에 답하는 숫자다"


@dataclass(frozen=True)
class ConditionDifference:
    label: str
    left_text: str
    right_text: str


@dataclass(frozen=True)
class ComparisonVerdict:
    kind: ComparisonKind
    reasons: tuple[str, ...]
    cautions: tuple[str, ...]


def workload_field_text(record: MeasurementRecord, field_name: str) -> str:
    field_value = getattr(record.workload, field_name)
    return field_value.value if isinstance(field_value, Enum) else str(field_value)


def find_workload_differences(left: MeasurementRecord, right: MeasurementRecord,
                              fields: Sequence[tuple[str, str]]) -> list[ConditionDifference]:
    return [ConditionDifference(label, workload_field_text(left, name), workload_field_text(right, name))
            for name, label in fields if workload_field_text(left, name) != workload_field_text(right, name)]


def find_environment_differences(left: MeasurementRecord, right: MeasurementRecord) -> list[ConditionDifference]:
    differences = []
    for key, label in ENVIRONMENT_FIELDS:
        left_text = left.environment.get(key, measurement.NOT_REPORTED)
        right_text = right.environment.get(key, measurement.NOT_REPORTED)
        if left_text != right_text:
            differences.append(ConditionDifference(label, left_text, right_text))
    return differences


def collect_cautions(left: MeasurementRecord, right: MeasurementRecord) -> list[str]:
    cautions = []
    if left.warm_up_count != right.warm_up_count:
        cautions.append(f"warm-up 횟수가 다르다 ({left.warm_up_count} vs {right.warm_up_count})")
    for record in (left, right):
        for key, label in (("power_mode", "전력 모드"), ("cooling", "냉각 조건")):
            if record.environment.get(key, measurement.NOT_REPORTED) == measurement.NOT_REPORTED:
                cautions.append(f"{record.device_label}: {label} 기록 없음")
        if len(record.samples_ms) < FEW_SAMPLES_LIMIT:
            cautions.append(f"{record.device_label}: 측정값이 {len(record.samples_ms)}개뿐이다. p95를 믿기 어렵다")
    return cautions


def classify_comparison(left: MeasurementRecord, right: MeasurementRecord) -> ComparisonVerdict:
    cautions = tuple(collect_cautions(left, right))
    identity_differences = find_workload_differences(left, right, WORKLOAD_IDENTITY_FIELDS)
    if identity_differences:
        return ComparisonVerdict(ComparisonKind.NOT_COMPARABLE,
                                 tuple(f"{difference.label} 불일치 ({difference.left_text} vs {difference.right_text})"
                                       for difference in identity_differences), cautions)
    if left.workload.measurement_scope is not right.workload.measurement_scope:
        return ComparisonVerdict(ComparisonKind.NOT_COMPARABLE,
                                 (f"측정 범위가 다르다 ({left.workload.measurement_scope.value} vs "
                                  f"{right.workload.measurement_scope.value})",), cautions)
    execution_differences = find_workload_differences(left, right, WORKLOAD_EXECUTION_FIELDS)
    digests_differ = left.workload.results_digest != right.workload.results_digest
    if execution_differences:
        reasons = [f"{difference.label} 불일치 ({difference.left_text} vs {difference.right_text})"
                   for difference in execution_differences]
        if digests_differ:
            reasons.append("결과 해시가 다르다: 정확도를 따로 측정해 함께 보고해야 한다")
        return ComparisonVerdict(ComparisonKind.SOLUTION, tuple(reasons), cautions)
    if digests_differ:
        return ComparisonVerdict(ComparisonKind.NOT_COMPARABLE,
                                 ("같은 작업·입력·정밀도인데 결과 해시가 다르다: 코드와 입력이 정말 같은지 먼저 확인한다",),
                                 cautions)
    return ComparisonVerdict(ComparisonKind.HARDWARE, (), cautions)


def describe_efficiency(record: MeasurementRecord) -> str:
    if record.throughput_fps is None or record.power is None:
        return "-"
    frames_per_watt = record.throughput_fps / record.power.average_watts
    if record.throughput_fps == 0.0:
        return f"{frames_per_watt:.2f} FPS/W"
    millijoules_per_frame = record.power.average_watts / record.throughput_fps * 1000.0
    return f"{frames_per_watt:.2f} FPS/W, 프레임당 {millijoules_per_frame:.1f} mJ"


def explain_efficiency_comparison(left: MeasurementRecord, right: MeasurementRecord) -> str:
    """FPS/W를 비교해도 되는지 설명한다. 비교할 수 없으면 그 이유를 돌려준다."""
    if left.throughput_fps is None or right.throughput_fps is None:
        return "FPS/W 계산하지 않음: 처리량(FPS)이 없는 기록이 있다 (end_to_end 기록에만 처리량이 있다)"
    if left.power is None or right.power is None:
        return "FPS/W 계산하지 않음: 전력을 측정하지 않은 기록이 있다"
    if left.power.scope is not right.power.scope:
        return (f"FPS/W 비교하지 않음: 전력 측정 범위가 다르다 ({left.power.scope.value} vs "
                f"{right.power.scope.value}). 같은 범위에서 다시 재야 한다 (본문 12절)")
    return (f"FPS/W ({left.power.scope.value}): {left.device_label} {describe_efficiency(left)} / "
            f"{right.device_label} {describe_efficiency(right)}")


def format_comparison(left: MeasurementRecord, right: MeasurementRecord) -> str:
    verdict = classify_comparison(left, right)
    lines = [f"비교: {left.device_label} (왼쪽) vs {right.device_label} (오른쪽)", "", f"판정: {verdict.kind.value}"]
    lines += [f"  - {reason}" for reason in verdict.reasons]
    lines += ["", "작업 조건:"]
    for name, label in WORKLOAD_IDENTITY_FIELDS + WORKLOAD_EXECUTION_FIELDS + (
            ("measurement_scope", "측정 범위"), ("results_digest", "결과 해시")):
        left_text, right_text = workload_field_text(left, name), workload_field_text(right, name)
        marker = "같음" if left_text == right_text else "다름"
        lines.append(f"  [{marker}] {label}: {left_text} | {right_text}")
    lines += ["", "환경 차이 (결과를 보고할 때 함께 적는다):"]
    environment_differences = find_environment_differences(left, right)
    lines += [f"  {difference.label}: {difference.left_text} | {difference.right_text}"
              for difference in environment_differences] or ["  없음"]
    if verdict.cautions:
        lines += ["", "주의:"] + [f"  - {caution}" for caution in verdict.cautions]

    lines += ["", f"{'':<16}{'n':>6}{'mean':>10}{'p50':>10}{'p95':>10}{'max':>10}  (ms)"]
    summaries = []
    for record in (left, right):
        summary = measurement.summarize_latencies(record.samples_ms)
        summaries.append(summary)
        lines.append(f"{record.device_label:<16}{summary.sample_count:>6}{summary.mean_ms:>10.3f}{summary.p50_ms:>10.3f}"
                     f"{summary.p95_ms:>10.3f}{summary.maximum_ms:>10.3f}")
    if verdict.kind is ComparisonKind.NOT_COMPARABLE:
        lines.append("p50 비율: 계산하지 않음 (비교할 수 없는 기록)")
    elif summaries[1].p50_ms > 0.0:
        lines.append(f"p50 비율 (왼쪽/오른쪽): {summaries[0].p50_ms / summaries[1].p50_ms:.2f}  "
                     f"p95 비율: {summaries[0].p95_ms / summaries[1].p95_ms:.2f}")
    lines += ["", explain_efficiency_comparison(left, right)]
    return "\n".join(lines)


def table_rows_for(record: MeasurementRecord) -> list[tuple[str, str]]:
    """기록 하나가 채우는 (지표 이름, 값) 목록. 지표 이름에 작업·조건을 넣어 서로 다른 측정이 한 칸에 섞이지 않게 한다."""
    workload = record.workload
    summary = measurement.summarize_latencies(record.samples_ms)
    rows: list[tuple[str, str]] = []
    if workload.measurement_scope is MeasurementScope.CODE_SECTION:
        rows.append((f"CPU 작업 p50 ms ({workload.name})", f"{summary.p50_ms:.3f}"))
    elif workload.measurement_scope is MeasurementScope.INFERENCE_ONLY:
        rows.append((f"추론 지연 p50 ms ({workload.name}, {workload.precision}, {workload.execution_unit})",
                     f"{summary.p50_ms:.3f}"))
    else:
        rows.append((f"E2E 지연 p50 ms ({workload.name})", f"{summary.p50_ms:.3f}"))
        rows.append((f"E2E 지연 p95 ms ({workload.name})", f"{summary.p95_ms:.3f}"))
    if record.throughput_fps is not None:
        rows.append((f"처리량 FPS ({workload.name})", f"{record.throughput_fps:.1f}"))
    if record.power is not None:
        rows.append((f"전력 W [{record.power.scope.value}] ({workload.name})", f"{record.power.average_watts:.2f}"))
        if record.throughput_fps is not None:
            rows.append((f"FPS/W [{record.power.scope.value}] ({workload.name})",
                         f"{record.throughput_fps / record.power.average_watts:.2f}"))
    return rows


def build_measurement_table(records: Sequence[MeasurementRecord]) -> str:
    device_labels: list[str] = []
    cells: dict[str, dict[str, str]] = {}
    for record in records:
        if record.device_label not in device_labels:
            device_labels.append(record.device_label)
        for row_label, cell_text in table_rows_for(record):
            row = cells.setdefault(row_label, {})
            if record.device_label in row:
                raise ValueError(f"{record.device_label}의 '{row_label}' 기록이 두 개다. 하나만 넣는다")
            row[record.device_label] = cell_text
    lines = ["| 지표 | " + " | ".join(device_labels) + " |", "|---" * (len(device_labels) + 1) + "|"]
    for row_label, row in cells.items():
        lines.append(f"| {row_label} | " + " | ".join(row.get(label, NOT_MEASURED) for label in device_labels) + " |")
    for row_label, _ in NOT_MEASURED_ROWS:
        lines.append(f"| {row_label} | " + " | ".join(NOT_MEASURED for _ in device_labels) + " |")
    lines.append("")
    lines.append(f"'{NOT_MEASURED}' 칸은 측정하지 않았다는 뜻이다. 사양표 숫자로 채우지 않는다.")
    lines += [f"- {row_label}: {hint}" for row_label, hint in NOT_MEASURED_ROWS]
    return "\n".join(lines)


def format_lecture_efficiency() -> str:
    lines = ["본문 12절 가상 산술 예시 (Raspberry Pi·Jetson 측정값 아님):"]
    for device_name, frames_per_second, watts in LECTURE_EFFICIENCY_EXAMPLE:
        lines.append(f"  {device_name}: {frames_per_second:g} FPS / {watts:g} W = {frames_per_second / watts:.1f} FPS/W, "
                     f"프레임당 {watts / frames_per_second * 1000.0:.0f} mJ")
    return "\n".join(lines)


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="측정 기록의 조건 확인과 공정 비교")
    commands = parser.add_subparsers(dest="command_name", required=True)
    compare_parser = commands.add_parser("compare", help="두 기록의 조건·분포·효율 비교")
    compare_parser.add_argument("left_path", type=Path)
    compare_parser.add_argument("right_path", type=Path)
    table_parser = commands.add_parser("table", help="본문 15절 형식의 비교표 (Markdown)")
    table_parser.add_argument("record_paths", type=Path, nargs="+")
    commands.add_parser("lecture-efficiency", help="본문 12절 FPS/W 예시")
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_argument_parser().parse_args(arguments)
    if options.command_name == "lecture-efficiency":
        print(format_lecture_efficiency())
        return 0
    paths = [options.left_path, options.right_path] if options.command_name == "compare" else options.record_paths
    if len(paths) > MAX_TABLE_FILES:
        print(f"기록 파일은 {MAX_TABLE_FILES}개까지 받는다", file=sys.stderr)
        return 2
    try:
        records = [measurement.read_record(path) for path in paths]
        report = format_comparison(*records) if options.command_name == "compare" else build_measurement_table(records)
    except (OSError, ValueError, UnicodeDecodeError) as error:
        print(f"기록을 읽지 못했다: {error}", file=sys.stderr)
        return 1
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
