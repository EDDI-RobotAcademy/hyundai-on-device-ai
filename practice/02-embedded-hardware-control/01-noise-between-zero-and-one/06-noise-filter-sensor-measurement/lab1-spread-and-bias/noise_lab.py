"""Lab 1: 흔들림의 종류와 평균·표준편차·편향 (본문 01~04, 06절).

명령:
  stats --values v [v ...] [--reference 기준 °C]
        평균, 표본 표준편차, 평균의 흔들림 s/√N, 편향 (본문 06절)
  average [--bias-celsius 0.8] [--noise-celsius 0.33] [--counts 1 10 100 1000] [--trials 200] [--seed 1]
        평균을 많이 내면 무엇이 줄고 무엇이 남는가 (본문 06절, 23절 사례 C)
  explore [--noise-celsius s] [--bias-celsius b] [--drift-celsius-per-minute d] [--spike-celsius k]
          [--quantization-celsius q] [--snapshot 파일.png]
        슬라이더로 잡음·편향·드리프트·튐·양자화를 섞어 보며 평균·표준편차·편향이 어떻게 바뀌는지 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

모든 데이터는 고정 seed의 합성 데이터다. 실측값이 아니며 장비에 접근하지 않는다.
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

HERE = Path(__file__).resolve().parent
MODULE = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(MODULE / "05-pwm-duty-signal-analysis" / "lab1-period-and-duty"))
sys.path.insert(2, str(MODULE / "01-voltage-current-resistance" / "lab1-ohms-law"))
from explorer_tool import ControlSpecification, ExplorerUnavailable, add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from sensor_model import (LECTURE_SEED, finite_array, lecture_temperature, require_finite,  # noqa: E402
                          require_non_negative, stable_mask, summarize)

DEFAULT_OUTPUT = HERE / "figures"
REFERENCE_CELSIUS = 25.0
LECTURE_VALUES = (24.9, 25.2, 25.0, 24.8, 25.1)          # 본문 01, 06절
MAXIMUM_AVERAGE_SAMPLES = 2_000_000                      # trials × N 상한 (메모리 보호)
EXPLORE_SAMPLE_HERTZ = 20.0
EXPLORE_SECONDS = 20.0
EXPLORE_SPIKE_SECONDS = 5.45
EXPLORE_CONTROLS = (
    ControlSpecification("noise-celsius", "Random noise σ (°C)", 0.0, 1.0, 0.33, 0.01),
    ControlSpecification("bias-celsius", "Bias (°C)", -1.5, 1.5, 0.0, 0.05),
    ControlSpecification("drift-celsius-per-minute", "Drift (°C / min)", -3.0, 3.0, 0.0, 0.1),
    ControlSpecification("spike-celsius", "One spike at 5.45 s (°C)", -10.0, 10.0, 0.0, 0.5),
    ControlSpecification("quantization-celsius", "Quantization step (°C, 0 = none)", 0.0, 0.5, 0.0, 0.05),
)


def quantize(values: np.ndarray, step_celsius: float) -> np.ndarray:
    """가장 가까운 step의 배수로. step 0은 양자화하지 않는다."""
    require_non_negative(step_celsius=step_celsius)
    return values.copy() if step_celsius == 0 else np.round(values / step_celsius) * step_celsius


def stats_report(values: Sequence[float], reference: float | None = None) -> list[str]:
    array = finite_array(values, minimum_count=2)
    summary = summarize(array, reference)
    squares = float(np.sum((array - summary.mean) ** 2))
    lines = [f"값 {summary.count}개: {', '.join(number_text(value) for value in array)}",
             f"평균 = {number_text(float(np.sum(array)))} / {summary.count} = {summary.mean:.3f} °C",
             f"표본 표준편차 s = √({number_text(squares)} / {summary.count - 1}) = {summary.sample_standard_deviation:.3f} °C "
             "(평균 주변으로 퍼진 정도, N-1로 나눈다)",
             f"평균의 흔들림 s/√N = {summary.standard_error:.3f} °C (측정을 더 모으면 줄어든다)"]
    if summary.bias is None:
        return lines + ["기준값이 없으므로 편향은 알 수 없다. 기준 온도계 값을 --reference로 준다 (본문 06절)"]
    return lines + [f"편향 = 평균 - 기준 = {summary.mean:.3f} - {number_text(reference)} = {summary.bias:+.3f} °C",
                    "편향은 측정을 더 모아도 줄지 않는다. 기준 장비 비교·보정이 필요하다. 기준 장비의 정확도도 확인한다 "
                    "(본문 06절, 23절 사례 C)"]


def average_report(bias_celsius: float, noise_celsius: float, counts: Sequence[int], trials: int, seed: int) -> list[str]:
    require_finite(bias_celsius=bias_celsius)
    require_non_negative(noise_celsius=noise_celsius)
    if trials < 2 or any(count < 1 for count in counts):
        raise ValueError("trials는 2 이상, counts는 1 이상")
    if trials * max(counts) > MAXIMUM_AVERAGE_SAMPLES:
        raise ValueError(f"trials × N은 {MAXIMUM_AVERAGE_SAMPLES} 이하: {trials * max(counts)}")
    generator = np.random.default_rng(seed)
    lines = [f"기준 {number_text(REFERENCE_CELSIUS)} °C, 센서 편향 {bias_celsius:+.2f} °C, 잡음 σ {noise_celsius:.2f} °C, "
             f"N개 평균을 {trials}번 반복 (합성 데이터, seed {seed})"]
    for count in counts:
        samples = REFERENCE_CELSIUS + bias_celsius + generator.normal(0, noise_celsius, (trials, count))
        means = samples.mean(axis=1)
        lines.append(f"N = {count:>4}: 평균들의 평균 {float(means.mean()):.3f} °C (기준과 차이 {float(means.mean()) - REFERENCE_CELSIUS:+.3f}), "
                     f"평균들의 흩어짐 {float(np.std(means, ddof=1)):.3f} °C (이론 σ/√N {noise_celsius / math.sqrt(count):.3f})")
    return lines + ["→ N을 늘리면 흩어짐(무작위 잡음)은 줄지만 편향은 그대로 남는다 (본문 03, 06절)"]


# --- 그림 ---
def draw_measured_versus_reference(figure: Figure) -> list[str]:
    axes = figure.subplots()
    record = lecture_temperature()
    axes.plot(record.elapsed_seconds, record.raw_celsius, color="tab:blue", linewidth=0.9, label="measured (synthetic)")
    axes.plot(record.elapsed_seconds, record.truth_celsius, color="tab:orange", linewidth=2, label="assumed reference")
    spikes = list(record.spike_indices)
    axes.plot(record.elapsed_seconds[spikes], record.raw_celsius[spikes], "o", color="tab:red", markersize=8, label="spike")
    axes.set_xlabel("Time (s), 20 samples per second")
    axes.set_ylabel("Temperature (°C)")
    axes.set_title("Measured values wander around a reference that we usually do not know exactly")
    axes.legend(fontsize=8, loc="upper left")
    axes.grid(alpha=0.3)
    stable = summarize(record.raw_celsius[stable_mask(record.elapsed_seconds)])
    lecture = summarize(LECTURE_VALUES)
    return [f"본문 01절 다섯 값 {', '.join(map(str, LECTURE_VALUES))}: 평균 {lecture.mean:.1f} °C, 표본 표준편차 "
            f"{lecture.sample_standard_deviation:.3f} °C",
            f"합성 데이터 1~4초(실제 온도 거의 일정): 표본 표준편차 {stable.sample_standard_deviation:.3f} °C",
            "튐: " + ", ".join(f"{record.elapsed_seconds[index]:.2f}초 {record.raw_celsius[index]:.2f} °C "
                              f"(기준 {record.truth_celsius[index]:.2f})" for index in spikes),
            "현장에서는 주황색 '완벽한 기준'을 알기 어렵다. 그래서 측정 조건과 비교 기준을 기록한다 (본문 01절)"]


def error_kinds(seed: int = 7) -> dict[str, np.ndarray]:
    """본문 03절 네 현상과 02절 그림의 양자화. 기준 25°C, 20Hz 10초."""
    elapsed = np.arange(0, 10, 1 / EXPLORE_SAMPLE_HERTZ)
    generator = np.random.default_rng(seed)
    small = generator.normal(0, 0.1, len(elapsed))
    spike = REFERENCE_CELSIUS + small
    spike[100] += 4.0
    return {"time": elapsed,
            "random noise": REFERENCE_CELSIUS + generator.normal(0, 0.3, len(elapsed)),
            "spike": spike,
            "bias +0.8": REFERENCE_CELSIUS + 0.8 + small,
            "drift +0.1/s": REFERENCE_CELSIUS + 0.1 * elapsed + small,
            "quantization 0.25": quantize(REFERENCE_CELSIUS + 0.6 * np.sin(2 * np.pi * 0.1 * elapsed), 0.25)}


def draw_four_kinds(figure: Figure) -> list[str]:
    kinds = error_kinds()
    elapsed = kinds.pop("time")
    panels = figure.subplots(1, len(kinds), sharey=True)
    facts = []
    for axes, (name, values) in zip(panels, kinds.items()):
        axes.plot(elapsed, values, color="tab:blue", linewidth=0.9)
        axes.axhline(REFERENCE_CELSIUS, color="tab:orange", linewidth=1.5)
        axes.set_title(name, fontsize=10)
        axes.set_xlabel("Time (s)")
        axes.grid(alpha=0.3)
        summary = summarize(values, REFERENCE_CELSIUS)
        facts.append(f"{name}: 평균 {summary.mean:.2f}, 중앙값 {float(np.median(values)):.2f}, 표준편차 "
                     f"{summary.sample_standard_deviation:.2f}, 편향 {summary.bias:+.2f} °C")
    panels[0].set_ylabel("Temperature (°C), orange = reference 25")
    return facts + ["편향은 평균이 옮겨 가고, 드리프트는 시간에 따라 옮겨 가며, 튐은 평균만 조금 끌고 중앙값은 거의 그대로다",
                    "같은 필터로 모두를 해결할 수 없다. 원인과 대응이 다르다 (본문 03절 표)"]


def draw_spread_histogram(figure: Figure) -> list[str]:
    axes = figure.subplots()
    generator = np.random.default_rng(11)
    facts = []
    for name, sigma, color in (("sensor A", 0.005, "tab:green"), ("sensor B", 0.5, "tab:purple")):
        values = REFERENCE_CELSIUS + generator.normal(0, sigma, 1000)
        axes.hist(values, bins=np.arange(23.4, 26.6, 0.05), color=color, alpha=0.6, label=f"{name}: σ = {sigma} °C")
        summary = summarize(values)
        facts.append(f"{name}: 평균 {summary.mean:.3f}, 표본 표준편차 {summary.sample_standard_deviation:.3f}, "
                     f"범위 {float(values.min()):.2f} ~ {float(values.max()):.2f} °C")
    axes.set_xlabel("Temperature (°C)")
    axes.set_ylabel("Count of 1000 readings")
    axes.set_title("Same mean 25 °C, very different spread")
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3)
    return facts + ["평균이 같아도 흔들림이 다르면 다르게 해석한다. 평균 하나만 보고하지 않는다 (본문 06절)"]


def draw_averaging_keeps_bias(figure: Figure) -> list[str]:
    axes = figure.subplots()
    generator = np.random.default_rng(3)
    bias, sigma = 0.8, 0.33
    readings = REFERENCE_CELSIUS + bias + generator.normal(0, sigma, 1000)
    counts = np.arange(1, len(readings) + 1)
    running_mean = np.cumsum(readings) / counts
    axes.plot(counts, running_mean, color="tab:blue", label="mean of the first N readings")
    axes.fill_between(counts, REFERENCE_CELSIUS + bias - sigma / np.sqrt(counts), REFERENCE_CELSIUS + bias + sigma / np.sqrt(counts),
                      color="tab:blue", alpha=0.15, label="± σ/√N around 25.8")
    axes.axhline(REFERENCE_CELSIUS, color="tab:orange", linewidth=2, label="reference 25.0")
    axes.set_xscale("log")
    axes.set_xlabel("N readings averaged (log scale)")
    axes.set_ylabel("Temperature (°C)")
    axes.set_title("Averaging more readings shrinks the wobble, not the +0.8 °C bias")
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3, which="both")
    return [f"N = {count}: 평균 {running_mean[count - 1]:.3f} °C" for count in (1, 10, 100, 1000)] + \
        ["평균은 25.8°C로 모일 뿐 25.0°C로 가지 않는다. 편향은 보정(캘리브레이션)의 문제다 (본문 06절, 23절 사례 C)"]


def draw_precision_versus_accuracy(figure: Figure) -> list[str]:
    panels = figure.subplots(2, 2, sharex=True, sharey=True)
    generator = np.random.default_rng(5)
    elapsed = np.arange(100) / EXPLORE_SAMPLE_HERTZ
    facts = []
    cases = (("precise, accurate", 0.05, 0.0), ("precise, NOT accurate", 0.05, 0.8),
             ("NOT precise, accurate", 0.4, 0.0), ("NOT precise, NOT accurate", 0.4, 0.8))
    for axes, (title, sigma, bias) in zip(panels.flat, cases):
        values = REFERENCE_CELSIUS + bias + generator.normal(0, sigma, len(elapsed))
        axes.plot(elapsed, values, ".", color="tab:blue", markersize=4)
        axes.axhline(REFERENCE_CELSIUS, color="tab:orange", linewidth=2)
        axes.set_title(title, fontsize=10)
        axes.grid(alpha=0.3)
        summary = summarize(values, REFERENCE_CELSIUS)
        facts.append(f"{title}: 표준편차 {summary.sample_standard_deviation:.2f} °C, 편향 {summary.bias:+.2f} °C")
    for axes in panels[1]:
        axes.set_xlabel("Time (s)")
    for axes in panels[:, 0]:
        axes.set_ylabel("°C")
    return facts + ["정밀도(반복 측정의 일관성)와 정확도(기준에 대한 근접성)는 다르다. 매번 비슷해도 틀릴 수 있다 (본문 06절)"]


FIGURES: dict[str, FigureEntry] = {
    "measured-vs-reference": FigureEntry("01", "센서를 고정했는데 값은 왜 계속 달라지는가?", draw_measured_versus_reference,
                                         (11, 4.5), "synthetic data, not measured"),
    "four-kinds": FigureEntry("02, 03", "잡음·튐·편향·드리프트·양자화는 그림에서 어떻게 다른가?", draw_four_kinds, (16, 3.8),
                              "synthetic data, not measured"),
    "spread-histogram": FigureEntry("06", "평균이 같은 두 센서는 같은 센서인가?", draw_spread_histogram, (9, 4.5),
                                    "synthetic data, not measured"),
    "averaging-keeps-bias": FigureEntry("06", "평균을 많이 내면 편향도 사라지는가?", draw_averaging_keeps_bias, (9, 4.5),
                                        "synthetic data, not measured"),
    "precision-vs-accuracy": FigureEntry("06", "매번 비슷한 값은 정확한 값인가?", draw_precision_versus_accuracy, (10, 6),
                                         "synthetic data, not measured"),
}


# --- explore ---
def explore_readings(values: Mapping[str, float]) -> tuple[np.ndarray, np.ndarray]:
    """기준 25°C에 다섯 성분을 더한다. seed가 고정이라 슬라이더를 움직여도 잡음의 모양은 같다."""
    elapsed = np.arange(0, EXPLORE_SECONDS, 1 / EXPLORE_SAMPLE_HERTZ)
    shape = np.random.default_rng(LECTURE_SEED).standard_normal(len(elapsed))
    readings = (REFERENCE_CELSIUS + values["bias-celsius"] + values["noise-celsius"] * shape
                + values["drift-celsius-per-minute"] * elapsed / 60)
    readings[int(EXPLORE_SPIKE_SECONDS * EXPLORE_SAMPLE_HERTZ)] += values["spike-celsius"]
    return elapsed, quantize(readings, values["quantization-celsius"])


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    elapsed, readings = explore_readings(values)
    summary = summarize(readings, REFERENCE_CELSIUS)
    timeline, histogram = plot_axes
    timeline.plot(elapsed, readings, color="tab:blue", linewidth=0.8, label="readings")
    timeline.axhline(REFERENCE_CELSIUS, color="tab:orange", linewidth=2, label="reference 25.0")
    timeline.axhline(summary.mean, color="tab:blue", linestyle="--", linewidth=1, label=f"mean {summary.mean:.2f}")
    timeline.set_xlabel("Time (s)")
    timeline.set_ylabel("Temperature (°C)")
    timeline.legend(fontsize=8, loc="upper left", ncol=3)
    timeline.grid(alpha=0.3)
    histogram.hist(readings, bins=40, color="tab:blue", alpha=0.6)
    histogram.axvline(REFERENCE_CELSIUS, color="tab:orange", linewidth=2)
    histogram.axvline(summary.mean, color="tab:blue", linestyle="--")
    histogram.set_xlabel("Temperature (°C) — histogram of all 400 readings")
    histogram.set_ylabel("Count")
    histogram.grid(alpha=0.3)
    first = readings[elapsed < 5].mean()
    last = readings[elapsed >= 15].mean()
    return [f"Reference  {REFERENCE_CELSIUS:.2f} °C", f"Mean       {summary.mean:.3f} °C",
            f"Median     {float(np.median(readings)):.3f} °C", f"Std s      {summary.sample_standard_deviation:.3f} °C",
            f"Bias       {summary.bias:+.3f} °C", f"s/sqrt(N)  {summary.standard_error:.3f} °C", "",
            f"Mean 0-5 s   {first:.3f} °C", f"Mean 15-20 s {last:.3f} °C", "",
            "More samples shrink s/sqrt(N),", "not the bias or the drift."]


EXPLORE_TITLE = "Noise, spike, bias, drift, quantization explorer (synthetic readings, reference 25 °C)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="흔들림의 종류와 평균·표준편차·편향: 계산, 그림, 슬라이더 창")
    commands = parser.add_subparsers(dest="command_name", required=True)
    stats = commands.add_parser("stats", help="평균·표본 표준편차·편향 (본문 06절)")
    stats.add_argument("--values", type=float, nargs="+", required=True)
    stats.add_argument("--reference", type=float)
    average = commands.add_parser("average", help="평균을 많이 내면 무엇이 줄고 무엇이 남는가")
    average.add_argument("--bias-celsius", type=float, default=0.8)
    average.add_argument("--noise-celsius", type=float, default=0.33)
    average.add_argument("--counts", type=int, nargs="+", default=[1, 10, 100, 1000])
    average.add_argument("--trials", type=int, default=200)
    average.add_argument("--seed", type=int, default=1)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "stats":
            print("\n".join(stats_report(options.values, options.reference)))
        elif options.command_name == "average":
            print("\n".join(average_report(options.bias_celsius, options.noise_celsius, options.counts, options.trials,
                                           options.seed)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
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
