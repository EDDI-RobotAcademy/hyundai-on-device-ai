"""Lab 1: 타이머는 시간을 세고 인터럽트는 알린다 — 분주기·카운터·비교값·자동 재시작, 인터럽트 지연, 긴 ISR
(본문 01~06, 24, 28절).

명령:
  timer [--source-hertz F] [--prescaler N] [--period-ms P]
        본문 24절 계산(80MHz ÷ 80 → 1MHz, 1µs, 10ms = 10,000틱), 본문 04절 표, 16비트 카운터(가정)에 들어가는가
  isr [--period-ms P] [--isr-us D] [--entry-us E] [--other-busy-us B] [--other-period-ms Q] [--alarms N]
        타이머 알람 시각과 ISR이 실제로 시작한 시각의 차이(인터럽트 지연), 놓친 알람, 일반 코드에 남는 CPU 시간
  explore [...] [--snapshot 파일.png]    분주·비교값·ISR 길이·다른 작업 → 알람과 지연
  animate [--isr-us D] [--other-busy-us B] [--save 파일.gif]
        카운터가 1000까지 세고 → 알람 → 인터럽트 요청 → ISR → 화면 속 LED, CPU가 그 사이 무엇을 하는지
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. 타이머 레지스터·GPIO에 접근하지 않는다. 클록 80MHz와 분주 80은 본문 04·24절의 가상 타이머 값이다.
ISR 실행 시간, 진입 시간, 더 높은 우선순위 작업의 길이·간격, 16비트 카운터는 설명용 가정이다.
인터럽트 모델: 타이머마다 대기 표시(flag)가 하나다. ISR이 시작되기 전에 다음 알람이 오면 그 알람은 앞의 것과 합쳐져 사라진다.
"""

from __future__ import annotations

import argparse
import enum
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyBboxPatch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from clock_model import (divided_hertz, frequency_text, require_non_negative, require_positive, require_whole,  # noqa: E402
                         time_text, whole_from_float)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI = 1e-3
MICRO = 1e-6
LECTURE_SOURCE_HERTZ = 80e6                 # 본문 04·24절: 가상 입력 클록
LECTURE_PRESCALER = 80
LECTURE_PERIOD_SECONDS = 10e-3              # 본문 24절: 10ms
LECTURE_TABLE_PERIODS = (100e-6, 1e-3, 10e-3, 100e-3)    # 본문 04절 표
LECTURE_ALARM_TICKS = 1000                  # 본문 05절: 1,000틱 = 1ms
ASSUMED_COUNTER_BITS = 16                   # 설명용 가정. 실제 카운터 폭은 칩 문서로 확인한다
ASSUMED_ISR_SECONDS = 20e-6                 # 짧은 ISR (가정)
ASSUMED_ENTRY_SECONDS = 2e-6                # 인터럽트를 받아 ISR 본문에 들어가기까지 (가정)
ASSUMED_OTHER_BUSY_SECONDS = 400e-6         # 더 높은 우선순위 작업(예: 통신 인터럽트) 한 번의 길이 (가정)
ASSUMED_OTHER_PERIOD_SECONDS = 3.7e-3       # 그 작업의 간격 (가정, 1ms와 맞물리지 않게 고른 값)
OTHER_PHASE_SECONDS = 0.8e-3                # 그 작업이 처음 시작하는 시각 (임의의 위상)
LONG_ISR_SECONDS = 1.2e-3                   # ISR 안에서 긴 계산·통신을 한 경우 (가정)
ALARM_COUNT = 50
WHOLE_TICK_TOLERANCE = 1e-9
ANIMATION_ALARMS = 5
ANIMATION_FRAMES = 125

EXPLORE_CONTROLS = (
    ControlSpecification("prescaler", "Prescaler (divide by)", 1.0, 200.0, float(LECTURE_PRESCALER), 1.0),
    ControlSpecification("compare", "Compare value (ticks)", 100.0, 5000.0, float(LECTURE_ALARM_TICKS), 100.0),
    ControlSpecification("isr-us", "ISR length (us)", 0.0, 1500.0, ASSUMED_ISR_SECONDS / MICRO, 10.0),
    ControlSpecification("other-busy-us", "Higher-priority work (us)", 0.0, 1000.0, ASSUMED_OTHER_BUSY_SECONDS / MICRO, 10.0),
    ControlSpecification("other-period-ms", "... every (ms)", 1.5, 10.0, ASSUMED_OTHER_PERIOD_SECONDS / MILLI, 0.1),
)
ANIMATION_CONTROLS = (
    ControlSpecification("isr-us", "ISR length (us)", 0.0, 1500.0, ASSUMED_ISR_SECONDS / MICRO, 10.0),
    ControlSpecification("other-busy-us", "Higher-priority work (us)", 0.0, 1000.0, ASSUMED_OTHER_BUSY_SECONDS / MICRO, 10.0),
)


