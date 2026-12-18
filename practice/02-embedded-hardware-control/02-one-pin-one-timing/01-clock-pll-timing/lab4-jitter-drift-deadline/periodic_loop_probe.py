"""Raspberry Pi(Linux)에서 '10ms마다 일하는 루프'를 실제로 돌려 지터·드리프트·마감 초과를 잰다 (본문 10, 14, 15, 19, 21, 22절).

사용:
  python3 periodic_loop_probe.py loop                       # 10ms 주기, 300번, 일 2ms, 세 방식 비교
  python3 periodic_loop_probe.py loop --work-ms 9 --cycles 200 --csv figures/loop.csv --plot figures/loop.png
  python3 periodic_loop_probe.py sleep --milliseconds 100 --repeats 20      # 본문 21절: 100ms 쉬기를 요청하고 실제 경과를 잰다

세 방식:
  relative  일하고 나서 sleep(주기)            → 일한 시간과 깨어나는 지연이 매번 더해져 점점 늦어진다 (드리프트)
  absolute  다음 예정 시각까지만 sleep          → 매번 흔들리지만(지터) 늦음이 쌓이지 않는다
  busy      다음 예정 시각까지 시계를 계속 확인   → 흔들림은 작지만 그동안 CPU 한 코어를 100% 쓴다 (본문 10절)
'일'은 정해진 시간 동안 시계를 확인하며 도는 가짜 계산이다. GPIO·센서·시리얼에 접근하지 않는다.
시각은 time.perf_counter_ns (Linux에서는 CLOCK_MONOTONIC 계열)로 잰다. 소프트웨어 시각은 실제 핀의 시점과 다를 수 있다 (본문 22절).
Windows·macOS PC에서도 실행되지만, 그 결과를 Raspberry Pi 결과로 옮겨 적지 않는다.
"""

from __future__ import annotations

import argparse
import csv
import math
import platform
import sys
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Sequence

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

NANOSECONDS_PER_SECOND = 1_000_000_000
NANOSECONDS_PER_MILLISECOND = 1_000_000
NANOSECONDS_PER_MICROSECOND = 1_000
MAXIMUM_RUN_SECONDS = 120.0
PERCENTILE = 99
ACCUMULATION_RATIO = 0.01      # 주기마다 늦음이 주기의 1% 넘게 늘면 '쌓인다'고 표시한다 (판정 기준은 설명용)


class LoopMethod(Enum):
    RELATIVE = "relative"
    ABSOLUTE = "absolute"
    BUSY = "busy"


@dataclass(frozen=True)
class LoopClock:
    """시각 읽기와 쉬기. 테스트에서는 가짜 시계로 바꾼다."""
    now_nanoseconds: Callable[[], int]
    sleep_seconds: Callable[[float], None]


SYSTEM_CLOCK = LoopClock(time.perf_counter_ns, time.sleep)


@dataclass(frozen=True)
class LoopRecord:
    method: LoopMethod
    period_nanoseconds: int
    scheduled: np.ndarray     # 각 주기의 예정 시작 시각 (첫 시작 기준, ns)
    started: np.ndarray       # 실제 시작 시각
    finished: np.ndarray      # 일이 끝난 시각

    @property
    def intervals(self) -> np.ndarray:
        return np.diff(self.started)

    @property
    def lateness(self) -> np.ndarray:
        """예정보다 늦게 시작한 정도. relative 방식은 예정 시각이 없으므로 k × 주기를 예정으로 본다."""
        return self.started - self.scheduled

    @property
    def overruns(self) -> int:
        """일이 마감(다음 예정 시각)을 넘겨 끝난 횟수. relative 방식은 고정된 예정이 없어 '자기 시작 + 주기'를 마감으로 본다."""
        reference = self.started if self.method is LoopMethod.RELATIVE else self.scheduled
        return int(np.count_nonzero(self.finished > reference + self.period_nanoseconds))

    @property
    def lateness_growth_nanoseconds(self) -> float:
        """주기마다 늦음이 늘어나는 정도 (최소제곱 기울기). 드리프트면 크고, 지터뿐이면 0 근처다."""
        cycles = np.arange(len(self.started), dtype=float)
        return float(np.polyfit(cycles, self.lateness.astype(float), 1)[0])


def spin_until(clock: LoopClock, deadline_nanoseconds: int) -> None:
    while clock.now_nanoseconds() < deadline_nanoseconds:
        pass


