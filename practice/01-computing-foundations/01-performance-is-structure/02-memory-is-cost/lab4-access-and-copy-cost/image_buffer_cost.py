"""Lab 4-B: Python에서도 메모리 비용은 사라지지 않는다.

카메라 프레임 하나를 bytearray로 흉내 내고, 복사·슬라이스·보관이 메모리와 시간에 주는 비용을 잰다.
표준 라이브러리만 사용한다 (NumPy는 3모듈에서 다룬다).

실행: python3 image_buffer_cost.py [--height 480] [--width 640] [--channels 3] [--pipeline-stages 4]
"""

from __future__ import annotations

import argparse
import sys
import time
import tracemalloc
from dataclasses import dataclass
from typing import Callable, Sequence

BYTES_PER_MIB = 1024 * 1024
TIMING_REPETITION_COUNT = 20
MAX_FRAME_SIZE_BYTES = 256 * BYTES_PER_MIB


@dataclass(frozen=True)
class FrameShape:
    """프레임의 픽셀 구조. 크기는 순수 픽셀 데이터만 계산한다 (본문 10절)."""

    height_pixels: int
    width_pixels: int
    channel_count: int
    bytes_per_channel: int = 1

    def __post_init__(self) -> None:
        for field_name in ("height_pixels", "width_pixels", "channel_count", "bytes_per_channel"):
            if getattr(self, field_name) <= 0:
                raise ValueError(f"{field_name}는 1 이상이어야 한다")
        if self.size_bytes > MAX_FRAME_SIZE_BYTES:
            raise ValueError(f"프레임 크기 {self.size_bytes}바이트가 상한 {MAX_FRAME_SIZE_BYTES}바이트를 넘는다")

    @property
    def size_bytes(self) -> int:
        return self.height_pixels * self.width_pixels * self.channel_count * self.bytes_per_channel


@dataclass(frozen=True)
class OperationCost:
    """한 작업의 비용: 새로 할당된 메모리(최대치)와 1회 평균 시간."""

    operation_name: str
    peak_allocated_bytes: int
    mean_elapsed_ns: int


def measure_peak_allocation(operation: Callable[[], object]) -> int:
    """operation이 실행 중 새로 할당한 Python 메모리의 최대치(바이트)를 tracemalloc으로 잰다.

    반환한 객체는 측정이 끝날 때까지 살아 있으므로 최대치에 포함된다.
    """
    was_tracing = tracemalloc.is_tracing()
    if not was_tracing:
        tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        baseline_bytes, _ = tracemalloc.get_traced_memory()
        operation_output = operation()
        _, peak_bytes = tracemalloc.get_traced_memory()
        del operation_output
    finally:
        if not was_tracing:
            tracemalloc.stop()
    return max(0, peak_bytes - baseline_bytes)


def measure_mean_elapsed_ns(operation: Callable[[], object], repetition_count: int) -> int:
    """warm-up 1회 후 repetition_count회 실행한 평균 시간(ns). tracemalloc을 끈 상태에서 잰다."""
    if repetition_count <= 0:
        raise ValueError("repetition_count는 1 이상이어야 한다")
    operation()
    start_ns = time.perf_counter_ns()
    for _ in range(repetition_count):
        operation()
    return (time.perf_counter_ns() - start_ns) // repetition_count


def measure_operation(
    operation_name: str, operation: Callable[[], object], repetition_count: int = TIMING_REPETITION_COUNT
) -> OperationCost:
    return OperationCost(
        operation_name=operation_name,
        peak_allocated_bytes=measure_peak_allocation(operation),
        mean_elapsed_ns=measure_mean_elapsed_ns(operation, repetition_count),
    )


def compare_copy_and_view(frame: bytearray) -> list[OperationCost]:
    """같은 프레임을 다루는 네 가지 방법의 비용을 비교한다."""
    half_length = len(frame) // 2
    return [
        measure_operation("bytes(frame): 전체 복사", lambda: bytes(frame)),
        measure_operation("frame[:half]: 절반 슬라이스 (복사)", lambda: frame[:half_length]),
        measure_operation("memoryview(frame)[:half]: 절반 뷰 (복사 없음)", lambda: memoryview(frame)[:half_length]),
        measure_operation("frame: 같은 객체 참조 (복사 없음)", lambda: frame),
    ]