# --- 타이머 계산 (본문 03~05, 24절) ---
def timer_hertz(source_hertz: float, prescaler: int) -> float:
    """분주 뒤 타이머 틱 주파수 = 입력 클록 ÷ 분주 (본문 04절)."""
    return divided_hertz(source_hertz, prescaler)


def ticks_for_period(source_hertz: float, prescaler: int, period: float) -> int:
    """period초를 만들려면 몇 틱을 세야 하는가. 정수 틱으로 나타낼 수 없으면 ValueError (반올림해서 숨기지 않는다)."""
    require_positive(period_seconds=period)
    ticks = timer_hertz(source_hertz, prescaler) * period
    nearest = round(ticks)
    if nearest < 1 or abs(ticks - nearest) > WHOLE_TICK_TOLERANCE * max(1.0, ticks):
        raise ValueError(f"{time_text(period)}는 틱 {ticks:.6g}개: 정수 틱으로 나타낼 수 없다")
    return int(nearest)


def counter_after(elapsed_ticks: int, reload_ticks: int) -> int:
    """자동 재시작(Auto-reload): 0부터 세다가 reload_ticks에 닿으면 알람을 내고 0으로 돌아간다 (본문 05절)."""
    require_whole(0, elapsed_ticks=elapsed_ticks)
    require_whole(1, reload_ticks=reload_ticks)
    return elapsed_ticks % reload_ticks


def fitting_prescaler(source_hertz: float, period: float, counter_bits: int) -> int | None:
    """period가 counter_bits 카운터에 정수 틱으로 들어가는 가장 작은 분주. 2^counter_bits까지 찾아 없으면 None."""
    require_whole(1, counter_bits=counter_bits)
    limit = 2 ** counter_bits - 1
    for prescaler in range(1, 2 ** counter_bits + 1):
        try:
            ticks = ticks_for_period(source_hertz, prescaler, period)
        except ValueError:
            continue
        if ticks <= limit:
            return prescaler
    return None


def section_24_lines(source_hertz: float, prescaler: int, period: float) -> list[str]:
    """본문 24절 Python 코드와 같은 계산과 같은 출력 형식."""
    timer = timer_hertz(source_hertz, prescaler)
    one_tick_us = 1_000_000 / timer
    period_ms = period / MILLI
    required_ticks = int(timer * period_ms / 1000)
    return [f"timer clock: {timer:,.0f} Hz", f"tick period: {one_tick_us:.1f} us", f"{period_ms:g}ms count: {required_ticks:,} ticks"]


def timer_report(source_hertz: float, prescaler: int, period: float) -> list[str]:
    lines = ["본문 24절 계산:", *(f"  {line}" for line in section_24_lines(source_hertz, prescaler, period))]
    limit = 2 ** ASSUMED_COUNTER_BITS - 1
    lines.append(f"본문 04절 표 ({frequency_text(source_hertz)} ÷ {prescaler}), 카운터가 {ASSUMED_COUNTER_BITS}비트(최대 {limit:,}, 가정)라면:")
    for table_period in LECTURE_TABLE_PERIODS:
        try:
            ticks = ticks_for_period(source_hertz, prescaler, table_period)
        except ValueError as error:
            lines.append(f"  {time_text(table_period):>7}: {error}")
            continue
        if ticks <= limit:
            lines.append(f"  {time_text(table_period):>7}: {ticks:>9,}틱 — 들어간다")
            continue
        better = fitting_prescaler(source_hertz, table_period, ASSUMED_COUNTER_BITS)
        advice = "맞는 분주가 없다" if better is None else (
            f"분주를 {better}로 키우면 {ticks_for_period(source_hertz, better, table_period):,}틱, "
            f"대신 1틱이 {time_text(better / source_hertz)}로 거칠어진다")
        lines.append(f"  {time_text(table_period):>7}: {ticks:>9,}틱 — 들어가지 않는다. {advice}")
    return lines + ["분주를 키우면 더 긴 시간을 셀 수 있고, 작게 하면 더 잘게 셀 수 있다. 둘을 함께 얻을 수는 없다",
                    "위 숫자는 입력 클록이 정확히 80MHz이고 분주가 정확히 80인 가상 타이머다. 실제 클록 소스·카운터 폭은 문서로 확인한다"]


# --- 인터럽트 모델 (본문 05, 06절) ---
class CpuState(enum.Enum):
    MAIN = "main code"
    TIMER_ISR = "timer ISR"
    OTHER = "higher-priority work"


