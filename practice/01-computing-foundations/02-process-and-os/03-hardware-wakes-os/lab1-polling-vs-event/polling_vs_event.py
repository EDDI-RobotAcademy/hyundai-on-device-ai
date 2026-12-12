"""Lab 1: 계속 물어볼까, 알려 줄 때까지 잠들까 (본문 01~03, 07, 19절).

"장치" 스레드가 불규칙한 간격(지수 분포, 시드 고정)으로 사건을 만든다. 사건이 생기면 그 시각을 기록해 둔다.
"소비자" 스레드는 두 가지 방법 중 하나로 사건을 알아챈다.

  poll  : 정해진 간격마다 "사건 있어?"를 확인한다. 간격 0이면 쉬지 않고 확인한다(busy polling)
  event : 사건이 생길 때까지 잠들어 있고, 장치 스레드가 깨운다 (threading.Condition → 커널의 대기·깨우기)

측정: 알아챈 지연(사건 시각 → 소비자가 알아챈 시각), 소비자 스레드의 CPU 시간, 확인(또는 깨어남) 횟수.
--load N: 계산만 하는 프로세스 N개를 함께 돌린다. CPU가 바쁘면 깨어난 스레드가 바로 실행되지 못한다(본문 19절).

이것은 하드웨어 IRQ가 아니라 **사용자 공간에서 만든 모형**이다. event 방식의 "깨우기"는 커널의 스레드 대기·깨우기를
거치지만, 장치 인터럽트 경로(본문 04~06절)는 포함하지 않는다. Python의 GIL 때문에 쉬지 않고 확인하는 소비자는
장치 스레드의 실행까지 늦출 수 있다(README 참고).
"""

from __future__ import annotations

import argparse
import math
import multiprocessing
import os
import random
import sys
import threading
import time
from dataclasses import dataclass
from enum import Enum
from typing import Sequence

MAX_EVENTS = 5000
MIN_MEAN_INTERVAL_MS, MAX_MEAN_INTERVAL_MS = 0.5, 1000.0
MAX_POLL_INTERVAL_MS = 1000.0
MAX_LOAD_PROCESSES = 64
CONDITION_WAIT_TIMEOUT_SECONDS = 1.0
LOAD_START_TIMEOUT_SECONDS = 30.0
NANOSECONDS_PER_MILLISECOND = 1_000_000


class DetectionMode(Enum):
    POLL = "poll"
    EVENT = "event"


@dataclass(frozen=True)
class DetectionResult:
    mode: DetectionMode
    poll_interval_ms: float | None
    event_count: int
    latencies_ns: tuple[int, ...]
    consumer_cpu_seconds: float
    wall_seconds: float
    check_count: int

    @property
    def consumer_cpu_share(self) -> float:
        return self.consumer_cpu_seconds / self.wall_seconds if self.wall_seconds > 0 else 0.0

    @property
    def label(self) -> str:
        if self.mode is DetectionMode.EVENT:
            return "event"
        return "poll busy" if self.poll_interval_ms == 0 else f"poll {self.poll_interval_ms:g} ms"


def generate_intervals_seconds(event_count: int, mean_interval_ms: float, seed: int) -> list[float]:
    """사건 사이 간격 (지수 분포). 같은 시드면 같은 간격이 나온다."""
    if not 1 <= event_count <= MAX_EVENTS:
        raise ValueError(f"사건 수는 1~{MAX_EVENTS}")
    if not MIN_MEAN_INTERVAL_MS <= mean_interval_ms <= MAX_MEAN_INTERVAL_MS:
        raise ValueError(f"평균 간격은 {MIN_MEAN_INTERVAL_MS}~{MAX_MEAN_INTERVAL_MS} ms")
    generator = random.Random(seed)
    return [generator.expovariate(1.0 / mean_interval_ms) / 1000.0 for _ in range(event_count)]


def percentile_nearest_rank(sorted_values: Sequence[int], percent: float) -> int:
    if not sorted_values:
        raise ValueError("값이 없다")
    rank = max(1, math.ceil(percent / 100.0 * len(sorted_values)))
    return sorted_values[rank - 1]


