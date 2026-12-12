"""Lab 3: 듀티 해상도, PWM·ADC·DAC 구분, RC 평활과 응답 속도 (본문 14~17, 22, 24절).

명령:
  resolution [--timer-hertz 80000000] --hertz f [f ...]
        같은 타이머 클록에서 PWM 주파수를 올리면 듀티 단계 수가 줄어든다 (본문 14절)
  count --count n --bits b
        카운터 값 → 듀티비 (본문 22절: 8비트에서 64 ≈ 25%)
  smooth --hertz f --duty 퍼센트 --tau-ms τ [--high-volts 3.3]
        RC 평활 출력의 평균, 리플, 차단 주파수, 99% 도달 시간 (본문 16, 17절)
  explore [--frequency-hertz f] [--duty-percent d] [--tau-milliseconds τ] [--snapshot 파일.png]
        슬라이더로 PWM과 RC를 바꾸며 리플과 응답 속도의 맞바꿈을 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

RC는 이상적 1차 모델(3차시 rc_model), 출력에 부하 없음. 80MHz 타이머 클록은 설명용 가정이다. 장비에 접근하지 않는다.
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
LESSON = HERE.parent
MODULE = LESSON.parent
sys.path.insert(0, str(LESSON / "lab1-period-and-duty"))
sys.path.insert(1, str(MODULE / "03-rc-time-constant-filtering" / "lab1-time-constant"))
sys.path.insert(2, str(MODULE / "01-voltage-current-resistance" / "lab1-ohms-law"))
from explorer_tool import (ControlSpecification, ExplorerUnavailable, add_explore_command,  # noqa: E402
                           run_explore_command)
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from pwm_model import (LECTURE_HIGH_VOLTS, MILLI_PER_BASE, PERCENT_PER_RATIO, average_volts, pwm_wave,  # noqa: E402
                       require_positive, require_ratio)
from rc_model import pwm_ripple_volts, simulate_lowpass  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
ASSUMED_TIMER_HERTZ = 80e6           # 설명용 가정. 실제 클록 원천·분주·최대 비트는 칩과 공식 문서를 따른다
MAXIMUM_COUNTER_BITS = 24
SETTLED_REMAINING_RATIO = 0.01       # '도착했다' = 남은 차이 1% 이하
SAMPLES_PER_PERIOD = 100
EXPLORE_SECONDS = 0.060
EXPLORE_CONTROLS = (
    ControlSpecification("frequency-hertz", "PWM frequency (Hz)", 100.0, 5000.0, 1000.0, 50.0),
    ControlSpecification("duty-percent", "Duty (%)", 0.0, 100.0, 35.0, 1.0),
    ControlSpecification("tau-milliseconds", "RC time constant τ (ms)", 0.2, 20.0, 5.0, 0.2),
)


def largest_resolution_bits(timer_hertz: float, pwm_hertz: float) -> int:
    """한 주기에 타이머가 셀 수 있는 수(timer / pwm) 안에 들어가는 가장 큰 2^B의 B."""
    require_positive(timer_hertz=timer_hertz, pwm_hertz=pwm_hertz)
    ticks = timer_hertz / pwm_hertz
    if ticks < 2:
        raise ValueError(f"한 주기에 타이머가 {ticks:g}번밖에 못 센다. 1비트(2단계)도 만들 수 없다")
    return min(int(math.floor(math.log2(ticks) + 1e-12)), MAXIMUM_COUNTER_BITS)


def settling_seconds(time_constant: float, remaining_ratio: float = SETTLED_REMAINING_RATIO) -> float:
    """남은 차이가 remaining_ratio로 줄어드는 시간 = τ × ln(1 / 남은 비율). 1%면 약 4.6τ."""
    require_positive(time_constant=time_constant)
    if not 0 < remaining_ratio < 1:
        raise ValueError(f"남은 비율은 0과 1 사이: {remaining_ratio}")
    return time_constant * math.log(1 / remaining_ratio)


def filtered_pwm(frequency_hertz: float, duty_ratio: float, time_constant: float, seconds: float,
                 high_volts: float = LECTURE_HIGH_VOLTS) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """0V에서 시작해 RC 출력을 계산한다. (시각, PWM 입력, RC 출력)."""
    require_positive(frequency_hertz=frequency_hertz, time_constant=time_constant, seconds=seconds)
    require_ratio(duty_ratio=duty_ratio)
    step = 1 / frequency_hertz / SAMPLES_PER_PERIOD
    elapsed = np.arange(int(round(seconds / step))) * step
    wave = pwm_wave(elapsed, frequency_hertz, duty_ratio, high_volts)
    output = simulate_lowpass(np.concatenate(([0.0], wave)), step, time_constant)[1:]    # 커패시터는 0V에서 시작
    return elapsed, wave, output


def resolution_report(pwm_hertz_list: Sequence[float], timer_hertz: float = ASSUMED_TIMER_HERTZ) -> list[str]:
    lines = [f"타이머 클록 {number_text(timer_hertz / 1e6)} MHz (설명용 가정)"]
    for pwm_hertz in pwm_hertz_list:
        bits = largest_resolution_bits(timer_hertz, pwm_hertz)
        lines.append(f"{number_text(pwm_hertz)} Hz: 한 주기에 {number_text(timer_hertz / pwm_hertz)}번 셈 → 최대 {bits}비트 "
                     f"({2 ** bits}단계, 한 단계 {PERCENT_PER_RATIO / 2 ** bits:.4g}%)")
    return lines + ["→ 주파수를 올리면 한 주기가 짧아져 셀 수 있는 단계가 줄어든다. 칩마다 최대 비트 상한이 따로 있다 (본문 14절)"]


def count_report(count: int, bits: int) -> list[str]:
    if not 1 <= bits <= MAXIMUM_COUNTER_BITS:
        raise ValueError(f"bits는 1~{MAXIMUM_COUNTER_BITS}: {bits}")
    steps = 2 ** bits
    if not 0 <= count <= steps:
        raise ValueError(f"count는 0~{steps}: {count}")
    return [f"{bits}비트: 값 0~{steps - 1} ({steps}개). {count} / {steps} = {count / steps * PERCENT_PER_RATIO:.4g}%",
            f"이상적 평균 {average_volts(count / steps):.4g} V (3.3V 기준)",
            f"한 단계 = {PERCENT_PER_RATIO / steps:.4g}%. 100%에 해당하는 값({steps - 1} 또는 {steps})은 API·버전마다 다르다 "
            "→ 공식 문서로 확인 (본문 14, 22절)"]


def smooth_report(frequency_hertz: float, duty_percent: float, tau_milliseconds: float,
                  high_volts: float = LECTURE_HIGH_VOLTS) -> list[str]:
    require_positive(tau_milliseconds=tau_milliseconds, frequency_hertz=frequency_hertz)
    if not 0 <= duty_percent <= PERCENT_PER_RATIO:
        raise ValueError(f"듀티비는 0~100%: {duty_percent}")
    ratio = duty_percent / PERCENT_PER_RATIO
    tau = tau_milliseconds / MILLI_PER_BASE
    ripple = pwm_ripple_volts(high_volts, ratio, frequency_hertz, tau)
    cutoff = 1 / (2 * math.pi * tau)
    return [f"평균(목표) = {number_text(ratio)} × {number_text(high_volts)} V = {average_volts(ratio, high_volts):.4g} V",
            f"정상 상태 리플(최고 - 최저) = {ripple * MILLI_PER_BASE:.3g} mV",
            f"RC 차단 주파수 fc = 1 / (2πτ) = {cutoff:.3g} Hz, PWM {number_text(frequency_hertz)} Hz는 fc의 {frequency_hertz / cutoff:.3g}배",
            f"듀티비를 바꾼 뒤 남은 차이가 1%가 되기까지 = 4.6τ = {settling_seconds(tau) * MILLI_PER_BASE:.3g} ms",
            "→ τ를 키우면 리플은 줄고 응답은 느려진다 (본문 17절). 출력에 부하가 붙으면 결과가 달라진다"]


# --- 그림 ---
def draw_three_bit_steps(figure: Figure) -> list[str]:
    axes = figure.subplots()
    requested = np.linspace(0, 100, 1001)
    counts = np.round(requested / PERCENT_PER_RATIO * 8)
    axes.plot(requested, requested, color="gray", linestyle="--", label="ideal continuous duty")
    axes.step(requested, counts / 8 * PERCENT_PER_RATIO, where="mid", color="tab:blue", linewidth=2,
              label="3-bit counter: 0/8 … 8/8")
    axes.set_xlabel("Requested duty (%)")
    axes.set_ylabel("Duty the counter can make (%)")
    axes.set_title("A 3-bit counter has 8 steps of 12.5 % (nearest step chosen)")
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3)
    half_step = PERCENT_PER_RATIO / 8 / 2
    return ["3비트 카운터: 0, 12.5, 25, …, 100% (이 그림은 8/8을 100%로 둔 약속)",
            f"30%를 원해도 25% 또는 37.5%만 가능. 가장 가까운 단계로 고르면 오차는 최대 반 단계 {half_step}%",
            "8비트면 한 단계 0.39%, 10비트면 0.098% (본문 14절)"]


def draw_frequency_versus_resolution(figure: Figure) -> list[str]:
    axes = figure.subplots()
    frequencies = np.logspace(2, 6.5, 400)
    bits = [largest_resolution_bits(ASSUMED_TIMER_HERTZ, value) for value in frequencies]
    axes.step(frequencies, bits, where="post", color="tab:blue")
    marks = (1000.0, 5000.0, 20000.0, 100000.0, 1e6)
    facts = []
    for frequency in marks:
        bit_count = largest_resolution_bits(ASSUMED_TIMER_HERTZ, frequency)
        axes.plot(frequency, bit_count, "o", color="tab:red")
        axes.annotate(f"{number_text(frequency / 1000)} kHz → {bit_count} bit", (frequency, bit_count), textcoords="offset points",
                      xytext=(6, 6), fontsize=8)
        facts.append(f"{number_text(frequency)} Hz → 최대 {bit_count}비트 ({2 ** bit_count}단계)")
    axes.set_xscale("log")
    axes.set_xlabel("PWM frequency (Hz)")
    axes.set_ylabel("Largest duty resolution (bits)")
    axes.set_title("Same 80 MHz timer clock (assumed): higher PWM frequency → fewer duty steps")
    axes.grid(alpha=0.3, which="both")
    return facts + ["80MHz는 설명용 가정이다. ESP32 LEDC의 실제 조합은 공식 문서를 확인한다 (본문 14, 22절)"]


def draw_adc_pwm_dac(figure: Figure) -> list[str]:
    adc, pwm, dac = figure.subplots(1, 3)
    elapsed = np.linspace(0, 1, 500)
    analog = 1.65 + 1.2 * np.sin(2 * np.pi * elapsed)
    sample_times = np.arange(0, 1, 0.1)
    codes = np.floor((1.65 + 1.2 * np.sin(2 * np.pi * sample_times)) / 3.3 * 16).astype(int)
    adc.plot(elapsed, analog, color="tab:blue", label="analog voltage in")
    adc.stem(sample_times, codes * 3.3 / 16, linefmt="tab:red", markerfmt="o", basefmt=" ", label="4-bit codes out")
    adc.set_title("ADC: voltage → numbers", fontsize=10)
    adc.legend(fontsize=7, loc="lower left")
    settings = (0.25, 0.5, 0.75)
    pwm_time = np.linspace(0, 0.03, 3000, endpoint=False)
    duty = np.select([pwm_time < 0.01, pwm_time < 0.02], settings[:2], settings[2])
    pulses = np.where((pwm_time * 500) % 1.0 < duty, 3.3, 0.0)      # 500Hz: 10ms마다 다섯 주기
    pwm.plot(pwm_time * MILLI_PER_BASE, pulses, color="tab:orange", linewidth=0.8)
    for start, value in zip((0, 10, 20), settings):
        pwm.text(start + 5, 3.6, f"duty {value:.0%}", ha="center", fontsize=8)
    pwm.set_ylim(-0.2, 4.0)
    pwm.set_xlabel("Time (ms)")
    pwm.set_title("PWM: duty setting → HIGH/LOW pulses", fontsize=10)
    dac_codes = np.array([2, 5, 9, 12, 9, 5, 2, 0])
    dac.step(np.arange(len(dac_codes) + 1), np.append(dac_codes, dac_codes[-1]) * 3.3 / 16, where="post", color="tab:green",
             linewidth=2)
    dac.set_title("DAC: numbers → analog voltage", fontsize=10)
    dac.set_xlabel("Update number")
    for axes in (adc, pwm, dac):
        axes.set_ylabel("Voltage (V)")
        axes.grid(alpha=0.3)
    return ["ADC: 아날로그 전압 → 숫자 / PWM: 듀티 설정 → HIGH·LOW 펄스 / DAC: 숫자 → 아날로그 전압 (본문 15절 표)",
            "PWM 출력은 어느 순간에도 중간 전압이 아니다. RC를 붙여야 평균에 가까운 전압이 된다 (Lab 3 rc-35-percent)",
            f"ADC 4비트 코드 예: {', '.join(map(str, codes))} (합성 신호)"]


def draw_rc_thirty_five(figure: Figure) -> list[str]:
    whole, zoom = figure.subplots(1, 2, width_ratios=(2.2, 1))
    elapsed, wave, output = filtered_pwm(1000.0, 0.35, 0.005, 0.040)
    whole.plot(elapsed * MILLI_PER_BASE, wave, color="tab:blue", linewidth=0.6, alpha=0.5, label="PWM input (1 kHz, 35%)")
    whole.plot(elapsed * MILLI_PER_BASE, output, color="tab:orange", linewidth=2, label="RC output (τ = 5 ms)")
    whole.axhline(1.155, color="tab:red", linestyle="--", label="average 1.155 V")
    whole.set_xlabel("Time (ms)")
    whole.set_ylabel("Voltage (V)")
    whole.legend(fontsize=8, loc="upper right")
    whole.set_ylim(-0.2, 4.2)
    whole.grid(alpha=0.3)
    last = elapsed >= 0.037
    zoom.plot(elapsed[last] * MILLI_PER_BASE, output[last] * MILLI_PER_BASE, color="tab:orange", linewidth=2)
    zoom.set_title("Zoom: last 3 ms (mV)", fontsize=10)
    zoom.set_xlabel("Time (ms)")
    zoom.grid(alpha=0.3)
    ripple = pwm_ripple_volts(3.3, 0.35, 1000.0, 0.005)
    steady = output[last]
    return [f"평균(목표) 3.3 × 0.35 = 1.155 V. 마지막 3ms 출력 평균 {float(steady.mean()):.3f} V",
            f"리플 식 {ripple * MILLI_PER_BASE:.0f} mV, 시뮬레이션 마지막 3ms의 최고-최저 {float(np.ptp(steady)) * MILLI_PER_BASE:.0f} mV",
            f"1% 안으로 들어오기까지 4.6τ = {settling_seconds(0.005) * MILLI_PER_BASE:.1f} ms. 이론적 1차 RC 모델이며 측정값이 아니다 (본문 16절)"]


def draw_tau_tradeoff(figure: Figure) -> list[str]:
    axes = figure.subplots()
    step_seconds, total = 0.030, 0.150
    facts = []
    for tau, color, width in ((0.001, "tab:red", 0.7), (0.005, "tab:orange", 1.4), (0.020, "tab:green", 1.8)):
        first = filtered_pwm(1000.0, 0.2, tau, step_seconds)
        step = 1 / 1000.0 / SAMPLES_PER_PERIOD
        later_time = np.arange(int(round((total - step_seconds) / step))) * step
        later_wave = pwm_wave(later_time, 1000.0, 0.7)
        later = simulate_lowpass(np.concatenate(([first[2][-1]], later_wave)), step, tau)[1:]
        elapsed = np.concatenate((first[0], later_time + step_seconds))
        axes.plot(elapsed * MILLI_PER_BASE, np.concatenate((first[2], later)), color=color, linewidth=width,
                  label=f"τ = {tau * MILLI_PER_BASE:.0f} ms")
        ripple = pwm_ripple_volts(3.3, 0.7, 1000.0, tau)
        facts.append(f"τ {tau * MILLI_PER_BASE:.0f} ms: 70%에서 리플 {ripple * MILLI_PER_BASE:.0f} mV, "
                     f"바꾼 뒤 1% 안까지 {settling_seconds(tau) * MILLI_PER_BASE:.1f} ms")
    axes.axhline(average_volts(0.2), color="gray", linestyle=":", linewidth=1)
    axes.axhline(average_volts(0.7), color="gray", linestyle=":", linewidth=1)
    axes.axvline(step_seconds * MILLI_PER_BASE, color="black", linestyle="--", linewidth=1)
    axes.text(step_seconds * MILLI_PER_BASE + 1, 0.3, "duty 20% → 70%", fontsize=9)
    axes.set_xlabel("Time (ms)")
    axes.set_ylabel("RC output (V)")
    axes.set_title("1 kHz PWM, duty changed at 30 ms: small τ = fast but rippled, large τ = smooth but slow")
    axes.legend(fontsize=8, loc="lower right")
    axes.grid(alpha=0.3)
    return facts + ["리플을 줄이는 것과 빨리 따라오는 것은 서로 영향을 주는 설계 조건이다 (본문 17절)"]


def draw_pin_versus_after_filter(figure: Figure) -> list[str]:
    pin, after = figure.subplots(2, 1, sharex=True)
    elapsed, wave, output = filtered_pwm(1000.0, 0.6, 0.005, 0.030)
    pin.plot(elapsed * MILLI_PER_BASE, wave, color="gold", linewidth=0.8)
    after.plot(elapsed * MILLI_PER_BASE, output, color="gold", linewidth=1.5)
    for axes, title in ((pin, "Probe on the GPIO pin: 0 V ↔ 3.3 V"), (after, "Probe after the RC filter: about 1.98 V with ripple")):
        axes.set_facecolor("#10141a")
        axes.set_ylim(-0.2, 3.8)
        axes.set_title(title, fontsize=10)
        axes.set_ylabel("Voltage (V)")
        axes.grid(color="#3a4048")
    after.set_xlabel("Time (ms)")
    steady = output[elapsed >= 0.025]
    return ["같은 1kHz 60% 신호, 측정 위치만 다르다 (본문 24절)",
            f"핀: 0 V 또는 3.3 V. RC 뒤 마지막 5ms: {float(steady.min()):.3f} ~ {float(steady.max()):.3f} V (평균 1.98 V 부근)",
            "측정 위치를 모르면 두 파형을 서로 모순된 결과로 오해할 수 있다"]


FIGURES: dict[str, FigureEntry] = {
    "three-bit-steps": FigureEntry("14", "3비트 카운터로는 어떤 듀티비만 만들 수 있는가?", draw_three_bit_steps, (8, 5),
                                   "ideal counter"),
    "frequency-vs-resolution": FigureEntry("14", "같은 타이머에서 PWM 주파수를 올리면 듀티 해상도는?",
                                           draw_frequency_versus_resolution, (10, 4.5), "assumed 80 MHz timer clock"),
    "adc-pwm-dac": FigureEntry("15", "ADC·PWM·DAC는 각각 무엇을 무엇으로 바꾸는가?", draw_adc_pwm_dac, (12, 4),
                               "synthetic signals, concept only"),
    "rc-35-percent": FigureEntry("16", "1kHz 35% PWM을 τ 5ms RC에 넣으면?", draw_rc_thirty_five, (11, 4.5),
                                 "ideal first-order RC model, not measured"),
    "tau-tradeoff": FigureEntry("17", "τ를 바꾸면 리플과 응답 속도는 어떻게 바뀌는가?", draw_tau_tradeoff, (10, 5),
                                "ideal first-order RC model, not measured"),
    "pin-vs-after-filter": FigureEntry("24", "같은 신호를 핀과 RC 뒤에서 재면 어떻게 다른가?", draw_pin_versus_after_filter,
                                       (10, 5.5), "ideal first-order RC model, not measured"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    frequency = values["frequency-hertz"]
    ratio = values["duty-percent"] / PERCENT_PER_RATIO
    tau = values["tau-milliseconds"] / MILLI_PER_BASE
    elapsed, wave, output = filtered_pwm(frequency, ratio, tau, EXPLORE_SECONDS)
    target = average_volts(ratio)
    whole, zoom = plot_axes
    whole.plot(elapsed * MILLI_PER_BASE, wave, color="tab:blue", linewidth=0.5, alpha=0.35, label="PWM input")
    whole.plot(elapsed * MILLI_PER_BASE, output, color="tab:orange", linewidth=1.8, label="RC output")
    whole.axhline(target, color="tab:red", linestyle="--", linewidth=1, label=f"average {target:.3f} V")
    settle = settling_seconds(tau)
    if settle < EXPLORE_SECONDS:
        whole.axvline(settle * MILLI_PER_BASE, color="gray", linestyle=":", label="within 1 % (4.6 τ)")
    whole.set_ylim(-0.2, 3.8)
    whole.set_xlabel("Time (ms) — starts from 0 V")
    whole.set_ylabel("Voltage (V)")
    whole.legend(fontsize=8, loc="upper right", ncol=2)
    whole.grid(alpha=0.3)
    last = elapsed >= EXPLORE_SECONDS - 3 / frequency
    zoom.plot(elapsed[last] * MILLI_PER_BASE, output[last], color="tab:orange", linewidth=1.8)
    zoom.axhline(target, color="tab:red", linestyle="--", linewidth=1)
    zoom.set_xlabel("Last 3 PWM periods (ms) — zoomed")
    zoom.set_ylabel("RC output (V)")
    zoom.grid(alpha=0.3)
    ripple = pwm_ripple_volts(LECTURE_HIGH_VOLTS, ratio, frequency, tau)
    cutoff = 1 / (2 * math.pi * tau)
    reached = "yes" if settle < EXPLORE_SECONDS else "no (needs more time)"
    return [f"PWM        {frequency:.0f} Hz, {ratio * PERCENT_PER_RATIO:.0f} %", f"τ          {tau * MILLI_PER_BASE:.1f} ms",
            f"fc         {cutoff:.1f} Hz", f"PWM / fc   {frequency / cutoff:.0f} ×", "",
            f"Target     {target:.3f} V", f"Ripple     {ripple * MILLI_PER_BASE:.1f} mV p-p", f"1 % time   {settle * MILLI_PER_BASE:.1f} ms",
            f"Settled in 60 ms: {reached}", "", "Bigger τ: less ripple,", "slower response."]


EXPLORE_TITLE = "PWM + RC explorer: ripple versus response time (ideal first-order RC, starts from 0 V)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="듀티 해상도와 RC 평활: 계산, 그림, 슬라이더 창")
    commands = parser.add_subparsers(dest="command_name", required=True)
    resolution = commands.add_parser("resolution", help="PWM 주파수별 최대 듀티 비트 (본문 14절)")
    resolution.add_argument("--timer-hertz", type=float, default=ASSUMED_TIMER_HERTZ)
    resolution.add_argument("--hertz", type=float, nargs="+", required=True)
    count = commands.add_parser("count", help="카운터 값 → 듀티비 (본문 22절)")
    count.add_argument("--count", type=int, required=True)
    count.add_argument("--bits", type=int, required=True)
    smooth = commands.add_parser("smooth", help="RC 평활 출력의 평균·리플·응답 시간 (본문 16, 17절)")
    smooth.add_argument("--hertz", type=float, required=True)
    smooth.add_argument("--duty", type=float, required=True, help="퍼센트 (0~100)")
    smooth.add_argument("--tau-ms", type=float, required=True)
    smooth.add_argument("--high-volts", type=float, default=LECTURE_HIGH_VOLTS)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "resolution":
            print("\n".join(resolution_report(options.hertz, options.timer_hertz)))
        elif options.command_name == "count":
            print("\n".join(count_report(options.count, options.bits)))
        elif options.command_name == "smooth":
            print("\n".join(smooth_report(options.hertz, options.duty, options.tau_ms, options.high_volts)))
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
