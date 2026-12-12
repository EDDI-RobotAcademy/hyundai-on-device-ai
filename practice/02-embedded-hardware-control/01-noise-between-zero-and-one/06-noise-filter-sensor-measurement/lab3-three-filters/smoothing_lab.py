"""Lab 3: 이동평균·중앙값·EMA를 같은 데이터에 걸어 흔들림과 반응 지연을 함께 잰다 (본문 09~13, 16, 20절).

명령:
  compare [--window 7] [--median-window 5] [--alpha 0.2] [--noise-celsius 0.33] [--seed 20261201]
        본문 20절 프로그램과 같은 계산. 안정 구간 표준편차, 26°C 도달 반응 시간, 튐이 남긴 차이
  window --counts n [n ...] [--sample-hertz 20]
        최근 n개가 걸친 시간 (본문 09절: 20Hz에서 3개 0.10초, 15개 0.70초)
  spike --values v [v ...]
        평균과 중앙값 (본문 10절: 25.0, 25.2, 47.0 → 32.4와 25.2)
  explore [--window n] [--median-window n] [--alpha a] [--noise-celsius s] [--snapshot 파일.png]
        슬라이더로 세 필터의 설정을 바꾸며 흔들림·지연·튐의 맞바꿈을 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

데이터는 본문 16·20절과 같은 설정의 합성 온도다 (Lab 1 sensor_model). 실측값이 아니며 장비에 접근하지 않는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
MODULE = LESSON.parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(LESSON / "lab1-spread-and-bias"))
sys.path.insert(2, str(MODULE / "05-pwm-duty-signal-analysis" / "lab1-period-and-duty"))
sys.path.insert(3, str(MODULE / "01-voltage-current-resistance" / "lab1-ohms-law"))
from digital_filters import (FilterChoice, FilterKind, exponential_moving_average, largest_deviation,  # noqa: E402
                             lecture_choices, moving_average, moving_median, reaction_seconds, stable_spread,
                             window_span_seconds)
from explorer_tool import ControlSpecification, ExplorerUnavailable, add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from sensor_model import (LECTURE_NOISE_CELSIUS, LECTURE_SAMPLE_HERTZ, LECTURE_SEED, LECTURE_STEP_SECONDS,  # noqa: E402
                          REACTION_LEVEL_CELSIUS, TemperatureRecord, finite_array, lecture_temperature, lecture_truth,
                          lecture_time_axis)

DEFAULT_OUTPUT = HERE / "figures"
SPIKE_HALF_WIDTH_SAMPLES = 10          # 튐 앞뒤 0.5초에서 기준과의 최대 차이를 본다
FILTER_COLORS = {FilterKind.RAW: "lightgray", FilterKind.MOVING_AVERAGE: "tab:blue", FilterKind.MEDIAN: "tab:green",
                 FilterKind.EMA: "tab:orange"}
EXPLORE_CONTROLS = (
    ControlSpecification("window", "Moving average N", 1.0, 41.0, 7.0, 1.0),
    ControlSpecification("median-window", "Median N", 1.0, 41.0, 5.0, 1.0),
    ControlSpecification("alpha", "EMA α", 0.02, 1.0, 0.2, 0.01),
    ControlSpecification("noise-celsius", "Noise σ (°C)", 0.0, 1.0, 0.33, 0.01),
)


def reaction_text(reaction: float | None) -> str:
    return "반응 없음 (26°C에 닿지 않음)" if reaction is None else f"반응 {reaction:.2f}s"


def filter_metrics(record: TemperatureRecord, choice: FilterChoice) -> tuple[np.ndarray, float, float | None, float]:
    """(필터 출력, 안정 구간 표준편차, 반응 시간, 첫 튐 주변 최대 차이)."""
    filtered = choice.apply(record.raw_celsius)
    spike = largest_deviation(filtered, record.truth_celsius, record.spike_indices[0], SPIKE_HALF_WIDTH_SAMPLES)
    return filtered, stable_spread(record.elapsed_seconds, filtered), reaction_seconds(record.elapsed_seconds, filtered), spike


def compare_report(window: int = 7, median_window: int = 5, alpha: float = 0.2,
                   noise_celsius: float = LECTURE_NOISE_CELSIUS, seed: int = LECTURE_SEED) -> list[str]:
    record = lecture_temperature(noise_celsius, seed)
    choices = lecture_choices(window, median_window, alpha)
    lines = [f"합성 온도: 20Hz 20초, 10초에 +2°C, 잡음 σ {noise_celsius:g}°C, 튐 2번 (seed {seed}, 본문 16·20절)"]
    spikes = []
    for choice in choices:
        _, spread, reaction, spike = filter_metrics(record, choice)
        lines.append(f"{choice.label} | 표준편차 {spread:.3f}°C | {reaction_text(reaction)}")
        spikes.append(f"{choice.label} {spike:.2f}")
    return lines + ["5.45초 튐(+3.8°C) 주변 0.5초에서 기준과의 최대 차이(°C): " + ", ".join(spikes),
                    "보관해야 하는 값의 수: " + ", ".join(f"{choice.label} → {choice.stored_samples}개" for choice in choices[1:]),
                    "표준편차 = 1~4초 안정 구간 표본 표준편차, 반응 = 10초 이후 처음 26.0°C 이상이 된 시각 - 10초",
                    "한 번 만든 합성 데이터의 결과다. 표준편차가 가장 작다고 가장 좋은 필터가 아니다 (본문 16절)"]


def window_report(counts: Sequence[int], sample_hertz: float = LECTURE_SAMPLE_HERTZ) -> list[str]:
    lines = [f"샘플링 {number_text(sample_hertz)} Hz (샘플 간격 {number_text(1000 / sample_hertz)} ms)"]
    for count in counts:
        lines.append(f"최근 {count}개: 첫 샘플과 마지막 샘플 사이 {window_span_seconds(count, sample_hertz):.2f}초")
    return lines + ["같은 '최근 N개'라도 샘플링 속도가 다르면 다른 시간 구간이다 (본문 09, 22절)"]


def spike_report(values: Sequence[float]) -> list[str]:
    array = finite_array(values)
    return [f"값: {', '.join(number_text(value) for value in array)}",
            f"평균 {float(np.mean(array)):.4g}, 중앙값 {float(np.median(array)):.4g}",
            "한 번 튄 값은 평균을 크게 끌지만 중앙값은 덜 반영한다. 그 튐이 진짜 사건이라면 중앙값이 지워 버릴 수 있다 (본문 10절)"]


# --- 그림 ---
def plot_filtered(axes: Axes, record: TemperatureRecord, choices: Sequence[FilterChoice], start: float, end: float) -> list[str]:
    shown = (record.elapsed_seconds >= start) & (record.elapsed_seconds <= end)
    axes.plot(record.elapsed_seconds[shown], record.raw_celsius[shown], color="lightgray", linewidth=1, label="raw")
    axes.plot(record.elapsed_seconds[shown], record.truth_celsius[shown], color="black", linestyle="--", linewidth=1,
              label="reference")
    facts = []
    for choice in choices:
        filtered, spread, reaction, _ = filter_metrics(record, choice)
        axes.plot(record.elapsed_seconds[shown], filtered[shown], linewidth=1.8, label=english_label(choice))
        facts.append(f"{choice.label}: 표준편차 {spread:.3f}°C, {reaction_text(reaction)}")
    axes.set_xlabel("Time (s)")
    axes.set_ylabel("Temperature (°C)")
    axes.grid(alpha=0.3)
    return facts


def english_label(choice: FilterChoice) -> str:
    if choice.kind is FilterKind.RAW:
        return "raw"
    if choice.kind is FilterKind.EMA:
        return f"EMA α = {choice.setting:g}"
    name = "moving average" if choice.kind is FilterKind.MOVING_AVERAGE else "median"
    return f"{name} N = {int(choice.setting)}"


def short_label(choice: FilterChoice) -> str:
    """슬라이더 창 숫자 칸용 짧은 이름."""
    if choice.kind is FilterKind.RAW:
        return "Raw"
    if choice.kind is FilterKind.EMA:
        return f"EMA {choice.setting:.2f}"
    return f"{'MA' if choice.kind is FilterKind.MOVING_AVERAGE else 'Median'} {int(choice.setting)}"


def draw_moving_average_three_fifteen(figure: Figure) -> list[str]:
    axes = figure.subplots()
    record = lecture_temperature()
    facts = plot_filtered(axes, record, (FilterChoice("이동평균 3개", FilterKind.MOVING_AVERAGE, 3),
                                         FilterChoice("이동평균 15개", FilterKind.MOVING_AVERAGE, 15)), 6, 14)
    axes.set_title("Moving average of 3 vs 15 samples at 20 Hz (step at 10 s)")
    axes.legend(fontsize=8, loc="upper left")
    return [f"20Hz에서 3개는 {window_span_seconds(3, 20):.2f}초, 15개는 {window_span_seconds(15, 20):.2f}초 구간 (본문 09절)"] + facts


def draw_median_versus_spike(figure: Figure) -> list[str]:
    spike_axes, event_axes = figure.subplots(1, 2, sharey=True)
    record = lecture_temperature()
    choices = (FilterChoice("이동평균 5개", FilterKind.MOVING_AVERAGE, 5), FilterChoice("중앙값 5개", FilterKind.MEDIAN, 5))
    plot_filtered(spike_axes, record, choices, 4.5, 6.5)
    spike_axes.set_title("One spike (+3.8 °C at 5.45 s): median ignores it", fontsize=10)
    spike_axes.legend(fontsize=7, loc="upper left")
    facts = ["본문 10절: 25.0, 25.2, 47.0의 평균 32.4, 중앙값 25.2"]
    for choice in choices:
        _, _, _, spike = filter_metrics(record, choice)
        facts.append(f"튐 주변 최대 차이: {choice.label} {spike:.2f} °C")
    elapsed = lecture_time_axis()
    event = lecture_truth(elapsed)
    real_event = (elapsed >= 5.0) & (elapsed < 5.1)                   # 진짜 0.1초(2샘플) 사건이라고 가정
    truth = event.copy()
    event[real_event] += 4.0
    shown = (elapsed >= 4.5) & (elapsed <= 6.5)
    event_axes.plot(elapsed[shown], event[shown], color="black", linewidth=1, label="a REAL 0.1 s event (no noise)")
    for choice in choices:
        filtered = choice.apply(event)
        event_axes.plot(elapsed[shown], filtered[shown], linewidth=1.8, label=english_label(choice))
        height = float(np.max(filtered[shown] - truth[shown]))
        facts.append(f"진짜 0.1초 사건(+4°C)이 출력에 남긴 높이: {choice.label} {height:+.2f} °C")
    event_axes.set_title("A real 2-sample event: median removes it too", fontsize=10)
    event_axes.set_xlabel("Time (s)")
    event_axes.legend(fontsize=7, loc="upper left")
    event_axes.grid(alpha=0.3)
    return facts + ["무엇을 노이즈로 볼지 먼저 정한다. 화재·충돌처럼 짧은 진짜 사건을 지우면 위험하다 (본문 10절)"]


def draw_ema_slow_and_fast(figure: Figure) -> list[str]:
    axes = figure.subplots()
    record = lecture_temperature()
    facts = plot_filtered(axes, record, (FilterChoice("EMA 0.1", FilterKind.EMA, 0.1), FilterChoice("EMA 0.65", FilterKind.EMA, 0.65)),
                          6, 14)
    axes.set_title("EMA α = 0.10 (smooth, slow) vs α = 0.65 (fast, noisy)")
    axes.legend(fontsize=8, loc="upper left")
    return facts + ["EMA는 이전 출력 하나만 보관한다. 샘플 간격이 일정하지 않으면 같은 α가 같은 시간 특성이 아니다 (본문 11절)"]


def draw_three_filters_same_data(figure: Figure) -> list[str]:
    axes = figure.subplots()
    record = lecture_temperature()
    facts = plot_filtered(axes, record, lecture_choices()[1:], 0, 20)
    raw_spread = stable_spread(record.elapsed_seconds, record.raw_celsius)
    axes.set_title("Same synthetic data, three causal filters (moving average 7, median 5, EMA 0.2)")
    axes.legend(fontsize=8, loc="upper left", ncol=5)
    return [f"원본: 표준편차 {raw_spread:.3f}°C, 반응 0.00s"] + facts + \
        ["같은 데이터·같은 샘플링·같은 지표로 비교해야 공정하다 (본문 12, 22절)"]


def draw_step_delay(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = lecture_time_axis()
    step = 25.0 + 2.0 * (elapsed >= LECTURE_STEP_SECONDS)             # 잡음 없는 깨끗한 계단
    shown = (elapsed >= 9.0) & (elapsed <= 12.0)
    axes.plot(elapsed[shown], step[shown], color="black", linewidth=2, drawstyle="steps-post", label="real step 25 → 27 °C")
    facts = []
    for choice in (FilterChoice("이동평균 7개", FilterKind.MOVING_AVERAGE, 7), FilterChoice("이동평균 15개", FilterKind.MOVING_AVERAGE, 15),
                   FilterChoice("중앙값 5개", FilterKind.MEDIAN, 5), FilterChoice("EMA 0.2", FilterKind.EMA, 0.2),
                   FilterChoice("EMA 0.1", FilterKind.EMA, 0.1)):
        filtered = choice.apply(step)
        axes.plot(elapsed[shown], filtered[shown], ".-", markersize=3, linewidth=1.3, label=english_label(choice))
        half = reaction_seconds(elapsed, filtered, level=26.0)
        ninety = reaction_seconds(elapsed, filtered, level=26.8)
        facts.append(f"{choice.label}: 26.0°C까지 {half:.2f}초, 26.8°C(90%)까지 {ninety:.2f}초")
    axes.axhline(REACTION_LEVEL_CELSIUS, color="gray", linestyle=":")
    axes.set_xlabel("Time (s)")
    axes.set_ylabel("Temperature (°C)")
    axes.set_title("No noise at all: every filter still arrives late")
    axes.legend(fontsize=8, loc="lower right")
    axes.grid(alpha=0.3)
    return facts + ["표시용이면 늦어도 괜찮을 수 있지만, 과열·안전 감지라면 이 지연이 곧 늦은 경보다 (본문 13절)"]


def tradeoff_points() -> dict[FilterKind, list[tuple[float, float]]]:
    record = lecture_temperature()
    points: dict[FilterKind, list[tuple[float, float]]] = {}
    settings = {FilterKind.MOVING_AVERAGE: range(1, 32, 2), FilterKind.MEDIAN: range(1, 32, 2),
                FilterKind.EMA: (1.0, 0.8, 0.65, 0.5, 0.4, 0.3, 0.2, 0.15, 0.1, 0.07, 0.05)}
    for kind, values in settings.items():
        for setting in values:
            _, spread, reaction, _ = filter_metrics(record, FilterChoice("", kind, setting))
            if reaction is not None:
                points.setdefault(kind, []).append((reaction, spread))
    return points


def draw_spread_and_reaction(figure: Figure) -> list[str]:
    bars, tradeoff = figure.subplots(1, 2)
    record = lecture_temperature()
    names, spreads, reactions = [], [], []
    facts = []
    for choice in lecture_choices():
        _, spread, reaction, _ = filter_metrics(record, choice)
        names.append(english_label(choice))
        spreads.append(spread)
        reactions.append(reaction if reaction is not None else np.nan)
        facts.append(f"{choice.label} | 표준편차 {spread:.3f}°C | {reaction_text(reaction)}")
    positions = np.arange(len(names))
    bars.bar(positions - 0.2, spreads, width=0.4, color="tab:blue", label="stable spread (°C)")
    bars.bar(positions + 0.2, reactions, width=0.4, color="tab:red", label="reaction to 26 °C (s)")
    bars.set_xticks(positions, names, fontsize=8)
    bars.set_title("Lecture table (section 16)", fontsize=10)
    bars.legend(fontsize=8)
    bars.grid(alpha=0.3, axis="y")
    for kind, points in tradeoff_points().items():
        reaction_values, spread_values = zip(*points)
        tradeoff.plot(reaction_values, spread_values, "o-", color=FILTER_COLORS[kind], markersize=4, label=kind.value)
    tradeoff.set_xlabel("Reaction to 26 °C after the step (s)")
    tradeoff.set_ylabel("Stable spread (°C)")
    tradeoff.set_title("Many settings: less spread costs more delay", fontsize=10)
    tradeoff.legend(fontsize=8)
    tradeoff.grid(alpha=0.3)
    return facts + ["오른쪽: 이동평균·중앙값 N 1~31, EMA α 1.0~0.05. 흔들림을 줄일수록 반응이 늦어진다 (본문 13, 16절)"]


FIGURES: dict[str, FigureEntry] = {
    "moving-average-3-vs-15": FigureEntry("09", "이동평균 3개와 15개는 무엇이 다른가?", draw_moving_average_three_fifteen, (10, 4.5),
                                          "synthetic data, not measured"),
    "median-vs-spike": FigureEntry("10", "중앙값은 튐을 지운다. 진짜 짧은 사건도 지울까?", draw_median_versus_spike, (12, 4.5),
                                   "synthetic data, not measured"),
    "ema-010-vs-065": FigureEntry("11", "EMA 계수 0.10과 0.65는 어떻게 다르게 반응하는가?", draw_ema_slow_and_fast, (10, 4.5),
                                  "synthetic data, not measured"),
    "three-filters-same-data": FigureEntry("12", "같은 데이터에 세 필터를 걸면?", draw_three_filters_same_data, (12, 4.5),
                                           "synthetic data, not measured"),
    "step-delay": FigureEntry("13", "잡음이 없어도 필터는 늦게 도착하는가?", draw_step_delay, (10, 4.5),
                              "noise-free synthetic step"),
    "spread-and-reaction": FigureEntry("16", "흔들림을 줄이는 대가는 얼마의 지연인가?", draw_spread_and_reaction, (12, 4.5),
                                       "synthetic data, not measured"),
}


# --- explore ---
def explore_choices(values: Mapping[str, float]) -> tuple[FilterChoice, ...]:
    return lecture_choices(int(round(values["window"])), int(round(values["median-window"])), round(values["alpha"], 2))


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    record = lecture_temperature(values["noise-celsius"])
    whole, zoom = plot_axes
    lines = ["Filter       spread  react   spike", "             (°C)    (s)     (°C)"]
    for axes, start, end in ((whole, 0.0, 20.0), (zoom, 9.0, 12.0)):
        shown = (record.elapsed_seconds >= start) & (record.elapsed_seconds <= end)
        axes.plot(record.elapsed_seconds[shown], record.truth_celsius[shown], color="black", linestyle="--", linewidth=1,
                  label="reference")
        for choice in explore_choices(values):
            filtered, spread, reaction, spike = filter_metrics(record, choice)
            axes.plot(record.elapsed_seconds[shown], filtered[shown], color=FILTER_COLORS[choice.kind],
                      linewidth=1 if choice.kind is FilterKind.RAW else 1.6, label=english_label(choice))
            if axes is whole:
                reaction_cell = "none" if reaction is None else f"{reaction:.2f}"
                lines.append(f"{short_label(choice):<12} {spread:.3f}   {reaction_cell:<6}  {spike:.2f}")
        axes.set_ylabel("°C")
        axes.grid(alpha=0.3)
    zoom.axhline(REACTION_LEVEL_CELSIUS, color="gray", linestyle=":")
    whole.legend(fontsize=7, loc="upper left", ncol=5)
    whole.set_xlabel("Time (s) — spikes at 5.45 s and 15.25 s")
    zoom.set_xlabel("Zoom 9–12 s: the step at 10 s, dotted line = 26 °C")
    choices = explore_choices(values)
    return lines + ["", "spread: std of 1-4 s", "react: first ≥ 26 °C after 10 s", "spike: max error near 5.45 s", "",
                    "Values kept in memory:"] + [f"  {short_label(choice):<10} {choice.stored_samples}" for choice in choices[1:]]


EXPLORE_TITLE = "Three causal filters on the same synthetic temperature (section 20 settings, seed 20261201)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="이동평균·중앙값·EMA 비교: 계산, 그림, 슬라이더 창")
    commands = parser.add_subparsers(dest="command_name", required=True)
    compare = commands.add_parser("compare", help="본문 20절과 같은 비교 (표준편차, 반응 시간)")
    compare.add_argument("--window", type=int, default=7)
    compare.add_argument("--median-window", type=int, default=5)
    compare.add_argument("--alpha", type=float, default=0.2)
    compare.add_argument("--noise-celsius", type=float, default=LECTURE_NOISE_CELSIUS)
    compare.add_argument("--seed", type=int, default=LECTURE_SEED)
    window = commands.add_parser("window", help="최근 N개가 걸친 시간 (본문 09절)")
    window.add_argument("--counts", type=int, nargs="+", required=True)
    window.add_argument("--sample-hertz", type=float, default=LECTURE_SAMPLE_HERTZ)
    spike = commands.add_parser("spike", help="평균과 중앙값 (본문 10절)")
    spike.add_argument("--values", type=float, nargs="+", required=True)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "compare":
            print("\n".join(compare_report(options.window, options.median_window, options.alpha, options.noise_celsius,
                                           options.seed)))
        elif options.command_name == "window":
            print("\n".join(window_report(options.counts, options.sample_hertz)))
        elif options.command_name == "spike":
            print("\n".join(spike_report(options.values)))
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