def busy_windows(span_seconds: float, busy_seconds: float, every_seconds: float) -> tuple[tuple[float, float], ...]:
    """더 높은 우선순위 작업이 CPU를 쓰는 구간들 (OTHER_PHASE부터 every_seconds마다 busy_seconds씩)."""
    require_non_negative(busy_seconds=busy_seconds)
    require_positive(every_seconds=every_seconds, span_seconds=span_seconds)
    if busy_seconds >= every_seconds:
        raise ValueError(f"다른 작업({time_text(busy_seconds)})이 간격({time_text(every_seconds)}) 이상이면 CPU가 한 번도 비지 않는다")
    if busy_seconds == 0:
        return ()
    starts = np.arange(OTHER_PHASE_SECONDS, span_seconds, every_seconds)
    return tuple((float(start), float(start + busy_seconds)) for start in starts)


def run_until(start: float, work_seconds: float, windows: Sequence[tuple[float, float]]) -> float:
    """start부터 work_seconds만큼 실행한다. 더 높은 우선순위 작업 구간에서는 멈췄다가 이어 간다. 끝나는 시각."""
    moment, remaining = start, work_seconds
    for window_start, window_end in windows:
        if window_end <= moment:
            continue
        if window_start > moment:
            if window_start >= moment + remaining:
                break
            remaining -= window_start - moment
        moment = max(moment, window_end)
    return moment + remaining


@dataclass(frozen=True)
class InterruptRun:
    """알람마다: 알람 시각, ISR 본문 시작·끝 시각. 놓친 알람은 시작·끝이 nan."""
    alarm_times: np.ndarray
    isr_starts: np.ndarray
    isr_ends: np.ndarray
    windows: tuple[tuple[float, float], ...]
    span_seconds: float

    def lost(self) -> np.ndarray:
        return np.isnan(self.isr_starts)

    def latencies(self) -> np.ndarray:
        """알람 → ISR 본문 시작 (인터럽트 지연). 놓친 알람은 뺀다."""
        accepted = ~self.lost()
        return self.isr_starts[accepted] - self.alarm_times[accepted]

    def state_at(self, moment: float) -> CpuState:
        if any(start <= moment < end for start, end in self.windows):
            return CpuState.OTHER
        accepted = ~self.lost()
        if np.any((self.isr_starts[accepted] <= moment) & (moment < self.isr_ends[accepted])):
            return CpuState.TIMER_ISR
        return CpuState.MAIN

    def flag_pending_at(self, moment: float) -> bool:
        """알람은 왔지만 ISR이 아직 시작하지 않았는가 (인터럽트 대기 표시)."""
        accepted = ~self.lost()
        return bool(np.any((self.alarm_times[accepted] <= moment) & (moment < self.isr_starts[accepted])))

    def time_shares(self) -> dict[CpuState, float]:
        """첫 알람 ~ span 동안 CPU 시간 비율. ISR은 실제로 실행된 시간만 센다 (다른 작업에 멈춘 시간 제외)."""
        begin = float(self.alarm_times[0])
        length = self.span_seconds - begin
        other = sum(max(0.0, min(end, self.span_seconds) - max(start, begin)) for start, end in self.windows)
        accepted = ~self.lost()
        running = 0.0
        for start, end in zip(self.isr_starts[accepted], self.isr_ends[accepted]):
            clipped_end = min(float(end), self.span_seconds)
            if start >= self.span_seconds:
                continue
            paused = sum(max(0.0, min(clipped_end, window_end) - max(float(start), window_start))
                         for window_start, window_end in self.windows)
            running += clipped_end - float(start) - paused
        isr_share = running / length
        other_share = other / length
        return {CpuState.TIMER_ISR: isr_share, CpuState.OTHER: other_share,
                CpuState.MAIN: max(0.0, 1.0 - isr_share - other_share)}


def simulate_interrupts(period: float, alarm_count: int, isr_seconds: float, entry_seconds: float,
                        other_busy_seconds: float, other_every_seconds: float) -> InterruptRun:
    """타이머가 period마다 알람을 낸다(첫 알람은 period). ISR은 한 번에 하나, 대기 표시는 하나.
    ISR이 시작하기 전에 다음 알람이 오면 그 알람은 사라진다(앞의 대기 표시와 합쳐진다)."""
    require_positive(period_seconds=period)
    require_whole(1, alarm_count=alarm_count)
    require_non_negative(isr_seconds=isr_seconds, entry_seconds=entry_seconds)
    span = period * (alarm_count + 1)
    windows = busy_windows(span + alarm_count * (isr_seconds + entry_seconds) + other_every_seconds, other_busy_seconds,
                           other_every_seconds)
    alarms = period * np.arange(1, alarm_count + 1)
    starts = np.full(alarm_count, np.nan)
    ends = np.full(alarm_count, np.nan)
    previous_start = -math.inf
    previous_end = -math.inf
    for index, alarm in enumerate(alarms):
        if previous_start > alarm:          # 앞 알람의 대기 표시가 아직 남아 있다 → 이 알람은 사라진다
            continue
        start = run_until(max(float(alarm), previous_end), entry_seconds, windows)
        end = run_until(start, isr_seconds, windows)
        starts[index], ends[index] = start, end
        previous_start, previous_end = start, end
    return InterruptRun(alarms, starts, ends, windows, span)