def run_loop(method: LoopMethod, period_seconds: float, cycles: int, work_seconds: float,
             clock: LoopClock = SYSTEM_CLOCK) -> LoopRecord:
    period = round(period_seconds * NANOSECONDS_PER_SECOND)
    work = round(work_seconds * NANOSECONDS_PER_SECOND)
    started = np.empty(cycles, dtype=np.int64)
    finished = np.empty(cycles, dtype=np.int64)
    origin = clock.now_nanoseconds()
    next_start = origin
    for index in range(cycles):
        started[index] = clock.now_nanoseconds()
        spin_until(clock, int(started[index]) + work)                 # 가짜 '일'
        finished[index] = clock.now_nanoseconds()
        next_start += period
        if method is LoopMethod.RELATIVE:
            clock.sleep_seconds(period_seconds)
        elif method is LoopMethod.ABSOLUTE:
            remaining = next_start - clock.now_nanoseconds()
            if remaining > 0:
                clock.sleep_seconds(remaining / NANOSECONDS_PER_SECOND)
        else:
            spin_until(clock, next_start)
    scheduled = origin + np.arange(cycles, dtype=np.int64) * period
    return LoopRecord(method, period, scheduled - origin, started - origin, finished - origin)


def summary_lines(record: LoopRecord) -> list[str]:
    intervals = record.intervals / NANOSECONDS_PER_MILLISECOND
    lateness = record.lateness / NANOSECONDS_PER_MICROSECOND
    growth = record.lateness_growth_nanoseconds / NANOSECONDS_PER_MICROSECOND
    accumulating = growth > ACCUMULATION_RATIO * record.period_nanoseconds / NANOSECONDS_PER_MICROSECOND
    return [f"[{record.method.value}] {len(record.started)}주기, 예정 간격 {record.period_nanoseconds / NANOSECONDS_PER_MILLISECOND:g} ms",
            f"  시작 간격: 평균 {float(np.mean(intervals)):.4f} ms, 표준편차 {float(np.std(intervals)) * 1000:.1f} µs, "
            f"최소 {float(np.min(intervals)):.3f} ms, 최대 {float(np.max(intervals)):.3f} ms",
            f"  예정보다 늦은 시작: {PERCENTILE}% 지점 {float(np.percentile(lateness, PERCENTILE)) / 1000:.3f} ms, "
            f"마지막 주기 {float(lateness[-1]) / 1000:.3f} ms",
            f"  늦음이 주기마다 {growth:+.1f} µs씩 변한다 → {'쌓인다 (드리프트)' if accumulating else '쌓이지 않는다'}",
            f"  일이 마감(다음 예정 시각)을 넘겨 끝난 횟수: {record.overruns}"]


def save_csv(records: Sequence[LoopRecord], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["method", "cycle", "scheduled_ns", "started_ns", "finished_ns"])
        for record in records:
            for index in range(len(record.started)):
                writer.writerow([record.method.value, index, int(record.scheduled[index]), int(record.started[index]),
                                 int(record.finished[index])])


def save_plot(records: Sequence[LoopRecord], path: Path, title: str) -> None:
    figure = Figure(figsize=(12, 6.5), dpi=100, layout="constrained")
    FigureCanvasAgg(figure)
    interval_axes, lateness_axes = figure.subplots(2, 1)
    colors = {LoopMethod.RELATIVE: "tab:red", LoopMethod.ABSOLUTE: "tab:blue", LoopMethod.BUSY: "tab:green"}
    for record in records:
        interval_axes.plot(np.arange(1, len(record.started)), record.intervals / NANOSECONDS_PER_MILLISECOND, ".-",
                           color=colors[record.method], markersize=2, linewidth=0.6, label=record.method.value)
        lateness_axes.plot(record.lateness / NANOSECONDS_PER_MILLISECOND, color=colors[record.method], linewidth=1.2,
                           label=record.method.value)
    period_milliseconds = records[0].period_nanoseconds / NANOSECONDS_PER_MILLISECOND
    interval_axes.axhline(period_milliseconds, color="black", linestyle="--", linewidth=1)
    interval_axes.set_ylabel("Start interval (ms)")
    interval_axes.legend(fontsize=8)
    interval_axes.grid(alpha=0.3)
    lateness_axes.set_xlabel("Cycle")
    lateness_axes.set_ylabel("Start later than schedule (ms)")
    lateness_axes.legend(fontsize=8)
    lateness_axes.grid(alpha=0.3)
    figure.suptitle(title)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path)


def environment_line() -> str:
    clock = time.get_clock_info("perf_counter")
    return (f"실행 환경: {platform.system()} {platform.machine()}, Python {platform.python_version()}, "
            f"perf_counter 해상도 {clock.resolution:.3g} s ({clock.implementation})")


