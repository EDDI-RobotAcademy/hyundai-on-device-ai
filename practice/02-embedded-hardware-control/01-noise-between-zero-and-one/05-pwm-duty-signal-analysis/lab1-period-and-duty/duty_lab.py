"""Lab 1: 주기·주파수·듀티비·평균 전압 (본문 01~07, 13, 20절).

명령:
  calculate --hertz f --duty 퍼센트 [--high-volts 3.3] [--low-volts 0]
        주기 → ON 시간 → OFF 시간 → 이상적 평균 전압 (본문 13절의 계산 순서)
  simulate [--hertz 1000] [--duty 25] [--milliseconds 4]
        본문 20절 PC 예제와 같은 계산과 출력
  explore [--frequency-hertz f] [--duty-percent d] [--snapshot 파일.png]
        슬라이더로 주파수·듀티비를 바꾸며 파형과 숫자를 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

파형은 이상적인 직각 파형이다. 실제 GPIO에 접근하지 않는다.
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
from explorer_tool import (ControlSpecification, ExplorerUnavailable, add_explore_command,  # noqa: E402
                           run_explore_command)
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from pwm_model import (LECTURE_HIGH_VOLTS, LECTURE_LOW_VOLTS, MILLI_PER_BASE, PERCENT_PER_RATIO,  # noqa: E402
                       average_volts, on_off_seconds, pwm_wave, require_positive)

DEFAULT_OUTPUT = HERE / "figures"
LECTURE_DUTIES_PERCENT = (0.0, 25.0, 50.0, 75.0, 100.0)    # 본문 05, 07절
SIMULATION_POINTS_PER_MILLISECOND = 1000                   # 본문 20절: 4ms에 4001점
EXPLORE_WINDOW_SECONDS = 0.010
EXPLORE_CONTROLS = (
    ControlSpecification("frequency-hertz", "PWM frequency (Hz)", 100.0, 2000.0, 1000.0, 50.0),
    ControlSpecification("duty-percent", "Duty (%)", 0.0, 100.0, 25.0, 1.0),
)


def percent_to_ratio(duty_percent: float) -> float:
    ratio = duty_percent / PERCENT_PER_RATIO
    if not 0.0 <= ratio <= 1.0:          # nan도 여기서 걸린다
        raise ValueError(f"듀티비는 0~100% 사이여야 한다: {duty_percent}")
    return ratio


def edge_note(duty_ratio: float, frequency_hertz: float) -> str:
    if duty_ratio == 0.0:
        return "에지가 없다: 계속 LOW (본문 05절의 극단 상태)"
    if duty_ratio == 1.0:
        return "에지가 없다: 계속 HIGH (본문 05절의 극단 상태)"
    return f"1초에 켜고 끄기 {number_text(frequency_hertz)}번 (상승 에지 {number_text(frequency_hertz)}개)"


def calculate_report(frequency_hertz: float, duty_percent: float, high_volts: float = LECTURE_HIGH_VOLTS,
                     low_volts: float = LECTURE_LOW_VOLTS) -> list[str]:
    ratio = percent_to_ratio(duty_percent)
    if not high_volts > low_volts:
        raise ValueError(f"HIGH 전압이 LOW보다 높아야 한다: {high_volts}, {low_volts}")
    on, off = on_off_seconds(frequency_hertz, ratio)
    period = on + off
    average = average_volts(ratio, high_volts, low_volts)
    return [f"① 주기 T = 1 / {number_text(frequency_hertz)} Hz = {number_text(period * MILLI_PER_BASE)} ms",
            f"② ON 시간 = {number_text(period * MILLI_PER_BASE)} ms × {number_text(duty_percent)}% = {number_text(on * MILLI_PER_BASE)} ms",
            f"③ OFF 시간 = {number_text(period * MILLI_PER_BASE)} - {number_text(on * MILLI_PER_BASE)} = {number_text(off * MILLI_PER_BASE)} ms",
            f"④ 이상적 평균 = {number_text(ratio)} × {number_text(high_volts)} V + {number_text(1 - ratio)} × {number_text(low_volts)} V"
            f" = {number_text(average)} V",
            edge_note(ratio, frequency_hertz),
            f"→ 핀의 순간 전압은 {number_text(high_volts)} V 또는 {number_text(low_volts)} V다. "
            f"{number_text(average)} V는 시간 평균이다 (본문 07절)"]


def simulate_report(frequency_hertz: float = 1000.0, duty_percent: float = 25.0, milliseconds: float = 4.0) -> list[str]:
    """본문 20절의 PC 예제와 같은 계산. 화면 출력 세 줄은 본문의 '예상 출력'과 같다."""
    require_positive(milliseconds=milliseconds)
    ratio = percent_to_ratio(duty_percent)
    point_count = int(round(milliseconds * SIMULATION_POINTS_PER_MILLISECOND)) + 1
    elapsed = np.linspace(0, milliseconds / MILLI_PER_BASE, point_count)
    voltage = pwm_wave(elapsed, frequency_hertz, ratio)
    period_milliseconds = MILLI_PER_BASE / frequency_hertz
    high_count = int(np.sum(voltage == LECTURE_HIGH_VOLTS))
    return [f"주기: {period_milliseconds:.2f} ms",
            f"ON 시간: {period_milliseconds * ratio:.2f} ms",
            f"이상적 평균: {LECTURE_HIGH_VOLTS * ratio:.3f} V",
            f"배열: {point_count}점 중 HIGH {high_count}점 ({high_count / point_count * PERCENT_PER_RATIO:.2f}%), "
            f"배열 평균 {float(voltage.mean()):.4f} V, {number_text(milliseconds / period_milliseconds)}주기",
            "→ Python 배열로 만든 시뮬레이션이다. 하드웨어의 타이밍 정밀도를 시험한 결과가 아니다 (본문 20절)"]


# --- 그림 ---
def draw_wave(axes: Axes, frequency_hertz: float, duty_ratio: float, seconds: float, **style: object) -> None:
    elapsed = np.linspace(0, seconds, 20000, endpoint=False)    # 끝점은 다음 주기의 시작이라 뺀다
    axes.plot(elapsed * MILLI_PER_BASE, pwm_wave(elapsed, frequency_hertz, duty_ratio), **style)


def draw_duty_timeline(figure: Figure) -> list[str]:
    axes = figure.subplots()
    frequency, ratio = 1000.0, 0.25
    on, off = on_off_seconds(frequency, ratio)
    draw_wave(axes, frequency, ratio, 0.003, color="tab:blue", linewidth=2, label="PWM pin voltage")
    axes.axhline(average_volts(ratio), color="tab:red", linestyle="--", label="time average 0.825 V (not on the pin)")
    on_ms, period_ms = on * MILLI_PER_BASE, (on + off) * MILLI_PER_BASE
    for start, end, text, height in ((1.0, 1.0 + on_ms, "T_ON 0.25 ms", 3.6), (1.0 + on_ms, 2.0, "T_OFF 0.75 ms", 3.6),
                                     (1.0, 1.0 + period_ms, "T = 1 ms", 4.1)):
        axes.annotate("", xy=(start, height), xytext=(end, height), arrowprops={"arrowstyle": "<->"})
        axes.text((start + end) / 2, height + 0.08, text, ha="center", fontsize=9)
    axes.axvspan(1.0, 1.0 + on_ms, color="tab:orange", alpha=0.15)
    axes.set_xlabel("Time (ms)")
    axes.set_ylabel("Voltage (V)")
    axes.set_ylim(-0.2, 5.0)
    axes.set_title("1 kHz, duty 25%: the HIGH part is one quarter of each period")
    axes.legend(loc="upper right", fontsize=8)
    axes.grid(alpha=0.3)
    return ["T = 1 / 1000 Hz = 1 ms", f"T_ON = {number_text(on_ms)} ms, T_OFF = {number_text(off * MILLI_PER_BASE)} ms, "
            "T = T_ON + T_OFF", "D = 0.25 / 1.00 = 25%. HIGH 길이만 보지 말고 주기와 함께 본다 (본문 02절)"]


def draw_five_duties(figure: Figure) -> list[str]:
    panels = figure.subplots(len(LECTURE_DUTIES_PERCENT), 1, sharex=True)
    facts = []
    for axes, duty in zip(panels, LECTURE_DUTIES_PERCENT):
        ratio = duty / PERCENT_PER_RATIO
        draw_wave(axes, 1000.0, ratio, 0.003, color="tab:blue", linewidth=2)
        average = average_volts(ratio)
        axes.axhline(average, color="tab:red", linestyle="--", linewidth=1)
        axes.set_ylim(-0.3, 3.8)
        axes.set_yticks([0, 3.3])
        axes.text(1.01, 0.5, f"{duty:.0f}%\navg {average:.3f} V", transform=axes.transAxes, va="center", fontsize=9)
        axes.grid(alpha=0.3)
        facts.append(f"{duty:.0f}%: 한 주기 1 ms 중 HIGH {number_text(ratio)} ms, 평균 {average:.3f} V. {edge_note(ratio, 1000.0)}")
    panels[0].set_title("Same 1 kHz, five duty cycles (red dashed line = time average)", fontsize=10)
    panels[-1].set_xlabel("Time (ms)")
    return facts


def draw_same_duty_two_frequencies(figure: Figure) -> list[str]:
    panels = figure.subplots(2, 1, sharex=True)
    facts = []
    for axes, frequency in zip(panels, (250.0, 1000.0)):
        on, off = on_off_seconds(frequency, 0.5)
        draw_wave(axes, frequency, 0.5, 0.008, color="tab:blue", linewidth=2)
        axes.axhline(average_volts(0.5), color="tab:red", linestyle="--", linewidth=1)
        axes.set_title(f"{number_text(frequency)} Hz, duty 50%: period {number_text((on + off) * MILLI_PER_BASE)} ms, "
                       f"HIGH {number_text(on * MILLI_PER_BASE)} ms", fontsize=10)
        axes.set_ylim(-0.3, 3.8)
        axes.grid(alpha=0.3)
        facts.append(f"{number_text(frequency)}Hz 50%: 주기 {number_text((on + off) * MILLI_PER_BASE)} ms, "
                     f"HIGH {number_text(on * MILLI_PER_BASE)} ms, 8 ms 동안 {number_text(frequency * 0.008)}번 반복")
    panels[-1].set_xlabel("Time (ms)")
    return facts + ["두 파형의 평균 전압은 1.65 V로 같다. 평균만 보면 주파수 차이를 알 수 없다 (본문 06, 18절)"]


def draw_average_is_not_instant(figure: Figure) -> list[str]:
    curve, wave, share = figure.subplots(1, 3, width_ratios=(1.2, 1.6, 0.7))
    duties = np.linspace(0, 1, 101)
    curve.plot(duties * PERCENT_PER_RATIO, average_volts(duties), color="tab:red")
    points = np.array(LECTURE_DUTIES_PERCENT)
    curve.plot(points, average_volts(points / PERCENT_PER_RATIO), "o", color="tab:red")
    for duty in points:
        curve.annotate(f"{average_volts(duty / PERCENT_PER_RATIO):.3f} V", (duty, average_volts(duty / PERCENT_PER_RATIO)),
                       textcoords="offset points", xytext=(4, -12), fontsize=8)
    curve.set_xlim(-5, 120)
    curve.set_xlabel("Duty (%)")
    curve.set_ylabel("Ideal average voltage (V)")
    curve.set_title("Average = D × 3.3 V", fontsize=10)
    curve.grid(alpha=0.3)
    elapsed = np.linspace(0, 0.003, 30000, endpoint=False)
    voltage = pwm_wave(elapsed, 1000.0, 0.5)
    wave.plot(elapsed * MILLI_PER_BASE, voltage, color="tab:blue", label="pin voltage, duty 50%")
    wave.axhline(1.65, color="tab:red", linestyle="--", label="time average 1.65 V")
    wave.set_xlabel("Time (ms)")
    wave.set_ylim(-0.3, 4.6)
    wave.legend(fontsize=8, loc="upper center", ncol=2)
    wave.set_title("The pin is never at 1.65 V", fontsize=10)
    wave.grid(alpha=0.3)
    levels = (0.0, 1.65, 3.3)
    shares = [float(np.mean(np.isclose(voltage, level))) * PERCENT_PER_RATIO for level in levels]
    share.barh(levels, shares, height=0.3, color=["tab:blue", "tab:red", "tab:blue"])
    share.set_ylim(-0.3, 4.6)
    share.set_xlim(0, 60)
    share.set_xlabel("Time spent (%)")
    share.set_title("Time at each voltage", fontsize=10)
    for level, value in zip(levels, shares):
        share.text(value + 1, level, f"{value:.0f}%", va="center", fontsize=8)
    return ["듀티비 0·25·50·75·100% → 평균 0.000·0.825·1.650·2.475·3.300 V (본문 07절 표)",
            f"50% 파형이 머문 시간: 0 V {shares[0]:.0f}%, 1.65 V {shares[1]:.0f}%, 3.3 V {shares[2]:.0f}%",
            "1.65 V는 시간에 대해 평균한 값이지 핀의 전압이 아니다. 멀티미터 표시는 기종·모드에 따라 다를 수 있다"]


FIGURES: dict[str, FigureEntry] = {
    "duty-25-timeline": FigureEntry("02, 04", "1kHz 25% 파형에서 T, T_ON, T_OFF는 어디인가?", draw_duty_timeline, (10, 4.5),
                                    "ideal square wave"),
    "five-duties": FigureEntry("05", "같은 주파수에서 듀티비 0·25·50·75·100%는 어떻게 다른가?", draw_five_duties, (10, 7),
                               "ideal square wave"),
    "same-duty-two-frequencies": FigureEntry("06", "250Hz 50%와 1000Hz 50%는 무엇이 같고 무엇이 다른가?",
                                             draw_same_duty_two_frequencies, (10, 5), "ideal square wave"),
    "average-is-not-instant": FigureEntry("07", "50% PWM의 핀 전압은 1.65V인가?", draw_average_is_not_instant, (12, 4.5),
                                          "ideal square wave"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    frequency = values["frequency-hertz"]
    ratio = values["duty-percent"] / PERCENT_PER_RATIO
    on, off = on_off_seconds(frequency, ratio)
    average = average_volts(ratio)
    window, period_view = plot_axes
    draw_wave(window, frequency, ratio, EXPLORE_WINDOW_SECONDS, color="tab:blue", linewidth=1.5)
    window.axhline(average, color="tab:red", linestyle="--", label=f"time average {average:.3f} V")
    window.set_xlim(0, EXPLORE_WINDOW_SECONDS * MILLI_PER_BASE)
    window.set_ylim(-0.3, 3.8)
    window.set_xlabel("Time (ms) — 10 ms window")
    window.set_ylabel("Pin voltage (V)")
    window.legend(loc="upper right", fontsize=8)
    window.grid(alpha=0.3)
    period_ms, on_ms = (on + off) * MILLI_PER_BASE, on * MILLI_PER_BASE
    period_view.fill_between([0, on_ms], 0, LECTURE_HIGH_VOLTS, color="tab:orange", alpha=0.5, label="ON (HIGH)")
    period_view.fill_between([on_ms, period_ms], 0, 0.05, color="gray", alpha=0.5, label="OFF (LOW)")
    period_view.axhline(average, color="tab:red", linestyle="--")
    period_view.set_xlim(0, period_ms)
    period_view.set_ylim(-0.3, 3.8)
    period_view.set_xlabel("One period (ms)")
    period_view.set_ylabel("Voltage (V)")
    period_view.legend(loc="upper right", fontsize=8)
    period_view.grid(alpha=0.3)
    edges = "none (flat line)" if ratio in (0.0, 1.0) else f"{frequency:.0f} per second"
    return [f"Frequency  {frequency:.0f} Hz", f"Period T   {period_ms:.3f} ms", f"ON time    {on_ms:.3f} ms",
            f"OFF time   {off * MILLI_PER_BASE:.3f} ms", f"Duty       {ratio * PERCENT_PER_RATIO:.0f} %",
            f"Average    {average:.3f} V", "", "Pin is 3.3 V or 0 V;", "the average is over time.",
            f"Rising edges: {edges}"]


EXPLORE_TITLE = "PWM explorer: frequency sets the period, duty sets the ON share (ideal square wave)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="주기·듀티비·평균 전압: 계산, 그림, 슬라이더 창")
    commands = parser.add_subparsers(dest="command_name", required=True)
    calculate = commands.add_parser("calculate", help="주기 → ON → OFF → 평균 (본문 13절)")
    calculate.add_argument("--hertz", type=float, required=True)
    calculate.add_argument("--duty", type=float, required=True, help="퍼센트 (0~100)")
    calculate.add_argument("--high-volts", type=float, default=LECTURE_HIGH_VOLTS)
    calculate.add_argument("--low-volts", type=float, default=LECTURE_LOW_VOLTS)
    simulate = commands.add_parser("simulate", help="본문 20절 PC 예제와 같은 계산")
    simulate.add_argument("--hertz", type=float, default=1000.0)
    simulate.add_argument("--duty", type=float, default=25.0)
    simulate.add_argument("--milliseconds", type=float, default=4.0)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "calculate":
            print("\n".join(calculate_report(options.hertz, options.duty, options.high_volts, options.low_volts)))
        elif options.command_name == "simulate":
            print("\n".join(simulate_report(options.hertz, options.duty, options.milliseconds)))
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