def isr_report(period: float, isr_seconds: float, entry_seconds: float, other_busy_seconds: float,
               other_every_seconds: float, alarm_count: int = ALARM_COUNT) -> list[str]:
    run = simulate_interrupts(period, alarm_count, isr_seconds, entry_seconds, other_busy_seconds, other_every_seconds)
    latencies = run.latencies()
    shares = run.time_shares()
    lost = int(np.count_nonzero(run.lost()))
    lines = [f"타이머 알람 {time_text(period)}마다 {alarm_count}번. ISR {time_text(isr_seconds)}, 진입 {time_text(entry_seconds)}, "
             f"더 높은 우선순위 작업 {time_text(other_busy_seconds)} / {time_text(other_every_seconds)}마다 (모두 가정)",
             f"인터럽트 지연(알람 → ISR 본문 시작): 최소 {time_text(float(latencies.min()))}, "
             f"평균 {time_text(float(latencies.mean()))}, 최대 {time_text(float(latencies.max()))}",
             f"놓친 알람 {lost}번",
             f"CPU 시간: 타이머 ISR {shares[CpuState.TIMER_ISR] * 100:.1f}%, 다른 작업 {shares[CpuState.OTHER] * 100:.1f}%, "
             f"일반 코드 {shares[CpuState.MAIN] * 100:.1f}%"]
    if lost:
        lines.append("ISR이 알람 간격보다 오래 걸려 다음 알람이 와도 시작하지 못했다. 늦음이 쌓이다가 알람이 사라진다")
    if shares[CpuState.MAIN] < 0.05:
        lines.append("일반 코드에 남는 시간이 거의 없다: loop()가 멈춘 것처럼 보인다. ISR 안의 긴 계산·통신은 일반 흐름으로 옮긴다 (본문 06절)")
    return lines + ["타이머의 알람 시각은 정확해도 ISR이 시작하는 시각은 CPU가 그때 무엇을 하는지에 달려 있다 (본문 05, 06절)"]


# --- 그림 ---
def counter_trace(span_seconds: float, tick_seconds: float, reload_ticks: int, points: int = 4000) -> tuple[np.ndarray, np.ndarray]:
    times = np.linspace(0, span_seconds, points)
    elapsed = np.floor(times / tick_seconds + 1e-9).astype(int)
    return times, elapsed % reload_ticks


def add_block(axes: Axes, center_x: float, text: str, color: str) -> None:
    axes.add_patch(FancyBboxPatch((center_x - 0.9, 0.25), 1.8, 0.5, boxstyle="round,pad=0.05", facecolor=color,
                                  edgecolor="black"))
    axes.text(center_x, 0.5, text, ha="center", va="center", fontsize=8)


def draw_timer_pipeline(figure: Figure) -> list[str]:
    block_axes, counter_axes = figure.subplots(2, 1, height_ratios=[1, 2.2])
    blocks = (("clock source\n80 MHz", "lightyellow"), ("prescaler\n÷ 80", "lightblue"), ("counter\n1 MHz, 1 tick = 1 us", "lightgreen"),
              ("compare / alarm\n= 1000 ticks", "moccasin"), ("event\nIRQ / PWM edge", "mistyrose"))
    for index, (text, color) in enumerate(blocks):
        add_block(block_axes, index * 2.4, text, color)
        if index:
            block_axes.annotate("", (index * 2.4 - 0.95, 0.5), (index * 2.4 - 1.45, 0.5), arrowprops={"arrowstyle": "->"})
    block_axes.set_xlim(-1.1, 10.8)
    block_axes.set_ylim(0, 1)
    block_axes.set_axis_off()
    tick = 1 / timer_hertz(LECTURE_SOURCE_HERTZ, LECTURE_PRESCALER)
    times, counts = counter_trace(3.5e-3, tick, LECTURE_ALARM_TICKS)
    counter_axes.plot(times / MILLI, counts, color="tab:green", label="counter value")
    counter_axes.axhline(LECTURE_ALARM_TICKS, color="tab:orange", linestyle="--", label="compare = 1000")
    for alarm in (1, 2, 3):
        counter_axes.axvline(alarm, color="tab:red", linewidth=1)
        counter_axes.text(alarm + 0.03, 1040, "alarm, reload to 0", fontsize=7, color="tab:red")
    counter_axes.set_xlabel("Time (ms)")
    counter_axes.set_ylabel("Counter (ticks)")
    counter_axes.set_ylim(0, 1150)
    counter_axes.legend(fontsize=8, loc="lower right")
    counter_axes.grid(alpha=0.3)
    return section_24_lines(LECTURE_SOURCE_HERTZ, LECTURE_PRESCALER, LECTURE_PERIOD_SECONDS) + [
        f"1,000틱 = {time_text(LECTURE_ALARM_TICKS * tick)}: 카운터가 1000에 닿을 때마다 알람을 내고 0으로 돌아간다 (Auto-reload, 본문 05절)"]


