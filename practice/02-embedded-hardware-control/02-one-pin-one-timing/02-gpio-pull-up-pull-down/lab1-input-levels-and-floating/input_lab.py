"""Lab 1: 입력 핀은 전압을 읽는다 — 논리 레벨, 플로팅, 결합 잡음 (본문 01~04, 25절).

명령:
  level --volts V [V ...] [--vil V] [--vih V]
        전압 → LOW / HIGH / 보장되지 않음 (VIL·VIH는 설명용 가정값, 실제는 데이터시트)
  coupling [--resistances R [R ...]] [--coupling-picofarads C] [--node-picofarads C]
        떠 있는 핀과 R로 묶은 핀에 근처 교류 배선(220V, 60Hz)이 싣는 잡음의 크기
  explore [...] [--snapshot 파일.png]
        슬라이더로 풀 방향·저항·결합·문턱을 바꾸며 핀 전압과 읽은 값을 본다
  animate [--coupling-picofarads C] [--save 파일.gif]
        아무도 누르지 않은 버튼: 떠 있는 핀과 풀업 핀을 1ms마다 읽는 모습을 느리게 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

Raspberry Pi를 가정한 시뮬레이션이다. GPIO에 접근하지 않는다. 결합 정전용량·핀 정전용량·떠 있는 핀의 평균 전압·
'보장되지 않는 구간에서는 0과 1이 제멋대로'라는 읽기 모델은 설명용 가정이다.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle

HERE = Path(__file__).resolve().parent
CHAPTER = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(2, str(CHAPTER / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402
from gpio_model import (ASSUMED_COUPLING_CAPACITANCE_FARADS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS,  # noqa: E402
                        ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, ASSUMED_INTERNAL_PULL_OHMS, ASSUMED_NODE_CAPACITANCE_FARADS,
                        MAINS_HERTZ, SUPPLY_VOLTS, PinCondition, PullMode, count_changes, coupled_ripple_volts, farads_text,
                        level_text, logic_level, ohms_text, pin_voltage_trace, read_samples, require_positive, volts_text)

DEFAULT_OUTPUT = HERE / "figures"
PICO = 1e-12
MILLI = 1e-3
READ_HERTZ = 1000.0                 # 프로그램이 1ms마다 핀을 읽는다고 가정
TRACE_SECONDS = 0.05                # 60Hz 세 주기
READ_SEED = 20261218
EXAMPLE_VOLTS = (0.0, 0.5, 1.0, 1.65, 2.5, 3.3)
DEFAULT_RESISTANCES = (10e3, ASSUMED_INTERNAL_PULL_OHMS, 1e6, 10e6, 100e6, 1e9)
ANIMATION_FRAMES = 100
EXPLORE_CONTROLS = (
    ControlSpecification("pull", "Pull (0 none, 1 up, 2 down)", 0.0, 2.0, 0.0, 1.0),
    ControlSpecification("resistance-exponent", "Pull resistor log10(ohm)", 3.0, 9.0, math.log10(ASSUMED_INTERNAL_PULL_OHMS), 0.1),
    ControlSpecification("coupling-picofarads", "Coupling to mains (pF)", 0.0, 1.0, 0.1, 0.01),
    ControlSpecification("node-picofarads", "Pin capacitance (pF)", 2.0, 50.0, 10.0, 1.0),
    ControlSpecification("input-low-maximum", "VIL (V)", 0.3, 1.6, ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, 0.05),
    ControlSpecification("input-high-minimum", "VIH (V)", 1.7, 3.0, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, 0.05),
)
ANIMATION_CONTROLS = (
    ControlSpecification("coupling-picofarads", "Coupling to mains (pF)", 0.0, 1.0, 0.1, 0.01),
)


# --- 계산 ---
def level_report(volts_list: Sequence[float], input_low_maximum: float, input_high_minimum: float) -> list[str]:
    lines = [f"VIL {volts_text(input_low_maximum)}, VIH {volts_text(input_high_minimum)} (설명용 가정값, 실제는 칩 데이터시트)"]
    for volts in volts_list:
        lines.append(f"{volts_text(volts):>7}: {level_text(logic_level(volts, input_low_maximum, input_high_minimum))}")
    return lines + ["'1.65V보다 높으면 HIGH'처럼 외우지 않는다. 사이 구간은 어느 쪽으로도 보장되지 않는다 (본문 03절)"]


def coupling_report(resistances: Sequence[float], coupling_farads: float, node_farads: float) -> list[str]:
    floating = coupled_ripple_volts(None, coupling_farads, node_farads)
    lines = [f"근처 220V·60Hz 배선과 핀 사이 결합 {farads_text(coupling_farads)}, 핀 정전용량 {farads_text(node_farads)} (가정)",
             f"떠 있는 핀(연결 없음): 잡음 최댓값 {volts_text(floating)} → "
             f"{'레일에서 레일까지 흔들려 0과 1이 번갈아 읽힌다' if floating > SUPPLY_VOLTS / 2 else '평균 전압조차 정해져 있지 않다'}"]
    margin = SUPPLY_VOLTS - ASSUMED_INPUT_HIGH_MINIMUM_VOLTS
    for resistance in resistances:
        ripple = coupled_ripple_volts(resistance, coupling_farads, node_farads)
        verdict = "여유 안" if ripple < margin else "여유를 넘는다 → 잘못 읽힐 수 있다"
        lines.append(f"{ohms_text(resistance):>8} 풀업: 잡음 최댓값 {volts_text(ripple):>9} (HIGH 여유 {volts_text(margin)}의 "
                     f"{ripple / margin * 100:.3g}%, {verdict})")
    return lines + ["연결하지 않음은 0V에 연결됨과 다르다. 저항으로 레일에 묶으면 잡음 전류가 저항으로 빠져 전압이 거의 움직이지 않는다 (본문 04절)"]


def simulated_reads(condition: PinCondition, input_low_maximum: float, input_high_minimum: float,
                    seed: int = READ_SEED) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(읽은 시각, 그때 전압, 읽은 비트, 보장되지 않는 구간 여부)."""
    times = np.arange(0, TRACE_SECONDS, 1 / READ_HERTZ)
    volts = pin_voltage_trace(times, condition)
    bits, undefined = read_samples(volts, input_low_maximum, input_high_minimum, np.random.default_rng(seed))
    return times, volts, bits, undefined


