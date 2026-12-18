"""Lab 1: 클록의 출발점 — 주기와 주파수, RC와 수정 발진기, 클록 트리, PLL (본문 01~05, 08, 17, 18절).

명령:
  period --hertz f [f ...]
        한 주기 길이와 1초의 주기 수 (본문 02절 표: 40MHz → 25ns, 240MHz → 약 4.17ns)
  pll --reference-hertz f --multiplier N [--dividers d [d ...]]
        잠긴 PLL의 결과 관계 (기준 × N ÷ d). 실제 칩 내부 경로가 아니다 (본문 05절)
  lock [--offset-percent p] [--loop-gain g] [--reference-hertz f]
        장난감 PLL이 목표에 잠길 때까지 걸린 기준 주기 수
  explore [--reference-megahertz f] [--multiplier N] [--loop-gain g] [--offset-percent p] [--snapshot 파일.png]
        슬라이더로 PLL 잠금 과정을 본다
  animate [--reference-megahertz f] [--multiplier N] [--cpu-divider d] [--peripheral-divider d] [--save 파일.gif]
        클록 트리의 펄스를 수백만 배 느리게 보며 에지를 센다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

발진기 오차 곡선·명령 사이클 수·PLL 루프 이득은 설명용 가정이다. 장비에 접근하지 않는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
CHAPTER = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(CHAPTER / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from clock_model import (divided_hertz, frequency_text, period_seconds, pll_output_hertz, rising_edges_until,  # noqa: E402
                         simulate_pll, square_wave, time_text, whole_from_float)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402  (animation_tool이 경로를 더했다)
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MEGA = 1e6
LECTURE_REFERENCE_HERTZ = 40e6            # 본문 03·04절: 고전적인 ESP32 보드의 예
LECTURE_CPU_OPTIONS_HERTZ = (80e6, 160e6, 240e6)
EXAMPLE_PLL_MULTIPLIER = 12               # 40MHz × 12 = 480MHz (설명용. 실제 칩의 PLL 값은 공식 Clock Tree 문서)
SECONDS_PER_DAY = 86_400
ASSUMED_RC_ERROR_RATIO = 0.01             # 내부 RC 발진기 1% (설명용 가정)
LECTURE_CRYSTAL_ERROR_PPM = 20.0          # 본문 14절의 20ppm
ASSUMED_MEMORY_WAIT_SECONDS = 40 / 240e6  # 캐시 미스 한 번의 대기 (설명용 가정, 240MHz에서 40사이클)
BOX_WIDTH = 0.13
BOX_HEIGHT = 0.12
PLL_TRACE_CYCLES = 200
ANIMATION_REFERENCE_PERIODS = 4
ANIMATION_FRAMES = 120
EXPLORE_CONTROLS = (
    ControlSpecification("reference-megahertz", "Reference (MHz)", 1.0, 50.0, 40.0, 1.0),
    ControlSpecification("multiplier", "PLL multiplier N", 1.0, 24.0, 12.0, 1.0),
    ControlSpecification("loop-gain", "Loop gain", 0.05, 1.9, 0.3, 0.05),
    ControlSpecification("offset-percent", "Start offset (%)", -30.0, 30.0, -10.0, 1.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("reference-megahertz", "Reference (MHz)", 1.0, 50.0, 40.0, 1.0),
    ControlSpecification("multiplier", "PLL multiplier", 1.0, 16.0, 12.0, 1.0),
    ControlSpecification("cpu-divider", "CPU divider", 1.0, 8.0, 2.0, 1.0),
    ControlSpecification("peripheral-divider", "Peripheral divider", 1.0, 16.0, 6.0, 1.0),
)


# --- 계산 명령 ---
def period_report(hertz_list: Sequence[float]) -> list[str]:
    lines = []
    for hertz in hertz_list:
        lines.append(f"{frequency_text(hertz)}: 한 주기 {time_text(period_seconds(hertz))}, 1초에 {number_text(hertz)}주기")
    return lines + ["클록 주파수는 '1초에 실행하는 명령 수'가 아니다. 명령 하나에 드는 클록 수는 구조·명령·메모리에 따라 다르다 (본문 02, 08절)"]


def pll_report(reference_hertz: float, multiplier: int, dividers: Sequence[int]) -> list[str]:
    output = pll_output_hertz(reference_hertz, multiplier)
    lines = [f"기준 {frequency_text(reference_hertz)} × {multiplier} = {frequency_text(output)} (잠긴 PLL의 결과 관계)"]
    for divider in dividers:
        lines.append(f"  ÷{divider} → {frequency_text(divided_hertz(output, divider))}")
    return lines + ["실제 칩은 더 높은 주파수를 만든 뒤 여러 단계로 나눌 수 있다. 값과 경로는 칩별 공식 Clock Tree 문서를 따른다 (본문 05, 18절)"]


def lock_report(offset_percent: float, loop_gain: float, reference_hertz: float) -> list[str]:
    trace = simulate_pll(offset_percent / 100, loop_gain)
    head = f"시작 오차 {offset_percent:+g}%, 루프 이득 {loop_gain:g} (장난감 모델)"
    if trace.lock_cycle is None:
        return [head, f"{len(trace.output_ratio)}주기 안에 잠기지 않았다: 이득이 너무 크면 고치려다 지나쳐 흔들린다"]
    overshoot = float(np.max(np.abs(trace.output_ratio - 1)))
    return [head,
            f"잠김: 기준 클록 {trace.lock_cycle}주기 뒤 (기준 {frequency_text(reference_hertz)}이면 "
            f"{time_text(trace.lock_cycle / reference_hertz)})",
            f"가는 동안 목표에서 가장 멀었던 정도 {overshoot * 100:.2f}%",
            "잠기기 전의 클록으로 통신·타이머를 돌리면 안 된다. 실제 잠금 시간은 칩 문서를 따른다 (본문 05절)"]


# --- 그림 ---
def draw_period_and_frequency(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 50e-9, 4000)
    for row, (hertz, color) in enumerate(((40e6, "tab:blue"), (240e6, "tab:red"))):
        level = square_wave(elapsed, hertz) * 0.7 + row * 1.2
        axes.plot(elapsed * 1e9, level, color=color, linewidth=1.5)
        period = period_seconds(hertz)
        axes.annotate("", (period * 1e9 * 2, row * 1.2 + 0.85), (period * 1e9, row * 1.2 + 0.85),
                      arrowprops={"arrowstyle": "<->", "color": color})
        axes.text(period * 1e9 * 1.5, row * 1.2 + 0.92, f"T = {time_text(period)}", ha="center", fontsize=9, color=color)
        axes.text(51, row * 1.2 + 0.3, frequency_text(hertz), fontsize=10, color=color, va="center")
    axes.set_xlim(0, 56)
    axes.set_yticks([])
    axes.set_xlabel("Time (ns)")
    axes.set_title("Same 50 ns: a 40 MHz clock repeats 2 times, a 240 MHz clock 12 times")
    axes.grid(alpha=0.3, axis="x")
    return [f"{frequency_text(hertz)} → 한 주기 {time_text(period_seconds(hertz))}" for hertz in (1.0, 1e3, 1e6, 40e6, 240e6)] + \
        ["40MHz: 1 ÷ 40,000,000 = 0.000000025초 = 25ns (본문 02절의 계산 예시)"]


def draw_rc_versus_crystal(figure: Figure) -> list[str]:
    deviation, consequence = figure.subplots(1, 2, gridspec_kw={"width_ratios": [1.3, 1]})
    temperature = np.linspace(-20, 85, 200)
    rc_ratio = ASSUMED_RC_ERROR_RATIO * (0.3 + 0.7 * (temperature - 25) / 60)   # 온도에 따라 기우는 가정 곡선
    crystal_ratio = LECTURE_CRYSTAL_ERROR_PPM * 1e-6 * (1 - ((temperature - 25) / 60) ** 2)
    deviation.plot(temperature, rc_ratio * 100, color="tab:orange", linewidth=2, label="internal RC (assumed ~1 %)")
    deviation.plot(temperature, crystal_ratio * 100, color="tab:blue", linewidth=2, label="crystal (assumed ~20 ppm)")
    deviation.axhline(0, color="black", linewidth=0.8)
    deviation.set_xlabel("Temperature (°C)")
    deviation.set_ylabel("Frequency error (%)")
    deviation.set_title("Frequency error vs temperature (illustrative shapes)", fontsize=10)
    deviation.legend(fontsize=8)
    deviation.grid(alpha=0.3)
    labels = ["1 ms timer\nerror (µs)", "1 day\nerror (s)"]
    rc_values = [1e-3 * ASSUMED_RC_ERROR_RATIO * 1e6, SECONDS_PER_DAY * ASSUMED_RC_ERROR_RATIO]
    crystal_values = [1e-3 * LECTURE_CRYSTAL_ERROR_PPM * 1e-6 * 1e6, SECONDS_PER_DAY * LECTURE_CRYSTAL_ERROR_PPM * 1e-6]
    positions = np.arange(len(labels))
    consequence.bar(positions - 0.2, rc_values, 0.4, color="tab:orange", label="1 % (assumed RC)")
    consequence.bar(positions + 0.2, crystal_values, 0.4, color="tab:blue", label="20 ppm")
    for position, rc_value, crystal_value in zip(positions, rc_values, crystal_values):
        consequence.text(position - 0.2, rc_value * 1.3, f"{rc_value:g}", ha="center", fontsize=8)
        consequence.text(position + 0.2, crystal_value * 1.3, f"{crystal_value:g}", ha="center", fontsize=8)
    consequence.set_yscale("log")
    consequence.set_xticks(positions, labels)
    consequence.set_title("Same error, two time scales (log)", fontsize=10)
    consequence.legend(fontsize=8)
    return [f"오차 1%(가정): 1ms 타이머가 {rc_values[0]:g}µs 틀리고, 하루면 {rc_values[1]:g}초(약 {rc_values[1] / 60:.1f}분) 벌어진다",
            f"오차 20ppm: 1ms 타이머가 {crystal_values[0]:g}µs 틀리고, 하루면 {crystal_values[1]:g}초 벌어진다 (본문 14절)",
            "곡선 모양과 1%는 설명용 가정이다. '모든 RC보다 모든 수정이 정확하다'는 규칙이 아니다 (본문 03절)"]


def add_box(axes: Axes, center: tuple[float, float], text: str, color: str, width: float = BOX_WIDTH) -> None:
    axes.add_patch(FancyBboxPatch((center[0] - width / 2, center[1] - BOX_HEIGHT / 2), width, BOX_HEIGHT,
                                  boxstyle="round,pad=0.01", facecolor=color, edgecolor="black", linewidth=1))
    axes.text(center[0], center[1], text, ha="center", va="center", fontsize=7.5)


def arrow(axes: Axes, start: tuple[float, float], end: tuple[float, float]) -> None:
    axes.annotate("", end, start, arrowprops={"arrowstyle": "->", "linewidth": 1})


def draw_tree(axes: Axes, title: str, sources: Sequence[str], middle: Sequence[str], leaves: Sequence[str], slow: Sequence[str]) -> None:
    axes.set_xlim(0, 1)
    axes.set_ylim(0, 1)
    axes.set_axis_off()
    axes.set_title(title, fontsize=10, weight="bold")
    xs = (0.09, 0.27, 0.45, 0.65, 0.87)
    add_box(axes, (xs[0], 0.72), sources[0], "#f6e3c7")
    add_box(axes, (xs[0], 0.50), sources[1], "#f6e3c7")
    for column, text in enumerate(middle, start=1):
        add_box(axes, (xs[column], 0.72), text, "#dbe9f6")
    arrow(axes, (xs[0] + BOX_WIDTH / 2, 0.72), (xs[1] - BOX_WIDTH / 2, 0.72))
    arrow(axes, (xs[1] + BOX_WIDTH / 2, 0.72), (xs[2] - BOX_WIDTH / 2, 0.72))
    arrow(axes, (xs[0] + BOX_WIDTH / 2, 0.50), (xs[2] - BOX_WIDTH / 2, 0.68))
    arrow(axes, (xs[2] + BOX_WIDTH / 2, 0.72), (xs[3] - BOX_WIDTH / 2, 0.72))
    leaf_ys = np.linspace(0.86, 0.46, len(leaves))
    for leaf_y, text in zip(leaf_ys, leaves):
        add_box(axes, (xs[4], leaf_y), text, "#e8f3e0", width=0.2)
        arrow(axes, (xs[3] + BOX_WIDTH / 2, 0.72), (xs[4] - 0.1, leaf_y))
    add_box(axes, (xs[1], 0.20), slow[0], "#eadcf2", width=0.2)
    add_box(axes, (xs[3] + 0.05, 0.20), slow[1], "#eadcf2", width=0.24)
    arrow(axes, (xs[1] + 0.1, 0.20), (xs[3] + 0.05 - 0.12, 0.20))
    axes.text(0.5, 0.04, "slow / sleep domain keeps time while the fast clocks are gated or stopped", ha="center", fontsize=8,
              style="italic")


def draw_clock_tree(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2)
    draw_tree(left, "ESP32 example (lecture section 18)",
              ("XTAL\n40 MHz (board)", "internal RC\n(boot, low power)"),
              ("PLL", "MUX\n(select)", "dividers +\nclock gating"),
              ("CPU 80/160/240 MHz", "APB ~80 MHz\n(timer, UART...)", "LEDC PWM\n(own source)"),
              ("RTC slow clock\n(RC or 32 kHz XTAL)", "RTC timer: sleep time"))
    draw_tree(right, "Raspberry Pi (Linux SoC): same idea",
              ("crystal\n(board spec)", "other sources"),
              ("PLLs", "clock\nmanager", "dividers +\ngating"),
              ("ARM cores (cpufreq:\nchanges with load)", "core / VPU clock\n(mini UART baud)", "UART clock (PL011)\nPWM clock"),
              ("fixed counter\n(system timer)", "Linux clocksource:\nCLOCK_MONOTONIC"))
    return ["클록 소스 → PLL → 선택(MUX) → 분주·게이팅 → CPU·주변장치. 저속·절전용 클록은 따로 시간을 센다 (본문 04, 07, 17절)",
            "ESP32 쪽 숫자는 본문 18절의 고전적인 ESP32 예시다. 다른 ESP32 제품은 경로와 값이 다르다",
            "Raspberry Pi 쪽은 개념도다. 실제 클록 값은 Lab 1 pi_clock_probe.py와 vcgencmd measure_clock으로 그 보드에서 읽는다",
            "어느 쪽이든 'CPU 클록 = 주변장치 클록'이 아니다 (본문 18절 오해 1)"]


def draw_pll_lock(figure: Figure) -> list[str]:
    ratio_axes, error_axes = figure.subplots(1, 2)
    facts = []
    for gain, color in ((0.1, "tab:green"), (0.3, "tab:blue"), (1.5, "tab:red")):
        trace = simulate_pll(-0.10, gain, PLL_TRACE_CYCLES)
        cycles = np.arange(1, PLL_TRACE_CYCLES + 1)
        label = f"gain {gain:g}: lock at {trace.lock_cycle} cycles" if trace.lock_cycle is not None else f"gain {gain:g}: no lock"
        ratio_axes.plot(cycles, LECTURE_REFERENCE_HERTZ * EXAMPLE_PLL_MULTIPLIER * trace.output_ratio / MEGA, color=color,
                        label=label)
        error_axes.plot(cycles, trace.phase_error_cycles, color=color, label=f"gain {gain:g}")
        if trace.lock_cycle is not None:
            ratio_axes.axvline(trace.lock_cycle, color=color, linestyle=":", linewidth=1)
        facts.append(f"이득 {gain:g}: " + (f"기준 {trace.lock_cycle}주기 뒤 잠김, 가장 멀었던 정도 "
                                           f"{float(np.max(np.abs(trace.output_ratio - 1))) * 100:.1f}%"
                                           if trace.lock_cycle is not None else "잠기지 않음"))
    target = LECTURE_REFERENCE_HERTZ * EXAMPLE_PLL_MULTIPLIER / MEGA
    ratio_axes.axhspan(target * 0.999, target * 1.001, color="gray", alpha=0.3, label="±0.1 % lock band")
    ratio_axes.set_xlim(0, 80)
    ratio_axes.set_xlabel("Reference cycles")
    ratio_axes.set_ylabel("PLL output (MHz)")
    ratio_axes.set_title("40 MHz × 12 target 480 MHz, starting 10 % slow", fontsize=10)
    ratio_axes.legend(fontsize=8)
    ratio_axes.grid(alpha=0.3)
    error_axes.axhline(0, color="black", linewidth=0.8)
    error_axes.set_xlim(0, 80)
    error_axes.set_xlabel("Reference cycles")
    error_axes.set_ylabel("Phase error (reference cycles)")
    error_axes.set_title("Compare: reference phase - divided feedback phase", fontsize=10)
    error_axes.legend(fontsize=8)
    error_axes.grid(alpha=0.3)
    return facts + ["위상 차이를 보고 발진 주파수를 고치고, 출력을 나눠 다시 비교한다 → 차이가 0으로 가면 잠김 (본문 05절)",
                    "장난감 모델이다. 실제 PLL의 잠금 시간과 안정 조건은 칩 문서를 따른다"]


def draw_cycles_are_not_instructions(figure: Figure) -> list[str]:
    axes = figure.subplots()
    operations = (("add (assumed 1 cycle)", 1, "tab:green"), ("load, cache hit (assumed 1)", 1, "tab:blue"))
    facts = []
    for row, cpu_hertz in enumerate((240e6, 80e6)):
        cycle = period_seconds(cpu_hertz)
        start = 0.0
        y_position = 1 - row
        for label, cycles, color in operations:
            axes.barh(y_position, cycles * cycle * 1e9, left=start, color=color, edgecolor="black", height=0.5,
                      label=label if row == 0 else None)
            start += cycles * cycle * 1e9
        axes.barh(y_position, ASSUMED_MEMORY_WAIT_SECONDS * 1e9, left=start, color="tab:gray", edgecolor="black", height=0.5,
                  label="cache miss: wait for memory (assumed 166.7 ns)" if row == 0 else None)
        total = start + ASSUMED_MEMORY_WAIT_SECONDS * 1e9
        axes.text(total + 3, y_position, f"{total:.1f} ns  ({frequency_text(cpu_hertz)}, cycle {time_text(cycle)})",
                  va="center", fontsize=9)
        facts.append(f"{frequency_text(cpu_hertz)}: 명령 3개(덧셈, 캐시 적중 읽기, 캐시 미스 읽기) = {total:.1f} ns")
    axes.set_yticks([1, 0], ["240 MHz", "80 MHz"])
    axes.set_xlim(0, 330)
    axes.set_xlabel("Time (ns)")
    axes.set_title("3 instructions are not 3 × 4.17 ns: memory waits do not get faster with the CPU clock")
    axes.legend(fontsize=8, loc="lower right")
    axes.grid(alpha=0.3, axis="x")
    naive = 3 * period_seconds(240e6) * 1e9
    return facts + [f"'클록 1개 = 명령 1개'로 보면 240MHz에서 {naive:.1f} ns이지만, 메모리 대기가 끼면 몇 배가 된다",
                    "클록을 3배 올려도 이 예에서는 약 1.1배만 빨라진다. 사이클 수와 대기 시간은 설명용 가정이다 (본문 08절)"]


FIGURES: dict[str, FigureEntry] = {
    "period-and-frequency": FigureEntry("02", "40MHz와 240MHz의 한 주기는 얼마인가?", draw_period_and_frequency, (11, 4),
                                        "ideal square waves"),
    "rc-vs-crystal": FigureEntry("03, 14", "발진기 오차 1%와 20ppm은 1ms와 하루에서 얼마나 다른가?", draw_rc_versus_crystal,
                                 (12, 4.5), "assumed error curves, not datasheet values"),
    "clock-tree": FigureEntry("04, 07, 17, 18", "클록은 어디서 와서 어디로 나뉘는가? (ESP32와 Raspberry Pi)", draw_clock_tree,
                              (15, 5.5), "concept diagrams, check the official clock tree of your chip"),
    "pll-lock": FigureEntry("05", "PLL은 어떻게 목표 주파수에 잠기는가?", draw_pll_lock, (12, 4.5), "toy PLL model, not a real chip"),
    "cycles-are-not-instructions": FigureEntry("08", "240MHz면 명령 하나가 4.17ns인가?", draw_cycles_are_not_instructions,
                                               (12, 3.6), "assumed cycle counts and memory wait"),
}


# --- explore: PLL 잠금 ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    reference = values["reference-megahertz"] * MEGA
    multiplier = whole_from_float("multiplier", values["multiplier"])
    gain = values["loop-gain"]
    trace = simulate_pll(values["offset-percent"] / 100, gain, PLL_TRACE_CYCLES)
    target = pll_output_hertz(reference, multiplier)
    elapsed_microseconds = np.arange(1, PLL_TRACE_CYCLES + 1) / reference * 1e6
    output_axes, error_axes = plot_axes
    output_axes.plot(elapsed_microseconds, target * trace.output_ratio / MEGA, color="tab:blue", linewidth=1.5)
    output_axes.axhline(target / MEGA, color="black", linestyle="--", linewidth=1, label=f"target {frequency_text(target)}")
    output_axes.axhspan(target * 0.999 / MEGA, target * 1.001 / MEGA, color="gray", alpha=0.3, label="±0.1 %")
    if trace.lock_cycle is not None:
        output_axes.axvline(trace.lock_cycle / reference * 1e6, color="tab:green",
                            linestyle=":", label="locked")
    output_axes.set_ylabel("PLL output (MHz)")
    output_axes.legend(fontsize=7, loc="lower right")
    output_axes.grid(alpha=0.3)
    error_axes.plot(elapsed_microseconds, trace.phase_error_cycles, color="tab:red", linewidth=1.2)
    error_axes.axhline(0, color="black", linewidth=0.8)
    error_axes.set_xlabel("Time (µs)")
    error_axes.set_ylabel("Phase error (ref cycles)")
    error_axes.grid(alpha=0.3)
    lock_lines = (["Locked after", f"  {trace.lock_cycle} ref cycles", f"  = {time_text(trace.lock_cycle / reference)}"]
                  if trace.lock_cycle is not None else ["NOT locked in", f"  {PLL_TRACE_CYCLES} cycles:", "  gain too high?"])
    return [f"Reference  {frequency_text(reference)}", f"x N        {multiplier}", f"Target     {frequency_text(target)}",
            f"  /2       {frequency_text(target / 2)}", f"  /3       {frequency_text(target / 3)}", "",
            f"Gain       {gain:g}", f"Max error  {float(np.max(np.abs(trace.output_ratio - 1))) * 100:.2f} %", "",
            *lock_lines, "", "Toy loop model.", "Real lock time:", "chip datasheet."]


EXPLORE_TITLE = "PLL explorer: compare phase, correct the oscillator, divide and compare again (toy model)"


# --- animate: 클록 트리의 펄스를 느리게 ---
def build_clock_tree_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    reference = values["reference-megahertz"] * MEGA
    multiplier = whole_from_float("multiplier", values["multiplier"])
    cpu_divider = whole_from_float("cpu-divider", values["cpu-divider"])
    peripheral_divider = whole_from_float("peripheral-divider", values["peripheral-divider"])
    pll = pll_output_hertz(reference, multiplier)
    rows = (("Reference (crystal)", reference, "tab:orange"), ("PLL output", pll, "tab:purple"),
            (f"CPU = PLL / {cpu_divider}", divided_hertz(pll, cpu_divider), "tab:red"),
            (f"Peripheral = PLL / {peripheral_divider}", divided_hertz(pll, peripheral_divider), "tab:blue"))
    window = ANIMATION_REFERENCE_PERIODS / reference
    elapsed = np.linspace(0, window, 3000)
    axes_list = figure.subplots(len(rows), 1, sharex=True, gridspec_kw={"bottom": 0.2, "top": 0.9, "hspace": 0.35})
    bright_lines = []
    cursors = []
    for axes, (label, hertz, color) in zip(axes_list, rows):
        wave = square_wave(elapsed, hertz)
        axes.plot(elapsed * 1e9, wave, color=color, alpha=0.18, linewidth=1)
        bright_lines.append((axes.plot([], [], color=color, linewidth=1.8)[0], wave))
        cursors.append(axes.axvline(0, color="black", linewidth=1))
        axes.set_ylim(-0.2, 1.3)
        axes.set_yticks([])
        axes.set_ylabel(f"{label}\n{frequency_text(hertz)}", rotation=0, ha="right", va="center", fontsize=8)
    axes_list[-1].set_xlabel("Time (ns) — shown millions of times slower than real")

    def update(frame: int) -> list[str]:
        now = window * frame / (ANIMATION_FRAMES - 1)
        shown = elapsed <= now
        for (line, wave), cursor in zip(bright_lines, cursors):
            line.set_data(elapsed[shown] * 1e9, wave[shown])
            cursor.set_xdata([now * 1e9, now * 1e9])
        counts = [rising_edges_until(now, hertz) for _, hertz, _ in rows]
        return [f"t = {time_text(now):>9}   rising edges so far: reference {counts[0]}, PLL {counts[1]}, "
                f"CPU {counts[2]}, peripheral {counts[3]}",
                f"PLL makes {multiplier} edges per reference edge; dividers keep 1 of every {cpu_divider} / {peripheral_divider}. "
                "Same source, different clocks."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "Clock tree in slow motion: one crystal, a PLL, two dividers (ideal locked clocks)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="클록·발진기·PLL: 계산, 그림, 슬라이더 창, 느린 애니메이션")
    commands = parser.add_subparsers(dest="command_name", required=True)
    period = commands.add_parser("period", help="주파수 → 한 주기 (본문 02절)")
    period.add_argument("--hertz", type=float, nargs="+", required=True)
    pll = commands.add_parser("pll", help="기준 × 배수 ÷ 분주 (본문 05절)")
    pll.add_argument("--reference-hertz", type=float, required=True)
    pll.add_argument("--multiplier", type=int, required=True)
    pll.add_argument("--dividers", type=int, nargs="*", default=[2, 3, 6])
    lock = commands.add_parser("lock", help="장난감 PLL의 잠금")
    lock.add_argument("--offset-percent", type=float, default=-10.0)
    lock.add_argument("--loop-gain", type=float, default=0.3)
    lock.add_argument("--reference-hertz", type=float, default=LECTURE_REFERENCE_HERTZ)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "클록 트리의 펄스를 느리게 본다 (--save면 GIF로 저장)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "period":
            print("\n".join(period_report(options.hertz)))
        elif options.command_name == "pll":
            print("\n".join(pll_report(options.reference_hertz, options.multiplier, options.dividers)))
        elif options.command_name == "lock":
            print("\n".join(lock_report(options.offset_percent, options.loop_gain, options.reference_hertz)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_clock_tree_scene))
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