def validate_loop(period_milliseconds: float, cycles: int, work_milliseconds: float, method_count: int) -> None:
    if not (math.isfinite(period_milliseconds) and 1 <= period_milliseconds <= 1000):
        raise ValueError(f"--period-ms는 1 ~ 1000: {period_milliseconds}")
    if not 10 <= cycles <= 5000:
        raise ValueError(f"--cycles는 10 ~ 5000: {cycles}")
    if not (math.isfinite(work_milliseconds) and 0 <= work_milliseconds <= 1000):
        raise ValueError(f"--work-ms는 0 ~ 1000: {work_milliseconds}")
    estimated = method_count * cycles * max(period_milliseconds, work_milliseconds) / 1000
    if estimated > MAXIMUM_RUN_SECONDS:
        raise ValueError(f"예상 실행 시간 약 {estimated:.0f}초가 {MAXIMUM_RUN_SECONDS:g}초를 넘는다. --cycles를 줄인다")


def sleep_probe(milliseconds: float, repeats: int, clock: LoopClock = SYSTEM_CLOCK) -> np.ndarray:
    """sleep(ms)를 요청하고 실제 경과(ns)를 잰다. 본문 21절 ESP-IDF 예제(vTaskDelay + esp_timer_get_time)와 같은 질문."""
    if not (math.isfinite(milliseconds) and 0 <= milliseconds <= 1000):
        raise ValueError(f"--milliseconds는 0 ~ 1000: {milliseconds}")
    if not 1 <= repeats <= 200:
        raise ValueError(f"--repeats는 1 ~ 200: {repeats}")
    elapsed = np.empty(repeats, dtype=np.int64)
    for index in range(repeats):
        start = clock.now_nanoseconds()
        clock.sleep_seconds(milliseconds / 1000)
        elapsed[index] = clock.now_nanoseconds() - start
    return elapsed


def sleep_lines(milliseconds: float, elapsed: np.ndarray) -> list[str]:
    microseconds = elapsed / NANOSECONDS_PER_MICROSECOND
    extra = microseconds - milliseconds * 1000
    return [f"sleep({milliseconds:g} ms)을 {len(elapsed)}번: 실제 경과 최소 {float(np.min(microseconds)):.0f} µs, "
            f"평균 {float(np.mean(microseconds)):.0f} µs, 최대 {float(np.max(microseconds)):.0f} µs",
            f"요청보다 더 걸린 시간: 평균 {float(np.mean(extra)):.0f} µs, 최대 {float(np.max(extra)):.0f} µs",
            "쉬기 API는 '최소 이만큼'을 요청할 뿐 정확한 타이머가 아니다. 깨어난 뒤 실행되기까지의 지연이 더해진다 (본문 19, 21절)"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="주기 루프의 지터·드리프트·마감 초과를 이 장비에서 잰다 (GPIO 없음)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    loop = commands.add_parser("loop", help="relative / absolute / busy 세 방식의 주기 루프")
    loop.add_argument("--period-ms", type=float, default=10.0)
    loop.add_argument("--cycles", type=int, default=300)
    loop.add_argument("--work-ms", type=float, default=2.0)
    loop.add_argument("--methods", nargs="+", choices=[method.value for method in LoopMethod],
                      default=[method.value for method in LoopMethod])
    loop.add_argument("--csv", type=Path, help="주기별 시각을 CSV로 저장")
    loop.add_argument("--plot", type=Path, help="간격·늦음 그림을 PNG로 저장")
    sleep = commands.add_parser("sleep", help="sleep 요청과 실제 경과 (본문 21절)")
    sleep.add_argument("--milliseconds", type=float, default=100.0)
    sleep.add_argument("--repeats", type=int, default=20)
    return parser


def main(arguments: Sequence[str] | None = None, clock: LoopClock = SYSTEM_CLOCK) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "sleep":
            elapsed = sleep_probe(options.milliseconds, options.repeats, clock)
            print("\n".join([environment_line(), *sleep_lines(options.milliseconds, elapsed)]))
            return 0
        methods = [LoopMethod(name) for name in dict.fromkeys(options.methods)]
        validate_loop(options.period_ms, options.cycles, options.work_ms, len(methods))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    print(environment_line())
    if LoopMethod.BUSY in methods:
        print("busy 방식은 측정하는 동안 CPU 한 코어를 100% 쓴다.")
    records = [run_loop(method, options.period_ms / 1000, options.cycles, options.work_ms / 1000, clock) for method in methods]
    for record in records:
        print("\n".join(summary_lines(record)))
    if options.csv is not None:
        save_csv(records, options.csv)
        print(f"저장: {options.csv}")
    if options.plot is not None:
        save_plot(records, options.plot, f"Periodic loop {options.period_ms:g} ms, work {options.work_ms:g} ms ({platform.machine()})")
        print(f"저장: {options.plot}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