def false_presses(bits: np.ndarray) -> int:
    """Active-Low 버튼 코드가 '눌림'으로 볼 1 → 0 변화의 수 (아무도 누르지 않았다)."""
    values = np.asarray(bits)
    return int(np.count_nonzero((values[:-1] == 1) & (values[1:] == 0))) if values.size > 1 else 0


# --- 그림 ---
def draw_input_vs_output(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2)
    for axes in (left, right):
        axes.set_xlim(0, 10)
        axes.set_ylim(0, 6)
        axes.set_axis_off()
    left.set_title("Input: a buffer that only watches the voltage", fontsize=10)
    left.plot([0.5, 3.5], [3, 3], color="black")
    left.text(0.4, 3.3, "pin", fontsize=9)
    left.add_patch(Polygon([[3.5, 2.2], [3.5, 3.8], [5.3, 3]], closed=True, fill=False, linewidth=1.5))
    left.plot([5.3, 8.0], [3, 3], color="black")
    left.text(8.1, 3, "bit 0/1\nto software", va="center", fontsize=9)
    left.text(2.0, 4.6, "high input impedance:\nonly a tiny leakage current flows", ha="center", fontsize=8, color="tab:blue")
    left.text(4.4, 1.4, "threshold VIL / VIH\n(optional weak pull resistor)", ha="center", fontsize=8)
    right.set_title("Output (push-pull): a driver that makes the voltage", fontsize=10)
    for y_position, label, closed in ((4.6, "to 3.3 V", True), (1.4, "to GND", False)):
        right.add_patch(Rectangle((4.0, y_position - 0.5), 1.6, 1.0, facecolor="tab:green" if closed else "white",
                                  edgecolor="black", alpha=0.6))
        right.text(4.8, y_position, "ON" if closed else "OFF", ha="center", va="center", fontsize=9)
        right.text(6.0, y_position, label, va="center", fontsize=9)
    right.plot([4.8, 4.8], [2.0, 4.0], color="black")
    right.plot([1.0, 4.8], [3, 3], color="black")
    right.text(0.6, 3.3, "bit 1\nfrom software", fontsize=9)
    right.plot([4.8, 8.5], [3, 3], color="tab:red", linewidth=2)
    right.text(8.6, 3, "pin\nHIGH", va="center", fontsize=9, color="tab:red")
    right.text(4.8, 0.2, "drives current into a load, within its rated limit", ha="center", fontsize=8, color="tab:red")
    return ["입력: 전압을 '보기만' 하는 회로. 높은 입력 임피던스라 전류가 거의 흐르지 않는다 (본문 02절)",
            "출력(Push-Pull): 위·아래 구동 소자 중 하나를 켜서 전압을 '만드는' 회로. 부하에 전류를 줄 수 있지만 정격 한계가 있다",
            "입력의 주의점은 플로팅·과전압·잡음, 출력의 주의점은 과전류·출력 충돌·부하 정격이다 (본문 02절 표)"]