class _DeviceRegister:
    """장치 스레드와 소비자 스레드가 함께 보는 '장치 상태'. condition의 잠금으로 보호한다."""

    def __init__(self) -> None:
        self.condition = threading.Condition()
        self.pending_timestamps_ns: list[int] = []
        self.finished = False

    def take_pending(self) -> tuple[list[int], bool]:
        """(지금까지 쌓인 사건 시각들, 장치가 끝났는가). 호출자가 condition 잠금을 쥔 상태여야 한다."""
        taken, self.pending_timestamps_ns = self.pending_timestamps_ns, []
        return taken, self.finished


def _run_device(register: _DeviceRegister, intervals_seconds: Sequence[float]) -> None:
    for interval in intervals_seconds:
        time.sleep(interval)
        with register.condition:
            register.pending_timestamps_ns.append(time.perf_counter_ns())
            register.condition.notify()
    with register.condition:
        register.finished = True
        register.condition.notify()


def _consume_by_polling(register: _DeviceRegister, poll_interval_seconds: float,
                        latencies_ns: list[int]) -> int:
    check_count = 0
    while True:
        check_count += 1
        with register.condition:
            taken, finished = register.take_pending()
        noticed_ns = time.perf_counter_ns()
        latencies_ns.extend(noticed_ns - timestamp for timestamp in taken)
        if finished and not taken:
            return check_count
        if poll_interval_seconds > 0:
            time.sleep(poll_interval_seconds)


def _consume_by_waiting(register: _DeviceRegister, latencies_ns: list[int]) -> int:
    wake_count = 0
    while True:
        with register.condition:
            while not register.pending_timestamps_ns and not register.finished:
                register.condition.wait(CONDITION_WAIT_TIMEOUT_SECONDS)
            taken, finished = register.take_pending()
        wake_count += 1
        noticed_ns = time.perf_counter_ns()
        latencies_ns.extend(noticed_ns - timestamp for timestamp in taken)
        if finished and not taken:
            return wake_count


def run_detection(mode: DetectionMode, intervals_seconds: Sequence[float],
                  poll_interval_ms: float | None = None) -> DetectionResult:
    if mode is DetectionMode.POLL and (poll_interval_ms is None or not 0 <= poll_interval_ms <= MAX_POLL_INTERVAL_MS):
        raise ValueError(f"poll 간격은 0~{MAX_POLL_INTERVAL_MS} ms")
    register = _DeviceRegister()
    latencies_ns: list[int] = []
    consumer_measurements: dict[str, float] = {}

    def consume() -> None:
        cpu_start = time.thread_time()
        if mode is DetectionMode.POLL:
            consumer_measurements["checks"] = _consume_by_polling(register, (poll_interval_ms or 0) / 1000.0,
                                                                  latencies_ns)
        else:
            consumer_measurements["checks"] = _consume_by_waiting(register, latencies_ns)
        consumer_measurements["cpu"] = time.thread_time() - cpu_start

    consumer = threading.Thread(target=consume, name="consumer")
    device = threading.Thread(target=_run_device, args=(register, intervals_seconds), name="device")
    wall_start = time.perf_counter()
    consumer.start()
    device.start()
    device.join()
    consumer.join()
    wall_seconds = time.perf_counter() - wall_start
    if len(latencies_ns) != len(intervals_seconds):
        raise RuntimeError(f"사건 {len(intervals_seconds)}개 중 {len(latencies_ns)}개만 알아챘다")
    return DetectionResult(mode, poll_interval_ms if mode is DetectionMode.POLL else None, len(intervals_seconds),
                           tuple(latencies_ns), consumer_measurements["cpu"], wall_seconds,
                           int(consumer_measurements["checks"]))


def _burn_cpu(ready_event, stop_event) -> None:
    ready_event.set()
    accumulator = 0
    while not stop_event.is_set():
        for number in range(10_000):
            accumulator += number * number


