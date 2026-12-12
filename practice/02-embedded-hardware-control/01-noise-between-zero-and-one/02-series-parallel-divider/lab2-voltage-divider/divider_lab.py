"""Lab 2: 분압과 부하 효과를 숫자와 그림으로 본다 (본문 10~13절).

명령:
  calc --input-volts V --top-ohms R1 --bottom-ohms R2 [--load-ohms R ...]
        부하 없는 Vout, 분압 전류, 부하마다 바뀐 Vout과 처짐(%)을 본문 순서대로 출력한다
  design --input-volts V --top-ohms R1 --target-volts Vout
        목표 Vout을 만드는 R2와, 가까운 E12 표준값 두 개로 실제 얻는 Vout
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

이상적인 저항·전원으로 계산한 이론값이다. 측정값이 아니다. 이 파일은 장치에 접근하지 않는다.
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
FIRST_LESSON = HERE.parents[1] / "01-voltage-current-resistance"
sys.path.insert(0, str(FIRST_LESSON / "lab1-ohms-law"))
sys.path.insert(1, str(FIRST_LESSON / "lab3-led-and-power"))
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from led_lab import E12_SIGNIFICANDS  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI_PER_BASE = 1000.0
LECTURE_INPUT_VOLTS = 3.3
LECTURE_TOP_OHMS = 10000.0
LECTURE_TABLE_BOTTOM_OHMS = (1000.0, 4700.0, 10000.0, 22000.0, 47000.0)   # 본문 11절 표
LECTURE_LOAD_OHMS = 10000.0                                               # 본문 13절


# --- 모델 (연습 문제와 같은 공식. 도구는 배열도 받는다) ---
def divider_output(input_volts: float, top_ohms: np.ndarray | float, bottom_ohms: np.ndarray | float) -> np.ndarray | float:
    return input_volts * bottom_ohms / (top_ohms + bottom_ohms)


def parallel_pair(first_ohms: np.ndarray | float, second_ohms: np.ndarray | float) -> np.ndarray | float:
    return first_ohms * second_ohms / (first_ohms + second_ohms)


def loaded_output(input_volts: float, top_ohms: float, bottom_ohms: float, load_ohms: np.ndarray | float) -> np.ndarray | float:
    return divider_output(input_volts, top_ohms, parallel_pair(bottom_ohms, load_ohms))


def _require_positive_ohms(**resistances: float) -> None:
    for name, value in resistances.items():
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name}은(는) 0보다 큰 유한한 숫자여야 한다: {value}")


def _require_finite_volts(**voltages: float) -> None:
    for name, value in voltages.items():
        if not math.isfinite(value):
            raise ValueError(f"{name}이(가) 유한한 숫자가 아니다: {value}")


def nearest_e12_pair(resistance_ohms: float) -> tuple[float, float]:
    """resistance_ohms 바로 아래와 바로 위(같으면 둘 다 그 값)의 E12 표준값."""
    _require_positive_ohms(resistance=resistance_ohms)
    decade = 10.0 ** math.floor(math.log10(resistance_ohms) - 1)
    candidates = [round(significand * decade * scale, 6) for scale in (0.1, 1.0, 10.0) for significand in E12_SIGNIFICANDS]
    tolerance = resistance_ohms * 1e-12
    below = max(value for value in candidates if value <= resistance_ohms + tolerance)
    above = min(value for value in candidates if value >= resistance_ohms - tolerance)
    return below, above


def divider_report(input_volts: float, top_ohms: float, bottom_ohms: float, load_ohms: Sequence[float] = ()) -> list[str]:
    _require_finite_volts(input_volts=input_volts)
    _require_positive_ohms(top_ohms=top_ohms, bottom_ohms=bottom_ohms, **{f"load_ohms[{i}]": r for i, r in enumerate(load_ohms)})
    total = top_ohms + bottom_ohms
    unloaded = divider_output(input_volts, top_ohms, bottom_ohms)
    lines = [f"1. 총 저항 = {number_text(top_ohms)} + {number_text(bottom_ohms)} = {number_text(total)} Ω",
             f"2. 분압 전류 = {number_text(input_volts)} ÷ {number_text(total)} = {number_text(input_volts / total * MILLI_PER_BASE)} mA"
             " (부하가 없어도 늘 흐른다)",
             f"3. Vout = {number_text(input_volts)} × {number_text(bottom_ohms)} / {number_text(total)} = {number_text(unloaded)} V"
             f" (GND 기준, 비율 {bottom_ohms / total:.1%})"]
    for load in load_ohms:
        combined = parallel_pair(bottom_ohms, load)
        loaded = divider_output(input_volts, top_ohms, combined)
        sag = (unloaded - loaded) / unloaded if unloaded else 0.0
        lines.append(f"   부하 {number_text(load)} Ω: R₂ ∥ 부하 = {number_text(combined)} Ω → Vout {number_text(loaded)} V"
                     f" (처짐 {sag:.2%}, 부하 전류 {number_text(loaded / load * MILLI_PER_BASE)} mA)")
    return lines


def design_report(input_volts: float, top_ohms: float, target_volts: float) -> list[str]:
    _require_finite_volts(input_volts=input_volts, target_volts=target_volts)
    _require_positive_ohms(top_ohms=top_ohms)
    if input_volts <= 0 or not 0 < target_volts < input_volts:
        raise ValueError(f"목표 전압은 0보다 크고 Vin({input_volts}V)보다 작아야 한다: {target_volts}")
    exact = top_ohms * target_volts / (input_volts - target_volts)
    lines = [f"R₂ = R₁ × Vout / (Vin - Vout) = {number_text(top_ohms)} × {number_text(target_volts)} / "
             f"{number_text(input_volts - target_volts)} = {number_text(exact)} Ω"]
    for standard in sorted(set(nearest_e12_pair(exact))):
        produced = divider_output(input_volts, top_ohms, standard)
        lines.append(f"  E12 {number_text(standard)} Ω → Vout {number_text(produced)} V (목표와 {produced - target_volts:+.3f} V)")
    return lines


# --- 그림 ---
def draw_bottom_sweep(figure: Figure) -> list[str]:
    axes = figure.subplots()
    bottoms = np.logspace(2, 6, 400)
    axes.plot(bottoms, divider_output(LECTURE_INPUT_VOLTS, LECTURE_TOP_OHMS, bottoms), linewidth=2.5, label="Vout (R1 = 10 kΩ)")
    axes.axhline(LECTURE_INPUT_VOLTS, linestyle="--", color="gray", label="Vin = 3.3 V")
    axes.axvline(LECTURE_TOP_OHMS, linestyle=":", color="gray")
    facts = []
    for bottom in LECTURE_TABLE_BOTTOM_OHMS:
        output = divider_output(LECTURE_INPUT_VOLTS, LECTURE_TOP_OHMS, bottom)
        axes.plot([bottom], [output], marker="o", color="black")
        axes.annotate(f"{number_text(bottom / 1000)}k → {output:.2f} V", (bottom, output), textcoords="offset points",
                      xytext=(6, -14), fontsize=8)
        facts.append(f"R₂ {number_text(bottom / 1000)}kΩ → Vout {output:.2f}V")
    axes.set_xscale("log")
    axes.set_xlabel("Bottom resistor R2 (Ω, log scale)")
    axes.set_ylabel("Vout to GND (V)")
    axes.set_ylim(0, 3.6)
    axes.set_title("R2 grows → Vout approaches Vin (R2 = R1 gives exactly half)")
    axes.grid(alpha=0.3, which="both")
    axes.legend(loc="lower right")
    return facts + ["R₂가 R₁(10kΩ)과 같을 때 정확히 절반, 커질수록 3.3V에 다가가지만 넘지 않는다 (본문 11절)"]


def draw_swap_position(figure: Figure) -> list[str]:
    axes = figure.subplots()
    facts = []
    for offset, (top, bottom) in enumerate(((10000.0, 4700.0), (4700.0, 10000.0))):
        output = divider_output(LECTURE_INPUT_VOLTS, top, bottom)
        x = offset * 3.0
        axes.plot([x, x + 1, x + 1, x + 2], [LECTURE_INPUT_VOLTS, LECTURE_INPUT_VOLTS, output, output], linewidth=2.5,
                  color=f"C{offset}")
        axes.plot([x + 2, x + 2], [output, 0], linewidth=2.5, color=f"C{offset}")
        axes.text(x + 1.05, (LECTURE_INPUT_VOLTS + output) / 2, f"top {number_text(top / 1000)}k\n-{LECTURE_INPUT_VOLTS - output:.2f} V",
                  fontsize=9)
        axes.text(x + 2.05, output / 2, f"bottom {number_text(bottom / 1000)}k\n-{output:.2f} V", fontsize=9)
        axes.plot([x + 1.5], [output], marker="o", color="black")
        axes.annotate(f"Vout {output:.2f} V", (x + 1.5, output), textcoords="offset points", xytext=(-20, 8))
        facts.append(f"위 {number_text(top / 1000)}kΩ, 아래 {number_text(bottom / 1000)}kΩ → Vout {output:.2f}V")
    axes.set_xticks([0, 1, 2, 3, 4, 5], labels=["Vin", "", "GND", "Vin", "", "GND"])
    axes.set_ylabel("Potential to GND (V)")
    axes.set_ylim(-0.2, 3.8)
    axes.set_xlim(-0.3, 6.0)
    axes.set_title("Same two resistors, swapped positions: the middle node moves")
    axes.grid(alpha=0.3)
    return facts + ["같은 두 저항이라도 어느 쪽이 GND 쪽(아래)인지에 따라 Vout이 달라진다 (본문 10절)"]


LOAD_MARKS_OHMS = (100.0, 1000.0, 10000.0, 100000.0, 10_000_000.0)


def draw_loading_curve(figure: Figure) -> list[str]:
    axes = figure.subplots()
    loads = np.logspace(1.5, 7.5, 400)
    unloaded = divider_output(LECTURE_INPUT_VOLTS, LECTURE_TOP_OHMS, LECTURE_TOP_OHMS)
    axes.plot(loads, loaded_output(LECTURE_INPUT_VOLTS, LECTURE_TOP_OHMS, LECTURE_TOP_OHMS, loads), linewidth=2.5,
              label="Vout with load (10k / 10k divider)")
    axes.axhline(unloaded, linestyle="--", color="gray", label=f"no load: {unloaded:.2f} V")
    facts = []
    for load in LOAD_MARKS_OHMS:
        output = loaded_output(LECTURE_INPUT_VOLTS, LECTURE_TOP_OHMS, LECTURE_TOP_OHMS, load)
        axes.plot([load], [output], marker="o", color="black")
        axes.annotate(f"{number_text(load)} Ω → {output:.3f} V", (load, output), textcoords="offset points",
                      xytext=(6, 6) if output < 0.2 else (6, -14), fontsize=8)
        facts.append(f"부하 {number_text(load)}Ω → Vout {output:.3f}V ({(unloaded - output) / unloaded:.2%} 처짐)")
    axes.set_xscale("log")
    axes.set_xlabel("Load resistance connected from Vout to GND (Ω, log scale)")
    axes.set_ylabel("Vout (V)")
    axes.set_ylim(0, 1.9)
    axes.set_title("A divider is not a power supply: the load joins the bottom resistor in parallel")
    axes.grid(alpha=0.3, which="both")
    axes.legend(loc="lower right")
    return facts + ["10kΩ 부하에서 1.65V → 1.10V (본문 13절). 100Ω처럼 전류를 많이 쓰는 부하에서는 거의 0V가 된다"]


RATIO_PAIRS_OHMS = (1000.0, 10000.0, 100000.0)


def draw_ratio_not_values(figure: Figure) -> list[str]:
    current_axes, output_axes = figure.subplots(1, 2)
    labels = [f"{number_text(value / 1000)}k / {number_text(value / 1000)}k" for value in RATIO_PAIRS_OHMS]
    idle = [LECTURE_INPUT_VOLTS / (2 * value) * MILLI_PER_BASE for value in RATIO_PAIRS_OHMS]
    unloaded = [divider_output(LECTURE_INPUT_VOLTS, value, value) for value in RATIO_PAIRS_OHMS]
    loaded = [loaded_output(LECTURE_INPUT_VOLTS, value, value, LECTURE_LOAD_OHMS) for value in RATIO_PAIRS_OHMS]
    bars = current_axes.bar(labels, idle, color="tab:purple")
    current_axes.bar_label(bars, labels=[f"{number_text(value)} mA" for value in idle])
    current_axes.set_yscale("log")
    current_axes.set_ylim(0.005, 6)
    current_axes.set_ylabel("Current wasted in the divider (mA, log)")
    current_axes.set_title("Idle current (no load)")
    positions = np.arange(len(labels))
    first = output_axes.bar(positions - 0.2, unloaded, width=0.4, color="tab:gray", label="no load")
    second = output_axes.bar(positions + 0.2, loaded, width=0.4, color="tab:orange", label="10 kΩ load")
    output_axes.bar_label(first, labels=[f"{value:.2f}" for value in unloaded])
    output_axes.bar_label(second, labels=[f"{value:.2f}" for value in loaded])
    output_axes.set_xticks(positions, labels=labels)
    output_axes.set_ylim(0, 2.0)
    output_axes.set_ylabel("Vout (V)")
    output_axes.set_title("Same ratio, different behaviour under load")
    output_axes.legend()
    return ([f"{label}: 분압 전류 {number_text(current)}mA, 부하 없음 {free:.2f}V, 10kΩ 부하 {with_load:.3f}V"
             for label, current, free, with_load in zip(labels, idle, unloaded, loaded)]
            + ["비율이 같으면 부하 없는 Vout은 같다. 저항이 작을수록 부하에 덜 흔들리지만 늘 더 많은 전류를 쓴다 (설계 절충)"])


FIGURES: dict[str, FigureEntry] = {
    "bottom-sweep": FigureEntry("11", "R₁=10kΩ에서 R₂를 바꾸면 Vout은 어떻게 변하는가?", draw_bottom_sweep, (9, 5)),
    "swap-position": FigureEntry("10, 12", "같은 두 저항의 위아래를 바꾸면 Vout은?", draw_swap_position, (9, 5)),
    "loading-curve": FigureEntry("13", "분압 출력에 부하를 연결하면 Vout은 얼마나 처지는가?", draw_loading_curve, (9, 5)),
    "ratio-not-values": FigureEntry("13", "비율이 같은 1k/1k, 10k/10k, 100k/100k는 무엇이 다른가?", draw_ratio_not_values, (11, 4.5)),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="분압과 부하 효과: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    calc = commands.add_parser("calc", help="분압 출력과 부하 효과")
    calc.add_argument("--input-volts", type=float, required=True)
    calc.add_argument("--top-ohms", type=float, required=True)
    calc.add_argument("--bottom-ohms", type=float, required=True)
    calc.add_argument("--load-ohms", type=float, nargs="+", default=[])
    design = commands.add_parser("design", help="목표 Vout을 만드는 R2")
    design.add_argument("--input-volts", type=float, required=True)
    design.add_argument("--top-ohms", type=float, required=True)
    design.add_argument("--target-volts", type=float, required=True)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "calc":
            print("\n".join(divider_report(options.input_volts, options.top_ohms, options.bottom_ohms, options.load_ohms)))
        elif options.command_name == "design":
            print("\n".join(design_report(options.input_volts, options.top_ohms, options.target_volts)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
