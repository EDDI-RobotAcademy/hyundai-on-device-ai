"""Lab 3: 추론 시간과 입력→결과 전체 시간은 다르다 (본문 06, 07, 08, 13, 16절).

가상 카메라가 정해진 FPS로 프레임을 내보내고, 프로그램 하나가 프레임을 순서대로 처리한다.
  capture     : 카메라 프레임(320x240 RGB)을 프로그램 버퍼로 복사
  preprocess  : 32x32 흑백으로 줄이고 0~1 실수로 정규화
  inference   : **실제 AI 모델이 아닌 대체 계산**. 고정 가중치의 완전연결층(1024→16)을 repeat번 계산
  postprocess : 점수 중 가장 큰 클래스 선택, 결과 사전 만들기
  transmit    : JSON으로 직렬화하고 압축 (네트워크로 보내지는 않는다)

처리 정책은 "가장 최근 프레임": 처리하는 동안 도착한 프레임 중 마지막 것만 처리하고 나머지는 버린다.
  E2E 지연 = 결과 전송 준비가 끝난 시각 - 그 프레임이 카메라에 도착한 시각 (기다린 시간 포함)
실제 카메라·모델은 이후 모듈에서 다룬다. 여기서는 측정 범위와 분포를 구분하는 방법을 익힌다.

실행 예:
    python3 pipeline_benchmark.py --camera-fps 30 --duration 20
    python3 pipeline_benchmark.py --inference-repeat 8 --device-label pi4-team3 --output-prefix pi4-pipeline
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
import time
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab1-measure-distribution"))
import measurement  # noqa: E402  (같은 차시 Lab 1의 공통 측정 모듈)
from measurement import MeasurementRecord, MeasurementScope, PowerMeasurement, PowerScope, WorkloadDescription  # noqa: E402

WORKLOAD_VERSION = "1"
FRAME_WIDTH, FRAME_HEIGHT, CHANNEL_COUNT = 320, 240, 3
MODEL_INPUT_SIDE = 32
CLASS_COUNT = 16
REFERENCE_FRAME_COUNT = 8
FRAME_SEED = 20260201
WEIGHT_SEED = 20260202
NANOSECONDS_PER_SECOND = 1_000_000_000
STAGE_NAMES = ("capture", "preprocess", "inference", "postprocess", "transmit")
THROUGHPUT_WINDOW_SECONDS = 5


@dataclass(frozen=True)
class FrameSelection:
    """지금 처리할 프레임. frame_index가 None이면 다음 프레임 도착(wait_until_ns)까지 기다린다."""

    frame_index: int | None
    dropped_count: int
    wait_until_ns: int


def choose_next_frame(now_ns: int, start_ns: int, frame_interval_ns: int, next_index: int) -> FrameSelection:
    """가장 최근 프레임 정책. next_index보다 앞선 도착 프레임 중 마지막만 고르고 사이의 프레임은 버린다."""
    if frame_interval_ns <= 0 or now_ns < start_ns or next_index < 0:
        raise ValueError("잘못된 시각 또는 프레임 간격")
    latest_arrived_index = (now_ns - start_ns) // frame_interval_ns
    if latest_arrived_index < next_index:
        return FrameSelection(None, 0, start_ns + next_index * frame_interval_ns)
    return FrameSelection(latest_arrived_index, latest_arrived_index - next_index, now_ns)


def make_reference_frames() -> list[bytes]:
    generator = random.Random(FRAME_SEED)
    frame_size = FRAME_WIDTH * FRAME_HEIGHT * CHANNEL_COUNT
    return [generator.randbytes(frame_size) for _ in range(REFERENCE_FRAME_COUNT)]


def make_weights() -> list[list[float]]:
    generator = random.Random(WEIGHT_SEED)
    return [[generator.uniform(-1.0, 1.0) for _ in range(MODEL_INPUT_SIDE * MODEL_INPUT_SIDE)]
            for _ in range(CLASS_COUNT)]


def capture_frame(camera_frame: bytes) -> bytearray:
    return bytearray(camera_frame)  # bytes(bytes)는 복사하지 않으므로 bytearray로 복사한다 (2차시 Lab 4)


def preprocess_frame(frame_buffer: bytearray) -> list[float]:
    """최근접 표본으로 32x32로 줄이고 흑백(0~1)으로 바꾼다."""
    if len(frame_buffer) != FRAME_WIDTH * FRAME_HEIGHT * CHANNEL_COUNT:
        raise ValueError("프레임 크기가 맞지 않는다")
    features = []
    for output_row in range(MODEL_INPUT_SIDE):
        source_row = output_row * FRAME_HEIGHT // MODEL_INPUT_SIDE
        for output_column in range(MODEL_INPUT_SIDE):
            source_column = output_column * FRAME_WIDTH // MODEL_INPUT_SIDE
            offset = (source_row * FRAME_WIDTH + source_column) * CHANNEL_COUNT
            red, green, blue = frame_buffer[offset], frame_buffer[offset + 1], frame_buffer[offset + 2]
            features.append((0.299 * red + 0.587 * green + 0.114 * blue) / 255.0)
    return features


def run_stand_in_inference(features: Sequence[float], weights: Sequence[Sequence[float]], repeat_count: int) -> list[float]:
    """실제 모델이 아닌 대체 계산: 완전연결층 하나를 repeat_count번 계산한다(결과는 매번 같다)."""
    if repeat_count < 1:
        raise ValueError("repeat_count는 1 이상이어야 한다")
    scores: list[float] = []
    for _ in range(repeat_count):
        scores = [math.fsum(weight * feature for weight, feature in zip(class_weights, features))
                  for class_weights in weights]
    return scores


def postprocess_scores(scores: Sequence[float], frame_index: int) -> dict[str, object]:
    best_class = max(range(len(scores)), key=lambda class_index: scores[class_index])
    largest = scores[best_class]
    exponentials = [math.exp(score - largest) for score in scores]
    return {"frame": frame_index, "class": best_class, "confidence": exponentials[best_class] / math.fsum(exponentials)}


def serialize_for_transmit(detection: dict[str, object]) -> bytes:
    return zlib.compress(json.dumps(detection, sort_keys=True).encode("utf-8"))


def reference_results_digest(frames: Sequence[bytes], weights: Sequence[Sequence[float]]) -> str:
    """고정 입력 프레임에 대한 대체 추론 결과의 해시. 같은 코드·입력·정밀도라면 어느 장비에서나 같아야 한다."""
    class_indices = [postprocess_scores(run_stand_in_inference(preprocess_frame(bytearray(frame)), weights, 1),
                                        index)["class"] for index, frame in enumerate(frames)]
    return hashlib.sha256(json.dumps(class_indices).encode("ascii")).hexdigest()[:16]


@dataclass
class PipelineRun:
    stage_samples_ms: dict[str, list[float]]
    end_to_end_samples_ms: list[float]
    processed_count: int
    dropped_count: int
    elapsed_seconds: float
    completion_offsets_seconds: list[float]

    @property
    def throughput_fps(self) -> float:
        return self.processed_count / self.elapsed_seconds if self.elapsed_seconds > 0 else 0.0


def run_pipeline(frames: Sequence[bytes], weights: Sequence[Sequence[float]], camera_fps: float,
                 duration_seconds: float, inference_repeat: int, read_clock_ns: Callable[[], int],
                 sleep_seconds: Callable[[float], None]) -> PipelineRun:
    frame_interval_ns = int(NANOSECONDS_PER_SECOND / camera_fps)
    stage_samples: dict[str, list[float]] = {name: [] for name in STAGE_NAMES}
    end_to_end_samples: list[float] = []
    completion_offsets: list[float] = []
    dropped_total = 0
    next_index = 0
    start_ns = read_clock_ns()
    finish_ns = start_ns + int(duration_seconds * NANOSECONDS_PER_SECOND)

    while True:
        now_ns = read_clock_ns()
        if now_ns >= finish_ns:
            break
        selection = choose_next_frame(now_ns, start_ns, frame_interval_ns, next_index)
        if selection.frame_index is None:
            sleep_seconds((selection.wait_until_ns - now_ns) / NANOSECONDS_PER_SECOND)
            continue
        dropped_total += selection.dropped_count
        frame_index = selection.frame_index
        arrival_ns = start_ns + frame_index * frame_interval_ns

        stage_start_ns = read_clock_ns()
        frame_buffer = capture_frame(frames[frame_index % len(frames)])
        timestamps = [stage_start_ns, read_clock_ns()]
        features = preprocess_frame(frame_buffer)
        timestamps.append(read_clock_ns())
        scores = run_stand_in_inference(features, weights, inference_repeat)
        timestamps.append(read_clock_ns())
        detection = postprocess_scores(scores, frame_index)
        timestamps.append(read_clock_ns())
        serialize_for_transmit(detection)
        timestamps.append(read_clock_ns())

        for stage_position, stage_name in enumerate(STAGE_NAMES):
            stage_samples[stage_name].append((timestamps[stage_position + 1] - timestamps[stage_position]) / 1e6)
        end_to_end_samples.append((timestamps[-1] - arrival_ns) / 1e6)
        completion_offsets.append((timestamps[-1] - start_ns) / NANOSECONDS_PER_SECOND)
        next_index = frame_index + 1

    elapsed_seconds = (read_clock_ns() - start_ns) / NANOSECONDS_PER_SECOND
    return PipelineRun(stage_samples, end_to_end_samples, len(end_to_end_samples), dropped_total, elapsed_seconds,
                       completion_offsets)


def windowed_throughput(completion_offsets_seconds: Sequence[float], window_seconds: int,
                        total_seconds: float) -> list[float]:
    """window_seconds 구간마다 처리한 프레임 수 / 구간 길이. 끝의 불완전한 구간은 제외한다."""
    window_count = int(total_seconds // window_seconds)
    counts = [0] * window_count
    for offset in completion_offsets_seconds:
        window = int(offset // window_seconds)
        if window < window_count:
            counts[window] += 1
    return [count / window_seconds for count in counts]


def format_report(run: PipelineRun, camera_fps: float) -> str:
    lines = [f"{'구간':<14} {'p50 ms':>9} {'p95 ms':>9} {'max ms':>9} {'mean ms':>9}"]
    for stage_name in STAGE_NAMES:
        summary = measurement.summarize_latencies(run.stage_samples_ms[stage_name])
        lines.append(f"{stage_name:<14} {summary.p50_ms:9.3f} {summary.p95_ms:9.3f} {summary.maximum_ms:9.3f} {summary.mean_ms:9.3f}")
    end_to_end = measurement.summarize_latencies(run.end_to_end_samples_ms)
    lines.append(f"{'E2E (대기 포함)':<14} {end_to_end.p50_ms:9.3f} {end_to_end.p95_ms:9.3f} {end_to_end.maximum_ms:9.3f} {end_to_end.mean_ms:9.3f}")
    offered = run.processed_count + run.dropped_count
    lines.append("")
    lines.append(f"카메라 {camera_fps:g} FPS, 처리한 프레임 {run.processed_count}, 버린 프레임 {run.dropped_count} "
                 f"({100.0 * run.dropped_count / offered if offered else 0.0:.1f}%), 처리량 {run.throughput_fps:.1f} FPS")
    windows = windowed_throughput(run.completion_offsets_seconds, THROUGHPUT_WINDOW_SECONDS, run.elapsed_seconds)
    if windows:
        lines.append(f"{THROUGHPUT_WINDOW_SECONDS}초 구간별 처리량 (FPS): " + ", ".join(f"{fps:.1f}" for fps in windows))
    return "\n".join(lines)


def bounded_number(minimum: float, maximum: float, number_type: type) -> Callable[[str], float]:
    def parse(text: str) -> float:
        try:
            parsed = number_type(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(f"숫자가 아니다: {text}") from error
        if not (minimum <= parsed <= maximum):
            raise argparse.ArgumentTypeError(f"{minimum:g}~{maximum:g} 범위여야 한다: {text}")
        return parsed
    return parse


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="가상 카메라 파이프라인의 구간별·E2E 지연 측정")
    parser.add_argument("--camera-fps", type=bounded_number(1, 120, float), default=30.0)
    parser.add_argument("--duration", type=bounded_number(5, 600, float), default=20.0, help="측정 시간(초)")
    parser.add_argument("--inference-repeat", type=bounded_number(1, 50, int), default=1,
                        help="대체 추론 계산 반복 횟수 (더 무거운 모델을 흉내 낸다)")
    parser.add_argument("--device-label", help="결과 파일에 쓸 장비 이름. --output-prefix와 함께 필수")
    parser.add_argument("--output-prefix", type=Path, help="<prefix>-end_to_end.json, <prefix>-inference_only.json")
    parser.add_argument("--power-watts", type=bounded_number(0.01, 1000, float), help="측정 구간의 평균 전력(W)")
    parser.add_argument("--power-scope", choices=[scope.value for scope in PowerScope])
    parser.add_argument("--power-method", default="", help="전력 측정 방법 (계측기 이름, tegrastats 항목 등)")
    parser.add_argument("--power-mode", default="", help="확인한 전력 모드 (예: nvpmodel -q 결과)")
    parser.add_argument("--cooling", default="", help="냉각 조건")
    return parser


def build_records(run: PipelineRun, options: argparse.Namespace, environment: dict[str, str],
                  results_digest: str) -> list[tuple[Path, MeasurementRecord]]:
    power = None
    if options.power_watts is not None:
        power = PowerMeasurement(options.power_watts, PowerScope(options.power_scope), options.power_method)
    input_description = (f"synthetic {FRAME_WIDTH}x{FRAME_HEIGHT} RGB, {options.camera_fps:g} FPS camera, "
                         f"latest-frame policy, inference repeat {options.inference_repeat}")
    recorded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    notes = (f"processed {run.processed_count}, dropped {run.dropped_count}, duration {run.elapsed_seconds:.1f} s",
             "inference stage is a stand-in dense layer, not a real AI model")
    records = []
    # 처리량과 전력은 파이프라인 전체 실행 동안의 값이므로 end_to_end 기록에만 붙인다.
    for scope, samples, throughput, run_power in (
            (MeasurementScope.END_TO_END, run.end_to_end_samples_ms, run.throughput_fps, power),
            (MeasurementScope.INFERENCE_ONLY, run.stage_samples_ms["inference"], None, None)):
        workload = WorkloadDescription("stand_in_vision_pipeline", WORKLOAD_VERSION, input_description,
                                       "float64 (Python float)", "CPU", scope, results_digest)
        record = MeasurementRecord(options.device_label, recorded_at, environment, workload, warm_up_count=0,
                                   samples_ms=tuple(samples), throughput_fps=throughput, power=run_power, notes=notes)
        records.append((Path(f"{options.output_prefix}-{scope.value}.json"), record))
    return records


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_argument_parser().parse_args(arguments)
    if options.output_prefix is not None and not options.device_label:
        print("--output-prefix를 쓰려면 --device-label이 필요하다", file=sys.stderr)
        return 2
    if (options.power_watts is None) != (options.power_scope is None) or (
            options.power_watts is not None and not options.power_method.strip()):
        print("전력은 --power-watts, --power-scope, --power-method를 함께 줘야 한다 (범위를 모르는 값은 비교할 수 없다)",
              file=sys.stderr)
        return 2

    environment = measurement.collect_environment(options.power_mode, options.cooling)
    frames = make_reference_frames()
    weights = make_weights()
    results_digest = reference_results_digest(frames, weights)
    print(f"결과 해시 {results_digest} (고정 입력 {REFERENCE_FRAME_COUNT}프레임의 대체 추론 결과). "
          f"{options.duration:g}초 측정 중...")
    sys.stdout.flush()
    run = run_pipeline(frames, weights, options.camera_fps, options.duration, options.inference_repeat,
                       time.perf_counter_ns, time.sleep)
    if run.processed_count == 0:
        print("처리한 프레임이 없다", file=sys.stderr)
        return 1
    print(format_report(run, options.camera_fps))
    print(f"측정 시작 시 조건: 클록 {environment['cpu0_clock_at_start']}, 온도 {environment['thermal_zone0_at_start']}")

    if options.output_prefix is not None:
        try:
            for path, record in build_records(run, options, environment, results_digest):
                measurement.write_record(record, path)
                print(f"기록 저장: {path}")
        except (ValueError, OSError) as error:
            print(f"결과 파일을 쓰지 못했다: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
