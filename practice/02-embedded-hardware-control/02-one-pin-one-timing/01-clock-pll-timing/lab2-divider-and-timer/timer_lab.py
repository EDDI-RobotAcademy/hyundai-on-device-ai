"""Lab 2: 클록을 나누고 세어 시간을 만든다 — 분주기, 클록 도메인, 하드웨어 타이머 (본문 06, 07, 09, 20, 26절).

명령:
  divide --input-hertz f --divisors N [N ...]
        f_out = f_in / N (본문 06절 표)
  timer [--cpu-hertz f] [--source-hertz f] [--prescaler P] [--alarm-counts A]
        본문 20절 계산(CPU 1주기, 타이머 주파수, 1카운트, 알람 간격)과, CPU 클록으로 잘못 계산했을 때, 카운트 규칙(오프바이원)
  design --source-hertz f --prescaler P --period-seconds T
        T에 가장 가까운 알람 카운트와 실제 간격·오차 (정확히 나누어떨어지지 않는 경우)
  explore [...] [--snapshot 파일.png]
        슬라이더로 타이머 입력 클록·분주·카운트·CPU 클록을 바꾸며 알람이 언제 울리는지 본다
  animate [--source-megahertz f] [--prescaler P] [--alarm-counts A] [--save 파일.gif]
        타이머가 세고, 알람이 울리고, 화면 속 LED가 바뀌는 과정을 느리게 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

타이머 입력 80MHz, 분주 80, 카운트 1000은 본문 20절의 설명용 가정이다. 32.768kHz 예와 카운트 규칙 두 가지는 설명용 모델이며
특정 칩의 레지스터 규칙이 아니다 (제품 매뉴얼의 카운터·리로드 규칙을 따른다). LED는 화면 속 그림이며 GPIO를 쓰지 않는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
CHAPTER = HERE.parents[2]
sys.path.insert(0, str(LESSON / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(CHAPTER / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from clock_model import (divided_hertz, frequency_text, period_seconds, require_positive, require_whole,  # noqa: E402
                         square_wave, time_text, whole_from_float)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MEGA = 1e6
MILLI = 1e-3
SECONDS_PER_DAY = 86_400
LECTURE_CPU_HERTZ = 240e6
LECTURE_TIMER_SOURCE_HERTZ = 80e6     # 본문 09·20절: 타이머 입력 클록 (가정)
LECTURE_PRESCALER = 80
LECTURE_ALARM_COUNTS = 1000
WATCH_CRYSTAL_HERTZ = 32768.0         # 저속 32.768kHz 예 (본문 17절의 32kHz 계열)
EXPLORE_ALARM_PERIODS = 5
ANIMATION_ALARM_PERIODS = 4
ANIMATION_FRAMES = 100
EXPLORE_CONTROLS = (
    ControlSpecification("cpu-megahertz", "CPU clock (MHz)", 80.0, 240.0, 240.0, 80.0),
    ControlSpecification("source-megahertz", "Timer source (MHz)", 1.0, 80.0, 80.0, 1.0),
    ControlSpecification("prescaler", "Prescaler", 1.0, 400.0, 80.0, 1.0),
    ControlSpecification("alarm-counts", "Alarm counts", 10.0, 5000.0, 1000.0, 10.0),
    ControlSpecification("target-milliseconds", "Wanted period (ms)", 0.1, 5.0, 1.0, 0.1),
)
ANIMATION_CONTROLS = (
    ControlSpecification("source-megahertz", "Timer source (MHz)", 1.0, 80.0, 80.0, 1.0),
    ControlSpecification("prescaler", "Prescaler", 1.0, 400.0, 80.0, 1.0),
    ControlSpecification("alarm-counts", "Alarm counts", 10.0, 5000.0, 1000.0, 10.0),
)


# --- 계산 ---
def timer_tick_seconds(source_hertz: float, prescaler: int) -> float:
    """분주한 뒤 카운터가 1 증가하는 데 걸리는 시간 = 분주비 / 입력 주파수."""
    require_positive(source_hertz=source_hertz)
    require_whole(1, prescaler=prescaler)
    return prescaler / source_hertz


def alarm_period_seconds(source_hertz: float, prescaler: int, alarm_counts: int) -> float:
    """t = 카운트 수 / 타이머 카운터 주파수 (본문 09절)."""
    require_whole(1, alarm_counts=alarm_counts)
    return alarm_counts * timer_tick_seconds(source_hertz, prescaler)


def alarm_counts_for(source_hertz: float, prescaler: int, period: float) -> int:
    """원하는 간격에 가장 가까운 카운트 수 (반올림). 1보다 작아지면 그 분주로는 만들 수 없다."""
    require_positive(period_seconds=period)
    counts = round(period / timer_tick_seconds(source_hertz, prescaler))
    if counts < 1:
        raise ValueError(f"{time_text(period)}은(는) 1카운트({time_text(timer_tick_seconds(source_hertz, prescaler))})보다 짧다")
    return counts


def divide_report(input_hertz: float, divisors: Sequence[int]) -> list[str]:
    return [f"{frequency_text(input_hertz)} ÷ {divisor} = {frequency_text(divided_hertz(input_hertz, divisor))} "
            f"(한 주기 {time_text(period_seconds(input_hertz))} → {time_text(period_seconds(divided_hertz(input_hertz, divisor)))})"
            for divisor in divisors] + ["실제 분주기는 설정 가능한 범위와 방식이 정해져 있다. 모든 숫자를 쓸 수 있는 것은 아니다 (본문 06절)"]


def lecture_section_20_lines(cpu_hertz: float, source_hertz: float, prescaler: int, alarm_counts: int) -> list[str]:
    """본문 20절 clock_calculator.py와 같은 계산·표기 (본문 '실행 결과'처럼 콜론 뒤에 공백을 둔다)."""
    require_positive(cpu_hertz=cpu_hertz)
    timer_hertz = source_hertz / prescaler
    return [f"CPU 1주기: {1_000_000_000 / cpu_hertz:.2f} ns",
            f"Timer 주파수: {timer_hertz:,.0f} Hz",
            f"Timer 1카운트: {1_000_000 / timer_hertz:.1f} us",
            f"Alarm 간격: {alarm_period_seconds(source_hertz, prescaler, alarm_counts) * 1000:.1f} ms"]


def timer_report(cpu_hertz: float, source_hertz: float, prescaler: int, alarm_counts: int) -> list[str]:
    period = alarm_period_seconds(source_hertz, prescaler, alarm_counts)
    tick = timer_tick_seconds(source_hertz, prescaler)
    wrong_counts = alarm_counts_for(cpu_hertz, prescaler, period)
    wrong_period = alarm_period_seconds(source_hertz, prescaler, wrong_counts)
    return [*lecture_section_20_lines(cpu_hertz, source_hertz, prescaler, alarm_counts), "",
            f"타이머 입력 {frequency_text(source_hertz)} ÷ {prescaler} = {frequency_text(source_hertz / prescaler)}: "
            f"1카운트 {time_text(tick)}, {alarm_counts}카운트 = {time_text(period)}",
            f"같은 {time_text(period)} 간격을 CPU {frequency_text(cpu_hertz)}로 계산하면 카운트 {wrong_counts} → "
            f"실제 {time_text(wrong_period)} ({wrong_period / period:.3g}배). 타이머가 쓰는 클록으로 계산한다 (본문 07, 26절)",
            "카운트 규칙 (설명용 두 모델, 실제는 제품 매뉴얼):",
            f"  0부터 세어 값 {alarm_counts - 1}에서 알람·0으로 리로드 → {alarm_counts}틱 = {time_text(period)}",
            f"  값 {alarm_counts}에서 알람 뒤 0으로 리로드 → {alarm_counts + 1}틱 = {time_text(period + tick)} "
            f"(하루 {SECONDS_PER_DAY * tick / period:.4g}초 차이)"]


def design_report(source_hertz: float, prescaler: int, period: float) -> list[str]:
    counts = alarm_counts_for(source_hertz, prescaler, period)
    actual = alarm_period_seconds(source_hertz, prescaler, counts)
    error_ratio = actual / period - 1
    lines = [f"1카운트 {time_text(timer_tick_seconds(source_hertz, prescaler))}, 원하는 간격 {time_text(period)} → "
             f"가장 가까운 카운트 {counts}",
             f"실제 간격 {time_text(actual)}, 오차 {error_ratio * 100:+.4g}% ({error_ratio * 1e6:+.4g} ppm)"]
    if abs(error_ratio) < 1e-12:
        return lines + ["정확히 나누어떨어진다. 남는 오차는 클록 자체의 오차뿐이다 (Lab 4 드리프트)"]
    return lines + [f"알람 횟수로 시간을 세면 하루 {SECONDS_PER_DAY * error_ratio:+.4g}초 어긋난다. "
                    "입력 클록·분주를 바꾸거나, 남는 오차를 다음 주기에 보정한다"]


# --- 그림 ---
def draw_divider_waveforms(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 1e-6, 4000)
    for row, (divisor, color) in enumerate(((1, "tab:purple"), (2, "tab:blue"), (4, "tab:green"))):
        hertz = divided_hertz(8e6, divisor)
        axes.plot(elapsed * 1e9, square_wave(elapsed, hertz) * 0.7 + (2 - row) * 1.1, color=color, linewidth=1.5)
        axes.text(1010, (2 - row) * 1.1 + 0.35, f"÷{divisor}: {frequency_text(hertz)}\nT = {time_text(period_seconds(hertz))}",
                  fontsize=9, color=color, va="center")
    axes.set_xlim(0, 1200)
    axes.set_yticks([])
    axes.set_xlabel("Time (ns)")
    axes.set_title("A divider lets one output edge through for every N input edges: 8 MHz ÷ 2 ÷ 4")
    axes.grid(alpha=0.3, axis="x")
    return divide_report(8e6, [2, 4])[:2] + [divide_report(80e6, [80])[0], divide_report(1e6, [1000])[0]]


def counter_values(elapsed: np.ndarray, tick: float, alarm_counts: int) -> np.ndarray:
    """0부터 alarm_counts - 1까지 세고 0으로 돌아가는 카운터 값 (분주된 틱 단위)."""
    return np.mod(np.floor(elapsed / tick + 1e-9), alarm_counts)


def draw_timer_counts(figure: Figure) -> list[str]:
    axes = figure.subplots()
    tick = timer_tick_seconds(LECTURE_TIMER_SOURCE_HERTZ, LECTURE_PRESCALER)
    period = alarm_period_seconds(LECTURE_TIMER_SOURCE_HERTZ, LECTURE_PRESCALER, LECTURE_ALARM_COUNTS)
    elapsed = np.linspace(0, 3.2 * period, 6000)
    axes.plot(elapsed / MILLI, counter_values(elapsed, tick, LECTURE_ALARM_COUNTS), color="tab:blue", linewidth=1.2,
              label="timer counter (1 count = 1 µs)")
    for index in range(1, 4):
        axes.axvline(index * period / MILLI, color="tab:red", linestyle="--", linewidth=1, label="alarm" if index == 1 else None)
    axes.axhline(LECTURE_ALARM_COUNTS - 1, color="gray", linestyle=":", label="alarm value 999 (counts 0…999)")
    axes.set_xlabel("Time (ms)")
    axes.set_ylabel("Counter value")
    axes.set_title("80 MHz ÷ 80 = 1 MHz counter: 1000 counts = 1 ms (lecture sections 09, 20)")
    axes.legend(fontsize=8, loc="upper left")
    axes.grid(alpha=0.3)
    return [*lecture_section_20_lines(LECTURE_CPU_HERTZ, LECTURE_TIMER_SOURCE_HERTZ, LECTURE_PRESCALER, LECTURE_ALARM_COUNTS),
            "검산: 1,000 ÷ 1,000,000 = 0.001초 (본문 09절)"]


def event_row(axes: Axes, y_position: float, times: np.ndarray, color: str, label: str) -> None:
    axes.vlines(times / MILLI, y_position - 0.3, y_position + 0.3, color=color, linewidth=2)
    axes.text(-0.15, y_position, label, ha="right", va="center", fontsize=9, color=color)


def draw_wrong_clock_domain(figure: Figure) -> list[str]:
    axes = figure.subplots()
    target = 1 * MILLI
    right_counts = alarm_counts_for(LECTURE_TIMER_SOURCE_HERTZ, LECTURE_PRESCALER, target)
    wrong_counts = alarm_counts_for(LECTURE_CPU_HERTZ, LECTURE_PRESCALER, target)
    wrong_period = alarm_period_seconds(LECTURE_TIMER_SOURCE_HERTZ, LECTURE_PRESCALER, wrong_counts)
    span = 9.5 * MILLI
    event_row(axes, 2, np.arange(1, 10) * target, "black", "wanted: every 1 ms")
    event_row(axes, 1, np.arange(1, 10) * alarm_period_seconds(LECTURE_TIMER_SOURCE_HERTZ, LECTURE_PRESCALER, right_counts),
              "tab:green", f"counts from 80 MHz: {right_counts}")
    event_row(axes, 0, np.arange(1, 4) * wrong_period, "tab:red", f"counts from CPU 240 MHz: {wrong_counts}")
    axes.set_xlim(-3.2, span / MILLI)
    axes.set_ylim(-0.7, 2.7)
    axes.set_yticks([])
    axes.set_xticks(np.arange(0, 10))
    axes.set_xlabel("Time (ms)")
    axes.set_title("Same timer (80 MHz ÷ 80), counts computed from the wrong clock: alarms come 3× too late")
    axes.grid(alpha=0.3, axis="x")
    return [f"타이머 입력 80MHz로 계산: {right_counts}카운트 → 1 ms",
            f"CPU 240MHz로 계산: {wrong_counts}카운트 → 실제 {time_text(wrong_period)} (3배 늦음)",
            "CPU가 240MHz여도 타이머 입력이 80MHz일 수 있다. 타이머가 실제로 쓰는 클록과 분주비를 먼저 확인한다 (본문 07, 26절)"]


def draw_off_by_one(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2, sharey=True)
    tick_microseconds = 1.0
    for axes, last_value, color, title in ((left, LECTURE_ALARM_COUNTS - 1, "tab:green", "alarm at 999, reload 0: 1000 ticks"),
                                           (right, LECTURE_ALARM_COUNTS, "tab:orange", "alarm at 1000, then reload 0: 1001 ticks")):
        period_ticks = last_value + 1
        ticks = np.arange(990, 990 + 25)
        values = np.mod(ticks, period_ticks)
        axes.step(ticks * tick_microseconds, values, where="post", color=color, linewidth=1.5)
        axes.axvline(period_ticks * tick_microseconds, color="tab:red", linestyle="--", label=f"next period starts at {period_ticks} µs")
        axes.set_title(title, fontsize=10)
        axes.set_xlabel("Time (µs)")
        axes.legend(fontsize=8)
        axes.grid(alpha=0.3)
    left.set_ylabel("Counter value")
    error_ratio = 1 / LECTURE_ALARM_COUNTS
    return ["같은 '1000'이라도 0부터 999까지 세면 1000틱, 0부터 1000까지 세면 1001틱이다",
            f"1001틱이면 1ms 대신 1.001ms: 0.1% 길고, 하루면 {SECONDS_PER_DAY * error_ratio:.4g}초 차이 (1/1001이 아니라 1/1000 기준)",
            "어느 규칙인지는 칩·드라이버마다 다르다. 설명용 두 모델이다 (본문 09절: 제품 매뉴얼의 카운터·리로드 규칙)"]


def draw_inexact_period(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2)
    target = 1 * MILLI
    candidates = np.array([31, 32, 33, 34])
    errors = candidates / WATCH_CRYSTAL_HERTZ / target - 1
    colors = ["tab:gray"] * len(candidates)
    best = alarm_counts_for(WATCH_CRYSTAL_HERTZ, 1, target)
    colors[int(np.flatnonzero(candidates == best)[0])] = "tab:blue"
    left.bar([str(value) for value in candidates], errors * 100, color=colors)
    for index, error in enumerate(errors):
        left.text(index, error * 100 + (0.15 if error >= 0 else -0.35), f"{error * 100:+.2f}%", ha="center", fontsize=8)
    left.axhline(0, color="black", linewidth=0.8)
    left.set_xlabel("Alarm counts at 32.768 kHz")
    left.set_ylabel("Period error vs 1 ms (%)")
    left.set_title("1 ms cannot be made exactly from 32.768 kHz", fontsize=10)
    left.grid(alpha=0.3, axis="y")
    alarms = np.arange(0, 1001)
    right.plot(alarms, alarms * (best / WATCH_CRYSTAL_HERTZ - target) / MILLI, color="tab:blue",
               label=f"{best} counts: error adds up every alarm")
    right.plot(alarms, np.zeros_like(alarms, dtype=float), color="tab:green", label="32768 counts for 1 s: exact")
    right.set_xlabel("Number of alarms counted as '1 ms'")
    right.set_ylabel("Accumulated error (ms)")
    right.set_title("Counting alarms as time", fontsize=10)
    right.legend(fontsize=8)
    right.grid(alpha=0.3)
    actual = alarm_period_seconds(WATCH_CRYSTAL_HERTZ, 1, best)
    return [f"32.768kHz에서 1ms = 32.768카운트 → 가장 가까운 정수 {best}카운트 = {time_text(actual)} ({(actual / target - 1) * 100:+.3f}%)",
            f"알람 1000번을 1초로 믿으면 {time_text(1000 * actual)}: {time_text(1000 * actual - 1)} 늦다",
            "같은 클록으로 1초는 32768카운트로 정확히 나누어떨어진다. 원하는 주기와 입력 클록이 맞는지 먼저 본다 (본문 06, 17절)"]


FIGURES: dict[str, FigureEntry] = {
    "divider-waveforms": FigureEntry("06", "분주하면 신호는 어떻게 바뀌는가?", draw_divider_waveforms, (11, 4), "ideal square waves"),
    "timer-counts-to-1ms": FigureEntry("09, 20", "80MHz를 80으로 나눠 1000번 세면 1ms인가?", draw_timer_counts, (11, 4),
                                       "assumed timer source 80 MHz (lecture section 20)"),
    "wrong-clock-domain": FigureEntry("07, 26", "CPU 클록으로 타이머를 계산하면 어떻게 되는가?", draw_wrong_clock_domain, (12, 3.6),
                                      "assumed CPU 240 MHz, timer source 80 MHz"),
    "off-by-one": FigureEntry("09", "'1000번 센다'는 1000틱인가 1001틱인가?", draw_off_by_one, (12, 4),
                              "two illustrative counter rules, check the manual"),
    "inexact-period": FigureEntry("06, 09, 17", "32.768kHz로 1ms를 정확히 만들 수 있는가?", draw_inexact_period, (12, 4.2),
                                  "ideal 32.768 kHz clock"),
}


# --- explore ---
def explorer_numbers(values: Mapping[str, float]) -> dict[str, float | int]:
    source = values["source-megahertz"] * MEGA
    cpu = values["cpu-megahertz"] * MEGA
    prescaler = whole_from_float("prescaler", values["prescaler"])
    alarm_counts = whole_from_float("alarm-counts", values["alarm-counts"])
    target = values["target-milliseconds"] * MILLI
    tick = timer_tick_seconds(source, prescaler)
    numbers: dict[str, float | int] = {"source": source, "cpu": cpu, "prescaler": prescaler, "alarm_counts": alarm_counts,
                                       "target": target, "tick": tick,
                                       "alarm_period": alarm_period_seconds(source, prescaler, alarm_counts)}
    numbers["needed_counts"] = max(1, round(target / tick))
    numbers["needed_period"] = alarm_period_seconds(source, prescaler, int(numbers["needed_counts"]))
    numbers["cpu_counts"] = max(1, round(target * cpu / prescaler))
    numbers["cpu_period"] = alarm_period_seconds(source, prescaler, int(numbers["cpu_counts"]))
    return numbers


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    numbers = explorer_numbers(values)
    target = float(numbers["target"])
    alarm_period = float(numbers["alarm_period"])
    span = EXPLORE_ALARM_PERIODS * target
    counter_axes, event_axes = plot_axes
    elapsed = np.linspace(0, span, 4000)
    counter_axes.plot(elapsed / MILLI, counter_values(elapsed, float(numbers["tick"]), int(numbers["alarm_counts"])),
                      color="tab:blue", linewidth=1)
    counter_axes.axhline(int(numbers["alarm_counts"]) - 1, color="gray", linestyle=":")
    counter_axes.set_xlim(0, span / MILLI)
    counter_axes.set_ylabel("Counter value")
    counter_axes.grid(alpha=0.3)
    rows = (("wanted", np.arange(1, EXPLORE_ALARM_PERIODS + 1) * target, "black"),
            ("your alarm", np.arange(1, int(span / alarm_period) + 1) * alarm_period, "tab:blue"),
            ("counts from CPU", np.arange(1, int(span / float(numbers["cpu_period"])) + 1) * float(numbers["cpu_period"]), "tab:red"))
    for row, (label, times, color) in enumerate(rows):
        event_axes.vlines(times / MILLI, 2 - row - 0.3, 2 - row + 0.3, color=color, linewidth=2, label=label)
    event_axes.set_xlim(0, span / MILLI)
    event_axes.set_ylim(-0.6, 2.6)
    event_axes.set_yticks([2, 1, 0], ["want", "alarm", "CPU?"])
    event_axes.set_xlabel("Time (ms)")
    event_axes.grid(alpha=0.3, axis="x")
    error_ratio = float(numbers["needed_period"]) / target - 1
    return [f"CPU cycle  {time_text(period_seconds(float(numbers['cpu'])))}",
            f"Timer clk  {frequency_text(float(numbers['source']) / int(numbers['prescaler']))}",
            f"1 count    {time_text(float(numbers['tick']))}",
            f"Alarm      {time_text(alarm_period)}", "",
            f"Wanted     {time_text(target)}", f"Counts     {int(numbers['needed_counts'])}",
            f"Gives      {time_text(float(numbers['needed_period']))}", f"Error      {error_ratio * 1e6:+.0f} ppm", "",
            "If counts are", "computed from CPU:", f"  {int(numbers['cpu_counts'])} counts",
            f"  = {time_text(float(numbers['cpu_period']))}"]


EXPLORE_TITLE = "Timer explorer: source clock / prescaler = counter clock, counts x tick = alarm period"


# --- animate: 타이머 → 알람 → 화면 속 LED ---
def build_timer_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    source = values["source-megahertz"] * MEGA
    prescaler = whole_from_float("prescaler", values["prescaler"])
    alarm_counts = whole_from_float("alarm-counts", values["alarm-counts"])
    tick = timer_tick_seconds(source, prescaler)
    period = alarm_period_seconds(source, prescaler, alarm_counts)
    span = ANIMATION_ALARM_PERIODS * period
    elapsed = np.linspace(0, span, 3000)
    counter = counter_values(elapsed, tick, alarm_counts)
    led = np.mod(np.floor(elapsed / period + 1e-9), 2)
    grid = figure.add_gridspec(2, 2, width_ratios=[4, 1], bottom=0.2, top=0.9, hspace=0.35)
    counter_axes = figure.add_subplot(grid[0, 0])
    led_axes = figure.add_subplot(grid[1, 0], sharex=counter_axes)
    lamp_axes = figure.add_subplot(grid[:, 1])
    counter_axes.plot(elapsed / MILLI, counter, color="tab:blue", alpha=0.15)
    counter_line = counter_axes.plot([], [], color="tab:blue", linewidth=1.5)[0]
    counter_axes.axhline(alarm_counts - 1, color="tab:red", linestyle=":", label=f"alarm at {alarm_counts - 1}")
    counter_axes.set_ylabel("Timer counter")
    counter_axes.legend(fontsize=8, loc="upper left")
    counter_axes.grid(alpha=0.3)
    led_axes.plot(elapsed / MILLI, led, color="tab:orange", alpha=0.15)
    led_line = led_axes.plot([], [], color="tab:orange", linewidth=2)[0]
    led_axes.set_ylim(-0.2, 1.2)
    led_axes.set_yticks([0, 1], ["OFF", "ON"])
    led_axes.set_xlabel("Time (ms) — slowed down for the eye")
    led_axes.set_ylabel("Virtual LED")
    led_axes.grid(alpha=0.3)
    cursors = [axes.axvline(0, color="black", linewidth=1) for axes in (counter_axes, led_axes)]
    lamp_axes.set_xlim(-1, 1)
    lamp_axes.set_ylim(-1.4, 1.4)
    lamp_axes.set_aspect("equal")
    lamp_axes.set_axis_off()
    lamp = Circle((0, 0), 0.8, facecolor="white", edgecolor="black", linewidth=2)
    lamp_axes.add_patch(lamp)
    lamp_axes.text(0, -1.2, "virtual LED\n(not a GPIO)", ha="center", fontsize=9)

    def update(frame: int) -> list[str]:
        now = span * frame / (ANIMATION_FRAMES - 1)
        shown = elapsed <= now
        counter_line.set_data(elapsed[shown] / MILLI, counter[shown])
        led_line.set_data(elapsed[shown] / MILLI, led[shown])
        for cursor in cursors:
            cursor.set_xdata([now / MILLI, now / MILLI])
        alarms = int(np.floor(now / period + 1e-9))
        lamp.set_facecolor("gold" if alarms % 2 else "white")
        source_cycles = int(np.floor(now * source + 1e-6))
        return [f"t = {time_text(now):>9}   source cycles {source_cycles:>8}   counter ticks {source_cycles // prescaler:>6}   "
                f"counter value {(source_cycles // prescaler) % alarm_counts:>5}   alarms {alarms}",
                f"{frequency_text(source)} / {prescaler} = {frequency_text(source / prescaler)}; {alarm_counts} counts = "
                f"{time_text(period)} per alarm; the LED toggles at every alarm."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "Hardware timer in slow motion: count, alarm, toggle a virtual LED"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="분주기·타이머: 계산, 그림, 슬라이더 창, 느린 애니메이션")
    commands = parser.add_subparsers(dest="command_name", required=True)
    divide = commands.add_parser("divide", help="f_out = f_in / N (본문 06절)")
    divide.add_argument("--input-hertz", type=float, required=True)
    divide.add_argument("--divisors", type=int, nargs="+", required=True)
    timer = commands.add_parser("timer", help="본문 20절 계산과 클록 도메인·카운트 규칙")
    timer.add_argument("--cpu-hertz", type=float, default=LECTURE_CPU_HERTZ)
    timer.add_argument("--source-hertz", type=float, default=LECTURE_TIMER_SOURCE_HERTZ)
    timer.add_argument("--prescaler", type=int, default=LECTURE_PRESCALER)
    timer.add_argument("--alarm-counts", type=int, default=LECTURE_ALARM_COUNTS)
    design = commands.add_parser("design", help="원하는 간격에 가장 가까운 카운트와 오차")
    design.add_argument("--source-hertz", type=float, required=True)
    design.add_argument("--prescaler", type=int, required=True)
    design.add_argument("--period-seconds", type=float, required=True)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "타이머·알람·화면 속 LED를 느리게 본다 (--save면 GIF로 저장)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "divide":
            print("\n".join(divide_report(options.input_hertz, options.divisors)))
        elif options.command_name == "timer":
            print("\n".join(timer_report(options.cpu_hertz, options.source_hertz, options.prescaler, options.alarm_counts)))
        elif options.command_name == "design":
            print("\n".join(design_report(options.source_hertz, options.prescaler, options.period_seconds)))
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