def simulate_pipeline_retention(frame_shape: FrameShape, stage_count: int, copy_each_stage: bool) -> int:
    """카메라 입력 -> 전처리 -> ... 단계마다 프레임을 넘기고, 모든 단계의 결과를 보관한다(본문 12절).

    copy_each_stage가 True면 단계마다 복사본을 만든다. 보관된 버퍼들이 차지한 최대 메모리(바이트)를 반환한다.
    """
    if stage_count <= 0:
        raise ValueError("stage_count는 1 이상이어야 한다")

    def run_pipeline() -> list[object]:
        captured_frame = bytearray(frame_shape.size_bytes)
        retained_buffers: list[object] = [captured_frame]
        for _ in range(stage_count - 1):
            previous_buffer = retained_buffers[-1]
            # bytes(x)는 x가 이미 bytes면 복사하지 않고 같은 객체를 돌려준다(불변 객체 최적화).
            # 단계마다 확실히 복사하려고 bytearray를 쓴다. 실제 전처리 단계도 보통 새 버퍼를 만든다.
            retained_buffers.append(
                bytearray(previous_buffer) if copy_each_stage else memoryview(captured_frame)
            )
        return retained_buffers

    return measure_peak_allocation(run_pipeline)


def format_mib(size_bytes: int) -> str:
    return f"{size_bytes / BYTES_PER_MIB:8.3f} MiB"


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="프레임 버퍼의 복사·보관 비용 측정")
    parser.add_argument("--height", type=int, default=480, help="세로 픽셀 수")
    parser.add_argument("--width", type=int, default=640, help="가로 픽셀 수")
    parser.add_argument("--channels", type=int, default=3, help="채널 수 (컬러 3, 흑백 1)")
    parser.add_argument("--pipeline-stages", type=int, default=4, help="파이프라인 단계 수")
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_argument_parser().parse_args(arguments)
    try:
        frame_shape = FrameShape(options.height, options.width, options.channels)
        if options.pipeline_stages <= 0:
            raise ValueError("pipeline-stages는 1 이상이어야 한다")
    except ValueError as invalid_option:
        print(f"입력 오류: {invalid_option}", file=sys.stderr)
        return 2

    frame = bytearray(frame_shape.size_bytes)
    print(f"[1] 프레임 {frame_shape.height_pixels}x{frame_shape.width_pixels}x{frame_shape.channel_count},"
          f" 채널당 {frame_shape.bytes_per_channel}바이트")
    print(f"    순수 픽셀 데이터 : {frame_shape.size_bytes:,} 바이트 ({format_mib(frame_shape.size_bytes).strip()})")
    print(f"    bytearray 객체   : {sys.getsizeof(frame):,} 바이트 (객체 헤더 등 추가분 포함)")

    print(f"\n[2] 같은 프레임을 다루는 방법별 비용 (시간은 {TIMING_REPETITION_COUNT}회 평균)")
    print(f"    {'작업':<44} {'새 할당 최대치':>16} {'1회 시간':>12}")
    for cost in compare_copy_and_view(frame):
        print(f"    {cost.operation_name:<44} {format_mib(cost.peak_allocated_bytes):>16}"
              f" {cost.mean_elapsed_ns / 1000:>9.1f} us")

    print(f"\n[3] {options.pipeline_stages}단계 파이프라인에서 모든 단계 결과를 보관할 때 메모리")
    for copy_each_stage in (True, False):
        retained_bytes = simulate_pipeline_retention(frame_shape, options.pipeline_stages, copy_each_stage)
        strategy_name = "단계마다 복사" if copy_each_stage else "원본 공유 (memoryview)"
        print(f"    {strategy_name:<24} {format_mib(retained_bytes)}"
              f"  (프레임 {retained_bytes / frame_shape.size_bytes:.2f}개 분량)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
