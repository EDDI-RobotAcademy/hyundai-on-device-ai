"""영상 처리 파이프라인의 지연(latency)과 처리량(throughput) 모델 (본문 10절, 03절).

카메라 입력 → 전처리 → AI 추론 → 결과 전송처럼 단계별 처리 시간이 주어졌을 때 계산한다.
- 순차 처리: 한 프레임을 끝까지 처리한 뒤 다음 프레임을 시작한다.
- 파이프라인 처리: 단계마다 담당 자원이 따로 있어(예: 카메라·CPU·GPU·네트워크) 여러 프레임이 겹쳐 진행된다.
  처리량은 가장 느린 단계(병목)가 정하고, 한 프레임의 지연은 줄지 않는다.
- 단계 하나를 k배 빠르게 했을 때 전체가 얼마나 좋아지는가.
- 암달의 법칙: 병렬화할 수 없는 비율이 s일 때 N개 코어의 최대 속도 향상.

단계 시간은 모델의 입력일 뿐이다. 내장 예시(`lecture`)의 숫자는 **설명용 가상 값**이며 실제 장비 측정값이 아니다.

실행 예:
    python3 pipeline_model.py lecture
    python3 pipeline_model.py custom --stage camera=33.3 --stage inference=40 --speed-up inference=2
    python3 pipeline_model.py amdahl --serial-fraction 0.2 --workers 1 2 4 6
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from typing import Sequence

MILLISECONDS_PER_SECOND = 1000.0


@dataclass(frozen=True)
class PipelineStage:
    name: str
    duration_ms: float

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("단계 이름이 비어 있다")
        if not math.isfinite(self.duration_ms) or self.duration_ms <= 0.0:
            raise ValueError(f"{self.name}: 처리 시간은 0보다 큰 유한한 값(ms)이어야 한다")


@dataclass(frozen=True)
class PipelineEstimate:
    frame_latency_ms: float  # 한 프레임이 입력부터 결과까지 걸리는 시간 (대기 시간 제외)
    sequential_throughput_fps: float
    pipelined_throughput_fps: float
    bottleneck_stage_name: str


def _validate_stages(stages: Sequence[PipelineStage]) -> None:
    if not stages:
        raise ValueError("단계가 하나 이상 필요하다")
    names = [stage.name for stage in stages]
    if len(set(names)) != len(names):
        raise ValueError("단계 이름이 중복된다")


def estimate_pipeline(stages: Sequence[PipelineStage]) -> PipelineEstimate:
    _validate_stages(stages)
    total_ms = sum(stage.duration_ms for stage in stages)
    bottleneck = max(stages, key=lambda stage: stage.duration_ms)
    return PipelineEstimate(
        frame_latency_ms=total_ms,
        sequential_throughput_fps=MILLISECONDS_PER_SECOND / total_ms,
        pipelined_throughput_fps=MILLISECONDS_PER_SECOND / bottleneck.duration_ms,
        bottleneck_stage_name=bottleneck.name,
    )


def speed_up_stage(stages: Sequence[PipelineStage], stage_name: str, speed_up_factor: float) -> list[PipelineStage]:
    """stage_name 단계만 speed_up_factor배 빠르게 한 새 목록. 없는 이름이나 1 미만 배율은 ValueError."""
    _validate_stages(stages)
    if not math.isfinite(speed_up_factor) or speed_up_factor < 1.0:
        raise ValueError("배율은 1 이상의 유한한 값이어야 한다")
    if stage_name not in {stage.name for stage in stages}:
        raise ValueError(f"없는 단계: {stage_name}")
    return [PipelineStage(stage.name, stage.duration_ms / speed_up_factor) if stage.name == stage_name else stage
            for stage in stages]


def amdahl_speedup(serial_fraction: float, worker_count: int) -> float:
    """1 / (s + (1 - s) / N). s는 0~1, N은 1 이상."""
    if not 0.0 <= serial_fraction <= 1.0:
        raise ValueError("serial_fraction은 0 이상 1 이하여야 한다")
    if worker_count < 1:
        raise ValueError("worker_count는 1 이상이어야 한다")
    return 1.0 / (serial_fraction + (1.0 - serial_fraction) / worker_count)


# 설명용 가상 값 (본문 10절의 네 단계). 실제 Raspberry Pi·Jetson 측정값이 아니다.
LECTURE_STAGES = (
    PipelineStage("camera", 33.3),       # 30 FPS 카메라가 프레임 하나를 넘겨주는 간격
    PipelineStage("preprocess", 8.0),
    PipelineStage("inference", 40.0),
    PipelineStage("transmit", 12.0),
)


def format_estimate(title: str, stages: Sequence[PipelineStage]) -> str:
    estimate = estimate_pipeline(stages)
    stage_text = " → ".join(f"{stage.name} {stage.duration_ms:g} ms" for stage in stages)
    return "\n".join([
        f"[{title}] {stage_text}",
        f"  한 프레임 지연          : {estimate.frame_latency_ms:.1f} ms",
        f"  순차 처리 처리량        : {estimate.sequential_throughput_fps:.1f} FPS",
        f"  파이프라인 처리 처리량  : {estimate.pipelined_throughput_fps:.1f} FPS (병목: {estimate.bottleneck_stage_name})",
    ])


def format_comparison(stages: Sequence[PipelineStage], stage_name: str, speed_up_factor: float) -> str:
    before = estimate_pipeline(stages)
    improved_stages = speed_up_stage(stages, stage_name, speed_up_factor)
    after = estimate_pipeline(improved_stages)
    return "\n".join([
        format_estimate("변경 전", stages),
        format_estimate(f"{stage_name} {speed_up_factor:g}배 빠르게", improved_stages),
        f"  → 지연 {before.frame_latency_ms / after.frame_latency_ms:.2f}배, "
        f"순차 처리량 {after.sequential_throughput_fps / before.sequential_throughput_fps:.2f}배, "
        f"파이프라인 처리량 {after.pipelined_throughput_fps / before.pipelined_throughput_fps:.2f}배 개선",
    ])


def parse_stage(stage_text: str) -> PipelineStage:
    name, separator, duration_text = stage_text.partition("=")
    if not separator:
        raise argparse.ArgumentTypeError(f"이름=ms 형식이어야 한다: {stage_text}")
    try:
        return PipelineStage(name.strip(), float(duration_text))
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def parse_speed_up(speed_up_text: str) -> tuple[str, float]:
    name, separator, factor_text = speed_up_text.partition("=")
    if not separator:
        raise argparse.ArgumentTypeError(f"이름=배율 형식이어야 한다: {speed_up_text}")
    try:
        return name.strip(), float(factor_text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"배율이 숫자가 아니다: {factor_text}") from error


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="파이프라인 지연·처리량, 암달의 법칙 계산")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("lecture", help="본문 10절 네 단계 예시 (가상 값), 추론을 2배 빠르게 했을 때")
    custom_parser = commands.add_parser("custom", help="직접 측정한 단계 시간으로 계산")
    custom_parser.add_argument("--stage", type=parse_stage, action="append", required=True, help="이름=ms, 순서대로")
    custom_parser.add_argument("--speed-up", type=parse_speed_up, help="이름=배율: 이 단계를 빠르게 했을 때와 비교")
    amdahl_parser = commands.add_parser("amdahl", help="암달의 법칙 예측")
    amdahl_parser.add_argument("--serial-fraction", type=float, required=True, help="병렬화할 수 없는 비율 0~1")
    amdahl_parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 6])
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_argument_parser().parse_args(arguments)
    try:
        if options.command_name == "lecture":
            print("※ 단계 시간은 설명용 가상 값이다. 실제 장비에서는 측정한 값으로 custom을 쓴다.")
            print(format_comparison(LECTURE_STAGES, "inference", 2.0))
        elif options.command_name == "custom":
            if options.speed_up is None:
                print(format_estimate("입력", options.stage))
            else:
                print(format_comparison(options.stage, *options.speed_up))
        else:
            speedups = [(count, amdahl_speedup(options.serial_fraction, count)) for count in options.workers]
            print(f"직렬 비율 {options.serial_fraction:g}: 코어 수 → 최대 속도 향상")
            for worker_count, speedup in speedups:
                print(f"  {worker_count:3d} → {speedup:.2f}배")
            if options.serial_fraction > 0.0:
                print(f"  코어가 무한히 많아도 → {1.0 / options.serial_fraction:.2f}배")
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
