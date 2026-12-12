"""Lab 4: 흐름에도 비용이 있다 — 반복 횟수, 반복 방식, 출력, break, 기다리는 방법 (본문 13~19절 + 모듈 제목).

명령:
  scale [--sizes 10000 100000 1000000]   : 측정값 개수가 10배가 되면 시간도 10배가 되는가
  same-result [--items 1000000]          : 같은 개수를 세는 네 가지 반복 방식의 시간 (결과는 모두 같다)
  print-cost [--items 20000]             : 경고마다 출력하는 것과 개수만 세는 것의 시간
  early-stop [--items 1000000]           : 처음 하나만 찾으면 될 때 break가 줄이는 일의 양
  wait [--seconds 1.0]                   : 조건이 될 때까지 기다리는 while: 쉬지 않고 확인 vs 잠깐씩 쉬며 확인

모든 측정값은 이 장비·이 Python 버전의 값이다. 측정값 목록은 고정 시드의 합성 데이터다 (실제 센서가 아니다).
"""

from __future__ import annotations

import argparse
import io
import os
import random
import sys
import time
from dataclasses import dataclass
from typing import Callable, Sequence

THRESHOLD = 30.0
SEED = 7
REPEATS = 3
MAX_ITEMS = 5_000_000
MAX_PRINT_ITEMS = 1_000_000
MAX_WAIT_SECONDS = 5.0
POLL_SLEEP_SECONDS = 0.01


def make_readings(count: int, seed: int = SEED) -> list[float]:
    """20.0~40.0 사이 온도 (소수 첫째 자리). 약 절반이 30 이상이다."""
    if not 0 <= count <= MAX_ITEMS:
        raise ValueError(f"개수는 0~{MAX_ITEMS}")
    generator = random.Random(seed)
    return [round(generator.uniform(20.0, 40.0), 1) for _ in range(count)]


@dataclass(frozen=True)
class Measurement:
    label: str
    result: object
    best_seconds: float
    item_count: int

    @property
    def nanoseconds_per_item(self) -> float:
        return self.best_seconds * 1e9 / self.item_count if self.item_count else 0.0


def measure(label: str, function: Callable[[], object], item_count: int, repeats: int = REPEATS) -> Measurement:
    """같은 일을 repeats번 하고 가장 빠른 시간을 쓴다 (다른 프로그램의 방해를 덜 받은 값)."""
    best, result = float("inf"), None
    for _ in range(repeats):
        started = time.perf_counter()
        result = function()
        best = min(best, time.perf_counter() - started)
    return Measurement(label, result, best, item_count)


# --- 같은 개수를 세는 방법들 ---
def count_with_for(readings: Sequence[float], threshold: float = THRESHOLD) -> int:
    count = 0
    for value in readings:
        if value >= threshold:
            count += 1
    return count


def count_with_while(readings: Sequence[float], threshold: float = THRESHOLD) -> int:
    count = 0
    index = 0
    while index < len(readings):
        if readings[index] >= threshold:
            count += 1
        index += 1
    return count


def count_with_sum(readings: Sequence[float], threshold: float = THRESHOLD) -> int:
    return sum(1 for value in readings if value >= threshold)


def count_with_list(readings: Sequence[float], threshold: float = THRESHOLD) -> int:
    return len([value for value in readings if value >= threshold])


COUNTING_METHODS: tuple[tuple[str, Callable[[Sequence[float], float], int]], ...] = (
    ("for + if", count_with_for),
    ("while + 위치", count_with_while),
    ("sum(... for ... if ...)", count_with_sum),
    ("len([... for ... if ...])", count_with_list),
)


# --- 출력 비용 ---
def count_and_print(readings: Sequence[float], destination: io.TextIOBase, threshold: float = THRESHOLD) -> int:
    count = 0
    for value in readings:
        if value >= threshold:
            count += 1
            print("고온 감지:", value, file=destination)
    return count


# --- break ---
@dataclass(frozen=True)
class SearchResult:
    position: int | None
    items_checked: int


def find_first_with_break(readings: Sequence[float], threshold: float = THRESHOLD) -> SearchResult:
    checked = 0
    for index, value in enumerate(readings):
        checked += 1
        if value >= threshold:
            return SearchResult(index, checked)
    return SearchResult(None, checked)


def find_first_without_break(readings: Sequence[float], threshold: float = THRESHOLD) -> SearchResult:
    """첫 위치를 기억해 두지만 끝까지 다 본다."""
    position, checked = None, 0
    for index, value in enumerate(readings):
        checked += 1
        if value >= threshold and position is None:
            position = index
    return SearchResult(position, checked)


def readings_with_first_hot_at(count: int, position: int) -> list[float]:
    """position 앞은 모두 30 미만, position에서 처음으로 30 이상."""
    if not 0 <= position < count:
        raise ValueError("위치는 0 이상, 개수 미만")
    generator = random.Random(SEED)
    readings = [round(generator.uniform(20.0, 29.9), 1) for _ in range(position)]
    readings.append(35.0)
    readings += [round(generator.uniform(20.0, 40.0), 1) for _ in range(count - position - 1)]
    return readings


