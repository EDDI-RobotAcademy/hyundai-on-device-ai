"""Lab 1: 언제 읽을 것인가 — 샘플링 간격, 에일리어싱, 나이퀴스트 기준, ADC 앞 필터 (본문 03~08, 23절).

명령:
  rate --sample-hertz fs [--signal-hertz f] [--seconds S]
        샘플 간격, S초 동안 샘플 수, (f를 주면) 한 주기당 샘플 수·나이퀴스트 판정·보이는 주파수
  compare --low-hertz f1 --high-hertz f2 --sample-hertz fs [--count N]
        두 코사인을 같은 시각에 읽은 값 표 (본문 23절)
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

신호는 합성 데이터이고, 샘플링은 이상적인 순간 측정이다. 실제 ADC·GPIO에 접근하지 않는다.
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
MODULE = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(MODULE / "03-rc-time-constant-filtering" / "lab1-time-constant"))   # 3차시 RC 식
sys.path.insert(2, str(MODULE / "01-voltage-current-resistance" / "lab1-ohms-law"))
from adc_model import (LECTURE_REFERENCE_VOLTS, MILLI_PER_BASE, apparent_frequency, ideal_code,  # noqa: E402
                       midpoint_volts, require_positive)
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from rc_model import cutoff_hertz, lowpass_ratio  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MAXIMUM_COMPARE_COUNT = 50
FOLDING_SAMPLE_HERTZ = 100.0                  # 본문 07절: 40Hz까지 보려면 80Hz보다 빠르게 → 100Hz로 예를 든다
FOLDING_BAND_HERTZ = 40.0
FOLDING_RESISTANCE_OHMS = 3300.0              # 3.3kΩ · 1µF → fc 약 48Hz (설명용 선택)
FOLDING_CAPACITANCE_FARADS = 1e-6
FOLDING_TONES_HERTZ = (10.0, 60.0, 90.0, 140.0)   # 10Hz는 보려는 신호, 나머지는 잡음 (합성)


def rate_report(sample_hertz: float, signal_hertz: float | None = None, seconds: float = 1.0) -> list[str]:
    require_positive(sample_hertz=sample_hertz, seconds=seconds)
    period = 1 / sample_hertz
    lines = [f"Tₛ = 1 / fₛ = 1 / {number_text(sample_hertz)} Hz = {number_text(period)} s ({number_text(period * MILLI_PER_BASE)} ms)",
             f"{number_text(seconds)}초 동안 샘플 수 = {number_text(sample_hertz * seconds)}개"]
    if signal_hertz is None:
        return lines
    if not math.isfinite(signal_hertz) or signal_hertz < 0:
        raise ValueError(f"신호 주파수는 0 이상의 유한한 숫자여야 한다: {signal_hertz}")
    if signal_hertz > 0:
        lines.append(f"{number_text(signal_hertz)} Hz 신호 한 주기에 샘플 {number_text(sample_hertz / signal_hertz)}개")
    enough = sample_hertz > 2 * signal_hertz
    lines.append(f"나이퀴스트: fₛ {number_text(sample_hertz)} Hz {'>' if enough else '≤'} 2 × {number_text(signal_hertz)} Hz"
                 f" = {number_text(2 * signal_hertz)} Hz → {'충족' if enough else '부족'}")
    lines.append(f"샘플 점에서 보이는 주파수 = {number_text(apparent_frequency(signal_hertz, sample_hertz))} Hz")
    if not enough:
        lines.append("→ 샘플만 보고는 더 느린 신호와 구별할 수 없다. ADC 앞에서 이 성분을 줄이거나 더 빠르게 읽는다 (본문 06~08절)")
    return lines


def compare_report(low_hertz: float, high_hertz: float, sample_hertz: float, count: int = 6) -> list[str]:
    require_positive(sample_hertz=sample_hertz)
    for name, value in (("low_hertz", low_hertz), ("high_hertz", high_hertz)):
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"{name}는 0 이상의 유한한 숫자여야 한다: {value}")
    if not 1 <= count <= MAXIMUM_COMPARE_COUNT:
        raise ValueError(f"count는 1~{MAXIMUM_COMPARE_COUNT}: {count}")
    lines = []
    largest_gap = 0.0
    for index in range(count):
        moment = index / sample_hertz
        low = math.cos(2 * math.pi * low_hertz * moment)
        high = math.cos(2 * math.pi * high_hertz * moment)
        largest_gap = max(largest_gap, abs(low - high))
        lines.append(f"t={moment:.1f}s  {number_text(low_hertz)}Hz={low:+.3f}  {number_text(high_hertz)}Hz={high:+.3f}")
    verdict = "같다 (구별할 수 없다)" if largest_gap < 1e-9 else "다르다"
    lines.append(f"샘플 점에서 두 값의 가장 큰 차이 = {largest_gap:.3g} → {verdict}")
    lines.append(f"{number_text(high_hertz)} Hz는 {number_text(sample_hertz)} Hz 샘플링에서 "
                 f"{number_text(apparent_frequency(high_hertz, sample_hertz))} Hz로 보인다")
    return lines


# --- 그림 ---
def draw_three_views(figure: Figure) -> list[str]:
    axes = figure.subplots()
    bits = 3
    elapsed = np.linspace(0, 1, 1000)
    signal = 1.65 + 1.2 * np.sin(2 * np.pi * elapsed)
    sample_times = np.arange(0, 1, 0.1)
    samples = 1.65 + 1.2 * np.sin(2 * np.pi * sample_times)
    codes = ideal_code(samples, LECTURE_REFERENCE_VOLTS, bits)
    restored = midpoint_volts(codes, LECTURE_REFERENCE_VOLTS, bits)
    axes.plot(elapsed, signal, color="tab:blue", linewidth=2, label="continuous voltage (synthetic)")
    axes.plot(sample_times, samples, "o", color="tab:red", markersize=7, label="samples at 10 Hz (when)")
    axes.step(np.append(sample_times, 1.0), np.append(restored, restored[-1]), where="post", color="tab:green",
              linewidth=2, label="3-bit codes shown as voltage (how finely)")
    for level in range(1, 2 ** bits):
        axes.axhline(level * LECTURE_REFERENCE_VOLTS / 2 ** bits, color="gray", linewidth=0.5, alpha=0.5)
    axes.set_xlabel("Time (s)")
    axes.set_ylabel("Voltage (V)")
    axes.set_ylim(0, 3.3)
    axes.set_title("One signal, three views: curve, sample dots, quantized steps")
    axes.legend(loc="upper right", fontsize=8)
    axes.grid(alpha=0.2)
    error = np.max(np.abs(restored - samples))
    return [f"10Hz 샘플링: 1초에 점 {len(samples)}개, 점 사이 0.1초 동안의 변화는 기록되지 않는다",
            f"3비트 = 코드 8개, 한 칸 {number_text(LECTURE_REFERENCE_VOLTS / 8)}V. 코드 {', '.join(map(str, codes))}",
            f"구간 가운데 전압으로 되돌렸을 때 가장 큰 차이 {error:.3f}V (반 칸 {LECTURE_REFERENCE_VOLTS / 16:.3f}V 이하)"]


def draw_sampling_rates(figure: Figure) -> list[str]:
    panels = figure.subplots(3, 1, sharex=True)
    signal_hertz = 2.0
    elapsed = np.linspace(0, 1, 2000)
    facts = []
    for axes, sample_hertz in zip(panels, (5.0, 20.0, 100.0)):
        sample_times = np.arange(0, 1 + 1e-9, 1 / sample_hertz)
        axes.plot(elapsed, np.sin(2 * np.pi * signal_hertz * elapsed), color="tab:blue", alpha=0.35)
        axes.plot(sample_times, np.sin(2 * np.pi * signal_hertz * sample_times), "o-", color="tab:red", markersize=4)
        axes.set_title(f"2 Hz sampled at {number_text(sample_hertz)} Hz: {number_text(sample_hertz / signal_hertz)} samples per cycle",
                       fontsize=10)
        axes.set_ylim(-1.3, 1.3)
        axes.grid(alpha=0.3)
        facts.append(f"{number_text(sample_hertz)}Hz: 주기당 {number_text(sample_hertz / signal_hertz)}개, "
                     f"1초에 {number_text(sample_hertz)}개 저장")
    panels[-1].set_xlabel("Time (s)")
    return facts + ["빠르게 읽을수록 모양이 촘촘히 남지만, 저장·전송할 숫자도 그만큼 늘어난다 (본문 04, 25절)"]


def draw_aliasing_two_eight(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 1, 2000)
    sample_times = np.arange(0, 1 + 1e-9, 0.1)
    axes.plot(elapsed, np.cos(2 * np.pi * 2 * elapsed), color="tab:blue", linewidth=2, label="2 Hz cosine")
    axes.plot(elapsed, np.cos(2 * np.pi * 8 * elapsed), color="tab:orange", alpha=0.7, label="8 Hz cosine")
    axes.plot(sample_times, np.cos(2 * np.pi * 2 * sample_times), "o", color="black", markersize=9,
              label="samples at 10 Hz (both give these)")
    axes.set_xlabel("Time (s)")
    axes.set_ylabel("Value")
    axes.set_ylim(-1.3, 1.5)
    axes.set_title("At 10 Hz, 2 Hz and 8 Hz leave exactly the same samples")
    axes.legend(loc="upper right", fontsize=8, ncol=3)
    axes.grid(alpha=0.3)
    gap = float(np.max(np.abs(np.cos(2 * np.pi * 2 * sample_times) - np.cos(2 * np.pi * 8 * sample_times))))
    return [f"샘플 점 11개에서 두 코사인의 가장 큰 차이 {gap:.1e} (계산 오차 수준)",
            "8Hz가 2Hz로 바뀐 것이 아니라, 샘플만으로는 둘을 구별할 정보가 없다 (본문 06절)",
            "10Hz 샘플링의 나이퀴스트 주파수는 5Hz. 8Hz는 그보다 빠르다"]


def draw_folding_and_filter(figure: Figure) -> list[str]:
    before, after = figure.subplots(2, 1)
    cutoff = cutoff_hertz(FOLDING_RESISTANCE_OHMS, FOLDING_CAPACITANCE_FARADS)
    tones = np.array(FOLDING_TONES_HERTZ)
    kept = lowpass_ratio(tones, cutoff)
    seen = apparent_frequency(tones, FOLDING_SAMPLE_HERTZ)
    sweep = np.linspace(0, 160, 400)
    before.plot(sweep, lowpass_ratio(sweep, cutoff), color="tab:orange", linestyle="--", label=f"RC low-pass (fc {cutoff:.1f} Hz)")
    before.vlines(tones - 1, 0, 1.0, color="gray", linewidth=4, label="without RC")
    before.vlines(tones + 1, 0, kept, color="tab:orange", linewidth=4, label="with RC before the ADC")
    before.axvline(FOLDING_SAMPLE_HERTZ / 2, color="tab:red", linestyle=":", label="Nyquist 50 Hz")
    before.axvspan(0, FOLDING_BAND_HERTZ, color="tab:green", alpha=0.08, label="band we care about (≤ 40 Hz)")
    before.set_title("Before the ADC: real frequencies (10 Hz signal + 60 / 90 / 140 Hz noise)", fontsize=10)
    before.set_xlabel("Real frequency (Hz)")
    before.set_ylabel("Amplitude")
    before.set_ylim(0, 1.15)
    before.legend(fontsize=7, loc="upper right", ncol=2)
    for index, (tone, frequency, ratio) in enumerate(zip(tones, seen, kept)):
        slot = int(np.sum(np.isclose(seen[:index], frequency)))      # 같은 자리로 접힌 성분은 옆으로 나란히 세운다
        center = frequency - 1.2 + 2.4 * slot
        after.vlines(center - 0.4, 0, 1.0, color="gray", linewidth=4)
        after.vlines(center + 0.4, 0, ratio, color="tab:orange", linewidth=4)
        after.text(center, 1.04, f"from {number_text(tone)} Hz", rotation=90, ha="center", va="bottom", fontsize=8)
    after.set_xlim(0, 50)
    after.set_ylim(0, 1.6)
    after.set_title("After sampling at 100 Hz: everything lands in 0 – 50 Hz (same-frequency pairs drawn side by side)",
                    fontsize=10)
    after.set_xlabel("Frequency seen in the samples (Hz)")
    after.set_ylabel("Amplitude")
    facts = [f"RC 3.3kΩ·1µF → fc {cutoff:.1f}Hz, 샘플링 100Hz (나이퀴스트 50Hz)"]
    for tone, frequency, ratio in zip(tones, seen, kept):
        facts.append(f"{number_text(tone)}Hz → 샘플에서 {number_text(frequency)}Hz, 진폭 1 → RC 뒤 {ratio:.2f}")
    return facts + ["90Hz 잡음은 10Hz 신호와 같은 자리에 겹친다. 샘플링 뒤에는 둘을 나눌 수 없다",
                    "RC 하나로는 60Hz가 0.63이나 남는다. 필요한 감쇠량에 맞춘 필터를 따로 설계해야 한다 (본문 08절)"]


FIGURES: dict[str, FigureEntry] = {
    "three-views": FigureEntry("01, 03", "같은 신호를 곡선·샘플 점·양자화 계단으로 보면 무엇이 다른가?", draw_three_views, (10, 5),
                               "synthetic signal, ideal 3-bit ADC"),
    "sampling-rates": FigureEntry("04", "2Hz 파형을 5·20·100Hz로 읽으면 기록은 어떻게 다른가?", draw_sampling_rates, (10, 7),
                                  "synthetic signal, ideal sampling"),
    "aliasing-2-8hz": FigureEntry("06, 23", "10Hz로 읽으면 2Hz와 8Hz는 구별되는가?", draw_aliasing_two_eight, (10, 5),
                                  "synthetic signal, ideal sampling"),
    "folding-and-filter": FigureEntry("07, 08", "100Hz 샘플링에서 60·90·140Hz 잡음은 어디로 접히고, ADC 앞 RC는 얼마나 줄이는가?",
                                      draw_folding_and_filter, (10, 7), "synthetic tones, ideal RC and sampling"),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="샘플링과 에일리어싱: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    rate = commands.add_parser("rate", help="샘플 간격과 나이퀴스트 판정")
    rate.add_argument("--sample-hertz", type=float, required=True)
    rate.add_argument("--signal-hertz", type=float)
    rate.add_argument("--seconds", type=float, default=1.0)
    compare = commands.add_parser("compare", help="두 코사인의 샘플 값 비교 (본문 23절)")
    compare.add_argument("--low-hertz", type=float, required=True)
    compare.add_argument("--high-hertz", type=float, required=True)
    compare.add_argument("--sample-hertz", type=float, required=True)
    compare.add_argument("--count", type=int, default=6)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "rate":
            print("\n".join(rate_report(options.sample_hertz, options.signal_hertz, options.seconds)))
        elif options.command_name == "compare":
            print("\n".join(compare_report(options.low_hertz, options.high_hertz, options.sample_hertz, options.count)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