def draw_ticks_for_periods(figure: Figure) -> list[str]:
    count_axes, choice_axes = figure.subplots(1, 2)
    limit = 2 ** ASSUMED_COUNTER_BITS - 1
    ticks = [ticks_for_period(LECTURE_SOURCE_HERTZ, LECTURE_PRESCALER, period) for period in LECTURE_TABLE_PERIODS]
    labels = [time_text(period) for period in LECTURE_TABLE_PERIODS]
    count_axes.bar(labels, ticks, color=["tab:blue" if count <= limit else "tab:red" for count in ticks])
    count_axes.axhline(limit, color="black", linestyle="--", label=f"{ASSUMED_COUNTER_BITS}-bit limit {limit:,} (assumed)")
    count_axes.set_yscale("log")
    count_axes.set_ylabel("Ticks to count (1 MHz timer)")
    count_axes.set_title("Lecture section 04 table: 80 MHz / 80", fontsize=10)
    count_axes.legend(fontsize=8)
    for index, count in enumerate(ticks):
        count_axes.text(index, count * 1.15, f"{count:,}", ha="center", fontsize=8)
    prescalers = (8, 80, 125, 800, 8000)
    longest = [limit * prescaler / LECTURE_SOURCE_HERTZ for prescaler in prescalers]
    resolution = [prescaler / LECTURE_SOURCE_HERTZ for prescaler in prescalers]
    choice_axes.loglog([value / MICRO for value in resolution], [value / MILLI for value in longest], "o-", color="tab:purple")
    for prescaler, tick, span in zip(prescalers, resolution, longest):
        choice_axes.annotate(f"/{prescaler}", (tick / MICRO, span / MILLI), textcoords="offset points", xytext=(5, -10), fontsize=8)
    choice_axes.axhline(100, color="tab:red", linestyle=":", label="100 ms needed")
    choice_axes.set_xlabel("One tick (us): finer to the left")
    choice_axes.set_ylabel(f"Longest time a {ASSUMED_COUNTER_BITS}-bit counter holds (ms)")
    choice_axes.set_title("Prescaler: longer reach or finer steps, not both", fontsize=10)
    choice_axes.legend(fontsize=8)
    choice_axes.grid(alpha=0.3, which="both")
    return timer_report(LECTURE_SOURCE_HERTZ, LECTURE_PRESCALER, LECTURE_PERIOD_SECONDS)[5:9]


def shade_windows(axes: Axes, windows: Sequence[tuple[float, float]], span: float, scale: float, label: str) -> None:
    first = True
    for start, end in windows:
        if start < span:
            axes.axvspan(start / scale, min(end, span) / scale, color="gray", alpha=0.25, label=label if first else None)
            first = False


def draw_interrupt_latency(figure: Figure) -> list[str]:
    timeline_axes, histogram_axes = figure.subplots(2, 1, height_ratios=[1.3, 1])
    run = simulate_interrupts(LECTURE_ALARM_TICKS / timer_hertz(LECTURE_SOURCE_HERTZ, LECTURE_PRESCALER), ALARM_COUNT,
                              ASSUMED_ISR_SECONDS, ASSUMED_ENTRY_SECONDS, ASSUMED_OTHER_BUSY_SECONDS, ASSUMED_OTHER_PERIOD_SECONDS)
    shown = 8.5e-3
    shade_windows(timeline_axes, run.windows, shown, MILLI, "higher-priority work (assumed)")
    visible = run.alarm_times < shown
    timeline_axes.plot(run.alarm_times[visible] / MILLI, np.ones(np.count_nonzero(visible)), "v", color="tab:red", markersize=9,
                       label="timer alarm (exact)")
    accepted = visible & ~run.lost()
    for start, end in zip(run.isr_starts[accepted], run.isr_ends[accepted]):
        timeline_axes.broken_barh([(start / MILLI, (end - start) / MILLI)], (0.25, 0.4), color="tab:orange")
    timeline_axes.plot([], [], color="tab:orange", linewidth=6, label="timer ISR runs")
    timeline_axes.set_ylim(0, 1.4)
    timeline_axes.set_yticks([])
    timeline_axes.set_xlabel("Time (ms)")
    timeline_axes.legend(fontsize=8, loc="upper right", ncols=3)
    timeline_axes.grid(alpha=0.3, axis="x")
    latencies = run.latencies()
    histogram_axes.hist(latencies / MICRO, bins=30, color="tab:orange")
    histogram_axes.set_xlabel("Interrupt latency: alarm → ISR body starts (us)")
    histogram_axes.set_ylabel(f"Alarms (of {ALARM_COUNT})")
    histogram_axes.grid(alpha=0.3)
    return isr_report(run.alarm_times[0], ASSUMED_ISR_SECONDS, ASSUMED_ENTRY_SECONDS, ASSUMED_OTHER_BUSY_SECONDS,
                      ASSUMED_OTHER_PERIOD_SECONDS)[1:4]


