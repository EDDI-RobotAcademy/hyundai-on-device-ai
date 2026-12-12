"""Lab 1: 옴의 법칙을 숫자와 그림으로 본다 (본문 04~08, 12, 18, 22절).

명령:
  calc  세 값 중 두 값을 주면 나머지와 전력을 본문 07절처럼 단계별로 계산한다
        전압 --volts 또는 --millivolts, 전류 --amperes 또는 --milliamperes, 저항 --ohms 또는 --kiloohms
        예: calc --volts 3.3 --ohms 330,  calc --milliamperes 5 --ohms 680
  list  그림 목록과 질문
  draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

단위는 옵션 이름에 들어 있다 (--milliamperes 5 = 5mA). 단위 없는 숫자를 받지 않기 위해서다 (본문 06절).
그림은 창을 띄우지 않고 PNG로 저장한다. 기본 폴더는 이 파일 옆의 figures/ (저장소에 올리지 않는다).
모든 그림과 계산은 이상적인 저항의 옴의 법칙으로 구한 **이론값**이다. 측정값이 아니다 (본문 08, 21절).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Sequence

import numpy as np
from matplotlib.figure import Figure

from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command

HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = HERE / "figures"
MILLI_PER_BASE = 1000.0
LECTURE_SUPPLY_VOLTS = 3.3
TYPICAL_RATING_WATTS = 0.25          # 본문 12절의 '일반적인 0.25W 정격' 예
SAME_VOLTAGE_RESISTORS_OHMS = (220, 330, 470, 660, 1000, 10000)   # 본문 05절


# --- calc: 두 값으로 나머지를 구한다 ---
def _require_finite(value: float, name: str) -> None:
    if not math.isfinite(value):
        raise ValueError(f"{name}이(가) 유한한 숫자가 아니다: {value}")


def _given_line(name: str, base_value: float, base_unit: str, typed_value: float, typed_unit: str) -> str:
    if typed_unit == base_unit:
        return f"   {name}: {number_text(base_value)} {base_unit}"
    if typed_unit.startswith("m"):
        return f"   {name}: {number_text(typed_value)} {typed_unit} = {number_text(typed_value)} ÷ 1000 = {number_text(base_value)} {base_unit}"
    return f"   {name}: {number_text(typed_value)} {typed_unit} = {number_text(typed_value)} × 1000 = {number_text(base_value)} {base_unit}"


def solve_ohms_law(options: argparse.Namespace) -> list[str]:
    """옵션에서 두 값을 읽어 세 번째 값과 전력을 계산하는 단계를 글로 돌려준다. 잘못된 입력은 ValueError."""
    given: dict[str, tuple[float, str, float, str]] = {}   # 이름 → (기본 단위 값, 기본 단위, 입력 값, 입력 단위)
    if options.volts is not None:
        given["전압"] = (options.volts, "V", options.volts, "V")
    if options.millivolts is not None:
        given["전압"] = (options.millivolts / MILLI_PER_BASE, "V", options.millivolts, "mV")
    if options.amperes is not None:
        given["전류"] = (options.amperes, "A", options.amperes, "A")
    if options.milliamperes is not None:
        given["전류"] = (options.milliamperes / MILLI_PER_BASE, "A", options.milliamperes, "mA")
    if options.ohms is not None:
        given["저항"] = (options.ohms, "Ω", options.ohms, "Ω")
    if options.kiloohms is not None:
        given["저항"] = (options.kiloohms * MILLI_PER_BASE, "Ω", options.kiloohms, "kΩ")
    if len(given) != 2:
        raise ValueError("전압·전류·저항 중 정확히 두 가지를 준다 (예: --volts 3.3 --ohms 330)")
    for name, (base_value, _, _, _) in given.items():
        _require_finite(base_value, name)

    lines = ["알고 있는 값 → 1. 기본 단위로 바꾼다"]
    lines += [_given_line(name, *values) for name, values in given.items()]
    if "전류" not in given:
        voltage_volts, resistance_ohms = given["전압"][0], given["저항"][0]
        if resistance_ohms <= 0:
            raise ValueError("저항은 0보다 커야 한다 (0Ω은 단락: I = V ÷ R로 정할 수 없다)")
        current_amperes = voltage_volts / resistance_ohms
        lines += ["구할 값: 전류 — I = V ÷ R",
                  f"2. 계산한다: {number_text(voltage_volts)} ÷ {number_text(resistance_ohms)} = {number_text(current_amperes)} A",
                  f"3. 읽기 쉬운 단위로: {number_text(current_amperes)} A × 1000 = {number_text(current_amperes * MILLI_PER_BASE)} mA"]
    elif "전압" not in given:
        current_amperes, resistance_ohms = given["전류"][0], given["저항"][0]
        if resistance_ohms <= 0:
            raise ValueError("저항은 0보다 커야 한다")
        voltage_volts = current_amperes * resistance_ohms
        lines += ["구할 값: 저항 양단 전압 — V = I × R",
                  f"2. 계산한다: {number_text(current_amperes)} × {number_text(resistance_ohms)} = {number_text(voltage_volts)} V"]
    else:
        voltage_volts, current_amperes = given["전압"][0], given["전류"][0]
        if current_amperes == 0:
            raise ValueError("전류가 0이면(열린 회로) 저항을 정할 수 없다")
        resistance_ohms = voltage_volts / current_amperes
        if resistance_ohms < 0:
            raise ValueError("전압과 전류의 부호가 반대다: 수동 저항이 아니다")
        lines += ["구할 값: 저항 — R = V ÷ I",
                  f"2. 계산한다: {number_text(voltage_volts)} ÷ {number_text(current_amperes)} = {number_text(resistance_ohms)} Ω",
                  "   실제 부품은 표준 저항값·허용오차·전력 정격을 보고 고른다 (본문 07절 사례 C, Lab 3)"]
    power_watts = voltage_volts * current_amperes
    lines += [f"전력: P = V × I = {number_text(voltage_volts)} × {number_text(current_amperes)} = {number_text(power_watts)} W"
              f" = {number_text(power_watts * MILLI_PER_BASE)} mW (본문 12절)",
              "가정: 이 전압이 저항 하나의 양단에 모두 걸린다. LED가 직렬로 있으면 저항 양단 전압부터 구한다 (Lab 3 calc, 본문 11·22절)"]
    return lines


# --- 그림 ---
def _milliamperes(voltage_volts: np.ndarray | float, resistance_ohms: np.ndarray | float) -> np.ndarray | float:
    return voltage_volts / resistance_ohms * MILLI_PER_BASE


def draw_iv_lines(figure: Figure) -> list[str]:
    axes = figure.subplots()
    voltages_volts = np.linspace(0.0, 5.0, 51)
    facts = []
    for resistance_ohms in (330, 1000):
        line, = axes.plot(voltages_volts, _milliamperes(voltages_volts, resistance_ohms), label=f"{resistance_ohms} Ω")
        current_at_supply = _milliamperes(LECTURE_SUPPLY_VOLTS, resistance_ohms)
        axes.plot([LECTURE_SUPPLY_VOLTS], [current_at_supply], marker="o", color=line.get_color())
        axes.annotate(f"{current_at_supply:.1f} mA", (LECTURE_SUPPLY_VOLTS, current_at_supply),
                      textcoords="offset points", xytext=(8, -12))
        facts.append(f"{resistance_ohms}Ω: 기울기 {1000 / resistance_ohms:.2f} mA/V, 3.3V에서 {current_at_supply:.1f}mA, "
                     f"5V에서 {_milliamperes(5.0, resistance_ohms):.1f}mA")
    axes.axvline(LECTURE_SUPPLY_VOLTS, color="gray", linestyle=":", linewidth=1)
    axes.set_xlabel("Voltage across the resistor (V)")
    axes.set_ylabel("Current (mA)")
    axes.set_title("I = V / R: a larger R gives a less steep line")
    axes.set_xlim(0, 5)
    axes.set_ylim(bottom=0)
    axes.grid(alpha=0.3)
    axes.legend()
    return facts + ["두 선 모두 원점을 지나는 직선이다 (저항이 일정한 이상적인 저항). LED는 이런 직선이 아니다 → Lab 3 led-vs-resistor"]


def draw_same_voltage(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2)
    labels = [f"{ohms} Ω" if ohms < 1000 else f"{ohms // 1000} kΩ" for ohms in SAME_VOLTAGE_RESISTORS_OHMS]
    currents = [_milliamperes(LECTURE_SUPPLY_VOLTS, ohms) for ohms in SAME_VOLTAGE_RESISTORS_OHMS]
    bars = left.bar(labels, currents)
    left.bar_label(bars, labels=[f"{current:.2f}" for current in currents])
    left.set_xlabel("Resistor")
    left.set_ylabel("Current at 3.3 V (mA)")
    left.set_title("Same 3.3 V, different resistors")
    resistances_ohms = np.linspace(100, 2000, 200)
    right.plot(resistances_ohms, _milliamperes(LECTURE_SUPPLY_VOLTS, resistances_ohms))
    for ohms in (330, 660):
        right.plot([ohms], [_milliamperes(LECTURE_SUPPLY_VOLTS, ohms)], marker="o", color="tab:red")
        right.annotate(f"{ohms} Ω → {_milliamperes(LECTURE_SUPPLY_VOLTS, ohms):.1f} mA",
                       (ohms, _milliamperes(LECTURE_SUPPLY_VOLTS, ohms)), textcoords="offset points", xytext=(10, 5))
    right.set_xlabel("Resistance (Ω)")
    right.set_ylabel("Current at 3.3 V (mA)")
    right.set_title("Double R → half I (curve, not a straight line)")
    right.set_ylim(bottom=0)
    right.grid(alpha=0.3)
    return [", ".join(f"{label} {current:.2f}mA" for label, current in zip(labels, currents)),
            f"330Ω → 660Ω: 저항 ×2, 전류 {currents[1]:.1f} → {currents[3]:.1f}mA (×1/2)",
            "오른쪽 곡선: 저항이 같은 양만큼 늘어도 전류가 줄어드는 양은 점점 작아진다 (반비례)"]


UNIT_SLIPS = (   # (설명, 전압 숫자, 저항 숫자, 결과를 읽은 배율) — 모두 '3.3V를 330Ω에 건다'를 계산하려던 것
    ("Correct: 3.3 V / 330 Ω", 3.3, 330.0, 1.0),
    ("330 Ω typed as 0.33 (kΩ number)", 3.3, 0.33, 1.0),
    ("3.3 V typed as 3300 (mV number)", 3300.0, 330.0, 1.0),
    ("0.01 A read as 0.01 mA", 3.3, 330.0, 1.0 / MILLI_PER_BASE),
)


def draw_unit_slips(figure: Figure) -> list[str]:
    axes = figure.subplots()
    correct = _milliamperes(UNIT_SLIPS[0][1], UNIT_SLIPS[0][2])
    labels, values, facts = [], [], []
    for description, voltage_number, resistance_number, reading_scale in UNIT_SLIPS:
        value = _milliamperes(voltage_number, resistance_number) * reading_scale
        labels.append(description)
        values.append(value)
        facts.append(f"{description}: {value:g} mA (정답의 {value / correct:g}배)")
    colors = ["tab:green"] + ["tab:red"] * (len(values) - 1)
    bars = axes.barh(labels, values, color=colors)
    axes.bar_label(bars, labels=[f"{value:g} mA (x{value / correct:g})" for value in values], padding=4)
    axes.set_xscale("log")
    axes.set_xlim(1e-3, 1e6)
    axes.invert_yaxis()
    axes.set_xlabel("Calculated current (mA, log scale)")
    axes.set_title("One missed unit conversion = a factor of 1000")
    return facts + ["가로축은 로그 눈금이다. 한 칸이 10배다. 단위 하나를 놓치면 세 칸(1000배)이 움직인다"]


def draw_resistor_power(figure: Figure) -> list[str]:
    axes = figure.subplots()
    voltages_volts = np.linspace(0.0, 10.0, 201)
    facts = []
    for resistance_ohms in (330, 100):
        power_milliwatts = voltages_volts ** 2 / resistance_ohms * MILLI_PER_BASE
        line, = axes.plot(voltages_volts, power_milliwatts, label=f"{resistance_ohms} Ω")
        limit_volts = math.sqrt(TYPICAL_RATING_WATTS * resistance_ohms)
        axes.plot([limit_volts], [TYPICAL_RATING_WATTS * MILLI_PER_BASE], marker="x", markersize=10, color=line.get_color())
        at_supply = LECTURE_SUPPLY_VOLTS ** 2 / resistance_ohms * MILLI_PER_BASE
        axes.plot([LECTURE_SUPPLY_VOLTS], [at_supply], marker="o", color=line.get_color())
        facts.append(f"{resistance_ohms}Ω: 3.3V에서 {at_supply:.1f}mW, 5V에서 {25 / resistance_ohms * 1000:.1f}mW, "
                     f"0.25W에 닿는 전압 {limit_volts:.2f}V")
    axes.axhline(TYPICAL_RATING_WATTS * MILLI_PER_BASE, color="black", linestyle="--", linewidth=1,
                 label="0.25 W rating (example)")
    axes.set_xlabel("Voltage across the resistor (V)")
    axes.set_ylabel("Power turned into heat (mW)")
    axes.set_title("P = V² / R grows with the square of the voltage")
    axes.set_xlim(0, 10)
    axes.set_ylim(0, 400)
    axes.grid(alpha=0.3)
    axes.legend()
    return facts + ["전압이 2배면 전력은 4배다. 같은 3.3V라도 저항이 작으면 열이 더 난다 (본문 12절)",
                    "0.25W는 본문의 예다. 실제 부품은 사양서의 정격과 주변 온도를 확인한다"]


QUIZ_OPTIONS_MILLIAMPERES = (0.5, 2.0, 20.0, 300.0)   # 본문 22절의 보기 ①~④


def draw_quiz(figure: Figure) -> list[str]:
    axes = figure.subplots()
    correct = _milliamperes(6.0, 300.0)
    for number, option in enumerate(QUIZ_OPTIONS_MILLIAMPERES, start=1):
        is_correct = math.isclose(option, correct)
        axes.plot([option], [0], marker="o", markersize=14 if is_correct else 9,
                  color="tab:green" if is_correct else "tab:gray")
        axes.annotate(f"({number}) {option:g} mA", (option, 0), textcoords="offset points", xytext=(0, 14), ha="center")
    axes.set_xscale("log")
    axes.set_xlim(0.1, 1000)
    axes.set_yticks([])
    axes.set_xlabel("Current (mA, log scale)")
    axes.set_title("Quiz: 6 V across 300 Ω — I = 6 / 300 = 0.02 A")
    return [f"정답: {correct:g}mA = {correct / 1000:g}A (③)"] + [
        f"보기 {option:g}mA는 정답의 {option / correct:g}배" for option in QUIZ_OPTIONS_MILLIAMPERES if option != correct]


FIGURES: dict[str, FigureEntry] = {
    "iv-lines": FigureEntry("08", "저항이 일정하면 전압과 전류는 어떤 모양의 관계인가? 330Ω과 1kΩ은 무엇이 다른가?",
                            draw_iv_lines, (7, 4.5)),
    "same-voltage": FigureEntry("05", "같은 3.3V에서 저항이 두 배가 되면 전류는 어떻게 되는가?", draw_same_voltage, (11, 4)),
    "unit-slips": FigureEntry("06", "단위 변환 하나를 놓치면 결과가 몇 배 달라지는가?", draw_unit_slips, (10, 3.5)),
    "resistor-power": FigureEntry("12", "전압이 올라가거나 저항이 작아지면 저항의 발열은 어떻게 되는가?",
                                  draw_resistor_power, (7, 4.5)),
    "quiz": FigureEntry("22", "보기들은 정답과 몇 배씩 차이 나는가?", draw_quiz, (8, 2.5)),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="옴의 법칙: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    calc = commands.add_parser("calc", help="두 값으로 나머지를 단계별로 계산")
    voltage = calc.add_mutually_exclusive_group()
    voltage.add_argument("--volts", type=float)
    voltage.add_argument("--millivolts", type=float)
    current = calc.add_mutually_exclusive_group()
    current.add_argument("--amperes", type=float)
    current.add_argument("--milliamperes", type=float)
    resistance = calc.add_mutually_exclusive_group()
    resistance.add_argument("--ohms", type=float)
    resistance.add_argument("--kiloohms", type=float)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "calc":
            print("\n".join(solve_ohms_law(options)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