def draw_logic_levels(figure: Figure) -> list[str]:
    axes = figure.subplots()
    low, high = ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS
    axes.axhspan(0, low, color="tab:blue", alpha=0.15)
    axes.axhspan(low, high, color="tab:gray", alpha=0.25)
    axes.axhspan(high, SUPPLY_VOLTS, color="tab:red", alpha=0.15)
    axes.text(0.2, low / 2, f"LOW: 0 … VIL = {low} V", va="center", fontsize=9)
    axes.text(0.2, (low + high) / 2, "not guaranteed", va="center", fontsize=9)
    axes.text(0.2, (high + SUPPLY_VOLTS) / 2, f"HIGH: VIH = {high} V … 3.3 V", va="center", fontsize=9)
    colors = {0: "tab:blue", 1: "tab:red", None: "black"}
    for index, volts in enumerate(EXAMPLE_VOLTS):
        level = logic_level(volts)
        axes.plot(2.0 + index, volts, "o", color=colors[level], markersize=9)
        axes.text(2.0 + index, volts + 0.12, f"{volts} V → {'?' if level is None else level}", ha="center", fontsize=8)
    axes.set_xlim(0, 8)
    axes.set_ylim(-0.1, 3.6)
    axes.set_xticks([])
    axes.set_ylabel("Input voltage (V)")
    axes.set_title("A digital input sees a voltage; only the outer bands have a guaranteed meaning")
    return level_report(EXAMPLE_VOLTS, low, high)


def draw_floating_vs_pulled(figure: Figure) -> list[str]:
    rows = figure.subplots(3, 1, sharex=True)
    conditions = (("floating (nothing connected)", PinCondition(PullMode.NONE)),
                  (f"internal pull-up {ohms_text(ASSUMED_INTERNAL_PULL_OHMS)} (assumed)", PinCondition(PullMode.UP)),
                  ("external pull-down 10 kΩ", PinCondition(PullMode.DOWN, resistance_ohms=10e3)))
    elapsed = np.linspace(0, TRACE_SECONDS, 2000)
    facts = []
    for axes, (label, condition) in zip(rows, conditions):
        axes.axhspan(ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="tab:gray", alpha=0.2)
        axes.plot(elapsed / MILLI, pin_voltage_trace(elapsed, condition), color="tab:purple", linewidth=1.2)
        times, volts, bits, undefined = simulated_reads(condition, ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS)
        axes.plot(times / MILLI, bits * SUPPLY_VOLTS, ".", color="black", markersize=3)
        axes.set_ylim(-0.3, 3.6)
        axes.set_ylabel("V")
        axes.set_title(label, fontsize=9, loc="left")
        axes.grid(alpha=0.3)
        facts.append(f"{label}: 50번 읽어 0이 {int(np.count_nonzero(bits == 0))}번, 1이 {int(np.count_nonzero(bits == 1))}번, "
                     f"값이 바뀐 횟수 {count_changes(bits)}, Active-Low 코드가 '눌림'으로 볼 변화 {false_presses(bits)}번")
    rows[-1].set_xlabel("Time (ms) — dots: value read every 1 ms (shown at 0 V or 3.3 V)")
    return facts + ["버튼은 한 번도 누르지 않았다. 떠 있는 핀은 근처 교류 배선(가정 0.1pF 결합)을 따라 흔들린다 (본문 04절)"]