# --- 기다리기 ---
@dataclass(frozen=True)
class WaitResult:
    label: str
    wall_seconds: float
    cpu_seconds: float
    checks: int

    @property
    def cpu_share(self) -> float:
        return self.cpu_seconds / self.wall_seconds if self.wall_seconds > 0 else 0.0


def wait_until(deadline_seconds: float, pause_seconds: float, label: str) -> WaitResult:
    """'시간이 됐는가?'를 확인하며 기다린다. pause_seconds가 0이면 쉬지 않고 계속 확인한다."""
    wall_started, cpu_started = time.perf_counter(), time.process_time()
    deadline = wall_started + deadline_seconds
    checks = 0
    while time.perf_counter() < deadline:
        checks += 1
        if pause_seconds > 0:
            time.sleep(pause_seconds)
    return WaitResult(label, time.perf_counter() - wall_started, time.process_time() - cpu_started, checks)


# --- 출력 형식 ---
def format_measurements(measurements: Sequence[Measurement]) -> str:
    lines = [f"{'방법':<28}{'결과':>10}{'시간(ms)':>12}{'항목당 ns':>12}"]
    for item in measurements:
        lines.append(f"{item.label:<28}{str(item.result):>10}{item.best_seconds * 1000:>12.2f}"
                     f"{item.nanoseconds_per_item:>12.1f}")
    return "\n".join(lines)


def run_scale(sizes: Sequence[int]) -> list[Measurement]:
    results = []
    for size in sizes:
        readings = make_readings(size)
        results.append(measure(f"{size:,}개", lambda: count_with_for(readings), size))
    return results


def run_same_result(items: int) -> list[Measurement]:
    readings = make_readings(items)
    return [measure(label, lambda method=method: method(readings, THRESHOLD), items)
            for label, method in COUNTING_METHODS]


def run_print_cost(items: int) -> list[Measurement]:
    if not 0 < items <= MAX_PRINT_ITEMS:
        raise ValueError(f"개수는 1~{MAX_PRINT_ITEMS}")
    readings = make_readings(items)
    measurements = [measure("세기만", lambda: count_with_for(readings), items),
                    measure("출력 → 메모리(StringIO)", lambda: count_and_print(readings, io.StringIO()), items)]
    with open(os.devnull, "w", encoding="utf-8") as discard:
        measurements.append(measure("출력 → 버리는 파일(devnull)", lambda: count_and_print(readings, discard), items))
    return measurements


def _bounded(kind: type, low: float, high: float):
    def convert(text: str):
        value = kind(text)
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"{low:g}~{high:g}만 허용한다")
        return value
    return convert


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="흐름의 비용")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("scale").add_argument("--sizes", type=_bounded(int, 1, MAX_ITEMS), nargs="+",
                                              default=[10_000, 100_000, 1_000_000])
    commands.add_parser("same-result").add_argument("--items", type=_bounded(int, 1, MAX_ITEMS), default=1_000_000)
    commands.add_parser("print-cost").add_argument("--items", type=_bounded(int, 1, MAX_PRINT_ITEMS), default=20_000)
    commands.add_parser("early-stop").add_argument("--items", type=_bounded(int, 10, MAX_ITEMS), default=1_000_000)
    commands.add_parser("wait").add_argument("--seconds", type=_bounded(float, 0.1, MAX_WAIT_SECONDS), default=1.0)
    options = parser.parse_args(arguments)

    if options.command_name == "wait":
        print(f"Python {sys.version.split()[0]}, {options.seconds:.1f}초 동안 기다리기")
    else:
        print(f"Python {sys.version.split()[0]}, 같은 일을 {REPEATS}번 하고 가장 빠른 시간")
    if options.command_name == "scale":
        print(format_measurements(run_scale(options.sizes)))
    elif options.command_name == "same-result":
        print(format_measurements(run_same_result(options.items)))
    elif options.command_name == "print-cost":
        print(format_measurements(run_print_cost(options.items)))
    elif options.command_name == "early-stop":
        readings = readings_with_first_hot_at(options.items, options.items // 10)
        for label, search in (("break로 멈춤", find_first_with_break), ("끝까지 봄", find_first_without_break)):
            measured = measure(label, lambda search=search: search(readings), options.items)
            found: SearchResult = measured.result   # type: ignore[assignment]
            print(f"{label:<14} 찾은 위치 {found.position:,}, 확인한 항목 {found.items_checked:,}개, "
                  f"{measured.best_seconds * 1000:.2f} ms")
    else:
        for pause, label in ((0.0, "쉬지 않고 확인"), (POLL_SLEEP_SECONDS, f"{POLL_SLEEP_SECONDS * 1000:.0f} ms씩 쉬며 확인")):
            result = wait_until(options.seconds, pause, label)
            print(f"{label:<18} 걸린 시간 {result.wall_seconds:.2f} s, CPU 시간 {result.cpu_seconds:.2f} s "
                  f"({result.cpu_share * 100:.0f}%), 확인 횟수 {result.checks:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
