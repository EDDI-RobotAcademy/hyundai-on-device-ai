"""Lab 4: Python에서 스레드와 프로세스, 동시성과 병렬성 (본문 13, 16, 18, 19절).

명령:
  identity : 본문 19절 예제. 메인과 작업 스레드의 PID(같음)와 native TID(다름)
  compare  : 같은 양의 일을 1, 2, 4, …개 작업자에게 나눠 스레드로 한 번, 프로세스로 한 번 실행해 경과 시간을 비교
               --work cpu  : 정수 제곱 합 (CPU 계산)
               --work wait : time.sleep (기다림 모형. 실제 I/O 아님)

GIL이 활성화된 CPython에서는 여러 Python 스레드가 Python 바이트코드를 동시에 실행하지 못한다.
그래서 CPU 계산은 스레드를 늘려도 빨라지기 어렵고, 기다림은 스레드로도 겹쳐 진행된다(동시성).
프로세스는 각자 인터프리터를 가지므로 CPU 계산도 여러 코어에서 병렬로 진행될 수 있지만, 만드는 비용이 든다.
결과는 Python 버전·빌드(free-threaded 여부)·OS에 따라 달라진다. 출력 첫 줄에 GIL 상태를 적는다.
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
import time
from concurrent.futures import Executor, ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable, Sequence

CPU_TOTAL_ITERATIONS = 8_000_000
WAIT_TASK_COUNT = 8
WAIT_SECONDS_PER_TASK = 0.1
MAX_WORKERS = 16
NANOSECONDS_PER_MILLISECOND = 1_000_000


@dataclass(frozen=True)
class ThreadIdentity:
    name: str
    process_id: int
    native_thread_id: int


@dataclass(frozen=True)
class ConcurrencyResult:
    executor_kind: str
    worker_count: int
    elapsed_ms: float
    work_result: int


def describe_gil_status() -> str:
    gil_check = getattr(sys, "_is_gil_enabled", None)
    version = f"Python {sys.version_info.major}.{sys.version_info.minor}"
    if gil_check is None:
        return f"{version}: GIL 활성 (이 버전에는 GIL을 끄는 빌드가 없다)"
    return f"{version}: GIL {'활성' if gil_check() else '비활성 (free-threaded 빌드)'}"


def collect_thread_identities(worker_count: int) -> list[ThreadIdentity]:
    """메인과 작업 스레드 worker_count개의 (PID, native TID).

    각 스레드는 자기 칸만 쓰고 Barrier에서 만난다. 모든 스레드가 동시에 살아 있는 순간에 기록하므로
    끝난 스레드의 TID가 재사용되어 겹치는 일이 없고, 메인은 Barrier를 통과한 뒤에만 목록을 읽는다.
    """
    if not 1 <= worker_count <= MAX_WORKERS:
        raise ValueError(f"worker_count는 1~{MAX_WORKERS}")
    identities: list[ThreadIdentity | None] = [None] * (worker_count + 1)
    all_recorded = threading.Barrier(worker_count + 1, timeout=10.0)

    def record(slot: int, name: str) -> None:
        identities[slot] = ThreadIdentity(name, os.getpid(), threading.get_native_id())
        all_recorded.wait()

    identities[0] = ThreadIdentity("main", os.getpid(), threading.get_native_id())
    workers = [threading.Thread(target=record, args=(slot, f"worker-{slot}")) for slot in range(1, worker_count + 1)]
    for worker in workers:
        worker.start()
    all_recorded.wait()
    for worker in workers:
        worker.join()
    return [identity for identity in identities if identity is not None]


def sum_squares_range(start: int, stop: int) -> int:
    total = 0
    for number in range(start, stop):
        total += number * number
    return total


def wait_for_task(task_number: int) -> int:
    time.sleep(WAIT_SECONDS_PER_TASK)
    return task_number


def split_range(total: int, parts: int) -> list[tuple[int, int]]:
    """0~total을 parts개의 연속 구간으로 나눈다. 앞쪽 구간이 최대 1 더 크다."""
    if total < 0 or parts < 1:
        raise ValueError("total은 0 이상, parts는 1 이상")
    base, remainder = divmod(total, parts)
    ranges, start = [], 0
    for part in range(parts):
        stop = start + base + (1 if part < remainder else 0)
        ranges.append((start, stop))
        start = stop
    return ranges


def run_work(executor: Executor, work_kind: str, worker_count: int) -> int:
    if work_kind == "cpu":
        ranges = split_range(CPU_TOTAL_ITERATIONS, worker_count)
        return sum(executor.map(sum_squares_range, [start for start, _ in ranges], [stop for _, stop in ranges]))
    return sum(executor.map(wait_for_task, range(WAIT_TASK_COUNT)))


def measure_executor(executor_kind: str, work_kind: str, worker_count: int,
                     read_clock_ns: Callable[[], int] = time.perf_counter_ns) -> ConcurrencyResult:
    """작업자 생성부터 결과 수집까지의 경과 시간. 프로세스는 만드는 비용까지 포함된다."""
    executor_type = ThreadPoolExecutor if executor_kind == "thread" else ProcessPoolExecutor
    start_ns = read_clock_ns()
    with executor_type(max_workers=worker_count) as executor:
        work_result = run_work(executor, work_kind, worker_count)
    elapsed_ms = (read_clock_ns() - start_ns) / NANOSECONDS_PER_MILLISECOND
    return ConcurrencyResult(executor_kind, worker_count, elapsed_ms, work_result)


def format_comparison(results: Sequence[ConcurrencyResult], work_kind: str) -> str:
    baseline = {result.executor_kind: result.elapsed_ms for result in results if result.worker_count == 1}
    lines = [f"{'방식':<8}{'작업자':>6}{'경과 ms':>11}{'1개 대비':>10}"]
    for result in results:
        speedup = baseline[result.executor_kind] / result.elapsed_ms if result.executor_kind in baseline else float("nan")
        lines.append(f"{result.executor_kind:<8}{result.worker_count:>6}{result.elapsed_ms:>11.1f}{speedup:>9.2f}배")
    expected = sum_squares_range(0, CPU_TOTAL_ITERATIONS) if work_kind == "cpu" else sum(range(WAIT_TASK_COUNT))
    all_match = all(result.work_result == expected for result in results)
    lines.append(f"모든 방식의 계산 결과 일치: {'예' if all_match else '아니오'}")
    return "\n".join(lines)


def parse_worker_counts(text: str) -> list[int]:
    try:
        counts = [int(part) for part in text.split(",")]
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"쉼표로 구분한 정수여야 한다: {text}") from error
    if not counts or any(not 1 <= count <= MAX_WORKERS for count in counts) or 1 not in counts:
        raise argparse.ArgumentTypeError(f"1~{MAX_WORKERS} 범위이고 기준이 되는 1을 포함해야 한다: {text}")
    return sorted(set(counts))


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Python 스레드와 프로세스 비교")
    commands = parser.add_subparsers(dest="command_name", required=True)
    identity_parser = commands.add_parser("identity", help="PID와 native TID")
    identity_parser.add_argument("--workers", type=int, choices=range(1, MAX_WORKERS + 1), default=3,
                                 metavar=f"1~{MAX_WORKERS}")
    compare_parser = commands.add_parser("compare", help="스레드 vs 프로세스 경과 시간")
    compare_parser.add_argument("--work", choices=("cpu", "wait"), required=True)
    compare_parser.add_argument("--workers", type=parse_worker_counts, default=[1, 2, 4])
    options = parser.parse_args(arguments)

    print(describe_gil_status(), f"/ 논리 CPU {os.cpu_count()}개")
    if options.command_name == "identity":
        identities = collect_thread_identities(options.workers)
        for identity in identities:
            print(f"{identity.name:<10} PID: {identity.process_id}  TID: {identity.native_thread_id}")
        print(f"PID 종류 {len({identity.process_id for identity in identities})}개, "
              f"TID 종류 {len({identity.native_thread_id for identity in identities})}개")
        return 0

    results = [measure_executor(executor_kind, options.work, worker_count)
               for executor_kind in ("thread", "process") for worker_count in options.workers]
    print(f"일: {options.work} ({'정수 제곱 합 ' + format(CPU_TOTAL_ITERATIONS, ',') + '번' if options.work == 'cpu' else f'{WAIT_TASK_COUNT}개 x {WAIT_SECONDS_PER_TASK}초 잠자기'})")
    print(format_comparison(results, options.work))
    return 0


if __name__ == "__main__":
    sys.exit(main())
