"""Lab 2: 파형을 보고 숫자를 읽는다 — 오실로스코프·로직 분석기·멀티미터, 잡음과 지터 (본문 11, 12, 18, 21, 25, 28절).

명령:
  read --period-ms T --high-ms t [--high-volts 3.3] [--low-volts 0]
        파형에서 읽은 주기·HIGH 시간으로 주파수·듀티비·평균을 구한다 (본문 12절)
  measure --hertz f --duty 퍼센트 [--capture-ms 20] [--sample-hertz 1000000] [--noise-millivolts 0]
          [--jitter-microseconds 0] [--rise-microseconds 0] [--threshold-volts 1.65] [--seed 7]
        합성 캡처를 만들고 문턱·에지로 주파수·듀티비를 다시 잰다
  explore [--noise-millivolts ..] [--jitter-microseconds ..] [--rise-microseconds ..] [--threshold-volts ..] [--snapshot 파일.png]
        1kHz 30% 합성 캡처를 슬라이더로 망가뜨려 보며 측정값이 어떻게 바뀌는지 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

캡처는 모두 계산으로 만든 합성 데이터이고, 잡음·지터·상승 시간의 크기는 설명용 가정이다. 장비에 접근하지 않는다.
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
MODULE = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(2, str(MODULE / "01-voltage-current-resistance" / "lab1-ohms-law"))
from capture_model import (Imperfections, NotEnoughEdges, hysteresis_levels, logic_levels, measure_pwm,  # noqa: E402
                           rising_edge_indices, synthetic_capture)
from explorer_tool import (ControlSpecification, ExplorerUnavailable, add_explore_command,  # noqa: E402
                           run_explore_command)
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from pwm_model import (LECTURE_HIGH_VOLTS, LECTURE_LOW_VOLTS, MICRO_PER_BASE, MILLI_PER_BASE,  # noqa: E402
                       PERCENT_PER_RATIO, average_volts, require_positive)

DEFAULT_OUTPUT = HERE / "figures"
DEFAULT_SEED = 7
DEFAULT_SAMPLE_HERTZ = 1e6
DEFAULT_THRESHOLD_VOLTS = LECTURE_HIGH_VOLTS / 2
SOFTWARE_JITTER_SECONDS = 20e-6        # 설명용 가정: 소프트웨어 PWM의 에지 흔들림 σ 20µs (실측 아님)
EXPLORE_HERTZ = 1000.0                 # 본문 11절의 1kHz 30%
EXPLORE_DUTY_RATIO = 0.30
EXPLORE_CAPTURE_SECONDS = 0.005          # 5주기: 평균이 이상적 값과 같고, t = 0의 시작은 에지로 세지 않아 진짜 상승 에지는 4개
EXPLORE_TRUE_EDGES = 4
MAXIMUM_CAPTURE_SAMPLES = 2_000_000      # measure 명령의 메모리·시간 보호
EXPLORE_CONTROLS = (
    ControlSpecification("noise-millivolts", "Noise σ (mV)", 0.0, 400.0, 0.0, 10.0),
    ControlSpecification("jitter-microseconds", "Edge jitter σ (µs)", 0.0, 100.0, 0.0, 5.0),
    ControlSpecification("rise-microseconds", "Rise time (µs)", 0.0, 300.0, 0.0, 10.0),
    ControlSpecification("threshold-volts", "Logic threshold (V)", 0.2, 3.1, 1.65, 0.05),
)


def read_report(period_milliseconds: float, high_milliseconds: float, high_volts: float = LECTURE_HIGH_VOLTS,
                low_volts: float = LECTURE_LOW_VOLTS) -> list[str]:
    require_positive(period_milliseconds=period_milliseconds)
    if not 0 <= high_milliseconds <= period_milliseconds:      # nan도 여기서 걸린다
        raise ValueError(f"HIGH 시간은 0 이상 주기 이하여야 한다: {high_milliseconds}")
    if not high_volts > low_volts:
        raise ValueError(f"HIGH 전압이 LOW보다 높아야 한다: {high_volts}, {low_volts}")
    ratio = high_milliseconds / period_milliseconds
    frequency = MILLI_PER_BASE / period_milliseconds
    average = average_volts(ratio, high_volts, low_volts)
    return [f"주파수 = 1 / {number_text(period_milliseconds)} ms = {number_text(frequency)} Hz",
            f"듀티비 = {number_text(high_milliseconds)} / {number_text(period_milliseconds)} × 100 = {number_text(ratio * PERCENT_PER_RATIO)}%",
            f"LOW 시간 = {number_text(period_milliseconds)} - {number_text(high_milliseconds)} = "
            f"{number_text(period_milliseconds - high_milliseconds)} ms",
            f"이상적 평균 = 면적 {number_text(high_volts - low_volts)} V × {number_text(high_milliseconds)} ms ÷ "
            f"{number_text(period_milliseconds)} ms + {number_text(low_volts)} V = {number_text(average)} V",
            "→ 평균은 파형의 높이가 아니라 면적을 시간으로 나눈 값이다 (본문 12절)"]


def measured_text(measurement_hertz: float, measurement_duty: float) -> str:
    return f"{number_text(measurement_hertz)} Hz, 듀티비 {measurement_duty * PERCENT_PER_RATIO:.1f}%"


def measure_report(frequency_hertz: float, duty_percent: float, capture_seconds: float = 0.020,
                   sample_hertz: float = DEFAULT_SAMPLE_HERTZ, imperfections: Imperfections = Imperfections(),
                   threshold_volts: float = DEFAULT_THRESHOLD_VOLTS, seed: int = DEFAULT_SEED) -> list[str]:
    if not 0 <= duty_percent <= PERCENT_PER_RATIO:        # nan도 여기서 걸린다
        raise ValueError(f"듀티비는 0~100% 사이여야 한다: {duty_percent}")
    ratio = duty_percent / PERCENT_PER_RATIO
    elapsed, volts = synthetic_capture(frequency_hertz, ratio, capture_seconds, sample_hertz, imperfections,
                                       np.random.default_rng(seed))
    levels = logic_levels(volts, threshold_volts)
    lines = [f"합성 캡처: {number_text(frequency_hertz)} Hz, 듀티비 {number_text(duty_percent)}%, "
             f"{number_text(capture_seconds * MILLI_PER_BASE)} ms를 {number_text(sample_hertz)} Hz로 ({len(elapsed)}점, seed {seed})",
             f"불완전함(가정): 상승 시간 {number_text(imperfections.rise_seconds * MICRO_PER_BASE)} µs, "
             f"잡음 σ {number_text(imperfections.noise_volts * MILLI_PER_BASE)} mV, "
             f"지터 σ {number_text(imperfections.jitter_seconds * MICRO_PER_BASE)} µs, 문턱 {number_text(threshold_volts)} V",
             f"캡처 평균 전압 {float(volts.mean()):.3f} V (멀티미터가 보는 쪽에 가까운 값, 이상적 평균 "
             f"{average_volts(ratio):.3f} V)"]
    try:
        measurement = measure_pwm(levels, sample_hertz)
    except NotEnoughEdges as error:
        return lines + [f"측정 불가: {error}"]
    periods = measurement.periods_seconds * MICRO_PER_BASE
    lines += [f"측정: {measured_text(measurement.frequency_hertz, measurement.duty_ratio)} "
              f"(상승 에지 {measurement.rising_edge_count}개)",
              f"주기 하나하나: 최소 {periods.min():.1f} µs, 최대 {periods.max():.1f} µs"]
    expected_edges = int(np.ceil(capture_seconds * frequency_hertz)) - 1
    if measurement.rising_edge_count > expected_edges + 1:
        lines.append(f"→ 상승 에지가 예상(약 {expected_edges}개)보다 많다. 문턱 근처 잡음이 가짜 에지를 만든다 (본문 18, 25절)")
    return lines


# --- 그림 ---
def plot_capture(axes: Axes, elapsed: np.ndarray, volts: np.ndarray, **style: object) -> None:
    axes.plot(elapsed * MILLI_PER_BASE, volts, **style)


def draw_scope_reading(figure: Figure) -> list[str]:
    axes = figure.subplots()
    imperfections = Imperfections(rise_seconds=5e-6, noise_volts=0.03)
    elapsed, volts = synthetic_capture(1000.0, 0.30, 0.003, DEFAULT_SAMPLE_HERTZ, imperfections, np.random.default_rng(1))
    plot_capture(axes, elapsed, volts, color="gold", linewidth=1)
    axes.set_facecolor("#10141a")
    axes.grid(color="#3a4048")
    marks = (("① HIGH ≈ 3.3 V", (0.15, 3.3), (0.15, 3.85)), ("② LOW ≈ 0 V", (0.65, 0.0), (0.55, 0.55)))
    for text, point, place in marks:
        axes.annotate(text, point, place, color="white", fontsize=9, arrowprops={"arrowstyle": "->", "color": "white"})
    for start, end, height, text in ((1.0, 2.0, 4.3, "③ period 1 ms"), (1.0, 1.3, 3.75, "④ HIGH 0.3 ms")):
        axes.annotate("", xy=(start, height), xytext=(end, height), arrowprops={"arrowstyle": "<->", "color": "white"})
        axes.text((start + end) / 2, height + 0.08, text, color="white", ha="center", fontsize=9)
    axes.text(2.05, 2.2, "⑤ duty = 0.3 / 1 = 30%", color="white", fontsize=10)
    axes.set_ylim(-0.5, 4.8)
    axes.set_xlabel("Time (ms)")
    axes.set_ylabel("Voltage (V)")
    axes.set_title("Reading a 1 kHz, 30% PWM like an oscilloscope (synthetic trace)")
    measurement = measure_pwm(logic_levels(volts, DEFAULT_THRESHOLD_VOLTS), DEFAULT_SAMPLE_HERTZ)
    return ["① HIGH 전압 ② LOW 전압 ③ 주기 ④ HIGH 유지 시간 ⑤ 듀티비가 설정과 같은가 (본문 11절의 다섯 질문)",
            f"합성 캡처(상승 5µs, 잡음 30mV)에서 다시 잰 값: {measured_text(measurement.frequency_hertz, measurement.duty_ratio)}",
            "프로브 그라운드 클립은 회로의 GND에만 연결한다 (본문 11절)"]


def draw_read_by_area(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 0.004, 40000, endpoint=False)
    volts = np.where((elapsed * 500) % 1.0 < 0.6, LECTURE_HIGH_VOLTS, 0.0)
    plot_capture(axes, elapsed, volts, color="tab:blue", linewidth=2)
    axes.fill_between(elapsed * MILLI_PER_BASE, 0, volts, color="tab:orange", alpha=0.35, label="area under the wave")
    axes.axhline(1.98, color="tab:red", linestyle="--", label="area ÷ time = 1.98 V")
    for start, end, height, text in ((0.0, 2.0, 4.1, "period 2.0 ms → 500 Hz"), (0.0, 1.2, 3.6, "HIGH 1.2 ms"),
                                     (1.2, 2.0, 3.6, "LOW 0.8 ms")):
        axes.annotate("", xy=(start, height), xytext=(end, height), arrowprops={"arrowstyle": "<->"})
        axes.text((start + end) / 2, height + 0.08, text, ha="center", fontsize=9)
    axes.text(2.1, 2.6, "per period: 3.3 V × 1.2 ms = 3.96 V·ms\n3.96 V·ms ÷ 2.0 ms = 1.98 V", fontsize=9)
    axes.set_ylim(-0.2, 4.6)
    axes.set_xlabel("Time (ms)")
    axes.set_ylabel("Voltage (V)")
    axes.set_title("500 Hz, 60%: the average is area divided by time, not the height")
    axes.legend(loc="upper right", fontsize=8)
    axes.grid(alpha=0.3)
    return read_report(2.0, 1.2)[:4]


def draw_three_instruments(figure: Figure) -> list[str]:
    panels = figure.subplots(3, 2, sharey="row", height_ratios=(1.4, 0.8, 0.35))
    imperfections = Imperfections(rise_seconds=20e-6, noise_volts=0.04)
    facts = []
    for column, frequency in enumerate((1000.0, 100.0)):
        elapsed, volts = synthetic_capture(frequency, 0.5, 0.030, 200e3, imperfections, np.random.default_rng(3 + column))
        levels = logic_levels(volts, DEFAULT_THRESHOLD_VOLTS)
        measurement = measure_pwm(levels, 200e3)
        scope, logic, meter = panels[:, column]
        plot_capture(scope, elapsed, volts, color="gold", linewidth=0.8)
        scope.set_facecolor("#10141a")
        scope.set_title(f"{number_text(frequency)} Hz, 50% — oscilloscope: voltage vs time", fontsize=9)
        logic.step(elapsed * MILLI_PER_BASE, levels.astype(int), where="post", color="tab:green")
        logic.set_yticks([0, 1])
        logic.set_title(f"logic analyzer: 0/1 at {DEFAULT_THRESHOLD_VOLTS} V → {number_text(measurement.frequency_hertz)} Hz, "
                        f"{measurement.duty_ratio * PERCENT_PER_RATIO:.1f}%", fontsize=9)
        meter.set_axis_off()
        meter.text(0.5, 0.45, f"meter-like average: {float(volts.mean()):.2f} V", ha="center", va="center", fontsize=13,
                   family="monospace", bbox={"facecolor": "#e8f0e0", "edgecolor": "gray"})
        logic.set_xlabel("Time (ms)")
        facts.append(f"{number_text(frequency)}Hz 50%: 로직 분석기 {measured_text(measurement.frequency_hertz, measurement.duty_ratio)},"
                     f" 시간 평균 {float(volts.mean()):.2f} V")
    return facts + ["두 신호의 평균은 같다. 숫자 하나(평균)로는 주파수를 알 수 없다 (본문 18절)",
                    "실제 멀티미터 표시는 측정 방식·기종·주파수에 따라 다르다. 여기 숫자는 캡처의 산술 평균이다"]


def draw_noise_and_threshold(figure: Figure) -> list[str]:
    analog, single, double = figure.subplots(3, 1, sharex=True, height_ratios=(1.4, 0.7, 0.7))
    imperfections = Imperfections(rise_seconds=150e-6, noise_volts=0.15)
    elapsed, volts = synthetic_capture(1000.0, 0.5, 0.004, DEFAULT_SAMPLE_HERTZ, imperfections, np.random.default_rng(11))
    single_levels = logic_levels(volts, DEFAULT_THRESHOLD_VOLTS)
    double_levels = hysteresis_levels(volts, 1.2, 2.1)
    single_edges, double_edges = rising_edge_indices(single_levels), rising_edge_indices(double_levels)
    plot_capture(analog, elapsed, volts, color="tab:blue", linewidth=0.6)
    analog.axhline(DEFAULT_THRESHOLD_VOLTS, color="tab:red", label="one threshold 1.65 V")
    analog.axhspan(1.2, 2.1, color="tab:green", alpha=0.15, label="two thresholds 1.2 / 2.1 V (hysteresis)")
    analog.legend(loc="upper right", fontsize=8)
    analog.set_ylabel("Voltage (V)")
    analog.set_title("Slow edges + noise (synthetic): one threshold sees extra edges", fontsize=10)
    single.step(elapsed * MILLI_PER_BASE, single_levels.astype(int), where="post", color="tab:red")
    single.plot(elapsed[single_edges] * MILLI_PER_BASE, np.ones(len(single_edges)), "v", color="black", markersize=5)
    single.set_title(f"one threshold: {len(single_edges)} rising edges", fontsize=9)
    double.step(elapsed * MILLI_PER_BASE, double_levels.astype(int), where="post", color="tab:green")
    double.plot(elapsed[double_edges] * MILLI_PER_BASE, np.ones(len(double_edges)), "v", color="black", markersize=5)
    double.set_title(f"two thresholds: {len(double_edges)} rising edges", fontsize=9)
    double.set_xlabel("Time (ms)")
    for axes in (single, double):
        axes.set_yticks([0, 1])
    return [f"4 ms 동안 진짜 상승 에지는 3개(1, 2, 3 ms). 문턱 하나: {len(single_edges)}개, 문턱 두 개: {len(double_edges)}개",
            "느린 에지가 문턱 근처에 머무는 동안 잡음이 문턱을 여러 번 넘나든다 → 주파수가 터무니없이 높게 잰다",
            "코드가 틀렸다고 단정하기 전에 측정 위치·문턱·잡음을 구분한다 (본문 25절). 두 문턱 값은 설명용 선택이다"]


def draw_software_versus_hardware(figure: Figure) -> list[str]:
    histogram = figure.subplots()
    facts = []
    for label, jitter, color in (("hardware timer (jitter ≈ 0)", 0.0, "tab:blue"),
                                 (f"software PWM (assumed jitter σ {SOFTWARE_JITTER_SECONDS * MICRO_PER_BASE:.0f} µs)",
                                  SOFTWARE_JITTER_SECONDS, "tab:orange")):
        _, volts = synthetic_capture(1000.0, 0.5, 0.200, DEFAULT_SAMPLE_HERTZ, Imperfections(jitter_seconds=jitter),
                                     np.random.default_rng(21))
        measurement = measure_pwm(logic_levels(volts, DEFAULT_THRESHOLD_VOLTS), DEFAULT_SAMPLE_HERTZ)
        periods = measurement.periods_seconds * MICRO_PER_BASE
        histogram.hist(periods, bins=np.arange(900, 1101, 4), color=color, alpha=0.7, label=label)
        facts.append(f"{label}: 주기 {len(periods)}개, 평균 {periods.mean():.1f} µs, 범위 {periods.min():.0f} ~ {periods.max():.0f} µs, "
                     f"평균 주파수 {number_text(measurement.frequency_hertz)} Hz")
    histogram.set_xlabel("Each measured period (µs), set to 1000 µs")
    histogram.set_ylabel("Count")
    histogram.set_title("1 kHz for 200 ms: same average frequency, different period-to-period stability")
    histogram.legend(fontsize=8)
    histogram.grid(alpha=0.3)
    return facts + ["평균 주파수는 거의 같아도 주기 하나하나는 흔들린다. 지터 크기는 가정이며 Raspberry Pi 실측이 아니다 (본문 21절)"]


FIGURES: dict[str, FigureEntry] = {
    "scope-1khz-30": FigureEntry("11", "오실로스코프 화면에서 무엇을 읽는가?", draw_scope_reading, (10, 4.5),
                                 "synthetic trace, assumed imperfections"),
    "read-500hz-60": FigureEntry("12", "주기 2ms, HIGH 1.2ms 파형의 주파수·듀티비·평균은?", draw_read_by_area, (10, 4.5),
                                 "ideal square wave"),
    "three-instruments": FigureEntry("18", "오실로스코프·로직 분석기·평균값은 같은 신호에서 무엇을 보여 주는가?",
                                     draw_three_instruments, (12, 6.5), "synthetic traces, assumed imperfections"),
    "noise-and-threshold": FigureEntry("18, 25", "느린 에지와 잡음이 있으면 문턱 판정은 어떻게 틀리는가?",
                                       draw_noise_and_threshold, (10, 6.5), "synthetic trace, assumed imperfections"),
    "software-vs-hardware-timing": FigureEntry("21", "소프트웨어 PWM과 하드웨어 PWM의 주기 흔들림은 어떻게 다른가?",
                                               draw_software_versus_hardware, (10, 4.5), "synthetic edges, assumed jitter"),
}


# --- explore ---
def explore_capture(values: Mapping[str, float]) -> tuple[np.ndarray, np.ndarray]:
    imperfections = Imperfections(rise_seconds=values["rise-microseconds"] / MICRO_PER_BASE,
                                  noise_volts=values["noise-millivolts"] / MILLI_PER_BASE,
                                  jitter_seconds=values["jitter-microseconds"] / MICRO_PER_BASE)
    return synthetic_capture(EXPLORE_HERTZ, EXPLORE_DUTY_RATIO, EXPLORE_CAPTURE_SECONDS, DEFAULT_SAMPLE_HERTZ, imperfections,
                             np.random.default_rng(DEFAULT_SEED))


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    analog, logic = plot_axes
    threshold = values["threshold-volts"]
    elapsed, volts = explore_capture(values)
    levels = logic_levels(volts, threshold)
    edges = rising_edge_indices(levels)
    plot_capture(analog, elapsed, volts, color="tab:blue", linewidth=0.7, label="captured voltage (synthetic)")
    analog.axhline(threshold, color="tab:red", linestyle="--", label=f"threshold {threshold:.2f} V")
    analog.plot(elapsed[edges] * MILLI_PER_BASE, np.full(len(edges), threshold), "v", color="black", label="rising edges found")
    analog.set_ylim(-1.0, 4.4)
    analog.set_ylabel("Voltage (V)")
    analog.legend(loc="upper right", fontsize=8, ncol=3)
    analog.grid(alpha=0.3)
    logic.step(elapsed * MILLI_PER_BASE, levels.astype(int), where="post", color="tab:green")
    logic.set_yticks([0, 1])
    logic.set_ylim(-0.2, 1.3)
    logic.set_xlabel("Time (ms)")
    logic.set_ylabel("Logic level")
    logic.grid(alpha=0.3)
    lines = ["Set:      1000 Hz, 30.0 %", f"Mean V:   {float(volts.mean()):.3f} V (ideal 0.990)", ""]
    try:
        measurement = measure_pwm(levels, DEFAULT_SAMPLE_HERTZ)
    except NotEnoughEdges:
        return lines + [f"Edges:    {len(edges)}", "Measured: not possible", "(fewer than 2 rising edges)"]
    periods = measurement.periods_seconds * MICRO_PER_BASE
    lines += [f"Edges:    {measurement.rising_edge_count} (true: {EXPLORE_TRUE_EDGES})",
              f"Measured: {measurement.frequency_hertz:.0f} Hz", f"          {measurement.duty_ratio * PERCENT_PER_RATIO:.1f} %",
              f"Periods:  {periods.min():.0f} ~ {periods.max():.0f} µs"]
    if measurement.rising_edge_count > EXPLORE_TRUE_EDGES:
        lines += ["", "Extra edges: noise crosses", "the threshold more than once."]
    return lines


EXPLORE_TITLE = "Capture explorer: 1 kHz, 30% PWM with assumed noise, jitter and slow edges (synthetic)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="파형 읽기: 계산, 합성 캡처 측정, 그림, 슬라이더 창")
    commands = parser.add_subparsers(dest="command_name", required=True)
    read = commands.add_parser("read", help="주기·HIGH 시간 → 주파수·듀티비·평균 (본문 12절)")
    read.add_argument("--period-ms", type=float, required=True)
    read.add_argument("--high-ms", type=float, required=True)
    read.add_argument("--high-volts", type=float, default=LECTURE_HIGH_VOLTS)
    read.add_argument("--low-volts", type=float, default=LECTURE_LOW_VOLTS)
    measure = commands.add_parser("measure", help="합성 캡처에서 주파수·듀티비를 다시 잰다")
    measure.add_argument("--hertz", type=float, required=True)
    measure.add_argument("--duty", type=float, required=True, help="퍼센트 (0~100)")
    measure.add_argument("--capture-ms", type=float, default=20.0)
    measure.add_argument("--sample-hertz", type=float, default=DEFAULT_SAMPLE_HERTZ)
    measure.add_argument("--noise-millivolts", type=float, default=0.0)
    measure.add_argument("--jitter-microseconds", type=float, default=0.0)
    measure.add_argument("--rise-microseconds", type=float, default=0.0)
    measure.add_argument("--threshold-volts", type=float, default=DEFAULT_THRESHOLD_VOLTS)
    measure.add_argument("--seed", type=int, default=DEFAULT_SEED)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "read":
            print("\n".join(read_report(options.period_ms, options.high_ms, options.high_volts, options.low_volts)))
        elif options.command_name == "measure":
            if not options.capture_ms / MILLI_PER_BASE * options.sample_hertz <= MAXIMUM_CAPTURE_SAMPLES:
                raise ValueError(f"캡처가 너무 크다: 샘플 수(capture-ms ÷ 1000 × sample-hertz)는 {MAXIMUM_CAPTURE_SAMPLES} 이하")
            imperfections = Imperfections(options.rise_microseconds / MICRO_PER_BASE, options.noise_millivolts / MILLI_PER_BASE,
                                          options.jitter_microseconds / MICRO_PER_BASE)
            print("\n".join(measure_report(options.hertz, options.duty, options.capture_ms / MILLI_PER_BASE, options.sample_hertz,
                                           imperfections, options.threshold_volts, options.seed)))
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
