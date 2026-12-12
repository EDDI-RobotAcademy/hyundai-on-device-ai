"""Lab 4: 샘플링이 빠른 잡음을 느린 가짜 신호로 바꾸는 과정과, 필터를 고르는 두 조건 (본문 14, 15, 18, 21, 22절).

명령:
  alias --signal-hertz f --sample-hertz fs
        샘플 점에서 보이는 주파수와, 샘플링 주파수의 절반(나이퀴스트 주파수)
  design --deadline-ms D --settle-percent P --noise-hertz f --max-noise-percent N [--microfarads C]
        두 조건을 만족하는 τ 범위, 판정, (C를 주면) 그 범위에 맞는 R 범위
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

신호는 합성 데이터, ADC 샘플링은 이상적인 순간 측정, RC는 1차 이상 모델이다. 실제 ADC나 GPIO에 접근하지 않는다.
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
sys.path.insert(1, str(LESSON / "lab1-time-constant"))
sys.path.insert(2, str(LESSON.parent / "01-voltage-current-resistance" / "lab1-ohms-law"))
from design_model import FilterVerdict  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from rc_model import (LECTURE_CAPACITANCE_FARADS, LECTURE_RESISTANCE_OHMS, MICRO_PER_BASE, MILLI_PER_BASE,  # noqa: E402
                      lowpass_ratio, moving_average, require_positive, simulate_lowpass)

DEFAULT_OUTPUT = HERE / "figures"
LECTURE_TAU = LECTURE_RESISTANCE_OHMS * LECTURE_CAPACITANCE_FARADS
SIMULATION_RATE_HERTZ = 5000.0
NOISE_VOLTS = 0.24


def alias_of(signal_hertz: float, sample_rate_hertz: float) -> float:
    return abs(signal_hertz - sample_rate_hertz * round(signal_hertz / sample_rate_hertz))


def window_of(deadline_seconds: float, settle_fraction: float, noise_hertz: float, max_noise_ratio: float) -> tuple[float, float]:
    require_positive(deadline_seconds=deadline_seconds, noise_hertz=noise_hertz)
    for name, value in (("settle_fraction", settle_fraction), ("max_noise_ratio", max_noise_ratio)):
        if not 0 < value < 1:
            raise ValueError(f"{name}는 0보다 크고 1보다 작아야 한다: {value}")
    return (math.sqrt(1 / max_noise_ratio ** 2 - 1) / (2 * math.pi * noise_hertz),
            deadline_seconds / -math.log(1 - settle_fraction))


def verdict_of(time_constant: float, minimum: float, maximum: float) -> FilterVerdict:
    quiet_enough = time_constant >= minimum
    fast_enough = time_constant <= maximum
    if quiet_enough and fast_enough:
        return FilterVerdict.MEETS_BOTH
    if quiet_enough:
        return FilterVerdict.TOO_SLOW
    if fast_enough:
        return FilterVerdict.TOO_LITTLE_NOISE_REDUCTION
    return FilterVerdict.NEITHER


def alias_report(signal_hertz: float, sample_hertz: float) -> list[str]:
    require_positive(sample_hertz=sample_hertz)
    if not math.isfinite(signal_hertz) or signal_hertz < 0:
        raise ValueError(f"신호 주파수는 0 이상의 유한한 숫자여야 한다: {signal_hertz}")
    apparent = alias_of(signal_hertz, sample_hertz)
    nyquist = sample_hertz / 2
    lines = [f"나이퀴스트 주파수 = 샘플링 {number_text(sample_hertz)} Hz ÷ 2 = {number_text(nyquist)} Hz",
             f"{number_text(signal_hertz)} Hz 신호가 샘플 점에서는 {number_text(apparent)} Hz로 보인다"]
    if signal_hertz > nyquist:
        lines.append(f"→ 에일리어싱: 샘플링 뒤에는 진짜 {number_text(apparent)} Hz 변화와 구별할 수 없다. ADC 앞에서 줄여야 한다")
    else:
        lines.append("→ 나이퀴스트 주파수 이하: 주파수는 그대로 보인다 (모양을 잘 보려면 더 촘촘히 샘플링한다)")
    return lines


def design_report(deadline_ms: float, settle_percent: float, noise_hertz: float, max_noise_percent: float,
                  microfarads: float | None = None) -> list[str]:
    minimum, maximum = window_of(deadline_ms / MILLI_PER_BASE, settle_percent / 100, noise_hertz, max_noise_percent / 100)
    lines = [f"잡음 조건: {number_text(noise_hertz)} Hz를 {number_text(max_noise_percent)}% 이하로 → τ ≥ {number_text(minimum * MILLI_PER_BASE)} ms",
             f"마감 조건: {number_text(deadline_ms)} ms 안에 {number_text(settle_percent)}% → τ ≤ {number_text(maximum * MILLI_PER_BASE)} ms"]
    if minimum > maximum:
        lines.append("판정: 두 조건을 함께 만족하는 1차 RC의 τ가 없다. 요구사항(마감·허용 잡음)을 다시 보거나 더 높은 차수의 필터·다른 방법을 검토한다")
        lines.append(f"본문의 3.3kΩ·10µF (τ 33ms): {verdict_of(LECTURE_TAU, minimum, maximum).value}")
        return lines
    lines.append(f"가능한 τ 범위: {number_text(minimum * MILLI_PER_BASE)} ~ {number_text(maximum * MILLI_PER_BASE)} ms")
    if microfarads is not None:
        require_positive(microfarads=microfarads)
        farads = microfarads / MICRO_PER_BASE
        lines.append(f"C = {number_text(microfarads)} µF이면 R = {number_text(minimum / farads)} ~ {number_text(maximum / farads)} Ω")
    lines.append(f"본문의 3.3kΩ·10µF (τ 33ms): {verdict_of(LECTURE_TAU, minimum, maximum).value}")
    return lines


# --- 그림 ---
def draw_aliasing_nine_hertz(figure: Figure) -> list[str]:
    slow_axes, fast_axes = figure.subplots(2, 1, sharex=True)
    elapsed = np.linspace(0, 2, 4000)
    signal = np.sin(2 * np.pi * 9 * elapsed)
    facts = []
    for axes, sample_hertz in ((slow_axes, 10.0), (fast_axes, 100.0)):
        sample_times = np.arange(0, 2 + 1e-9, 1 / sample_hertz)
        axes.plot(elapsed, signal, color="tab:blue", alpha=0.4, label="real 9 Hz signal")
        axes.plot(sample_times, np.sin(2 * np.pi * 9 * sample_times), "o-", color="tab:red", markersize=5,
                  label=f"samples at {number_text(sample_hertz)} Hz, joined")
        apparent = alias_of(9.0, sample_hertz)
        axes.set_title(f"Sampled at {number_text(sample_hertz)} Hz: the dots look like {number_text(apparent)} Hz", fontsize=10)
        axes.set_ylabel("V")
        axes.set_ylim(-1.3, 1.3)
        axes.grid(alpha=0.3)
        axes.legend(loc="upper right", fontsize=8)
        facts.append(f"9Hz를 {number_text(sample_hertz)}Hz로 샘플링: {number_text(apparent)}Hz로 보인다")
    fast_axes.set_xlabel("Time (s)")
    return facts + ["10Hz 샘플링의 나이퀴스트 주파수는 5Hz다. 9Hz는 그보다 빨라 1Hz의 가짜 느린 변화가 된다 (본문 15절)"]


def draw_alias_map(figure: Figure) -> list[str]:
    axes = figure.subplots()
    sample_hertz = 10.0
    signals = np.linspace(0, 30, 1201)
    axes.plot(signals, [alias_of(value, sample_hertz) for value in signals], linewidth=2.5)
    axes.axhline(sample_hertz / 2, color="gray", linestyle=":", label="Nyquist 5 Hz")
    facts = []
    for signal in (3.0, 9.0, 11.0, 19.0, 21.0):
        apparent = alias_of(signal, sample_hertz)
        axes.plot([signal], [apparent], marker="o", color="black")
        on_falling_edge = signal % sample_hertz > sample_hertz / 2      # 9, 19Hz는 점 왼쪽, 나머지는 오른쪽에 글자를 둔다
        axes.annotate(f"{number_text(signal)} → {number_text(apparent)} Hz", (signal, apparent), textcoords="offset points",
                      xytext=(-6 if on_falling_edge else 6, 8), ha="right" if on_falling_edge else "left", fontsize=8)
        facts.append(f"{number_text(signal)}Hz → {number_text(apparent)}Hz")
    axes.set_xlabel("Real signal frequency (Hz)")
    axes.set_ylabel("Frequency seen in the samples (Hz)")
    axes.set_ylim(0, 6.5)
    axes.set_title("Sampling at 10 Hz folds every frequency into 0 – 5 Hz")
    axes.grid(alpha=0.3)
    axes.legend()
    return facts + ["9, 11, 19, 21Hz가 모두 1Hz로 보인다. 샘플만 보고는 어느 것이었는지 알 수 없다"]


def draw_anti_aliasing(figure: Figure) -> list[str]:
    axes = figure.subplots()
    period = 1 / SIMULATION_RATE_HERTZ
    elapsed = np.arange(0, 3, period)
    noise_hertz, sample_hertz = 49.0, 50.0
    wanted = np.full_like(elapsed, 1.5)
    raw = wanted + NOISE_VOLTS * np.sin(2 * np.pi * noise_hertz * elapsed)
    filtered = simulate_lowpass(raw, period, LECTURE_TAU)
    step = int(SIMULATION_RATE_HERTZ / sample_hertz)
    sample_times = elapsed[::step]
    raw_samples = raw[::step]
    averaged_samples = moving_average(raw_samples, 10)
    filtered_samples = filtered[::step]
    axes.plot(elapsed, raw, color="gray", alpha=0.2, label="analog input: 1.5 V + 0.24 V at 49 Hz (synthetic)")
    axes.plot(sample_times, raw_samples, "o-", markersize=3, label="ADC at 50 Hz, no RC")
    axes.plot(sample_times, averaged_samples, linewidth=2, label="same samples + moving average of 10")
    axes.plot(sample_times, filtered_samples, linewidth=2.5, label="RC (τ 33 ms) before the ADC")
    axes.set_xlabel("Time (s)")
    axes.set_ylabel("Voltage (V)")
    axes.set_ylim(1.1, 2.0)
    axes.set_title("49 Hz noise sampled at 50 Hz becomes a fake 1 Hz wave")
    axes.grid(alpha=0.3)
    axes.legend(fontsize=8, loc="upper right")
    settled = sample_times >= 1.0

    def swing(values: np.ndarray) -> float:
        return float(values[settled].max() - values[settled].min()) / 2

    return [f"RC 없이 샘플링: ±{swing(raw_samples):.3f}V의 1Hz 가짜 흔들림 (실제 신호는 1.5V로 일정)",
            f"샘플 뒤 이동평균(10개 = 0.2초): ±{swing(averaged_samples):.3f}V. 가짜 1Hz는 이미 느린 신호라 평균으로 잘 지워지지 않는다",
            f"ADC 앞 RC: ±{swing(filtered_samples):.3f}V (49Hz 진폭 비율 {float(lowpass_ratio(49.0, 4.8229)):.1%})",
            "샘플링 전에 생긴 에일리어싱은 디지털 필터로 되돌릴 수 없다 (본문 15, 18절)"]


DESIGN_SCENARIOS = (("temperature monitor: 95 % within 1 s", 1.0), ("protection: 95 % within 20 ms", 0.020))


def draw_design_window(figure: Figure) -> list[str]:
    panels = figure.subplots(len(DESIGN_SCENARIOS), 1, sharex=True)
    facts = []
    for axes, (label, deadline) in zip(panels, DESIGN_SCENARIOS):
        minimum, maximum = window_of(deadline, 0.95, 50.0, 0.1)
        axes.axvspan(minimum * MILLI_PER_BASE, 1e4, color="tab:blue", alpha=0.15, label="50 Hz noise ≤ 10 %")
        axes.axvspan(1e-2, maximum * MILLI_PER_BASE, color="tab:red", alpha=0.15, label="fast enough")
        if minimum <= maximum:
            axes.axvspan(minimum * MILLI_PER_BASE, maximum * MILLI_PER_BASE, color="tab:green", alpha=0.35, label="both")
        verdict = verdict_of(LECTURE_TAU, minimum, maximum)
        axes.axvline(LECTURE_TAU * MILLI_PER_BASE, color="black", linewidth=2)
        axes.text(LECTURE_TAU * MILLI_PER_BASE * 1.08, 0.5, f"3.3 kΩ·10 µF (33 ms)\n{verdict.value}", fontsize=8, va="center")
        axes.set_xscale("log")
        axes.set_xlim(0.1, 3000)
        axes.set_yticks([])
        axes.set_title(f"{label}: τ ≥ {number_text(minimum * MILLI_PER_BASE)} ms and τ ≤ {number_text(maximum * MILLI_PER_BASE)} ms",
                       fontsize=10)
        axes.legend(loc="upper left", fontsize=8, ncol=3)
        window_text = (f"{number_text(minimum * MILLI_PER_BASE)} ~ {number_text(maximum * MILLI_PER_BASE)}ms"
                       if minimum <= maximum else "없음")
        facts.append(f"{label}: 가능한 τ {window_text}, τ 33ms 판정 {verdict.value}")
    panels[-1].set_xlabel("Time constant τ (ms, log scale)")
    return facts + ["같은 필터라도 요구사항이 바뀌면 판정이 바뀐다. 필터는 그래프를 예쁘게 만드는 것이 아니라 요구사항으로 고른다 (본문 22절)"]


FIGURES: dict[str, FigureEntry] = {
    "aliasing-9hz": FigureEntry("15", "9Hz 신호를 10Hz와 100Hz로 샘플링하면 점들은 어떤 신호처럼 보이는가?",
                                draw_aliasing_nine_hertz, (10, 6), "ideal sampling of a synthetic sine"),
    "alias-map": FigureEntry("15", "10Hz로 샘플링할 때 실제 주파수와 보이는 주파수의 관계는?", draw_alias_map, (9, 5),
                             "ideal sampling"),
    "anti-aliasing": FigureEntry("14, 15, 18", "49Hz 잡음을 50Hz로 샘플링하면? 샘플 뒤 평균과 ADC 앞 RC 중 무엇이 막는가?",
                                 draw_anti_aliasing, (10, 5), "synthetic signal, ideal RC and sampling"),
    "design-window": FigureEntry("08, 22", "온도 감시와 보호 장치에서 τ 33ms 필터의 판정은 각각?", draw_design_window, (10, 5)),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="샘플링과 필터 설계: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    alias = commands.add_parser("alias", help="샘플링 뒤 보이는 주파수")
    alias.add_argument("--signal-hertz", type=float, required=True)
    alias.add_argument("--sample-hertz", type=float, required=True)
    design = commands.add_parser("design", help="마감·잡음 조건에 맞는 τ 범위")
    design.add_argument("--deadline-ms", type=float, required=True)
    design.add_argument("--settle-percent", type=float, required=True)
    design.add_argument("--noise-hertz", type=float, required=True)
    design.add_argument("--max-noise-percent", type=float, required=True)
    design.add_argument("--microfarads", type=float)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "alias":
            print("\n".join(alias_report(options.signal_hertz, options.sample_hertz)))
        elif options.command_name == "design":
            print("\n".join(design_report(options.deadline_ms, options.settle_percent, options.noise_hertz,
                                          options.max_noise_percent, options.microfarads)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