class BackgroundLoad:
    """계산만 하는 프로세스 N개. with 블록이 끝나면 멈추고 회수한다."""

    def __init__(self, process_count: int) -> None:
        if not 0 <= process_count <= MAX_LOAD_PROCESSES:
            raise ValueError(f"부하 프로세스는 0~{MAX_LOAD_PROCESSES}개")
        self.process_count = process_count
        self.stop_event = multiprocessing.Event()
        self.processes: list[multiprocessing.Process] = []

    def __enter__(self) -> "BackgroundLoad":
        ready_events = [multiprocessing.Event() for _ in range(self.process_count)]
        self.processes = [multiprocessing.Process(target=_burn_cpu, args=(ready, self.stop_event), daemon=True)
                          for ready in ready_events]
        for process in self.processes:
            process.start()
        for ready in ready_events:
            if not ready.wait(LOAD_START_TIMEOUT_SECONDS):
                self.__exit__(None, None, None)
                raise RuntimeError("부하 프로세스가 시작하지 않았다")
        return self

    def __exit__(self, *exception_information) -> None:
        self.stop_event.set()
        for process in self.processes:
            process.join(timeout=5)
            if process.is_alive():
                process.terminate()
                process.join()


def format_results(results: Sequence[DetectionResult]) -> str:
    lines = [f"{'방식':<14}{'p50 ms':>9}{'p95 ms':>9}{'최대 ms':>9}{'소비자 CPU s':>14}{'CPU 몫':>8}{'확인·깨어남':>12}"]
    for result in results:
        ordered = sorted(result.latencies_ns)
        lines.append(f"{result.label:<14}"
                     f"{percentile_nearest_rank(ordered, 50) / NANOSECONDS_PER_MILLISECOND:>9.3f}"
                     f"{percentile_nearest_rank(ordered, 95) / NANOSECONDS_PER_MILLISECOND:>9.3f}"
                     f"{ordered[-1] / NANOSECONDS_PER_MILLISECOND:>9.3f}"
                     f"{result.consumer_cpu_seconds:>14.3f}{result.consumer_cpu_share:>8.0%}{result.check_count:>12}")
    return "\n".join(lines)


def parse_poll_intervals(text: str) -> list[float]:
    try:
        values = [float(part) for part in text.split(",") if part.strip()]
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"쉼표로 구분한 숫자: {text}") from error
    if not 1 <= len(values) <= 8 or any(not 0 <= value <= MAX_POLL_INTERVAL_MS for value in values):
        raise argparse.ArgumentTypeError(f"0~{MAX_POLL_INTERVAL_MS} ms, 1~8개")
    return values


def bounded_float(minimum: float, maximum: float):
    def parse(text: str) -> float:
        try:
            parsed = float(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(f"숫자가 아니다: {text}") from error
        if not minimum <= parsed <= maximum:
            raise argparse.ArgumentTypeError(f"{minimum:g}~{maximum:g}: {text}")
        return parsed
    return parse


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="polling vs 이벤트 대기")
    parser.add_argument("--events", type=int, choices=range(1, MAX_EVENTS + 1), default=200, metavar=f"1~{MAX_EVENTS}")
    parser.add_argument("--mean-interval-ms", type=bounded_float(MIN_MEAN_INTERVAL_MS, MAX_MEAN_INTERVAL_MS), default=10.0)
    parser.add_argument("--poll-intervals", type=parse_poll_intervals, default=[0.0, 1.0, 5.0, 20.0])
    parser.add_argument("--load", type=int, choices=range(0, MAX_LOAD_PROCESSES + 1), default=0,
                        metavar=f"0~{MAX_LOAD_PROCESSES}", help="함께 돌릴 계산 프로세스 수")
    parser.add_argument("--seed", type=int, default=1)
    options = parser.parse_args(arguments)

    intervals = generate_intervals_seconds(options.events, options.mean_interval_ms, options.seed)
    print(f"사건 {options.events}개, 평균 간격 {options.mean_interval_ms:g} ms (지수 분포, 시드 {options.seed}), "
          f"부하 프로세스 {options.load}개 / 논리 CPU {os.cpu_count()}개")
    try:
        with BackgroundLoad(options.load):
            results = [run_detection(DetectionMode.POLL, intervals, interval) for interval in options.poll_intervals]
            results.append(run_detection(DetectionMode.EVENT, intervals))
    except RuntimeError as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    print(format_results(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
