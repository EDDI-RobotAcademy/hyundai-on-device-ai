"""Lab 1: CPU 작업을 반복 측정해 분포로 보고, 측정 조건과 함께 결과 파일로 남긴다 (본문 04, 05, 08, 14절).

작업은 모두 고정된 입력을 쓰므로 어느 장비에서나 결과 해시(results_digest)가 같아야 한다.
  sum_squares  : 0~199999의 제곱 합. 파이썬 인터프리터가 반복문을 실행하는 비용
  sort_numbers : 고정 시드로 만든 정수 10만 개 정렬. 비교·메모리 이동 비용
  table_lookup : 처음 호출할 때만 조회표(약 100만 항목)를 만든다. 첫 실행이 왜 느린지(warm-up) 보여 준다

실행 예:
    python3 cpu_workloads.py lecture                                  # 본문 05절 예시 다시 계산
    python3 cpu_workloads.py run sort_numbers --repetitions 30 --warm-up 3
    python3 cpu_workloads.py run sort_numbers --device-label pi4-team3 --output pi4-sort.json --cooling "방열판"
"""

from __future__ import annotations

import argparse
import hashlib
import random
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence

import measurement
from measurement import MeasurementRecord, MeasurementScope, WorkloadDescription

WORKLOAD_VERSION = "1"
SORT_INPUT_SEED = 20260101
SORT_INPUT_COUNT = 100_000
SQUARE_SUM_LIMIT = 200_000
LOOKUP_TABLE_SIZE = 1 << 20
LOOKUP_QUERY_COUNT = 50_000
LECTURE_SAMPLES_MS = (24.0, 23.0, 25.0, 24.0, 48.0)  # 본문 05절의 설명용 예시
MIN_REPETITIONS, MAX_REPETITIONS = 5, 10_000
MAX_WARM_UP = 100


@dataclass(frozen=True)
class CpuWorkload:
    name: str
    input_description: str
    run: Callable[[], int]


def sum_squares() -> int:
    return sum(number * number for number in range(SQUARE_SUM_LIMIT))


def build_sort_workload() -> Callable[[], int]:
    generator = random.Random(SORT_INPUT_SEED)
    unsorted_numbers = [generator.randrange(1_000_000_000) for _ in range(SORT_INPUT_COUNT)]

    def sort_numbers() -> int:
        ordered = sorted(unsorted_numbers)  # 입력은 매번 같은 목록에서 새로 정렬한다
        return ordered[0] ^ ordered[len(ordered) // 2] ^ ordered[-1]

    return sort_numbers


def build_lookup_workload() -> Callable[[], int]:
    lookup_table: list[int] = []  # 처음 호출 전까지 비어 있다 (지연 초기화)

    def table_lookup() -> int:
        if not lookup_table:
            lookup_table.extend((index * 2654435761) & 0xFFFF for index in range(LOOKUP_TABLE_SIZE))
        return sum(lookup_table[(query * 7919) % LOOKUP_TABLE_SIZE] for query in range(LOOKUP_QUERY_COUNT))

    return table_lookup


def build_workloads() -> dict[str, CpuWorkload]:
    return {
        "sum_squares": CpuWorkload("sum_squares", f"range({SQUARE_SUM_LIMIT})", sum_squares),
        "sort_numbers": CpuWorkload("sort_numbers", f"{SORT_INPUT_COUNT} ints, seed {SORT_INPUT_SEED}",
                                    build_sort_workload()),
        "table_lookup": CpuWorkload("table_lookup", f"table {LOOKUP_TABLE_SIZE}, {LOOKUP_QUERY_COUNT} queries",
                                    build_lookup_workload()),
    }


def digest_result(result: int) -> str:
    return hashlib.sha256(str(result).encode("ascii")).hexdigest()[:16]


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


def build_argument_parser(workload_names: Sequence[str]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CPU 작업 반복 측정과 분포 요약")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("lecture", help="본문 05절 예시 5개 값의 평균·중앙값·p95")
    run_parser = commands.add_parser("run", help="작업 하나를 반복 측정")
    run_parser.add_argument("workload_name", choices=list(workload_names))
    run_parser.add_argument("--repetitions", type=bounded_integer(MIN_REPETITIONS, MAX_REPETITIONS), default=30)
    run_parser.add_argument("--warm-up", type=bounded_integer(0, MAX_WARM_UP), default=3)
    run_parser.add_argument("--device-label", help="결과 파일에 쓸 장비 이름 (예: pi4-team3). --output과 함께 필수")
    run_parser.add_argument("--output", type=Path, help="측정 기록 JSON 파일")
    run_parser.add_argument("--power-mode", default="", help="확인한 전력 모드 (예: nvpmodel -q 결과)")
    run_parser.add_argument("--cooling", default="", help="냉각 조건 (예: 방열판+팬)")
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    workloads = build_workloads()
    options = build_argument_parser(list(workloads)).parse_args(arguments)
    if options.command_name == "lecture":
        print("본문 05절 설명용 예시:", ", ".join(f"{sample:g}" for sample in LECTURE_SAMPLES_MS), "ms")
        print(measurement.format_summary(measurement.summarize_latencies(LECTURE_SAMPLES_MS)))
        return 0

    if options.output is not None and not options.device_label:
        print("--output을 쓰려면 --device-label이 필요하다", file=sys.stderr)
        return 2
    workload = workloads[options.workload_name]
    environment = measurement.collect_environment(options.power_mode, options.cooling)
    warm_up_samples, samples, last_result = measurement.measure_repeatedly(
        workload.run, options.repetitions, options.warm_up, time.perf_counter_ns)
    results_digest = digest_result(int(last_result))

    print(f"작업: {workload.name} ({workload.input_description}), 결과 해시 {results_digest}")
    print(f"측정 범위: 함수 호출 하나 (code_section), warm-up {options.warm_up}회 + 본 측정 {options.repetitions}회")
    if warm_up_samples:
        print("warm-up 측정값 (ms):", ", ".join(f"{sample:.3f}" for sample in warm_up_samples))
    print(measurement.format_summary(measurement.summarize_latencies(samples)))
    print(measurement.format_histogram(samples))
    print(f"측정 시작 시 조건: CPU {environment['cpu_model']}, 클록 {environment['cpu0_clock_at_start']}, "
          f"온도 {environment['thermal_zone0_at_start']}, governor {environment['cpu0_governor']}")

    if options.output is not None:
        try:
            record = MeasurementRecord(
                device_label=options.device_label,
                recorded_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                environment=environment,
                workload=WorkloadDescription(workload.name, WORKLOAD_VERSION, workload.input_description, "int64",
                                             "CPU", MeasurementScope.CODE_SECTION, results_digest),
                warm_up_count=options.warm_up,
                samples_ms=tuple(samples),
            )
            measurement.write_record(record, options.output)
        except (ValueError, OSError) as error:
            print(f"결과 파일을 쓰지 못했다: {error}", file=sys.stderr)
            return 1
        print(f"기록 저장: {options.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
