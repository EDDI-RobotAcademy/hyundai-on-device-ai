"""Lab 3: LED와 전류 제한 저항, 저항의 전력, 색 띠를 숫자와 그림으로 본다 (본문 07, 11~13, 17절).

명령:
  calc --supply-volts V --forward-volts V (--ohms Ω | --target-milliamperes mA)
        --ohms: 그 저항일 때의 LED 전류와 저항 전력을 본문 11절처럼 단계별로 계산한다
        --target-milliamperes: 전류를 그 값 이하로 만드는 최소 저항과, 그 이상인 가장 가까운 E12 표준값
        예: calc --supply-volts 3.3 --forward-volts 2.0 --ohms 470
  bands --ohms Ω [--tolerance-percent %] [--output 폴더]
        그 저항값의 4색 띠를 그려 bands.png로 저장하고 색 이름을 출력한다 (예: bands --ohms 4700)
  list  그림 목록과 질문
  draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

LED는 "켜져 있는 동안 양단 전압이 Vf로 일정하다"는 본문 11절의 단순 모델로 계산한다.
Vf 1.8·2.0·2.2V는 설명을 위한 가정값이고 특정 LED의 사양이 아니다. 실제 값과 허용 전류는 부품 사양서로 확인한다.
이 파일은 계산과 그림만 한다. GPIO를 켜거나 장치를 구동하지 않는다 (본문 18절).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.colors import LogNorm
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Rectangle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-ohms-law"))
from figure_tool import FIGURE_DPI, FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI_PER_BASE = 1000.0
LECTURE_SUPPLY_VOLTS = 3.3
LECTURE_FORWARD_VOLTS = 2.0          # 본문 11절의 가정값 (빨간 LED 예)
LECTURE_LED_RESISTOR_OHMS = 470.0
ASSUMED_FORWARD_VOLTS = (1.8, 2.0, 2.2)
TYPICAL_RATING_WATTS = 0.25          # 본문 12절의 예
E12_SIGNIFICANDS = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82)   # E12 표준 저항값의 두 자리
MAXIMUM_LISTED_OHMS = 1e9

DIGIT_COLORS = ("black", "brown", "red", "orange", "yellow", "green", "blue", "violet", "grey", "white")
FRACTION_MULTIPLIER_COLORS = {-1: "gold", -2: "silver"}
TOLERANCE_COLORS = {1.0: "brown", 2.0: "red", 0.5: "green", 0.25: "blue", 0.1: "violet", 0.05: "grey",
                    5.0: "gold", 10.0: "silver"}
DRAWING_COLORS = {"black": "#000000", "brown": "#7b3f00", "red": "#d62728", "orange": "#ff7f0e", "yellow": "#ffd700",
                  "green": "#2ca02c", "blue": "#1f5fbf", "violet": "#8a2be2", "grey": "#808080", "white": "#ffffff",
                  "gold": "#c9a227", "silver": "#c0c0c0"}


# --- 모델 ---
def led_current_model_amperes(supply_volts: np.ndarray | float, forward_volts: float,
                              resistance_ohms: np.ndarray | float) -> np.ndarray | float:
    """고정 Vf 모델의 LED 전류. 남는 전압이 없으면 0."""
    return np.maximum(np.asarray(supply_volts, dtype=float) - forward_volts, 0.0) / resistance_ohms


def next_e12_at_or_above(resistance_ohms: float) -> float:
    """resistance_ohms 이상인 가장 작은 E12 값 (예: 260 → 270). 저항을 키우는 쪽으로 골라 전류가 한도를 넘지 않게 한다."""
    decade = 10.0 ** math.floor(math.log10(resistance_ohms) - 1)
    while decade * 10 <= MAXIMUM_LISTED_OHMS:
        for significand in E12_SIGNIFICANDS:
            candidate = significand * decade
            if candidate >= resistance_ohms * (1 - 1e-12):
                return round(candidate, 6)
        decade *= 10
    raise ValueError("E12 목록 범위를 넘는다")


def encode_four_bands(resistance_ohms: float, tolerance_percent: float) -> tuple[str, str, str, str]:
    """저항값을 4색 띠 색 이름으로 (Lab 3 연습 문제의 거꾸로 방향). 두 자리 유효숫자로 나타낼 수 없으면 ValueError."""
    if tolerance_percent not in TOLERANCE_COLORS:
        raise ValueError(f"허용오차 띠가 없는 값: {tolerance_percent}% (가능: {sorted(TOLERANCE_COLORS)})")
    if not math.isfinite(resistance_ohms) or resistance_ohms <= 0:
        raise ValueError(f"저항은 0보다 큰 유한한 숫자여야 한다: {resistance_ohms}")
    for exponent in range(-2, 10):
        significand = resistance_ohms / 10.0 ** exponent
        rounded = round(significand)
        if 10 <= rounded <= 99 and math.isclose(significand, rounded, rel_tol=1e-9):
            multiplier = FRACTION_MULTIPLIER_COLORS.get(exponent) or DIGIT_COLORS[exponent]
            return (DIGIT_COLORS[rounded // 10], DIGIT_COLORS[rounded % 10], multiplier, TOLERANCE_COLORS[tolerance_percent])
    raise ValueError(f"{resistance_ohms}Ω은 4색 띠(두 자리 유효숫자 × 배수)로 나타낼 수 없다")


# --- calc ---
def _require_finite(**values: float) -> None:
    for name, value in values.items():
        if not math.isfinite(value):
            raise ValueError(f"{name}이(가) 유한한 숫자가 아니다: {value}")


def led_report(supply_volts: float, forward_volts: float, resistance_ohms: float | None,
               target_milliamperes: float | None) -> list[str]:
    _require_finite(supply_volts=supply_volts, forward_volts=forward_volts)
    if forward_volts <= 0:
        raise ValueError("forward_volts는 0보다 커야 한다")
    headroom_volts = supply_volts - forward_volts
    lines = ["가정: LED 양단 전압은 Vf로 일정하다 (본문 11절의 단순 모델, Vf는 가정값)",
             f"1. 저항 양단 전압 = 전원 - Vf = {number_text(supply_volts)} - {number_text(forward_volts)}"
             f" = {number_text(headroom_volts)} V  (전원 전압 전체를 저항으로 나누지 않는다)"]
    if resistance_ohms is not None:
        _require_finite(resistance_ohms=resistance_ohms)
        if resistance_ohms <= 0:
            raise ValueError("저항이 0 이하: 이 모델로 전류를 정할 수 없다. 저항 없이 LED를 전원에 연결하지 않는다")
        if headroom_volts <= 0:
            return lines + ["2. 남는 전압이 없다 → 이 모델에서 전류 0, LED가 켜지지 않는다"]
        current_amperes = headroom_volts / resistance_ohms
        power_watts = current_amperes ** 2 * resistance_ohms
        ignoring_vf = supply_volts / resistance_ohms
        return lines + [
            f"2. 전류 = {number_text(headroom_volts)} ÷ {number_text(resistance_ohms)} = {number_text(current_amperes)} A"
            f" = {number_text(current_amperes * MILLI_PER_BASE)} mA",
            f"3. 저항 전력 = I² × R = {number_text(power_watts * MILLI_PER_BASE)} mW (예로 든 0.25W 정격의 "
            f"{power_watts / TYPICAL_RATING_WATTS * 100:.1f}%)",
            f"비교: Vf를 빼먹고 {number_text(supply_volts)} ÷ {number_text(resistance_ohms)}로 계산하면"
            f" {number_text(ignoring_vf * MILLI_PER_BASE)} mA — {ignoring_vf / current_amperes:.2f}배로 잘못 본다",
            "이 전류가 LED와 GPIO에 괜찮은지는 각 사양서로 확인한다 (본문 17절)"]
    if target_milliamperes is None:
        raise ValueError("--ohms 또는 --target-milliamperes 중 하나를 준다")
    _require_finite(target_milliamperes=target_milliamperes)
    if target_milliamperes <= 0:
        raise ValueError("목표 전류는 0보다 커야 한다")
    if headroom_volts <= 0:
        raise ValueError("전원 전압이 Vf 이하다: 저항으로 맞출 문제가 아니다")
    minimum_ohms = headroom_volts / (target_milliamperes / MILLI_PER_BASE)
    standard_ohms = next_e12_at_or_above(minimum_ohms)
    standard_current = headroom_volts / standard_ohms
    return lines + [
        f"2. 최소 저항 = {number_text(headroom_volts)} ÷ {number_text(target_milliamperes / MILLI_PER_BASE)}"
        f" = {number_text(minimum_ohms)} Ω",
        f"3. 그 이상인 가장 가까운 E12 표준값 = {number_text(standard_ohms)} Ω → 전류 {number_text(standard_current * MILLI_PER_BASE)} mA",
        "   허용오차(±5%면 실제 저항이 5% 작을 수 있다)와 Vf의 편차도 고려해 여유를 둔다 (본문 07, 13, 21절)"]


# --- 그림 ---
def draw_led_vs_resistor(figure: Figure) -> list[str]:
    axes = figure.subplots()
    resistances_ohms = np.linspace(100, 2000, 300)
    for forward_volts in ASSUMED_FORWARD_VOLTS:
        axes.plot(resistances_ohms, led_current_model_amperes(LECTURE_SUPPLY_VOLTS, forward_volts, resistances_ohms)
                  * MILLI_PER_BASE, label=f"LED, assumed Vf {forward_volts} V")
    axes.plot(resistances_ohms, LECTURE_SUPPLY_VOLTS / resistances_ohms * MILLI_PER_BASE, linestyle="--", color="black",
              label="WRONG: 3.3 V / R (Vf ignored)")
    correct = (LECTURE_SUPPLY_VOLTS - LECTURE_FORWARD_VOLTS) / LECTURE_LED_RESISTOR_OHMS * MILLI_PER_BASE
    wrong = LECTURE_SUPPLY_VOLTS / LECTURE_LED_RESISTOR_OHMS * MILLI_PER_BASE
    for value, text in ((correct, f"{correct:.2f} mA"), (wrong, f"{wrong:.2f} mA (wrong)")):
        axes.plot([LECTURE_LED_RESISTOR_OHMS], [value], marker="o", color="tab:red")
        axes.annotate(text, (LECTURE_LED_RESISTOR_OHMS, value), textcoords="offset points", xytext=(10, 4))
    axes.set_xlabel("Series resistor (Ω)")
    axes.set_ylabel("LED current at 3.3 V supply (mA)")
    axes.set_title("Only (supply - Vf) is across the resistor")
    axes.set_ylim(bottom=0)
    axes.grid(alpha=0.3)
    axes.legend()
    at_470 = [led_current_model_amperes(LECTURE_SUPPLY_VOLTS, forward_volts, LECTURE_LED_RESISTOR_OHMS) * MILLI_PER_BASE
              for forward_volts in ASSUMED_FORWARD_VOLTS]
    return [f"470Ω: Vf 1.8/2.0/2.2V 가정이면 {' / '.join(f'{value:.2f}' for value in at_470)}mA",
            f"Vf를 빼먹은 계산 {wrong:.2f}mA는 {wrong / correct:.2f}배 크다",
            "Vf 가정이 0.2V만 달라도 전류가 15% 안팎 바뀐다 → 실제 LED는 사양서와 측정으로 확인한다"]


def draw_led_vs_supply(figure: Figure) -> list[str]:
    axes = figure.subplots()
    supplies_volts = np.linspace(0.0, 5.0, 501)
    axes.plot(supplies_volts, supplies_volts / LECTURE_LED_RESISTOR_OHMS * MILLI_PER_BASE, linestyle="--",
              label="470 Ω alone (Ohm's law: straight line through 0)")
    axes.plot(supplies_volts, led_current_model_amperes(supplies_volts, LECTURE_FORWARD_VOLTS, LECTURE_LED_RESISTOR_OHMS)
              * MILLI_PER_BASE, label="470 Ω + LED (fixed Vf 2.0 V model)")
    at_supply = (LECTURE_SUPPLY_VOLTS - LECTURE_FORWARD_VOLTS) / LECTURE_LED_RESISTOR_OHMS * MILLI_PER_BASE
    axes.plot([LECTURE_SUPPLY_VOLTS], [at_supply], marker="o", color="tab:red")
    axes.annotate(f"3.3 V → {at_supply:.2f} mA", (LECTURE_SUPPLY_VOLTS, at_supply), textcoords="offset points",
                  xytext=(8, -14))
    axes.axvline(LECTURE_FORWARD_VOLTS, color="gray", linestyle=":", linewidth=1)
    axes.set_xlabel("Supply voltage (V)")
    axes.set_ylabel("Current (mA)")
    axes.set_title("With an LED in the path, current is not proportional to supply voltage")
    axes.set_xlim(0, 5)
    axes.set_ylim(bottom=0)
    axes.grid(alpha=0.3)
    axes.legend(loc="upper left")
    return ["저항만 있으면 원점을 지나는 직선(옴의 법칙), LED가 끼면 Vf까지 0이다가 꺾인다 (비선형)",
            f"전원 2.0 → 3.3V (1.65배)일 때 저항만: {2.0 / 470 * 1000:.2f} → {3.3 / 470 * 1000:.2f}mA, "
            f"LED 회로: 0 → {at_supply:.2f}mA",
            "실제 LED는 꺾인 직선이 아니라 매끄러운 곡선이다. 이 그림은 본문 11절의 단순 모델이다"]


NO_RESISTOR_MARKS_OHMS = (1000.0, 470.0, 220.0, 100.0, 47.0, 10.0, 1.0)


def draw_no_resistor(figure: Figure) -> list[str]:
    axes = figure.subplots()
    resistances_ohms = np.logspace(0, 4, 200)
    headroom_volts = LECTURE_SUPPLY_VOLTS - LECTURE_FORWARD_VOLTS
    axes.plot(resistances_ohms, headroom_volts / resistances_ohms * MILLI_PER_BASE)
    for resistance in NO_RESISTOR_MARKS_OHMS:
        current = headroom_volts / resistance * MILLI_PER_BASE
        axes.plot([resistance], [current], marker="o", color="tab:red")
        axes.annotate(f"{resistance:g} Ω: {number_text(current)} mA", (resistance, current), textcoords="offset points",
                      xytext=(6, 4), fontsize=8)
    axes.set_xscale("log")
    axes.set_yscale("log")
    axes.invert_xaxis()
    axes.set_xlabel("Series resistor (Ω, log scale, smaller to the right)")
    axes.set_ylabel("Model LED current (mA, log scale)")
    axes.set_title("Removing the resistor: the model current has no limit")
    axes.grid(alpha=0.3, which="both")
    return [", ".join(f"{resistance:g}Ω {number_text(headroom_volts / resistance * 1000)}mA"
                      for resistance in NO_RESISTOR_MARKS_OHMS),
            "저항을 10배 줄이면 전류는 10배 커진다. 0Ω이면 식이 무한대가 된다",
            "실제로는 전원·배선·LED 내부가 전류를 정하며, 그 값은 LED나 GPIO가 견디는 범위를 넘을 수 있다 (본문 11, 17절)"]


POWER_MAP_POINTS = ((3.3, 330.0, "3.3 V / 330 Ω"), (1.3, 470.0, "LED resistor 1.3 V / 470 Ω"), (5.0, 100.0, "5 V / 100 Ω"))


def draw_power_map(figure: Figure) -> list[str]:
    axes = figure.subplots()
    voltages_volts = np.linspace(0.5, 12.0, 120)
    resistances_ohms = np.logspace(1, 4, 120)
    grid_resistance, grid_voltage = np.meshgrid(resistances_ohms, voltages_volts)
    power_milliwatts = grid_voltage ** 2 / grid_resistance * MILLI_PER_BASE
    mesh = axes.pcolormesh(grid_resistance, grid_voltage, power_milliwatts, norm=LogNorm(vmin=0.01, vmax=15000),
                           cmap="magma", shading="auto")
    figure.colorbar(mesh, ax=axes, label="Resistor power (mW, log scale)")
    contour = axes.contour(grid_resistance, grid_voltage, power_milliwatts, levels=[TYPICAL_RATING_WATTS * MILLI_PER_BASE],
                           colors="cyan", linewidths=2)
    axes.clabel(contour, fmt={TYPICAL_RATING_WATTS * MILLI_PER_BASE: "0.25 W"})
    facts = []
    for voltage, resistance, label in POWER_MAP_POINTS:
        power = voltage ** 2 / resistance * MILLI_PER_BASE
        axes.plot([resistance], [voltage], marker="o", color="white", markeredgecolor="black")
        axes.annotate(f"{label}\n{power:.3g} mW", (resistance, voltage), textcoords="offset points", xytext=(6, 4),
                      color="white", fontsize=8)
        facts.append(f"{label}: {power:.3g}mW ({power / (TYPICAL_RATING_WATTS * 1000) * 100:.1f}% of 0.25W)")
    axes.set_xscale("log")
    axes.set_xlabel("Resistance (Ω, log scale)")
    axes.set_ylabel("Voltage across the resistor (V)")
    axes.set_title("Heat in a resistor: P = V² / R (cyan line = 0.25 W example rating)")
    return facts + ["청록 선의 왼쪽 위(높은 전압·작은 저항)는 예로 든 0.25W 정격을 넘는다",
                    "본문 예제의 저항들은 정격보다 훨씬 아래다. 그래도 실제 설계에서는 주변 온도와 허용오차를 함께 본다"]


def _draw_band_resistor(axes: Axes, row: float, colors: Sequence[str], label: str) -> None:
    axes.plot([0.0, 1.0], [row, row], color="#888888", linewidth=3, zorder=1)                  # 다리
    axes.add_patch(FancyBboxPatch((1.0, row - 0.3), 4.0, 0.6, boxstyle="round,pad=0.05,rounding_size=0.25",
                                  facecolor="#e8d3a8", edgecolor="black", zorder=2))
    axes.plot([5.0, 6.0], [row, row], color="#888888", linewidth=3, zorder=1)
    for position, color in zip((1.5, 2.1, 2.7, 4.3), colors):                                  # 허용오차 띠는 떨어져 있다
        axes.add_patch(Rectangle((position, row - 0.3), 0.3, 0.6, facecolor=DRAWING_COLORS[color],
                                 edgecolor="black", linewidth=0.5, zorder=3))
    axes.text(6.3, row, label, va="center", fontsize=9)


def _tolerance_range_text(resistance_ohms: float, tolerance_percent: float) -> str:
    low = resistance_ohms * (1 - tolerance_percent / 100)
    high = resistance_ohms * (1 + tolerance_percent / 100)
    return f"{number_text(resistance_ohms)} Ω ±{tolerance_percent:g}% → {number_text(low)}~{number_text(high)} Ω"


def _band_axes(axes: Axes, rows: int) -> None:
    axes.set_xlim(-0.2, 13)
    axes.set_ylim(-0.8, rows - 0.2)
    axes.invert_yaxis()
    axes.axis("off")


BAND_EXAMPLES = ((220.0, 5.0), (330.0, 5.0), (470.0, 5.0), (1000.0, 5.0), (10000.0, 5.0), (3.3, 10.0))


def draw_color_bands(figure: Figure) -> list[str]:
    axes = figure.subplots()
    facts = []
    for row, (resistance_ohms, tolerance_percent) in enumerate(BAND_EXAMPLES):
        colors = encode_four_bands(resistance_ohms, tolerance_percent)
        _draw_band_resistor(axes, row, colors, f"{'-'.join(colors)}: {_tolerance_range_text(resistance_ohms, tolerance_percent)}")
        facts.append(f"{'-'.join(colors)} = {_tolerance_range_text(resistance_ohms, tolerance_percent)}")
    _band_axes(axes, len(BAND_EXAMPLES))
    axes.set_title("4-band resistors: digit, digit, multiplier, (gap) tolerance")
    return facts + ["허용오차 띠는 다른 띠와 조금 떨어져 있다. 이 간격으로 읽는 방향을 정한다",
                    "표시값은 '그 근처 어딘가'라는 뜻이다. 330Ω ±5%는 313.5~346.5Ω 중 어느 값이어도 정상이다"]


FIGURES: dict[str, FigureEntry] = {
    "led-vs-resistor": FigureEntry("11", "LED 전류를 3.3V ÷ R로 계산하면 얼마나 틀리는가? Vf 가정이 바뀌면?",
                                   draw_led_vs_resistor, (8, 4.5)),
    "led-vs-supply": FigureEntry("07, 11", "저항만 있을 때와 LED가 있을 때, 전원 전압과 전류의 관계는 어떻게 다른가?",
                                 draw_led_vs_supply, (8, 4.5)),
    "no-resistor": FigureEntry("11, 17", "전류 제한 저항을 줄여 0에 가까워지면 모델 전류는 어떻게 되는가?",
                               draw_no_resistor, (8, 4.5)),
    "power-map": FigureEntry("12", "어떤 전압과 저항의 조합에서 저항의 발열이 0.25W를 넘는가?", draw_power_map, (9, 5)),
    "color-bands": FigureEntry("13", "색 띠는 어떻게 읽고, 허용오차는 실제 저항값의 범위를 얼마나 넓히는가?",
                               draw_color_bands, (9, 4), "4-band color code"),
}


def save_band_figure(resistance_ohms: float, tolerance_percent: float, output: Path) -> list[str]:
    colors = encode_four_bands(resistance_ohms, tolerance_percent)   # 잘못된 값이면 폴더를 만들기 전에 거절한다
    figure = Figure(figsize=(9, 1.6), dpi=FIGURE_DPI, layout="constrained")
    axes = figure.subplots()
    _draw_band_resistor(axes, 0, colors, _tolerance_range_text(resistance_ohms, tolerance_percent))
    _band_axes(axes, 1)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "bands.png"
    figure.savefig(path)
    return [f"색 띠: {' - '.join(colors)}", _tolerance_range_text(resistance_ohms, tolerance_percent), f"저장: {path}"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="LED, 저항 전력, 색 띠: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    calc = commands.add_parser("calc", help="LED 전류 또는 필요한 저항을 단계별로 계산")
    calc.add_argument("--supply-volts", type=float, required=True)
    calc.add_argument("--forward-volts", type=float, required=True, help="LED 순방향 전압 (사양서의 값 또는 가정값)")
    target = calc.add_mutually_exclusive_group(required=True)
    target.add_argument("--ohms", type=float)
    target.add_argument("--target-milliamperes", type=float)
    band = commands.add_parser("bands", help="저항값의 4색 띠 그림")
    band.add_argument("--ohms", type=float, required=True)
    band.add_argument("--tolerance-percent", type=float, default=5.0)
    band.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "calc":
            lines = led_report(options.supply_volts, options.forward_volts, options.ohms, options.target_milliamperes)
            print("\n".join(lines))
        elif options.command_name == "bands":
            print("\n".join(save_band_figure(options.ohms, options.tolerance_percent, options.output)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
