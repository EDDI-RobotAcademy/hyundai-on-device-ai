"""Lab 1: 입력이 갑자기 바뀌면 RC 출력은 얼마나 늦게 따라가는가 (본문 03~08, 12절).

명령:
  calc --ohms R --microfarads C [--supply-volts V]   τ, 1·2·3·5τ의 출력, 95%·99% 도달 시간
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

이상적인 저항·커패시터·전원, 출력 부하 없음으로 계산한 이론값이다. 측정값이 아니다.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Sequence

import numpy as np
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from rc_model import (LECTURE_CAPACITANCE_FARADS, LECTURE_RESISTANCE_OHMS, LECTURE_SUPPLY_VOLTS,  # noqa: E402
                      MICRO_PER_BASE, MILLI_PER_BASE, cutoff_hertz, highpass_step, require_positive, step_toward, time_constant_seconds)

DEFAULT_OUTPUT = HERE / "figures"
TABLE_MULTIPLES = (1, 2, 3, 5)
COMPARISON_RESISTANCES_OHMS = (1000.0, 3300.0, 10000.0)     # 본문 08절 표 (모두 10µF)
PROTECTION_DEADLINE_SECONDS = 0.020                          # 본문 08절의 "20ms 안에" 예
SQUARE_PERIOD_SECONDS = 0.2


def calc_report(resistance_ohms: float, capacitance_farads: float, supply_volts: float = LECTURE_SUPPLY_VOLTS) -> list[str]:
    require_positive(supply_volts=supply_volts)
    tau = time_constant_seconds(resistance_ohms, capacitance_farads)
    lines = [f"τ = R × C = {number_text(resistance_ohms)} Ω × {number_text(capacitance_farads * MICRO_PER_BASE)} µF"
             f" = {number_text(tau)} s = {number_text(tau * MILLI_PER_BASE)} ms",
             f"입력 0 → {number_text(supply_volts)} V로 바뀐 뒤 출력 (처음 0V):"]
    for multiple in TABLE_MULTIPLES:
        output = float(step_toward(supply_volts, 0.0, tau, multiple * tau))
        lines.append(f"  {multiple}τ = {number_text(multiple * tau * MILLI_PER_BASE)} ms → {output:.2f} V ({output / supply_volts:.1%})")
    for fraction in (0.95, 0.99):
        lines.append(f"{fraction:.0%} 도달 = -τ × ln({1 - fraction:.2f}) = {number_text(-tau * math.log(1 - fraction) * MILLI_PER_BASE)} ms")
    lines.append(f"(Lab 2 미리 보기) 차단 주파수 fc = 1 / (2πRC) = {number_text(cutoff_hertz(resistance_ohms, capacitance_farads))} Hz")
    return lines


# --- 그림 ---
LECTURE_TAU = LECTURE_RESISTANCE_OHMS * LECTURE_CAPACITANCE_FARADS


def draw_step_response(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(-0.2 * LECTURE_TAU, 6 * LECTURE_TAU, 600)
    output = np.where(elapsed < 0, 0.0, step_toward(LECTURE_SUPPLY_VOLTS, 0.0, LECTURE_TAU, np.maximum(elapsed, 0)))
    axes.plot(elapsed * MILLI_PER_BASE, np.where(elapsed < 0, 0.0, LECTURE_SUPPLY_VOLTS), linestyle="--", color="gray", label="input")
    axes.plot(elapsed * MILLI_PER_BASE, output, linewidth=2.5, label="output (capacitor)")
    facts = []
    for multiple in TABLE_MULTIPLES:
        value = float(step_toward(LECTURE_SUPPLY_VOLTS, 0.0, LECTURE_TAU, multiple * LECTURE_TAU))
        milliseconds = multiple * LECTURE_TAU * MILLI_PER_BASE
        axes.plot([milliseconds], [value], marker="o", color="black")
        axes.annotate(f"{multiple}τ = {number_text(milliseconds)} ms\n{value:.2f} V ({value / LECTURE_SUPPLY_VOLTS:.1%})",
                      (milliseconds, value), textcoords="offset points", xytext=(6, -30), fontsize=8)
        facts.append(f"{multiple}τ ({number_text(milliseconds)}ms): {value:.2f}V ({value / LECTURE_SUPPLY_VOLTS:.1%})")
    axes.set_xlabel("Time after the input jumped (ms)")
    axes.set_ylabel("Voltage (V)")
    axes.set_ylim(-0.1, 3.7)
    axes.set_title("3.3 kΩ × 10 µF: τ = 33 ms is a time scale, not the finish time")
    axes.grid(alpha=0.3)
    axes.legend(loc="center right")
    return facts + ["33ms 뒤에 끝나는 것이 아니라 63.2%에 도달한다. 5τ에도 99.3%다 (본문 06, 07절)"]


def draw_why_not_instant(figure: Figure) -> list[str]:
    voltage_axes, current_axes, charge_axes = figure.subplots(1, 3)
    elapsed = np.linspace(0, 5 * LECTURE_TAU, 400)
    output = step_toward(LECTURE_SUPPLY_VOLTS, 0.0, LECTURE_TAU, elapsed)
    current = (LECTURE_SUPPLY_VOLTS - output) / LECTURE_RESISTANCE_OHMS
    charge = LECTURE_CAPACITANCE_FARADS * output
    milliseconds = elapsed * MILLI_PER_BASE
    voltage_axes.plot(milliseconds, output, color="tab:orange")
    voltage_axes.set_ylabel("Capacitor voltage (V)")
    voltage_axes.set_title("V = Q / C")
    current_axes.plot(milliseconds, current * MILLI_PER_BASE, color="tab:blue")
    current_axes.set_ylabel("Current through R (mA)")
    current_axes.set_title("I = (Vin - Vout) / R shrinks")
    charge_axes.plot(milliseconds, charge * MICRO_PER_BASE, color="tab:green")
    charge_axes.set_ylabel("Stored charge (µC)")
    charge_axes.set_title("Q = C × V fills slower and slower")
    for axes in (voltage_axes, current_axes, charge_axes):
        axes.set_xlabel("Time (ms)")
        axes.grid(alpha=0.3)
    start_current = LECTURE_SUPPLY_VOLTS / LECTURE_RESISTANCE_OHMS
    return [f"처음 전류 = 3.3V ÷ 3300Ω = {number_text(start_current * MILLI_PER_BASE)} mA (커패시터가 0V라 R에 3.3V가 다 걸린다)",
            f"1τ 뒤 전류 {number_text(start_current * math.exp(-1) * MILLI_PER_BASE)} mA (36.8%),"
            f" 최종 전하 = 10µF × 3.3V = {number_text(LECTURE_CAPACITANCE_FARADS * LECTURE_SUPPLY_VOLTS * MICRO_PER_BASE)} µC",
            "출력이 오를수록 R 양단 전압이 줄어 전류가 줄고, 그래서 충전이 점점 느려진다 (본문 05절)"]


def draw_rc_comparison(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 0.45, 600)
    facts = []
    for resistance in COMPARISON_RESISTANCES_OHMS:
        tau = resistance * LECTURE_CAPACITANCE_FARADS
        line = axes.plot(elapsed * MILLI_PER_BASE, step_toward(LECTURE_SUPPLY_VOLTS, 0.0, tau, elapsed), linewidth=2.5,
                         label=f"{number_text(resistance / 1000)} kΩ × 10 µF (τ = {number_text(tau * MILLI_PER_BASE)} ms)")[0]
        settle = -tau * math.log(0.05)
        axes.plot([settle * MILLI_PER_BASE], [0.95 * LECTURE_SUPPLY_VOLTS], marker="o", color=line.get_color())
        at_deadline = float(step_toward(LECTURE_SUPPLY_VOLTS, 0.0, tau, PROTECTION_DEADLINE_SECONDS))
        facts.append(f"τ {number_text(tau * MILLI_PER_BASE)}ms: 95% 도달 {number_text(settle * MILLI_PER_BASE)}ms,"
                     f" 20ms 시점 {at_deadline:.2f}V ({at_deadline / LECTURE_SUPPLY_VOLTS:.0%})")
    axes.axvline(PROTECTION_DEADLINE_SECONDS * MILLI_PER_BASE, color="tab:red", linestyle="--", label="20 ms deadline (example)")
    axes.axhline(0.95 * LECTURE_SUPPLY_VOLTS, color="gray", linestyle=":")
    axes.set_xlabel("Time (ms)")
    axes.set_ylabel("Output (V)")
    axes.set_title("Bigger R or C: slower output (dots: 95%)")
    axes.grid(alpha=0.3)
    axes.legend(loc="lower right")
    return facts + ["20ms 안에 위험을 알아야 한다면 τ 100ms 필터는 그때 18%밖에 오르지 않는다 (본문 08절)"]


SQUARE_TIME_CONSTANTS_SECONDS = (0.010, 0.033, 0.100)


def draw_charge_discharge(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 3 * SQUARE_PERIOD_SECONDS, 3000)
    half = SQUARE_PERIOD_SECONDS / 2
    square = np.where((elapsed % SQUARE_PERIOD_SECONDS) < half, LECTURE_SUPPLY_VOLTS, 0.0)
    axes.plot(elapsed * MILLI_PER_BASE, square, color="gray", linestyle="--", label="input (100 ms on / 100 ms off)")
    facts = []
    for tau in SQUARE_TIME_CONSTANTS_SECONDS:
        output = np.empty_like(elapsed)
        level, start = 0.0, 0.0
        for index, moment in enumerate(elapsed):   # 구간마다 바로 앞 구간 끝 전압에서 새 목표로 다가간다
            segment = int(moment // half)
            if segment * half != start:
                level = float(step_toward(square[index - 1], level, tau, segment * half - start))
                start = segment * half
            output[index] = step_toward(square[index], level, tau, moment - start)
        axes.plot(elapsed * MILLI_PER_BASE, output, linewidth=2, label=f"τ = {number_text(tau * MILLI_PER_BASE)} ms")
        last_period = elapsed >= 2 * SQUARE_PERIOD_SECONDS
        facts.append(f"τ {number_text(tau * MILLI_PER_BASE)}ms: 세 번째 주기 출력 {output[last_period].min():.2f} ~ {output[last_period].max():.2f}V")
    axes.set_xlabel("Time (ms)")
    axes.set_ylabel("Voltage (V)")
    axes.set_ylim(-0.1, 4.2)
    axes.set_title("Charge while the input is high, discharge while it is low")
    axes.grid(alpha=0.3)
    axes.legend(loc="upper right", fontsize=8, ncol=2)
    return facts + ["τ가 반 주기(100ms)보다 훨씬 작으면 출력이 입력을 거의 따라가고, 비슷하거나 크면 끝까지 오르내리지 못한다"]


def draw_highpass_step(figure: Figure) -> list[str]:
    low_axes, high_axes = figure.subplots(1, 2, sharey=True)
    elapsed = np.linspace(-0.02, 0.4, 2000)
    switch_off = 0.2
    input_volts = np.where((elapsed >= 0) & (elapsed < switch_off), LECTURE_SUPPLY_VOLTS, 0.0)
    rising = step_toward(LECTURE_SUPPLY_VOLTS, 0.0, LECTURE_TAU, np.clip(elapsed, 0, None))
    peak = float(step_toward(LECTURE_SUPPLY_VOLTS, 0.0, LECTURE_TAU, switch_off))
    falling = step_toward(0.0, peak, LECTURE_TAU, np.clip(elapsed - switch_off, 0, None))
    lowpass = np.where(elapsed < 0, 0.0, np.where(elapsed < switch_off, rising, falling))
    highpass = input_volts - lowpass      # 같은 R·C에서 저항 양단 = 입력 - 커패시터 양단
    for axes, output, title, color in ((low_axes, lowpass, "Low-pass: read across C", "tab:orange"),
                                       (high_axes, highpass, "High-pass: read across R", "tab:purple")):
        axes.plot(elapsed * MILLI_PER_BASE, input_volts, color="gray", linestyle="--", label="input")
        axes.plot(elapsed * MILLI_PER_BASE, output, color=color, linewidth=2.5, label="output")
        axes.axhline(0, color="black", linewidth=0.8)
        axes.set_title(title)
        axes.set_xlabel("Time (ms)")
        axes.grid(alpha=0.3)
        axes.legend()
    low_axes.set_ylabel("Voltage (V)")
    after_one_tau = float(highpass_step(LECTURE_SUPPLY_VOLTS, LECTURE_TAU, LECTURE_TAU))
    return [f"고역통과: 켜진 순간 +3.3V로 뛰고 1τ 뒤 {after_one_tau:.2f}V, 200ms 뒤 거의 0V",
            f"꺼진 순간 고역통과 출력은 {float(highpass[np.argmin(np.abs(elapsed - switch_off - 1e-4))]):.2f}V로 음수가 된다 (변화의 방향을 전한다)",
            "같은 R·C에서 고역통과 출력 = 입력 - 저역통과 출력. 변화는 전하고 일정한 값은 지운다 (본문 12절)"]


FIGURES: dict[str, FigureEntry] = {
    "step-response": FigureEntry("06, 07", "τ = 33ms일 때 1·2·3·5τ에 출력은 몇 V인가?", draw_step_response, (9, 5)),
    "why-not-instant": FigureEntry("05", "출력은 왜 처음엔 빠르고 나중엔 느리게 오르는가?", draw_why_not_instant, (12, 4)),
    "rc-comparison": FigureEntry("08", "R을 키우면 출력은 얼마나 늦어지고, 20ms 마감에 맞는가?", draw_rc_comparison, (9, 5)),
    "charge-discharge": FigureEntry("05, 07", "켜졌다 꺼지는 입력을 τ가 다른 세 필터는 어떻게 따라가는가?", draw_charge_discharge, (10, 4.5)),
    "highpass-step": FigureEntry("12", "같은 R·C에서 출력을 저항 양단에서 읽으면 무엇이 남는가?", draw_highpass_step, (11, 4.5)),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RC 시정수와 계단 응답: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    calc = commands.add_parser("calc", help="τ와 시간별 출력")
    calc.add_argument("--ohms", type=float, required=True)
    calc.add_argument("--microfarads", type=float, required=True)
    calc.add_argument("--supply-volts", type=float, default=LECTURE_SUPPLY_VOLTS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "calc":
            print("\n".join(calc_report(options.ohms, options.microfarads / MICRO_PER_BASE, options.supply_volts)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