def draw_ripple_vs_resistance(figure: Figure) -> list[str]:
    axes = figure.subplots()
    resistances = np.logspace(3, 10, 300)
    ripples = [coupled_ripple_volts(float(value)) for value in resistances]
    floating = coupled_ripple_volts(None)
    axes.loglog(resistances, ripples, color="tab:purple", label="pin tied to a rail through R")
    axes.axhline(floating, color="tab:red", linestyle="--", label=f"floating: {floating:.2f} V")
    margin = SUPPLY_VOLTS - ASSUMED_INPUT_HIGH_MINIMUM_VOLTS
    axes.axhline(margin, color="tab:gray", linestyle=":", label=f"HIGH margin 3.3 - VIH = {margin:.1f} V")
    for resistance in (10e3, ASSUMED_INTERNAL_PULL_OHMS, 1e6):
        axes.plot(resistance, coupled_ripple_volts(resistance), "o", color="tab:blue")
        axes.annotate(ohms_text(resistance), (resistance, coupled_ripple_volts(resistance)), textcoords="offset points",
                      xytext=(4, 6), fontsize=8)
    axes.set_xlabel("Pull resistor (Ω)")
    axes.set_ylabel("Mains ripple on the pin, peak (V)")
    axes.set_title("Coupled 60 Hz noise vs how firmly the pin is tied (assumed 0.1 pF coupling, 10 pF pin)")
    axes.legend(fontsize=8, loc="lower right")
    axes.grid(alpha=0.3, which="both")
    crossing = next(float(value) for value, ripple in zip(resistances, ripples) if ripple >= margin)
    return [*coupling_report((10e3, ASSUMED_INTERNAL_PULL_OHMS, 1e6), ASSUMED_COUPLING_CAPACITANCE_FARADS,
                             ASSUMED_NODE_CAPACITANCE_FARADS)[1:5],
            f"이 가정에서는 풀 저항이 약 {ohms_text(crossing)}를 넘으면 잡음이 HIGH 여유를 넘는다. 너무 큰 저항은 '거의 떠 있는' 핀이다 (본문 08절)"]


FIGURES: dict[str, FigureEntry] = {
    "input-vs-output": FigureEntry("01, 02", "같은 핀인데 입력과 출력은 무엇이 다른가?", draw_input_vs_output, (12, 3.8),
                                   "simplified concept drawing"),
    "logic-levels": FigureEntry("03", "몇 V부터 HIGH인가?", draw_logic_levels, (11, 4.2), "assumed VIL 0.8 V, VIH 2.0 V"),
    "floating-vs-pulled": FigureEntry("04, 05, 06", "아무것도 연결하지 않으면 0인가?", draw_floating_vs_pulled, (12, 6.5),
                                      "toy coupling model, assumed values"),
    "ripple-vs-resistance": FigureEntry("04, 08", "저항으로 묶으면 왜 조용해지는가?", draw_ripple_vs_resistance, (11, 4.6),
                                        "toy coupling model, assumed values"),
}


# --- explore ---
def explorer_condition(values: Mapping[str, float]) -> PinCondition:
    return PinCondition(PullMode.from_slider(values["pull"]), resistance_ohms=10 ** values["resistance-exponent"],
                        coupling_farads=values["coupling-picofarads"] * PICO, node_farads=values["node-picofarads"] * PICO)


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    condition = explorer_condition(values)
    low, high = values["input-low-maximum"], values["input-high-minimum"]
    voltage_axes, read_axes = plot_axes
    elapsed = np.linspace(0, TRACE_SECONDS, 2000)
    voltage_axes.axhspan(low, high, color="tab:gray", alpha=0.25)
    voltage_axes.plot(elapsed / MILLI, pin_voltage_trace(elapsed, condition), color="tab:purple")
    voltage_axes.set_ylim(-0.2, 3.5)
    voltage_axes.set_ylabel("Pin (V)")
    voltage_axes.grid(alpha=0.3)
    times, _, bits, undefined = simulated_reads(condition, low, high)
    read_axes.step(times / MILLI, bits, where="post", color="black", linewidth=1)
    read_axes.plot(times[undefined] / MILLI, bits[undefined], "x", color="tab:orange", label="read inside the gray band")
    read_axes.set_ylim(-0.3, 1.3)
    read_axes.set_yticks([0, 1])
    read_axes.set_ylabel("Value read")
    read_axes.set_xlabel("Time (ms), read every 1 ms")
    read_axes.grid(alpha=0.3)
    if np.any(undefined):
        read_axes.legend(fontsize=8, loc="upper right")
    resistance = None if condition.pull is PullMode.NONE else condition.resistance_ohms
    ripple = coupled_ripple_volts(resistance, condition.coupling_farads, condition.node_farads)
    return [f"Pull       {condition.pull.value}",
            f"Resistor   {'-' if resistance is None else ohms_text(resistance)}",
            f"Coupling   {farads_text(condition.coupling_farads)}",
            f"Ripple     {volts_text(ripple)} peak", "",
            f"Reads      {len(bits)}", f"  zeros    {int(np.count_nonzero(bits == 0))}",
            f"  ones     {int(np.count_nonzero(bits == 1))}", f"  in band  {int(np.count_nonzero(undefined))}",
            f"Changes    {count_changes(bits)}", f"'Presses'  {false_presses(bits)}", "",
            "Nobody touched", "the button."]


