"""Lab 2: 얼마나 세밀하게 — 비트 수, LSB, 코드, 양자화 오차, SAR, 기준 전압 (본문 09~14, 16, 22절).

명령:
  convert --volts V [V ...] [--reference-volts 3.3] [--bits 12] [--sar]
        전압 → 코드 → 구간 가운데 전압과 차이 (본문 22절 형식). --sar이면 비교 과정도 보인다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

이상적인 ADC 모델의 계산이다. 실제 칩의 변환식·보정은 데이터시트에 따른다. 장치에 접근하지 않는다.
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
LESSON = HERE.parent
sys.path.insert(0, str(LESSON / "lab1-sampling-and-aliasing"))
sys.path.insert(1, str(LESSON.parent / "01-voltage-current-resistance" / "lab1-ohms-law"))
from adc_model import (LECTURE_BITS, LECTURE_REFERENCE_VOLTS, MILLI_PER_BASE, code_count, ideal_code,  # noqa: E402
                       lsb_volts, midpoint_volts, successive_approximation)
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MAXIMUM_VOLTAGES = 20
TABLE_BITS = (8, 10, 12, 16)            # 본문 11절 표
SAR_EXAMPLE_VOLTS = 1.0
SAR_EXAMPLE_BITS = 8
COMPARE_REFERENCES_VOLTS = (3.3, 3.0)   # 본문 16절


def convert_report(voltages: Sequence[float], reference_volts: float = LECTURE_REFERENCE_VOLTS, bits: int = LECTURE_BITS,
                   show_sar: bool = False) -> list[str]:
    if not 1 <= len(voltages) <= MAXIMUM_VOLTAGES:
        raise ValueError(f"전압은 1~{MAXIMUM_VOLTAGES}개: {len(voltages)}개")
    if not all(math.isfinite(volts) for volts in voltages):
        raise ValueError("전압은 유한한 숫자여야 한다")
    step = lsb_volts(reference_volts, bits)
    largest = code_count(bits) - 1
    lines = [f"{bits}비트: 코드 {code_count(bits)}개 (0 ~ {largest}), 범위 0 ~ {number_text(reference_volts)} V"]
    for volts in voltages:
        code = ideal_code(volts, reference_volts, bits)
        restored = float(midpoint_volts(code, reference_volts, bits))
        difference = restored - volts
        line = (f"{volts:.3f} V →{code:4d}   구간 가운데 {restored:.5f} V, 차이 {difference * MILLI_PER_BASE:+.3f} mV"
                f" ({difference / step:+.2f} LSB)")
        if volts >= reference_volts or volts < 0:
            line += "  ← 범위 끝에 붙음(포화). 실제 전압은 이 코드로 알 수 없다"
        lines.append(line)
        if show_sar:
            steps = [f"{trial}{'✓' if kept else '✗'}" for trial, kept in successive_approximation(volts, reference_volts, bits)]
            lines.append(f"    SAR 비교: {' → '.join(steps)}")
    lines.append(f"1 LSB = {step * MILLI_PER_BASE:.3f} mV")
    return lines


# --- 그림 ---
def draw_staircase(figure: Figure) -> list[str]:
    axes = figure.subplots()
    inputs = np.linspace(0, LECTURE_REFERENCE_VOLTS, 2000, endpoint=False)
    axes.plot(inputs, inputs, color="black", linestyle=":", label="ideal (no quantization)")
    facts = []
    for bits, color in ((3, "tab:red"), (8, "tab:blue")):
        restored = midpoint_volts(ideal_code(inputs, LECTURE_REFERENCE_VOLTS, bits), LECTURE_REFERENCE_VOLTS, bits)
        axes.plot(inputs, restored, color=color, linewidth=2, label=f"{bits}-bit: {code_count(bits)} steps")
        facts.append(f"{bits}비트: 코드 {code_count(bits)}개, 한 칸 {number_text(lsb_volts(LECTURE_REFERENCE_VOLTS, bits) * MILLI_PER_BASE)}mV")
    axes.set_xlabel("Input voltage (V)")
    axes.set_ylabel("Voltage restored from the code (V)")
    axes.set_title("3-bit vs 8-bit: same range, different step size")
    axes.legend()
    axes.grid(alpha=0.3)
    return facts + ["비트가 늘면 이상적 계단이 촘촘해진다. 실제 정확도까지 같은 비율로 좋아진다는 뜻은 아니다 (본문 09, 18절)"]


def draw_lsb_by_bits(figure: Figure) -> list[str]:
    axes = figure.subplots()
    steps = [lsb_volts(LECTURE_REFERENCE_VOLTS, bits) * MILLI_PER_BASE for bits in TABLE_BITS]
    bars = axes.bar([f"{bits}-bit\n{code_count(bits)} codes" for bits in TABLE_BITS], steps, color="tab:blue")
    for bar, step in zip(bars, steps):
        axes.text(bar.get_x() + bar.get_width() / 2, step * 1.15, f"{step:.3f} mV", ha="center", fontsize=9)
    axes.set_yscale("log")
    axes.set_ylim(0.02, 40)
    axes.set_ylabel("1 LSB on 0 – 3.3 V (mV, log scale)")
    axes.set_title("Each extra bit halves the ideal step")
    axes.grid(alpha=0.3, axis="y")
    facts = [f"{bits}비트: {code_count(bits)}단계, 1 LSB {step:.3f}mV" for bits, step in zip(TABLE_BITS, steps)]
    return facts + ["12비트 최대 코드는 4095. 4096은 '코드의 개수'다 (본문 10절)"]


def draw_quantization_error(figure: Figure) -> list[str]:
    staircase, error_axes = figure.subplots(2, 1, sharex=True)
    bits = 3
    step = lsb_volts(LECTURE_REFERENCE_VOLTS, bits)
    inputs = np.linspace(0, LECTURE_REFERENCE_VOLTS, 3000, endpoint=False)
    restored = midpoint_volts(ideal_code(inputs, LECTURE_REFERENCE_VOLTS, bits), LECTURE_REFERENCE_VOLTS, bits)
    staircase.plot(inputs, inputs, color="black", linestyle=":")
    staircase.plot(inputs, restored, color="tab:red", linewidth=2)
    staircase.set_ylabel("Restored (V)")
    staircase.set_title("3-bit ADC, each code restored to the middle of its interval")
    error = (restored - inputs) / step
    error_axes.plot(inputs, error, color="tab:purple", linewidth=2)
    for limit in (-0.5, 0.5):
        error_axes.axhline(limit, color="gray", linestyle="--")
    error_axes.set_ylabel("Restored - input (LSB)")
    error_axes.set_xlabel("Input voltage (V)")
    error_axes.set_ylim(-0.8, 0.8)
    for axes in (staircase, error_axes):
        axes.grid(alpha=0.3)
    return [f"3비트 1 LSB = {number_text(step)}V. 오차는 {error.min():+.2f} ~ {error.max():+.2f} LSB 사이의 톱니",
            "이상적인 균등 양자화에서 가운데 값으로 되돌리면 최대 약 ±0.5 LSB (본문 13절)",
            "실제 ADC는 잡음·오프셋·비선형성 때문에 이보다 클 수 있다 (Lab 3)"]


def draw_sar_search(figure: Figure) -> list[str]:
    axes = figure.subplots()
    step = lsb_volts(LECTURE_REFERENCE_VOLTS, SAR_EXAMPLE_BITS)
    trials = successive_approximation(SAR_EXAMPLE_VOLTS, LECTURE_REFERENCE_VOLTS, SAR_EXAMPLE_BITS)
    numbers = np.arange(1, len(trials) + 1)
    trial_volts = [trial * step for trial, _ in trials]
    axes.axhline(SAR_EXAMPLE_VOLTS, color="black", linewidth=2, label="input 1.0 V")
    axes.plot(numbers, trial_volts, color="gray", alpha=0.5)
    for number, (trial, kept), volts in zip(numbers, trials, trial_volts):
        axes.plot(number, volts, "o", markersize=9, color="tab:green" if kept else "tab:red")
        axes.annotate(f"{trial}\n{'keep' if kept else 'drop'}", (number, volts), textcoords="offset points",
                      xytext=(0, 10 if kept else -28), ha="center", fontsize=8)
    axes.set_xticks(numbers)
    axes.set_xlabel("Comparison number (bit 7 → bit 0)")
    axes.set_ylabel("Trial code × LSB (V)")
    axes.set_ylim(0, 2.0)
    axes.set_title("SAR: try each bit from the top, keep it if the input is still higher")
    axes.legend(loc="upper right")
    axes.grid(alpha=0.3)
    final = max([trial for trial, kept in trials if kept], default=0)
    return [f"1.0V를 8비트로: 시험 코드 {', '.join(f'{trial}{chr(10003) if kept else chr(10007)}' for trial, kept in trials)}",
            f"8번 비교 뒤 코드 {final} (내림 계산 {ideal_code(SAR_EXAMPLE_VOLTS, LECTURE_REFERENCE_VOLTS, SAR_EXAMPLE_BITS)}과 같다)",
            "비교 횟수 = 비트 수. 범위를 절반씩 좁혀 간다. 실제 칩 내부 회로를 그린 것은 아니다 (본문 14절)"]


def draw_reference_changes_code(figure: Figure) -> list[str]:
    same_input, same_code = figure.subplots(1, 2)
    facts = []
    codes = [ideal_code(1.65, reference, LECTURE_BITS) for reference in COMPARE_REFERENCES_VOLTS]
    labels = [f"range 0 – {number_text(reference)} V" for reference in COMPARE_REFERENCES_VOLTS]
    bars = same_input.bar(labels, codes, color=["tab:blue", "tab:orange"])
    for bar, code in zip(bars, codes):
        same_input.text(bar.get_x() + bar.get_width() / 2, code + 60, str(code), ha="center")
    same_input.set_ylim(0, 4095)
    same_input.set_ylabel("12-bit code")
    same_input.set_title("Same input 1.65 V → different codes", fontsize=10)
    for reference, code in zip(COMPARE_REFERENCES_VOLTS, codes):
        facts.append(f"1.65V, 범위 0~{number_text(reference)}V → 코드 {code}")
    readings = [float(midpoint_volts(2048, reference, LECTURE_BITS)) for reference in COMPARE_REFERENCES_VOLTS]
    bars = same_code.bar(labels, readings, color=["tab:blue", "tab:orange"])
    for bar, volts in zip(bars, readings):
        same_code.text(bar.get_x() + bar.get_width() / 2, volts + 0.04, f"{volts:.3f} V", ha="center")
    same_code.set_ylim(0, 2.0)
    same_code.set_ylabel("Voltage (V)")
    same_code.set_title("Same code 2048 → different voltages", fontsize=10)
    for reference, volts in zip(COMPARE_REFERENCES_VOLTS, readings):
        facts.append(f"코드 2048을 범위 0~{number_text(reference)}V로 해석 → {volts:.3f}V")
    return facts + ["코드만 보고 전압을 단정할 수 없다. 기준 전압·감쇠·보정 설정을 함께 알아야 한다 (본문 16절)"]


FIGURES: dict[str, FigureEntry] = {
    "staircase-3-vs-8": FigureEntry("09", "같은 0~3.3V를 3비트와 8비트로 나누면 계단은?", draw_staircase, (9, 5)),
    "lsb-by-bits": FigureEntry("10, 11", "8·10·12·16비트에서 1 LSB는 몇 mV인가?", draw_lsb_by_bits, (9, 5)),
    "quantization-error": FigureEntry("13", "코드 구간의 가운데로 되돌리면 오차는 얼마나 남는가?", draw_quantization_error, (9, 6)),
    "sar-search": FigureEntry("14", "SAR ADC는 1.0V의 8비트 코드를 어떤 순서로 찾는가?", draw_sar_search, (10, 5)),
    "reference-changes-code": FigureEntry("16", "기준 범위가 3.3V와 3.0V일 때 같은 전압·같은 코드는?", draw_reference_changes_code, (10, 4.5)),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="양자화와 LSB: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    convert = commands.add_parser("convert", help="전압 → 코드 → 되돌린 전압")
    convert.add_argument("--volts", type=float, nargs="+", required=True)
    convert.add_argument("--reference-volts", type=float, default=LECTURE_REFERENCE_VOLTS)
    convert.add_argument("--bits", type=int, default=LECTURE_BITS)
    convert.add_argument("--sar", action="store_true", help="SAR 비교 과정도 보인다")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "convert":
            print("\n".join(convert_report(options.volts, options.reference_volts, options.bits, options.sar)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
