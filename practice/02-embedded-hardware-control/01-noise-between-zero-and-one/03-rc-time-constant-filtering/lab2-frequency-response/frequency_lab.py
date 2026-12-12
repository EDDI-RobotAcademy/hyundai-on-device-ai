"""Lab 2: RC 필터는 주파수마다 얼마나 통과시키는가 (본문 09, 10, 12, 19, 23, 24절).

명령:
  calc --ohms R --microfarads C --hertz f [f ...] [--noise-volts A]
        fc, 주파수마다 저역통과·고역통과 진폭 비율(%, dB), 저역통과 출력의 시간 지연.
        --noise-volts를 주면 그 진폭의 정현파가 필터 뒤에 얼마나 남는지도 출력한다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

단일 주파수 정현파에 대한 이상적인 무부하 RC의 이론값이다. 실제 잡음은 여러 주파수가 섞여 있다 (본문 10절).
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
sys.path.insert(0, str(LESSON / "lab1-time-constant"))
sys.path.insert(1, str(LESSON.parent / "01-voltage-current-resistance" / "lab1-ohms-law"))
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from rc_model import (LECTURE_CAPACITANCE_FARADS, LECTURE_RESISTANCE_OHMS, MICRO_PER_BASE, MILLI_PER_BASE,  # noqa: E402
                      cutoff_hertz, highpass_ratio, lowpass_lag_seconds, lowpass_ratio, require_positive)

DEFAULT_OUTPUT = HERE / "figures"
LECTURE_CUTOFF_HERTZ = cutoff_hertz(LECTURE_RESISTANCE_OHMS, LECTURE_CAPACITANCE_FARADS)
LECTURE_FREQUENCIES_HERTZ = (0.5, LECTURE_CUTOFF_HERTZ, 50.0)    # 본문 10절 표
LECTURE_NOISE_VOLTS = 0.2                                        # 본문 10절: 50Hz 잡음 0.2V
QUIZ_RESISTANCES_OHMS = (1000.0, 3300.0, 10000.0)
MAXIMUM_FREQUENCIES = 20


def decibels(ratio: float) -> float:
    return 20 * math.log10(ratio) if ratio > 0 else float("-inf")


def calc_report(resistance_ohms: float, capacitance_farads: float, frequencies_hertz: Sequence[float],
                noise_volts: float | None = None) -> list[str]:
    if not 1 <= len(frequencies_hertz) <= MAXIMUM_FREQUENCIES:
        raise ValueError(f"주파수는 1 ~ {MAXIMUM_FREQUENCIES}개")
    for frequency in frequencies_hertz:
        if not math.isfinite(frequency) or frequency < 0:
            raise ValueError(f"주파수는 0 이상의 유한한 숫자여야 한다: {frequency}")
    if noise_volts is not None:
        require_positive(noise_volts=noise_volts)
    cutoff = cutoff_hertz(resistance_ohms, capacitance_farads)
    lines = [f"RC = {number_text(resistance_ohms)} Ω × {number_text(capacitance_farads * MICRO_PER_BASE)} µF"
             f" = {number_text(resistance_ohms * capacitance_farads * MILLI_PER_BASE)} ms",
             f"fc = 1 / (2π × RC) = {number_text(cutoff)} Hz",
             "주파수 | 저역통과 진폭 | 고역통과 진폭 | 저역통과 지연"]
    for frequency in frequencies_hertz:
        low = float(lowpass_ratio(frequency, cutoff))
        high = float(highpass_ratio(frequency, cutoff))
        lag = f"{number_text(lowpass_lag_seconds(frequency, cutoff) * MILLI_PER_BASE)} ms" if frequency > 0 else "-"
        line = (f"  {number_text(frequency)} Hz | {low:.1%} ({decibels(low):.1f} dB) | {high:.1%} ({decibels(high):.1f} dB) | {lag}")
        if noise_volts is not None:
            line += f" | {number_text(noise_volts)} V → {number_text(noise_volts * low)} V"
        lines.append(line)
    return lines


# --- 그림 ---
def draw_bode_lowpass(figure: Figure) -> list[str]:
    axes = figure.subplots()
    frequencies = np.logspace(-2, 3, 500)
    ratios = lowpass_ratio(frequencies, LECTURE_CUTOFF_HERTZ)
    axes.plot(frequencies, ratios * 100, linewidth=2.5, label="RC low-pass (3.3 kΩ, 10 µF)")
    axes.axhline(100 / math.sqrt(2), color="gray", linestyle=":", label="70.7 % (-3 dB)")
    axes.axvline(LECTURE_CUTOFF_HERTZ, color="gray", linestyle="--")
    facts = []
    for frequency in LECTURE_FREQUENCIES_HERTZ:
        ratio = float(lowpass_ratio(frequency, LECTURE_CUTOFF_HERTZ))
        axes.plot([frequency], [ratio * 100], marker="o", color="black")
        axes.annotate(f"{number_text(frequency)} Hz → {ratio:.1%}", (frequency, ratio * 100), textcoords="offset points",
                      xytext=(8, 4), fontsize=9)
        facts.append(f"{number_text(frequency)}Hz: {ratio:.1%} ({decibels(ratio):.1f}dB)")
    axes.set_xscale("log")
    axes.set_yscale("log")
    axes.set_ylim(0.5, 150)
    axes.set_xlabel("Frequency (Hz, log scale)")
    axes.set_ylabel("Output amplitude / input amplitude (%, log)")
    axes.set_title(f"No cliff at fc = {LECTURE_CUTOFF_HERTZ:.2f} Hz: above it, 10x frequency → about 1/10 amplitude")
    axes.grid(alpha=0.3, which="both")
    axes.legend(loc="lower left")
    tenfold = float(lowpass_ratio(48.2, LECTURE_CUTOFF_HERTZ)) / float(lowpass_ratio(482.0, LECTURE_CUTOFF_HERTZ))
    return facts + [f"48.2Hz와 482Hz의 비율 차이는 {tenfold:.2f}배: 차단 주파수 위에서는 주파수가 10배면 진폭이 약 1/10 (1차 필터)",
                    "차단 주파수를 넘어도 0이 되지 않는다 (본문 09, 23절)"]


def draw_three_sines(figure: Figure) -> list[str]:
    panels = figure.subplots(3, 1)
    facts = []
    for axes, frequency in zip(panels, LECTURE_FREQUENCIES_HERTZ):
        period = 1 / frequency
        elapsed = np.linspace(0, 3 * period, 1500)
        ratio = float(lowpass_ratio(frequency, LECTURE_CUTOFF_HERTZ))
        lag = lowpass_lag_seconds(frequency, LECTURE_CUTOFF_HERTZ)
        axes.plot(elapsed * MILLI_PER_BASE, np.sin(2 * math.pi * frequency * elapsed), color="tab:blue", alpha=0.6, label="input (1 V)")
        axes.plot(elapsed * MILLI_PER_BASE, ratio * np.sin(2 * math.pi * frequency * (elapsed - lag)), color="tab:orange",
                  linewidth=2.5, label="output (steady state)")
        axes.set_ylim(-1.3, 1.3)
        axes.set_ylabel("V")
        axes.set_title(f"{number_text(frequency)} Hz: amplitude {ratio:.1%}, delayed {number_text(lag * MILLI_PER_BASE)} ms",
                       fontsize=10)
        axes.grid(alpha=0.3)
        facts.append(f"{number_text(frequency)}Hz: 진폭 {ratio:.1%}, 출력이 {number_text(lag * MILLI_PER_BASE)}ms 늦다")
    panels[0].legend(loc="upper right", fontsize=8)
    panels[-1].set_xlabel("Time (ms) — three periods each")
    noise_left = LECTURE_NOISE_VOLTS * float(lowpass_ratio(50.0, LECTURE_CUTOFF_HERTZ))
    return facts + [f"50Hz 잡음 0.2V → 약 {noise_left:.3f}V (본문 10절의 0.019V)",
                    "느린 신호도 조금 늦게 나온다. 필터는 잡음만 줄이는 것이 아니라 지연도 만든다 (본문 11절)"]


def draw_lowpass_vs_highpass(figure: Figure) -> list[str]:
    axes = figure.subplots()
    frequencies = np.logspace(-2, 3, 500)
    axes.plot(frequencies, lowpass_ratio(frequencies, LECTURE_CUTOFF_HERTZ) * 100, linewidth=2.5,
              label="low-pass (output across C)", color="tab:orange")
    axes.plot(frequencies, highpass_ratio(frequencies, LECTURE_CUTOFF_HERTZ) * 100, linewidth=2.5,
              label="high-pass (output across R)", color="tab:purple")
    axes.axvline(LECTURE_CUTOFF_HERTZ, color="gray", linestyle="--")
    axes.axhline(100 / math.sqrt(2), color="gray", linestyle=":")
    axes.set_xscale("log")
    axes.set_ylim(0, 105)
    axes.set_xlabel("Frequency (Hz, log scale)")
    axes.set_ylabel("Output amplitude / input amplitude (%)")
    axes.set_title("Same R and C, different output point: the curves are mirror images around fc")
    axes.grid(alpha=0.3, which="both")
    axes.legend()
    facts = []
    for frequency in (0.0, 0.5, LECTURE_CUTOFF_HERTZ, 50.0):
        facts.append(f"{number_text(frequency)}Hz: 저역 {float(lowpass_ratio(frequency, LECTURE_CUTOFF_HERTZ)):.1%},"
                     f" 고역 {float(highpass_ratio(frequency, LECTURE_CUTOFF_HERTZ)):.1%}")
    return facts + ["두 곡선은 fc에서 70.7%로 만난다. 고역통과는 직류(0Hz)를 0%로 만든다 (본문 12절)"]


def draw_resistor_moves_cutoff(figure: Figure) -> list[str]:
    axes = figure.subplots()
    frequencies = np.logspace(-2, 3, 500)
    facts = []
    for resistance in QUIZ_RESISTANCES_OHMS:
        cutoff = cutoff_hertz(resistance, LECTURE_CAPACITANCE_FARADS)
        line = axes.plot(frequencies, lowpass_ratio(frequencies, cutoff) * 100, linewidth=2.5,
                         label=f"R = {number_text(resistance / 1000)} kΩ → fc = {number_text(cutoff)} Hz")[0]
        axes.axvline(cutoff, color=line.get_color(), linestyle=":")
        left = float(lowpass_ratio(50.0, cutoff))
        tau_milliseconds = resistance * LECTURE_CAPACITANCE_FARADS * MILLI_PER_BASE
        facts.append(f"R {number_text(resistance / 1000)}kΩ: fc {number_text(cutoff)}Hz, 50Hz 잡음 {left:.1%} 남음,"
                     f" 95% 응답 {number_text(-tau_milliseconds * math.log(0.05))}ms")
    axes.axvline(50.0, color="tab:red", linestyle="--", label="50 Hz noise")
    axes.set_xscale("log")
    axes.set_yscale("log")
    axes.set_ylim(0.5, 150)
    axes.set_xlabel("Frequency (Hz, log scale)")
    axes.set_ylabel("Amplitude ratio (%, log)")
    axes.set_title("C = 10 µF fixed: a bigger R moves fc down (quiz option ② is wrong)")
    axes.grid(alpha=0.3, which="both")
    axes.legend(fontsize=8, loc="lower left")
    return facts + ["R을 키우면 fc가 낮아져 잡음은 더 줄지만 응답은 느려진다. 둘을 함께 봐야 한다 (본문 08, 24절)"]


FIGURES: dict[str, FigureEntry] = {
    "bode-lowpass": FigureEntry("09, 10, 23", "fc를 넘으면 진폭이 갑자기 0이 되는가?", draw_bode_lowpass, (9, 5)),
    "three-sines": FigureEntry("10, 11", "0.5Hz, 4.82Hz, 50Hz 정현파는 필터 뒤에 얼마나, 얼마나 늦게 남는가?", draw_three_sines, (10, 7)),
    "lowpass-vs-highpass": FigureEntry("12", "같은 R·C로 만든 저역통과와 고역통과는 무엇이 반대인가?", draw_lowpass_vs_highpass, (9, 5)),
    "resistor-moves-cutoff": FigureEntry("08, 24", "R을 키우면 fc는 올라가는가, 내려가는가?", draw_resistor_moves_cutoff, (9, 5)),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RC 필터의 주파수 응답: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    calc = commands.add_parser("calc", help="fc와 주파수별 진폭 비율")
    calc.add_argument("--ohms", type=float, required=True)
    calc.add_argument("--microfarads", type=float, required=True)
    calc.add_argument("--hertz", type=float, nargs="+", required=True)
    calc.add_argument("--noise-volts", type=float)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "calc":
            print("\n".join(calc_report(options.ohms, options.microfarads / MICRO_PER_BASE, options.hertz, options.noise_volts)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
