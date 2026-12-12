"""Lab 3: 12비트라고 정확도가 12비트는 아니다 — 포화, 반복 측정의 흔들림, 오프셋·이득·비선형, 보정 (본문 15, 17~19절).

명령:
  calibrate --low-code C --low-volts V --high-code C --high-volts V [--code C ...]
        2점 보정 직선과, 주어진 코드를 보정 전(이상적 3.3V/4096)·보정 후 전압으로 바꾼 값
  repeat --volts V [--noise-millivolts N] [--count K] [--seed S]
        같은 전압을 K번 읽은 합성 코드의 평균·표준편차·범위 (잡음만 있는 이상적 ADC)
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

오차·잡음 값은 설명용 가정이고(error_model.py), 코드는 합성 데이터다. 실제 ADC나 핀에 접근하지 않는다.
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
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(LESSON / "lab1-sampling-and-aliasing"))
sys.path.insert(2, str(LESSON.parent / "01-voltage-current-resistance" / "lab1-ohms-law"))
from adc_model import LECTURE_BITS, LECTURE_REFERENCE_VOLTS, MILLI_PER_BASE, ideal_code, lsb_volts, midpoint_volts  # noqa: E402
from error_model import EXAMPLE_ERRORS, AdcErrors, imperfect_codes  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MAXIMUM_CODES = 20
MAXIMUM_REPEATS = 100_000
DEFAULT_SEED = 7
CALIBRATION_POINTS_VOLTS = (0.3, 3.0)    # 알려진 기준 입력 두 개 (설명용)
LARGEST_CODE = 2 ** LECTURE_BITS - 1
IDEAL_VOLTS_PER_CODE = lsb_volts(LECTURE_REFERENCE_VOLTS, LECTURE_BITS)


def fit_line(low_code: int, low_volts: float, high_code: int, high_volts: float) -> tuple[float, float]:
    for name, value in (("low_volts", low_volts), ("high_volts", high_volts)):
        if not math.isfinite(value):
            raise ValueError(f"{name}는 유한한 숫자여야 한다: {value}")
    if not 0 <= low_code < high_code or not low_volts < high_volts:
        raise ValueError("0 ≤ low_code < high_code, low_volts < high_volts 여야 한다")
    slope = (high_volts - low_volts) / (high_code - low_code)
    return slope, low_volts - slope * low_code


def calibrate_report(low_code: int, low_volts: float, high_code: int, high_volts: float,
                     codes: Sequence[int] = ()) -> list[str]:
    slope, offset = fit_line(low_code, low_volts, high_code, high_volts)
    lines = [f"보정 직선: 전압 = {slope * MILLI_PER_BASE:.5f} mV × 코드 {offset * MILLI_PER_BASE:+.2f} mV",
             f"이상적 0~3.3V·12비트 모델의 기울기 {IDEAL_VOLTS_PER_CODE * MILLI_PER_BASE:.5f} mV/코드와 비교: "
             f"{slope / IDEAL_VOLTS_PER_CODE:.4f}배"]
    if len(codes) > MAXIMUM_CODES:
        raise ValueError(f"코드는 최대 {MAXIMUM_CODES}개")
    for code in codes:
        if not 0 <= code <= LARGEST_CODE:
            raise ValueError(f"12비트 코드는 0~{LARGEST_CODE}: {code}")
        plain = float(midpoint_volts(code, LECTURE_REFERENCE_VOLTS, LECTURE_BITS))
        note = "  ← 범위 끝 코드: 보정해도 실제 전압은 알 수 없다" if code in (0, LARGEST_CODE) else ""
        lines.append(f"코드 {code}: 보정 전 {plain:.4f} V → 보정 후 {slope * code + offset:.4f} V{note}")
    lines.append("두 점 사이의 휨(비선형성)은 직선 보정으로 없어지지 않는다. 온도·전원이 바뀌면 다시 확인한다 (본문 19절)")
    return lines


def repeat_report(volts: float, noise_millivolts: float = 2.0, count: int = 200, seed: int = DEFAULT_SEED) -> list[str]:
    if not math.isfinite(volts) or not math.isfinite(noise_millivolts) or noise_millivolts < 0:
        raise ValueError("전압은 유한한 숫자, 잡음은 0 이상이어야 한다")
    if not 1 <= count <= MAXIMUM_REPEATS:
        raise ValueError(f"count는 1~{MAXIMUM_REPEATS}: {count}")
    errors = AdcErrors(noise_volts=noise_millivolts / MILLI_PER_BASE)
    codes = imperfect_codes(np.full(count, volts), errors, LECTURE_REFERENCE_VOLTS, LECTURE_BITS, np.random.default_rng(seed))
    values, counts = np.unique(codes, return_counts=True)
    common = sorted(zip(counts, values), reverse=True)[:5]
    return [f"합성 데이터: {number_text(volts)} V + 잡음 σ {number_text(noise_millivolts)} mV, {count}번 읽음 (seed {seed})",
            f"처음 8개: {', '.join(map(str, codes[:8]))}",
            f"평균 {codes.mean():.2f}, 표준편차 {codes.std():.2f} 코드 ({codes.std() * IDEAL_VOLTS_PER_CODE * MILLI_PER_BASE:.2f} mV),"
            f" 범위 {codes.min()} ~ {codes.max()}",
            "자주 나온 코드: " + ", ".join(f"{value}({number})" for number, value in common),
            f"잡음이 없다면 늘 {ideal_code(volts, LECTURE_REFERENCE_VOLTS, LECTURE_BITS)}. 흔들림만으로 센서 고장이라 단정하지 않는다 (본문 17절)"]


# --- 그림 ---
def draw_saturation(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 2, 1000)
    volts = 2.1 + 1.9 * np.sin(2 * np.pi * elapsed)
    codes = ideal_code(volts, LECTURE_REFERENCE_VOLTS, LECTURE_BITS)
    restored = midpoint_volts(codes, LECTURE_REFERENCE_VOLTS, LECTURE_BITS)
    axes.plot(elapsed, volts, color="tab:blue", linewidth=2, label="input voltage (synthetic, up to 4.0 V)")
    axes.plot(elapsed, restored, color="tab:red", linewidth=2, label="voltage read back from the 12-bit code")
    axes.axhspan(LECTURE_REFERENCE_VOLTS, 4.3, color="tab:red", alpha=0.08,
                 label="above the ADC range: code stuck at 4095 (pin rating is a separate question)")
    axes.set_xlabel("Time (s)")
    axes.set_ylabel("Voltage (V)")
    axes.set_ylim(0, 4.3)
    axes.set_title("Saturation: the code cannot go above the top of the range")
    axes.legend(loc="lower left", fontsize=8)
    axes.grid(alpha=0.3)
    stuck = float(np.mean(codes == LARGEST_CODE))
    return [f"입력 최대 {volts.max():.2f}V, 코드로 되돌린 최대 {restored.max():.3f}V",
            f"시간의 {stuck:.0%} 동안 코드가 4095에 붙어 있다. 그동안 실제로 얼마나 높았는지는 코드로 알 수 없다",
            "포화는 측정의 문제, 핀 절대 최대 정격 초과는 손상의 문제다. 실물에서는 데이터시트와 보드 회로부터 확인한다 (본문 15절)"]


def draw_repeated_readings(figure: Figure) -> list[str]:
    sequence_axes, histogram_axes = figure.subplots(1, 2, gridspec_kw={"width_ratios": [1.6, 1]})
    count = 500
    errors = AdcErrors(noise_volts=0.002)
    codes = imperfect_codes(np.full(count, 1.65), errors, LECTURE_REFERENCE_VOLTS, LECTURE_BITS, np.random.default_rng(DEFAULT_SEED))
    sequence_axes.plot(np.arange(count), codes, ".", markersize=3)
    sequence_axes.axhline(2048, color="black", linestyle="--", label="noise-free code 2048")
    sequence_axes.set_xlabel("Reading number")
    sequence_axes.set_ylabel("12-bit code")
    sequence_axes.set_title("Fixed 1.65 V read 500 times (σ 2 mV noise)", fontsize=10)
    sequence_axes.legend(fontsize=8)
    values, counts = np.unique(codes, return_counts=True)
    histogram_axes.barh(values, counts, color="tab:blue")
    histogram_axes.set_xlabel("How many times")
    histogram_axes.set_title("Distribution", fontsize=10)
    histogram_axes.set_ylim(sequence_axes.get_ylim())
    for axes in (sequence_axes, histogram_axes):
        axes.grid(alpha=0.3)
    return [f"처음 6개: {', '.join(map(str, codes[:6]))} (합성 데이터, seed {DEFAULT_SEED})",
            f"평균 {codes.mean():.2f}, 표준편차 {codes.std():.2f} 코드, 범위 {codes.min()} ~ {codes.max()}",
            "1.65V는 코드 2047과 2048의 경계에 있어, 잡음이 섞이면 평균이 2048보다 약 0.5 아래(2047.5 근처)로 나온다",
            "잡음 2mV는 약 2.5 LSB. 12비트의 마지막 몇 비트는 이 조건에서 잡음에 묻힌다 (본문 17, 18절)"]


def draw_error_types(figure: Figure) -> list[str]:
    transfer, difference = figure.subplots(2, 1, sharex=True)
    inputs = np.linspace(0, 3.2, 600)     # 3.3V 근처는 오프셋 때문에 포화되므로 뺀다 (포화는 saturation 그림)
    kinds =(("ideal", AdcErrors()), ("offset +30 mV", AdcErrors(offset_volts=0.030)),
             ("gain 0.97", AdcErrors(gain=0.97)), ("bow 20 mV (nonlinear)", AdcErrors(bow_volts=0.020)))
    facts = []
    for label, errors in kinds:
        read = midpoint_volts(imperfect_codes(inputs, errors, LECTURE_REFERENCE_VOLTS, LECTURE_BITS), LECTURE_REFERENCE_VOLTS,
                              LECTURE_BITS)
        transfer.plot(inputs, read, linewidth=1.8, label=label)
        difference.plot(inputs, (read - inputs) * MILLI_PER_BASE, linewidth=1.8)
        if label != "ideal":
            at = [float((midpoint_volts(imperfect_codes(np.array([volts]), errors, LECTURE_REFERENCE_VOLTS, LECTURE_BITS),
                                        LECTURE_REFERENCE_VOLTS, LECTURE_BITS) - volts)[0]) * MILLI_PER_BASE for volts in (0.1, 1.65, 3.0)]
            facts.append(f"{label}: 0.1V에서 {at[0]:+.1f}mV, 1.65V에서 {at[1]:+.1f}mV, 3.0V에서 {at[2]:+.1f}mV")
    transfer.set_ylabel("Read back (V)")
    transfer.set_title("Four ADCs with the same 12 bits (error sizes are illustrative)")
    transfer.legend(fontsize=8)
    difference.set_ylabel("Read - input (mV)")
    difference.set_xlabel("Input voltage (V)")
    for axes in (transfer, difference):
        axes.grid(alpha=0.3)
    return facts + ["오프셋은 전체가 같은 만큼, 이득은 입력에 비례해서, 비선형은 구간마다 다르게 어긋난다 (본문 18절)",
                    "세 경우 모두 12비트(1 LSB 약 0.8mV)이지만 오차는 가장 큰 곳에서 20~90mV다. 분해능과 정확도는 다르다"]


def draw_two_point_calibration(figure: Figure) -> list[str]:
    axes = figure.subplots()
    plain_errors = AdcErrors(EXAMPLE_ERRORS.offset_volts, EXAMPLE_ERRORS.gain, EXAMPLE_ERRORS.bow_volts)
    inputs = np.linspace(0.1, 3.2, 600)
    codes = imperfect_codes(inputs, plain_errors, LECTURE_REFERENCE_VOLTS, LECTURE_BITS)
    reference_codes = imperfect_codes(np.array(CALIBRATION_POINTS_VOLTS), plain_errors, LECTURE_REFERENCE_VOLTS, LECTURE_BITS)
    slope, offset = fit_line(int(reference_codes[0]), CALIBRATION_POINTS_VOLTS[0], int(reference_codes[1]), CALIBRATION_POINTS_VOLTS[1])
    before = (midpoint_volts(codes, LECTURE_REFERENCE_VOLTS, LECTURE_BITS) - inputs) * MILLI_PER_BASE
    after = (slope * codes + offset - inputs) * MILLI_PER_BASE
    axes.plot(inputs, before, linewidth=2, label="before: code × 3.3 V / 4096")
    axes.plot(inputs, after, linewidth=2, label="after two-point calibration")
    for volts in CALIBRATION_POINTS_VOLTS:
        axes.axvline(volts, color="gray", linestyle=":")
    axes.text(CALIBRATION_POINTS_VOLTS[0] + 0.03, before.min() * 0.9, "known 0.3 V", fontsize=8, color="gray")
    axes.text(CALIBRATION_POINTS_VOLTS[1] - 0.6, before.min() * 0.9, "known 3.0 V", fontsize=8, color="gray")
    axes.axhline(0, color="black", linewidth=0.8)
    axes.set_xlabel("True input voltage (V)")
    axes.set_ylabel("Error (mV)")
    axes.set_title("Example ADC (offset +30 mV, gain 0.97, bow 20 mV): calibration fixes the line, not the bow")
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3)
    return [f"기준 0.3V → 코드 {reference_codes[0]}, 3.0V → 코드 {reference_codes[1]}",
            f"보정 직선: 전압 = {slope * MILLI_PER_BASE:.5f}mV × 코드 {offset * MILLI_PER_BASE:+.2f}mV",
            f"보정 전 최대 오차 {np.max(np.abs(before)):.1f}mV → 보정 후 {np.max(np.abs(after)):.1f}mV",
            "1.65V에서는 보정 전에도 거의 맞는다. 한 점만 확인하면 오차를 놓친다 (본문 19절의 질문 2)",
            "남은 오차는 휨(비선형). 더 줄이려면 여러 점 보정이나 표가 필요하다"]


def draw_averaging_limits(figure: Figure) -> list[str]:
    axes = figure.subplots()
    generator = np.random.default_rng(DEFAULT_SEED)
    errors = AdcErrors(offset_volts=0.010, noise_volts=0.004)
    window_sizes = np.array([1, 2, 4, 8, 16, 32, 64, 128, 256])
    trials = 400
    spreads = []
    biases = []
    for size in window_sizes:
        codes = imperfect_codes(np.full((trials, size), 1.2), errors, LECTURE_REFERENCE_VOLTS, LECTURE_BITS, generator)
        averaged = midpoint_volts(codes, LECTURE_REFERENCE_VOLTS, LECTURE_BITS).mean(axis=1)
        spreads.append(float(averaged.std()) * MILLI_PER_BASE)
        biases.append(float(averaged.mean() - 1.2) * MILLI_PER_BASE)
    axes.plot(window_sizes, spreads, "o-", linewidth=2, label="random spread of the average (mV)")
    axes.plot(window_sizes, spreads[0] / np.sqrt(window_sizes), color="gray", linestyle=":", label="1 / √N guide")
    axes.plot(window_sizes, biases, "s-", linewidth=2, label="offset that stays (mV)")
    axes.set_xscale("log", base=2)
    axes.set_yscale("log")
    axes.set_xlabel("Readings averaged (N)")
    axes.set_ylabel("mV (log)")
    axes.set_title("Averaging shrinks random noise, not a fixed offset (σ 4 mV, offset 10 mV)")
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3, which="both")
    return [f"N=1: 흔들림 {spreads[0]:.2f}mV, 치우침 {biases[0]:+.2f}mV (합성 데이터, seed {DEFAULT_SEED})",
            f"N=16: 흔들림 {spreads[4]:.2f}mV, 치우침 {biases[4]:+.2f}mV",
            f"N=256: 흔들림 {spreads[-1]:.2f}mV, 치우침 {biases[-1]:+.2f}mV",
            "평균은 무작위 흔들림을 약 1/√N로 줄이지만 오프셋은 그대로다. 오프셋은 보정으로 다룬다 (본문 17~19절)",
            "N개를 모을 때까지 기다려야 하므로 결과는 그만큼 늦어진다 (3차시 이동평균의 지연)"]


FIGURES: dict[str, FigureEntry] = {
    "saturation": FigureEntry("15", "0~3.3V ADC에 4.0V까지 오르는 신호가 들어오면 코드는?", draw_saturation, (10, 5),
                              "synthetic signal, ideal 12-bit ADC"),
    "repeated-readings": FigureEntry("17", "고정된 1.65V를 500번 읽으면 코드는 어떻게 흩어지는가?", draw_repeated_readings, (10, 4.5),
                                     "synthetic readings, assumed noise"),
    "error-types": FigureEntry("18", "오프셋·이득·비선형 오차는 입력 범위에서 각각 어떻게 나타나는가?", draw_error_types, (10, 7),
                               "illustrative error sizes, not a datasheet"),
    "two-point-calibration": FigureEntry("19", "두 점으로 보정하면 어떤 오차가 사라지고 어떤 오차가 남는가?", draw_two_point_calibration,
                                         (10, 5), "illustrative error sizes, not a datasheet"),
    "averaging-limits": FigureEntry("17, 18", "여러 번 읽어 평균하면 무엇이 줄고 무엇이 남는가?", draw_averaging_limits, (9, 5),
                                    "synthetic readings, assumed noise and offset"),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="실제 ADC의 오차: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    calibrate = commands.add_parser("calibrate", help="2점 보정")
    calibrate.add_argument("--low-code", type=int, required=True)
    calibrate.add_argument("--low-volts", type=float, required=True)
    calibrate.add_argument("--high-code", type=int, required=True)
    calibrate.add_argument("--high-volts", type=float, required=True)
    calibrate.add_argument("--code", type=int, nargs="*", default=[])
    repeat = commands.add_parser("repeat", help="같은 전압을 반복해서 읽은 합성 코드")
    repeat.add_argument("--volts", type=float, required=True)
    repeat.add_argument("--noise-millivolts", type=float, default=2.0)
    repeat.add_argument("--count", type=int, default=200)
    repeat.add_argument("--seed", type=int, default=DEFAULT_SEED)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "calibrate":
            print("\n".join(calibrate_report(options.low_code, options.low_volts, options.high_code, options.high_volts,
                                             options.code)))
        elif options.command_name == "repeat":
            print("\n".join(repeat_report(options.volts, options.noise_millivolts, options.count, options.seed)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
