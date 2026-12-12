"""Lab 2: 경보가 늦다. 어디가 느린가? (본문 03, 07, 08, 09, 16, 18절)

본문 18절 시나리오를 작게 흉내 낸 위험 구역 경보 파이프라인이다. 한 프레임을 순서대로 처리한다.
  capture        : 카메라 프레임(320x240 RGB, 합성 데이터)을 버퍼로 복사
  preprocess     : 32x32 흑백 특징으로 변환
  inference      : **실제 AI 모델이 아닌 대체 계산** (고정 가중치 완전연결층 1024→8)
  alarm_decision : 가장 높은 점수의 클래스가 위험 클래스면 경보

preprocess에는 두 가지 구현(variant)이 있다.
  baseline    : 프레임 전체를 픽셀 목록으로 한 번 더 복사하고, 전체 해상도(76,800 픽셀)를 흑백으로 바꾼 뒤 1,024개만 골라 쓴다
  single-pass : 필요한 1,024개 위치의 픽셀만 바로 흑백으로 바꾼다
두 구현은 **같은 결과**를 내야 한다 (결과 해시로 확인). 결과가 바뀌면 최적화가 아니라 다른 계산이다.

명령:
  run     : 구간별 시간(벤치마크). 측정 기록 JSON을 남길 수 있다 (5차시 형식, Lab 4가 읽는다)
  profile : cProfile(계측 기반)로 함수별 호출 수·tottime·cumtime, 그리고 프로파일러 자체의 부담
  sample  : 샘플링 프로파일러로 글자 Flame Graph
"""

from __future__ import annotations

import argparse
import cProfile
import hashlib
import io
import json
import math
import pstats
import random
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "05-measure-not-spec" / "lab1-measure-distribution"))
import measurement  # noqa: E402  (5차시 Lab 1의 측정 기록 모듈)
from measurement import MeasurementRecord, MeasurementScope, WorkloadDescription  # noqa: E402

import stack_sampler  # noqa: E402

FRAME_WIDTH, FRAME_HEIGHT, CHANNEL_COUNT = 320, 240, 3
MODEL_INPUT_SIDE = 32
CLASS_COUNT = 8
HAZARD_CLASS_INDICES = frozenset({2, 5})  # 가상 클래스: "구역 안 작업자"에 해당한다고 가정
REFERENCE_FRAME_COUNT = 4
FRAME_SEED = 20260301
WEIGHT_SEED = 20260302
STAGE_NAMES = ("capture", "preprocess", "inference", "alarm_decision")
NANOSECONDS_PER_MILLISECOND = 1_000_000
MIN_FRAMES, MAX_FRAMES = 5, 2000
MAX_WARM_UP_FRAMES = 50


class PreprocessVariant(Enum):
    BASELINE = "baseline"
    SINGLE_PASS = "single-pass"


@dataclass(frozen=True)
class AlarmDecision:
    frame_number: int
    class_index: int
    alarm_raised: bool


@dataclass
class PipelineTiming:
    stage_samples_ms: dict[str, list[float]]
    frame_samples_ms: list[float]
    decisions: list[AlarmDecision]


def make_reference_frames() -> list[bytes]:
    generator = random.Random(FRAME_SEED)
    return [generator.randbytes(FRAME_WIDTH * FRAME_HEIGHT * CHANNEL_COUNT) for _ in range(REFERENCE_FRAME_COUNT)]


def make_weights() -> list[list[float]]:
    generator = random.Random(WEIGHT_SEED)
    return [[generator.uniform(-1.0, 1.0) for _ in range(MODEL_INPUT_SIDE * MODEL_INPUT_SIDE)]
            for _ in range(CLASS_COUNT)]


def capture_frame(camera_frame: bytes) -> bytearray:
    return bytearray(camera_frame)


def to_grayscale(red: int, green: int, blue: int) -> float:
    return (0.299 * red + 0.587 * green + 0.114 * blue) / 255.0


