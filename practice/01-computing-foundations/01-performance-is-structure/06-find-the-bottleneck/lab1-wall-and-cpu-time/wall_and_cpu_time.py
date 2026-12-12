"""Lab 1: Wall Time과 CPU Time은 다르다 (본문 04, 05, 06, 09절).

작업마다 실제 경과 시간(Wall Time, time.perf_counter_ns)과 이 프로세스가 쓴 CPU 시간
(CPU Time, time.process_time_ns: 사용자 + 커널)을 함께 재고, 그 비율로 "계산 중이었는가, 기다렸는가"를 본다.

  compute      : 정수 제곱 합 (CPU 계산)
  sleep_wait   : 0.2초 잠자기. 실제 I/O가 아니라 "기다림"의 모형이다 (본문 05절 예제)
  file_sync    : 1 MiB 블록 8개를 임시 파일에 쓰고 블록마다 fsync. 저장장치가 쓰기를 끝낼 때까지 실제로 기다린다
  lecture_demo : 본문 09절 profile_demo.py와 같은 일 (계산 30만 번 + 0.15초 잠자기)

CPU Time / Wall Time 비율의 구분 기준(0.5, 0.9, 1.1)은 설명을 위한 실습용 경계다. 표준이 아니다.
여러 코어를 쓰는 프로그램(CPU Time > Wall Time)은 README의 /usr/bin/time 단계에서 C 프로그램으로 확인한다.

실행 예:
    python3 wall_and_cpu_time.py run compute --repetitions 5
    python3 wall_and_cpu_time.py run file_sync
    python3 wall_and_cpu_time.py all
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import tempfile
import time
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Sequence

COMPUTE_LIMIT = 3_000_000
WAIT_SECONDS = 0.2
FILE_BLOCK_BYTES = 1 << 20
FILE_BLOCK_COUNT = 8
LECTURE_COMPUTE_LIMIT = 300_000
LECTURE_WAIT_SECONDS = 0.15
WAITING_UPPER_RATIO = 0.5
CPU_BOUND_LOWER_RATIO = 0.9
PARALLEL_LOWER_RATIO = 1.1
MAX_REPETITIONS = 50
NANOSECONDS_PER_MILLISECOND = 1_000_000


class TimeProfile(Enum):
    CPU_BOUND = "CPU 계산 위주 (CPU Time ≈ Wall Time)"
    MIXED = "계산과 기다림이 섞임"
    WAITING = "기다림 위주 (CPU Time ≪ Wall Time): 잠자기·I/O·다른 자원 대기"
    PARALLEL = "여러 코어 병렬 (CPU Time > Wall Time)"


@dataclass(frozen=True)
class TimeMeasurement:
    wall_time_ns: int
    cpu_time_ns: int

    def __post_init__(self) -> None:
        if self.wall_time_ns <= 0 or self.cpu_time_ns < 0:
            raise ValueError("wall_time_ns는 양수, cpu_time_ns는 0 이상이어야 한다")

    @property
    def cpu_to_wall_ratio(self) -> float:
        return self.cpu_time_ns / self.wall_time_ns


def classify_time_profile(measured: TimeMeasurement) -> TimeProfile:
    ratio = measured.cpu_to_wall_ratio
    if ratio > PARALLEL_LOWER_RATIO:
        return TimeProfile.PARALLEL
    if ratio >= CPU_BOUND_LOWER_RATIO:
        return TimeProfile.CPU_BOUND
    if ratio <= WAITING_UPPER_RATIO:
        return TimeProfile.WAITING
    return TimeProfile.MIXED


def measure_wall_and_cpu(operation: Callable[[], object], read_wall_clock_ns: Callable[[], int],
                         read_cpu_clock_ns: Callable[[], int]) -> TimeMeasurement:
    """operation 한 번의 Wall Time과 CPU Time. 시계는 호출자가 공급한다 (테스트에서 모의 시계 사용)."""
    wall_start_ns, cpu_start_ns = read_wall_clock_ns(), read_cpu_clock_ns()
    operation()
    wall_finish_ns, cpu_finish_ns = read_wall_clock_ns(), read_cpu_clock_ns()
    if wall_finish_ns < wall_start_ns or cpu_finish_ns < cpu_start_ns:
        raise RuntimeError("시계가 뒤로 갔다")
    return TimeMeasurement(max(1, wall_finish_ns - wall_start_ns), cpu_finish_ns - cpu_start_ns)


def sum_squares(limit: int) -> int:
    total = 0
    for number in range(limit):
        total += number * number
    return total


def wait_without_work() -> None:
    time.sleep(WAIT_SECONDS)


def write_and_sync_blocks() -> None:
    block = bytes(FILE_BLOCK_BYTES)
    with tempfile.TemporaryFile() as scratch_file:  # 닫으면 자동으로 지워진다
        for _ in range(FILE_BLOCK_COUNT):
            scratch_file.write(block)
            scratch_file.flush()
            os.fsync(scratch_file.fileno())


def lecture_demo() -> None:
    sum_squares(LECTURE_COMPUTE_LIMIT)
    time.sleep(LECTURE_WAIT_SECONDS)


WORKLOADS: dict[str, tuple[str, Callable[[], object]]] = {
    "compute": (f"정수 제곱 합 {COMPUTE_LIMIT:,}번", lambda: sum_squares(COMPUTE_LIMIT)),
    "sleep_wait": (f"{WAIT_SECONDS}초 잠자기 (기다림 모형)", wait_without_work),
    "file_sync": (f"{FILE_BLOCK_COUNT} x {FILE_BLOCK_BYTES // 1024} KiB 쓰기 + fsync", write_and_sync_blocks),
    "lecture_demo": ("본문 09절 profile_demo (계산 + 0.15초 잠자기)", lecture_demo),
}


def format_measurements(workload_name: str, measurements: Sequence[TimeMeasurement]) -> str:
    description = WORKLOADS[workload_name][0]
    lines = [f"[{workload_name}] {description}", f"  {'회':>3} {'Wall ms':>10} {'CPU ms':>10} {'CPU/Wall':>9}"]
    for repetition, measured in enumerate(measurements, start=1):
        lines.append(f"  {repetition:>3} {measured.wall_time_ns / NANOSECONDS_PER_MILLISECOND:>10.2f} "
                     f"{measured.cpu_time_ns / NANOSECONDS_PER_MILLISECOND:>10.2f} {measured.cpu_to_wall_ratio:>9.2f}")
    median_measurement = TimeMeasurement(int(statistics.median(m.wall_time_ns for m in measurements)),
                                         int(statistics.median(m.cpu_time_ns for m in measurements)))
    lines.append(f"  중앙값 기준 CPU/Wall {median_measurement.cpu_to_wall_ratio:.2f} → "
                 f"{classify_time_profile(median_measurement).value}")
    return "\n".join(lines)


def bounded_repetitions(text: str) -> int:
    try:
        repetitions = int(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"정수가 아니다: {text}") from error
    if not 1 <= repetitions <= MAX_REPETITIONS:
        raise argparse.ArgumentTypeError(f"1~{MAX_REPETITIONS} 범위여야 한다: {text}")
    return repetitions


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Wall Time과 CPU Time 비교")
    commands = parser.add_subparsers(dest="command_name", required=True)
    run_parser = commands.add_parser("run", help="작업 하나")
    run_parser.add_argument("workload_name", choices=list(WORKLOADS))
    run_parser.add_argument("--repetitions", type=bounded_repetitions, default=5)
    all_parser = commands.add_parser("all", help="모든 작업")
    all_parser.add_argument("--repetitions", type=bounded_repetitions, default=3)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_argument_parser().parse_args(arguments)
    workload_names = [options.workload_name] if options.command_name == "run" else list(WORKLOADS)
    for workload_name in workload_names:
        operation = WORKLOADS[workload_name][1]
        try:
            measurements = [measure_wall_and_cpu(operation, time.perf_counter_ns, time.process_time_ns)
                            for _ in range(options.repetitions)]
        except OSError as error:
            print(f"[{workload_name}] 실행 실패: {error}", file=sys.stderr)
            return 1
        print(format_measurements(workload_name, measurements))
    return 0


if __name__ == "__main__":
    sys.exit(main())