def draw_long_isr(figure: Figure) -> list[str]:
    sweep_axes, timeline_axes = figure.subplots(1, 2)
    period = LECTURE_ALARM_TICKS / timer_hertz(LECTURE_SOURCE_HERTZ, LECTURE_PRESCALER)
    lengths = np.arange(0, 1.6e-3 + 1e-12, 50e-6)
    lost_percent, main_percent, worst_latency = [], [], []
    for length in lengths:
        run = simulate_interrupts(period, ALARM_COUNT, float(length), ASSUMED_ENTRY_SECONDS, 0.0, ASSUMED_OTHER_PERIOD_SECONDS)
        lost_percent.append(np.count_nonzero(run.lost()) / ALARM_COUNT * 100)
        main_percent.append(run.time_shares()[CpuState.MAIN] * 100)
        worst_latency.append(float(run.latencies().max()) / MILLI)
    sweep_axes.plot(lengths / MILLI, main_percent, "o-", color="tab:blue", markersize=3, label="CPU left for main code (%)")
    sweep_axes.plot(lengths / MILLI, lost_percent, "s-", color="tab:red", markersize=3, label="alarms lost (%)")
    sweep_axes.axvline(period / MILLI, color="black", linestyle="--", linewidth=0.8)
    sweep_axes.text(period / MILLI + 0.02, 50, "ISR = alarm period", fontsize=8)
    sweep_axes.set_xlabel("ISR length (ms), alarm every 1 ms")
    sweep_axes.set_ylabel("%")
    sweep_axes.legend(fontsize=8)
    sweep_axes.grid(alpha=0.3)
    run = simulate_interrupts(period, 12, LONG_ISR_SECONDS, ASSUMED_ENTRY_SECONDS, 0.0, ASSUMED_OTHER_PERIOD_SECONDS)
    for index, alarm in enumerate(run.alarm_times):
        lost = bool(run.lost()[index])
        timeline_axes.plot(alarm / MILLI, 1.0, "x" if lost else "v", color="tab:red", markersize=9)
        if not lost:
            timeline_axes.broken_barh([(run.isr_starts[index] / MILLI, (run.isr_ends[index] - run.isr_starts[index]) / MILLI)],
                                      (0.3, 0.4), color="tab:orange", edgecolor="black")
    timeline_axes.set_ylim(0, 1.3)
    timeline_axes.set_yticks([])
    timeline_axes.set_xlabel(f"Time (ms): ISR {LONG_ISR_SECONDS / MILLI:g} ms (assumed), x = alarm lost")
    timeline_axes.set_title("Each ISR starts later; main code never runs", fontsize=10)
    timeline_axes.grid(alpha=0.3, axis="x")
    index_1_2 = int(round(LONG_ISR_SECONDS / 50e-6))
    return [f"ISR {time_text(float(lengths[index_1_2]))}: 알람 {lost_percent[index_1_2]:.0f}% 사라짐, 일반 코드 CPU {main_percent[index_1_2]:.1f}%, "
            f"최대 지연 {worst_latency[index_1_2]:.2f} ms (50번 중)",
            f"ISR 0.5 ms: 알람 사라짐 {lost_percent[10]:.0f}%, 일반 코드 CPU {main_percent[10]:.1f}% — 알람은 지켜도 일반 코드의 절반을 뺏는다",
            "ISR은 짧고 예측 가능하게: 표시만 남기고 계산·통신은 일반 흐름에서 한다 (본문 06, 27절)"]