def sampled_positions() -> list[tuple[int, int]]:
    """32x32로 줄일 때 쓰는 원본 좌표(행, 열). 최근접 표본."""
    return [(output_row * FRAME_HEIGHT // MODEL_INPUT_SIDE, output_column * FRAME_WIDTH // MODEL_INPUT_SIDE)
            for output_row in range(MODEL_INPUT_SIDE) for output_column in range(MODEL_INPUT_SIDE)]


def validate_frame(frame_buffer: bytearray) -> None:
    if len(frame_buffer) != FRAME_WIDTH * FRAME_HEIGHT * CHANNEL_COUNT:
        raise ValueError("프레임 크기가 맞지 않는다")


def preprocess_baseline(frame_buffer: bytearray) -> list[float]:
    """일부러 비효율적인 구현: 프레임을 픽셀 목록으로 복사하고, 전체 해상도를 변환한 뒤 일부만 쓴다."""
    validate_frame(frame_buffer)
    pixels = [tuple(frame_buffer[offset:offset + CHANNEL_COUNT])
              for offset in range(0, len(frame_buffer), CHANNEL_COUNT)]
    grayscale_rows = [[to_grayscale(*pixels[row * FRAME_WIDTH + column]) for column in range(FRAME_WIDTH)]
                      for row in range(FRAME_HEIGHT)]
    return [grayscale_rows[row][column] for row, column in sampled_positions()]


def preprocess_single_pass(frame_buffer: bytearray) -> list[float]:
    """필요한 위치의 픽셀만 바로 변환한다. baseline과 같은 값을 낸다."""
    validate_frame(frame_buffer)
    features = []
    for row, column in sampled_positions():
        offset = (row * FRAME_WIDTH + column) * CHANNEL_COUNT
        features.append(to_grayscale(frame_buffer[offset], frame_buffer[offset + 1], frame_buffer[offset + 2]))
    return features


PREPROCESS_FUNCTIONS: dict[PreprocessVariant, Callable[[bytearray], list[float]]] = {
    PreprocessVariant.BASELINE: preprocess_baseline,
    PreprocessVariant.SINGLE_PASS: preprocess_single_pass,
}


def run_stand_in_inference(features: Sequence[float], weights: Sequence[Sequence[float]]) -> list[float]:
    """실제 모델이 아닌 대체 계산: 완전연결층 하나."""
    return [math.fsum(weight * feature for weight, feature in zip(class_weights, features)) for class_weights in weights]


def decide_alarm(scores: Sequence[float], frame_number: int) -> AlarmDecision:
    best_class = max(range(len(scores)), key=lambda class_index: scores[class_index])
    return AlarmDecision(frame_number, best_class, best_class in HAZARD_CLASS_INDICES)


def run_frames(frames: Sequence[bytes], weights: Sequence[Sequence[float]], variant: PreprocessVariant,
               frame_count: int, read_clock_ns: Callable[[], int]) -> PipelineTiming:
    preprocess = PREPROCESS_FUNCTIONS[variant]
    stage_samples: dict[str, list[float]] = {name: [] for name in STAGE_NAMES}
    frame_samples: list[float] = []
    decisions: list[AlarmDecision] = []
    for frame_number in range(frame_count):
        timestamps = [read_clock_ns()]
        frame_buffer = capture_frame(frames[frame_number % len(frames)])
        timestamps.append(read_clock_ns())
        features = preprocess(frame_buffer)
        timestamps.append(read_clock_ns())
        scores = run_stand_in_inference(features, weights)
        timestamps.append(read_clock_ns())
        decisions.append(decide_alarm(scores, frame_number))
        timestamps.append(read_clock_ns())
        for position, stage_name in enumerate(STAGE_NAMES):
            stage_samples[stage_name].append((timestamps[position + 1] - timestamps[position]) / NANOSECONDS_PER_MILLISECOND)
        frame_samples.append((timestamps[-1] - timestamps[0]) / NANOSECONDS_PER_MILLISECOND)
    return PipelineTiming(stage_samples, frame_samples, decisions)


def results_digest(decisions: Sequence[AlarmDecision]) -> str:
    """기준 프레임들의 (클래스, 경보) 결과 해시. 구현을 바꿔도 같아야 한다."""
    reference = [(decision.class_index, decision.alarm_raised) for decision in decisions[:REFERENCE_FRAME_COUNT]]
    return hashlib.sha256(json.dumps(reference).encode("ascii")).hexdigest()[:16]


def format_stage_table(timing: PipelineTiming) -> str:
    stage_means = {name: sum(samples) / len(samples) for name, samples in timing.stage_samples_ms.items()}
    mean_total = sum(stage_means.values())
    lines = [f"{'구간':<16}{'p50 ms':>10}{'p95 ms':>10}{'mean ms':>10}{'비중':>8}"]
    for stage_name in STAGE_NAMES:
        summary = measurement.summarize_latencies(timing.stage_samples_ms[stage_name])
        share = 100.0 * stage_means[stage_name] / mean_total if mean_total > 0 else 0.0
        lines.append(f"{stage_name:<16}{summary.p50_ms:>10.3f}{summary.p95_ms:>10.3f}{stage_means[stage_name]:>10.3f}{share:>7.1f}%")
    frame_summary = measurement.summarize_latencies(timing.frame_samples_ms)
    lines.append(f"{'프레임 전체':<16}{frame_summary.p50_ms:>10.3f}{frame_summary.p95_ms:>10.3f}{frame_summary.mean_ms:>10.3f}")
    alarm_count = sum(decision.alarm_raised for decision in timing.decisions)
    lines.append(f"프레임 {len(timing.frame_samples_ms)}개 처리, 경보 {alarm_count}회, 결과 해시 {results_digest(timing.decisions)}")
    return "\n".join(lines)


def profile_frames(frames: Sequence[bytes], weights: Sequence[Sequence[float]], variant: PreprocessVariant,
                   frame_count: int) -> tuple[str, float, float]:
    """(cProfile 보고서, 프로파일러 없이 잰 ms, 프로파일러를 켜고 잰 ms)."""
    started_ns = time.perf_counter_ns()
    run_frames(frames, weights, variant, frame_count, time.perf_counter_ns)
    plain_ms = (time.perf_counter_ns() - started_ns) / NANOSECONDS_PER_MILLISECOND

    profiler = cProfile.Profile()
    started_ns = time.perf_counter_ns()
    profiler.enable()
    run_frames(frames, weights, variant, frame_count, time.perf_counter_ns)
    profiler.disable()
    profiled_ms = (time.perf_counter_ns() - started_ns) / NANOSECONDS_PER_MILLISECOND

    report_stream = io.StringIO()
    statistics_view = pstats.Stats(profiler, stream=report_stream).strip_dirs()
    report_stream.write("=== cumtime 순 (하위 호출 포함) ===\n")
    statistics_view.sort_stats(pstats.SortKey.CUMULATIVE).print_stats(12)
    report_stream.write("=== tottime 순 (그 함수 자체) ===\n")
    statistics_view.sort_stats(pstats.SortKey.TIME).print_stats(8)
    return report_stream.getvalue(), plain_ms, profiled_ms


def sample_frames(frames: Sequence[bytes], weights: Sequence[Sequence[float]], variant: PreprocessVariant,
                  frame_count: int, interval_seconds: float) -> str:
    started_ns = time.perf_counter_ns()
    with stack_sampler.StackSampler(threading.get_ident(), interval_seconds) as sampler:
        run_frames(frames, weights, variant, frame_count, time.perf_counter_ns)
    elapsed_ms = (time.perf_counter_ns() - started_ns) / NANOSECONDS_PER_MILLISECOND
    stack_counts = sampler.stack_counts
    sample_count = sum(stack_counts.values())
    effective_interval = f"{elapsed_ms / sample_count:.1f} ms" if sample_count else "계산 불가"
    header = (f"실행 {elapsed_ms:.0f} ms 동안 표본 {sample_count}개: 요청한 간격 {interval_seconds * 1000:g} ms, "
              f"실제 평균 간격 {effective_interval}")
    return header + "\n" + stack_sampler.format_flame_text(stack_counts, start_at_function="run_frames")


def bounded_integer(minimum: int, maximum: int) -> Callable[[str], int]:
    def parse(text: str) -> int:
        try:
            parsed = int(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(f"정수가 아니다: {text}") from error
        if not minimum <= parsed <= maximum:
            raise argparse.ArgumentTypeError(f"{minimum}~{maximum} 범위여야 한다: {text}")
        return parsed
    return parse


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="위험 구역 경보 파이프라인의 벤치마크와 프로파일링")
    commands = parser.add_subparsers(dest="command_name", required=True)
    variant_choices = [variant.value for variant in PreprocessVariant]
    run_parser = commands.add_parser("run", help="구간별 시간 측정")
    run_parser.add_argument("--variant", choices=variant_choices, default=PreprocessVariant.BASELINE.value)
    run_parser.add_argument("--frames", type=bounded_integer(MIN_FRAMES, MAX_FRAMES), default=60)
    run_parser.add_argument("--warm-up", type=bounded_integer(0, MAX_WARM_UP_FRAMES), default=3)
    run_parser.add_argument("--device-label", help="기록에 쓸 장비 이름. --output과 함께 필수")
    run_parser.add_argument("--output", type=Path, help="측정 기록 JSON (프레임 전체 시간 분포)")
    run_parser.add_argument("--power-mode", default="")
    run_parser.add_argument("--cooling", default="")
    profile_parser = commands.add_parser("profile", help="cProfile 보고서")
    profile_parser.add_argument("--variant", choices=variant_choices, default=PreprocessVariant.BASELINE.value)
    profile_parser.add_argument("--frames", type=bounded_integer(MIN_FRAMES, MAX_FRAMES), default=20)
    sample_parser = commands.add_parser("sample", help="샘플링 프로파일러 Flame Graph")
    sample_parser.add_argument("--variant", choices=variant_choices, default=PreprocessVariant.BASELINE.value)
    sample_parser.add_argument("--frames", type=bounded_integer(MIN_FRAMES, MAX_FRAMES), default=200)
    sample_parser.add_argument("--interval-ms", type=bounded_integer(1, 100), default=2)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_argument_parser().parse_args(arguments)
    variant = PreprocessVariant(options.variant)
    frames, weights = make_reference_frames(), make_weights()

    if options.command_name == "profile":
        report, plain_ms, profiled_ms = profile_frames(frames, weights, variant, options.frames)
        print(report)
        print(f"프로파일러 없이 {plain_ms:.1f} ms, cProfile을 켜고 {profiled_ms:.1f} ms "
              f"({profiled_ms / plain_ms:.1f}배). 프로파일러 자체가 실행을 느리게 한다.")
        return 0
    if options.command_name == "sample":
        print(sample_frames(frames, weights, variant, options.frames, options.interval_ms / 1000.0))
        return 0

    if options.output is not None and not options.device_label:
        print("--output을 쓰려면 --device-label이 필요하다", file=sys.stderr)
        return 2
    environment = measurement.collect_environment(options.power_mode, options.cooling)
    if options.warm_up:
        run_frames(frames, weights, variant, options.warm_up, time.perf_counter_ns)
    timing = run_frames(frames, weights, variant, options.frames, time.perf_counter_ns)
    print(f"variant: {variant.value}, warm-up {options.warm_up}프레임 제외")
    print(format_stage_table(timing))
    if options.output is not None:
        try:
            record = MeasurementRecord(
                device_label=options.device_label,
                recorded_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                environment=environment,
                workload=WorkloadDescription("alarm_pipeline", variant.value,
                                             f"synthetic {FRAME_WIDTH}x{FRAME_HEIGHT} RGB, {REFERENCE_FRAME_COUNT} frames cycled",
                                             "float64 (Python float)", "CPU", MeasurementScope.CODE_SECTION,
                                             results_digest(timing.decisions)),
                warm_up_count=options.warm_up,
                samples_ms=tuple(timing.frame_samples_ms),
                notes=("per-frame time: capture to alarm decision, frames processed back to back",
                       "inference stage is a stand-in dense layer, not a real AI model"),
            )
            measurement.write_record(record, options.output)
        except (ValueError, OSError) as error:
            print(f"결과 파일을 쓰지 못했다: {error}", file=sys.stderr)
            return 1
        print(f"기록 저장: {options.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