EXPLORE_TITLE = "Input pin explorer: floating vs pulled, coupled 60 Hz noise, VIL/VIH (toy model, Raspberry Pi assumed)"


# --- animate ---
def build_floating_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    coupling = values["coupling-picofarads"] * PICO
    conditions = (("floating", PinCondition(PullMode.NONE, coupling_farads=coupling)),
                  ("internal pull-up (assumed 50 kΩ)", PinCondition(PullMode.UP, coupling_farads=coupling)))
    elapsed = np.linspace(0, TRACE_SECONDS, 1500)
    grid = figure.add_gridspec(2, 1, bottom=0.2, top=0.9, hspace=0.4)
    panels = []
    for row, (label, condition) in enumerate(conditions):
        axes = figure.add_subplot(grid[row, 0])
        volts = pin_voltage_trace(elapsed, condition)
        times, _, bits, _ = simulated_reads(condition, ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS)
        axes.axhspan(ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="tab:gray", alpha=0.2)
        axes.plot(elapsed / MILLI, volts, color="tab:purple", alpha=0.15)
        trace = axes.plot([], [], color="tab:purple", linewidth=1.5)[0]
        dots = axes.plot([], [], "o", color="black", markersize=4)[0]
        cursor = axes.axvline(0, color="black", linewidth=1)
        axes.set_xlim(0, TRACE_SECONDS / MILLI)
        axes.set_ylim(-0.3, 3.6)
        axes.set_ylabel("Pin (V)")
        axes.set_title(f"{label}: button never pressed; dots = value read (0 V or 3.3 V)", fontsize=9, loc="left")
        axes.grid(alpha=0.3)
        panels.append((label, volts, times, bits, trace, dots, cursor))
    panels[-1][-1].axes.set_xlabel("Time (ms) — slowed down for the eye")

    def update(frame: int) -> list[str]:
        now = TRACE_SECONDS * frame / (ANIMATION_FRAMES - 1)
        lines = [f"t = {now / MILLI:5.1f} ms   60 Hz mains nearby, coupling {farads_text(coupling)} (assumed)"]
        for label, volts, times, bits, trace, dots, cursor in panels:
            shown = elapsed <= now
            trace.set_data(elapsed[shown] / MILLI, volts[shown])
            read = times <= now
            dots.set_data(times[read] / MILLI, bits[read] * SUPPLY_VOLTS)
            cursor.set_xdata([now / MILLI, now / MILLI])
            lines.append(f"{label:<34} reads {int(np.count_nonzero(read)):>3}   changes {count_changes(bits[read]):>3}   "
                         f"false 'presses' {false_presses(bits[read]):>3}")
        return lines

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "Nobody presses the button: a floating input vs a pulled-up input (toy model)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="입력 핀: 논리 레벨, 플로팅, 결합 잡음 (Raspberry Pi 가정 시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    level = commands.add_parser("level", help="전압 → LOW / HIGH / 보장되지 않음")
    level.add_argument("--volts", type=float, nargs="+", required=True)
    level.add_argument("--vil", type=float, default=ASSUMED_INPUT_LOW_MAXIMUM_VOLTS)
    level.add_argument("--vih", type=float, default=ASSUMED_INPUT_HIGH_MINIMUM_VOLTS)
    coupling = commands.add_parser("coupling", help="떠 있는 핀과 풀 저항으로 묶은 핀의 60Hz 결합 잡음")
    coupling.add_argument("--resistances", type=float, nargs="+", default=list(DEFAULT_RESISTANCES))
    coupling.add_argument("--coupling-picofarads", type=float, default=ASSUMED_COUPLING_CAPACITANCE_FARADS / PICO)
    coupling.add_argument("--node-picofarads", type=float, default=ASSUMED_NODE_CAPACITANCE_FARADS / PICO)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "떠 있는 핀과 풀업 핀을 읽는 모습을 느리게 본다 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "level":
            print("\n".join(level_report(options.volts, options.vil, options.vih)))
        elif options.command_name == "coupling":
            require_positive(node_picofarads=options.node_picofarads)
            print("\n".join(coupling_report(options.resistances, options.coupling_picofarads * PICO, options.node_picofarads * PICO)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_floating_scene))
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