FIGURES: dict[str, FigureEntry] = {
    "timer-pipeline": FigureEntry("03, 04, 05, 24", "80MHz를 80으로 나눠 1000까지 세면 무슨 일이 생기는가?", draw_timer_pipeline, (12, 6),
                                  "ideal virtual timer from the lecture"),
    "ticks-for-periods": FigureEntry("04", "100ms를 세려면 카운터가 얼마나 커야 하는가?", draw_ticks_for_periods, (13, 4.8),
                                     "16-bit counter assumed"),
    "interrupt-latency": FigureEntry("05, 06", "알람 시각과 ISR이 시작한 시각은 같은가?", draw_interrupt_latency, (12, 6),
                                     "assumed ISR and higher-priority work"),
    "long-isr": FigureEntry("06, 27", "ISR이 길어지면 무엇이 사라지는가?", draw_long_isr, (13, 4.6), "assumed ISR lengths"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    prescaler = whole_from_float("prescaler", values["prescaler"])
    compare = whole_from_float("compare", values["compare"])
    isr = values["isr-us"] * MICRO
    other_busy = values["other-busy-us"] * MICRO
    other_every = values["other-period-ms"] * MILLI
    tick = 1 / timer_hertz(LECTURE_SOURCE_HERTZ, prescaler)
    period = compare * tick
    counter_axes, latency_axes = plot_axes
    lines = [f"Timer clock {frequency_text(1 / tick)}", f"1 tick      {time_text(tick)}", f"Alarm every {time_text(period)}", ""]
    if other_busy >= other_every:
        counter_axes.text(0.5, 0.5, "higher-priority work fills the CPU", ha="center", transform=counter_axes.transAxes)
        return lines + ["Other work >= its period:", "CPU never free"]
    run = simulate_interrupts(period, ALARM_COUNT, isr, ASSUMED_ENTRY_SECONDS, other_busy, other_every)
    shown = 6 * period
    times, counts = counter_trace(shown, tick, compare)
    counter_axes.plot(times / MILLI, counts, color="tab:green")
    counter_axes.axhline(compare, color="tab:orange", linestyle="--")
    shade_windows(counter_axes, run.windows, shown, MILLI, "other work")
    visible = run.alarm_times < shown
    counter_axes.plot(run.alarm_times[visible] / MILLI, [compare * 1.05] * int(np.count_nonzero(visible)), "v", color="tab:red")
    accepted = visible & ~run.lost()
    for start, end in zip(run.isr_starts[accepted], run.isr_ends[accepted]):
        counter_axes.broken_barh([(start / MILLI, max(end - start, shown * 2e-3) / MILLI)], (-compare * 0.12, compare * 0.08),
                                 color="tab:orange")
    counter_axes.set_ylim(-compare * 0.15, compare * 1.15)
    counter_axes.set_xlim(0, shown / MILLI)
    counter_axes.set_title("counter (green), alarms (red), ISR runs (orange bars), other work (gray)", fontsize=9, loc="left")
    counter_axes.grid(alpha=0.3)
    index = np.arange(1, ALARM_COUNT + 1)
    lost = run.lost()
    latency = np.where(lost, np.nan, run.isr_starts - run.alarm_times)
    latency_axes.plot(index, latency / MICRO, "o", color="tab:orange", markersize=4)
    top = float(np.nanmax(latency)) / MICRO if np.any(~lost) else 1.0
    latency_axes.plot(index[lost], [top * 1.1 + 1] * int(np.count_nonzero(lost)), "x", color="tab:red")
    latency_axes.set_xlabel("Alarm number (x = lost)")
    latency_axes.set_ylabel("Latency (us)")
    latency_axes.grid(alpha=0.3)
    shares = run.time_shares()
    latencies = run.latencies()
    return lines + [f"Latency min {time_text(float(latencies.min()))}", f"        max {time_text(float(latencies.max()))}",
                    f"Lost alarms {int(np.count_nonzero(lost))} / {ALARM_COUNT}", "", "CPU time:",
                    f"  timer ISR {shares[CpuState.TIMER_ISR] * 100:5.1f} %", f"  other     {shares[CpuState.OTHER] * 100:5.1f} %",
                    f"  main code {shares[CpuState.MAIN] * 100:5.1f} %"]


EXPLORE_TITLE = "Timer explorer: 80 MHz / prescaler, count to compare, alarm → ISR (assumed ISR and other work)"


# --- animate ---
def build_timer_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    isr = values["isr-us"] * MICRO
    other_busy = values["other-busy-us"] * MICRO
    tick = 1 / timer_hertz(LECTURE_SOURCE_HERTZ, LECTURE_PRESCALER)
    period = LECTURE_ALARM_TICKS * tick
    run = simulate_interrupts(period, ANIMATION_ALARMS + 1, isr, ASSUMED_ENTRY_SECONDS, other_busy, ASSUMED_OTHER_PERIOD_SECONDS)
    span = (ANIMATION_ALARMS + 0.2) * period
    grid = figure.add_gridspec(2, 2, width_ratios=[4, 1], bottom=0.17, top=0.9, hspace=0.45, wspace=0.15)
    counter_axes = figure.add_subplot(grid[0, 0])
    cpu_axes = figure.add_subplot(grid[1, 0], sharex=counter_axes)
    lamp_axes = figure.add_subplot(grid[:, 1])
    times, counts = counter_trace(span, tick, LECTURE_ALARM_TICKS, 3000)
    counter_axes.plot(times / MILLI, counts, color="tab:green", alpha=0.15)
    counter_line = counter_axes.plot([], [], color="tab:green", linewidth=1.8)[0]
    counter_axes.axhline(LECTURE_ALARM_TICKS, color="tab:orange", linestyle="--")
    counter_axes.set_ylim(0, 1150)
    counter_axes.set_ylabel("counter (ticks)")
    counter_axes.set_title("80 MHz / 80 = 1 MHz; compare = 1000 → alarm every 1 ms", fontsize=9, loc="left")
    shade_windows(cpu_axes, run.windows, span, MILLI, "other")
    for alarm, start, end in zip(run.alarm_times, run.isr_starts, run.isr_ends):
        if alarm < span:
            cpu_axes.plot(alarm / MILLI, 1.0, "v", color="tab:red", markersize=8)
            if not math.isnan(start):
                cpu_axes.broken_barh([(start / MILLI, max(end - start, 15e-6) / MILLI)], (0.3, 0.4), color="tab:orange")
            else:
                cpu_axes.plot(alarm / MILLI, 0.5, "x", color="tab:red", markersize=10)
    cursor = cpu_axes.axvline(0, color="black", linewidth=1)
    cpu_axes.set_ylim(0, 1.3)
    cpu_axes.set_yticks([0.5, 1.0], ["ISR", "alarm"])
    cpu_axes.set_xlim(0, span / MILLI)
    cpu_axes.set_xlabel("Time (ms) — slowed down about 3000x")
    for axes in (counter_axes, cpu_axes):
        axes.grid(alpha=0.3)
    lamp_axes.set_xlim(0, 2)
    lamp_axes.set_ylim(0, 6)
    lamp_axes.set_axis_off()
    flag = Circle((1, 4.4), 0.45, facecolor="white", edgecolor="black", linewidth=2)
    led = Circle((1, 1.8), 0.6, facecolor="white", edgecolor="black", linewidth=2)
    lamp_axes.add_patch(flag)
    lamp_axes.add_patch(led)
    lamp_axes.text(1, 3.6, "IRQ pending", ha="center", fontsize=8)
    lamp_axes.text(1, 0.8, "LED (toggled\nby the ISR)", ha="center", fontsize=8)
    accepted_starts = run.isr_starts[~run.lost()]

    def update(frame: int) -> list[str]:
        now = span * frame / (ANIMATION_FRAMES - 1)
        shown = times <= now
        counter_line.set_data(times[shown] / MILLI, counts[shown])
        cursor.set_xdata([now / MILLI, now / MILLI])
        pending = run.flag_pending_at(now)
        flag.set_facecolor("tab:red" if pending else "white")
        toggles = int(np.count_nonzero(accepted_starts <= now))
        led.set_facecolor("gold" if toggles % 2 else "white")
        alarms = int(np.count_nonzero(run.alarm_times <= now))
        lost = int(np.count_nonzero(run.lost() & (run.alarm_times <= now)))
        count = int(np.floor(now / tick + 1e-9)) % LECTURE_ALARM_TICKS
        return [f"t = {now / MILLI:5.3f} ms   counter {count:>4}   alarms {alarms}   ISR runs {toggles}   lost {lost}   "
                f"CPU: {run.state_at(now).value:<20} IRQ {'PENDING' if pending else 'clear'}",
                f"ISR {isr / MICRO:g} us, other work {other_busy / MICRO:g} us every {ASSUMED_OTHER_PERIOD_SECONDS / MILLI:g} ms (assumed). "
                "Simulation; no timer register or GPIO is touched."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "Timer counts, alarm fires, the CPU answers later (simulation)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="타이머·비교값·인터럽트 지연 (가상 타이머 시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    timer = commands.add_parser("timer", help="본문 24절 계산과 본문 04절 표")
    timer.add_argument("--source-hertz", type=float, default=LECTURE_SOURCE_HERTZ)
    timer.add_argument("--prescaler", type=int, default=LECTURE_PRESCALER)
    timer.add_argument("--period-ms", type=float, default=LECTURE_PERIOD_SECONDS / MILLI)
    isr = commands.add_parser("isr", help="알람 → ISR 시작 지연, 놓친 알람, CPU 시간")
    isr.add_argument("--period-ms", type=float, default=LECTURE_ALARM_TICKS / 1e6 / MILLI)
    isr.add_argument("--isr-us", type=float, default=ASSUMED_ISR_SECONDS / MICRO)
    isr.add_argument("--entry-us", type=float, default=ASSUMED_ENTRY_SECONDS / MICRO)
    isr.add_argument("--other-busy-us", type=float, default=ASSUMED_OTHER_BUSY_SECONDS / MICRO)
    isr.add_argument("--other-period-ms", type=float, default=ASSUMED_OTHER_PERIOD_SECONDS / MILLI)
    isr.add_argument("--alarms", type=int, default=ALARM_COUNT)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "카운터 → 알람 → 인터럽트 → ISR을 느리게 본다 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "timer":
            print("\n".join(timer_report(options.source_hertz, options.prescaler, options.period_ms * MILLI)))
        elif options.command_name == "isr":
            print("\n".join(isr_report(options.period_ms * MILLI, options.isr_us * MICRO, options.entry_us * MICRO,
                                       options.other_busy_us * MICRO, options.other_period_ms * MILLI, options.alarms)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_timer_scene))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    except ExplorerUnavailable as error:
        print(f"실행 환경: {error}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
