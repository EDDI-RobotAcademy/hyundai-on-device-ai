"""Lab 3: 잡음은 얼마나 줄고, 대가로 무엇을 잃는가 (본문 11, 13, 16, 18, 20, 22절).

명령:
  pwm --high-volts V --duty-percent D --pwm-hertz F --ohms R --microfarads C
        PWM 평균 전압, RC 출력 리플, 평균에 다가가는 시간
  load --supply-volts V --ohms R --microfarads C --load-ohms RL
        부하 없을 때와 있을 때의 최종 전압과 시정수
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

센서 신호와 잡음은 합성 데이터(본문 20절의 식)이고, RC는 이상적인 모델이다. 측정값이 아니다.
PWM을 실제 핀으로 내보내지 않는다. 모터처럼 전류가 큰 장치를 RC 출력으로 구동하지 않는다 (본문 13절).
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
from rc_model import (LECTURE_CAPACITANCE_FARADS, LECTURE_RESISTANCE_OHMS, LECTURE_SUPPLY_VOLTS, MICRO_PER_BASE,  # noqa: E402
                      MILLI_PER_BASE, lowpass_ratio, moving_average, pwm_ripple_volts, pwm_wave, require_positive,
                      simulate_lowpass, step_toward, time_constant_seconds)

DEFAULT_OUTPUT = HERE / "figures"
LECTURE_TAU = LECTURE_RESISTANCE_OHMS * LECTURE_CAPACITANCE_FARADS
SIMULATION_RATE_HERTZ = 5000.0          # 본문 20절
SLOW_SIGNAL_HERTZ = 0.5
NOISE_HERTZ = 50.0
NOISE_VOLTS = 0.24                       # 본문 20절
LECTURE_LOAD_OHMS = 10000.0              # 본문 16절
LECTURE_DUTY_RATIO = 0.30                # 본문 13절
PWM_FREQUENCIES_HERTZ = (10.0, 100.0, 1000.0)
DEADLINE_SECONDS = 0.020                 # 본문 08절의 예


def pwm_report(high_volts: float, duty_percent: float, pwm_hertz: float, resistance_ohms: float,
               capacitance_farads: float) -> list[str]:
    require_positive(high_volts=high_volts, pwm_hertz=pwm_hertz)
    if not 0 < duty_percent < 100:
        raise ValueError(f"듀티비는 0%보다 크고 100%보다 작아야 한다 (0%·100%는 PWM이 아니라 직류): {duty_percent}")
    tau = time_constant_seconds(resistance_ohms, capacitance_farads)
    duty = duty_percent / 100
    average = high_volts * duty
    ripple = pwm_ripple_volts(high_volts, duty, pwm_hertz, tau)
    return [f"평균 전압 = {number_text(high_volts)} V × {number_text(duty_percent)}% = {number_text(average)} V",
            f"τ = {number_text(tau * MILLI_PER_BASE)} ms, PWM 주기 = {number_text(1000 / pwm_hertz)} ms (τ의 {1 / pwm_hertz / tau:.2g}배)",
            f"정상 상태 리플(최고 - 최저) ≈ {number_text(ripple * MILLI_PER_BASE)} mV ({ripple / average:.1%} of 평균)",
            f"평균의 95%까지 다가가는 데 약 3τ = {number_text(3 * tau * MILLI_PER_BASE)} ms",
            "부하 전류가 있으면 평균과 리플이 달라진다. 이 출력은 정밀 DAC나 전원이 아니다 (본문 13절)"]


def load_report(supply_volts: float, resistance_ohms: float, capacitance_farads: float, load_ohms: float) -> list[str]:
    require_positive(supply_volts=supply_volts, load_ohms=load_ohms)
    tau = time_constant_seconds(resistance_ohms, capacitance_farads)
    combined = resistance_ohms * load_ohms / (resistance_ohms + load_ohms)
    final = supply_volts * load_ohms / (resistance_ohms + load_ohms)
    return [f"부하 없음: 최종 {number_text(supply_volts)} V, τ = {number_text(tau * MILLI_PER_BASE)} ms",
            f"부하 {number_text(load_ohms)} Ω: 최종 = {number_text(supply_volts)} × {number_text(load_ohms)} / "
            f"({number_text(resistance_ohms)} + {number_text(load_ohms)}) = {number_text(final)} V",
            f"            τ = (R ∥ RL) × C = {number_text(combined)} Ω × {number_text(capacitance_farads * MICRO_PER_BASE)} µF"
            f" = {number_text(combined * capacitance_farads * MILLI_PER_BASE)} ms",
            f"무부하 공식은 최종 전압을 {(supply_volts - final) / supply_volts:.1%} 높게 예상한다 (본문 16절)"]


# --- 그림 ---
def lecture_signals() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """본문 20절의 합성 신호: 시간, 원하는 신호, 잡음 섞인 입력, RC 출력."""
    period = 1 / SIMULATION_RATE_HERTZ
    elapsed = np.arange(0, 4, period)
    wanted = 1.5 + 0.5 * np.sin(2 * np.pi * SLOW_SIGNAL_HERTZ * elapsed)
    raw = wanted + NOISE_VOLTS * np.sin(2 * np.pi * NOISE_HERTZ * elapsed)
    return elapsed, wanted, raw, simulate_lowpass(raw, period, LECTURE_TAU)


def draw_sensor_noise(figure: Figure) -> list[str]:
    whole, zoom = figure.subplots(2, 1, gridspec_kw={"height_ratios": [1.3, 1]})
    elapsed, wanted, raw, filtered = lecture_signals()
    for axes in (whole, zoom):
        axes.plot(elapsed, raw, alpha=0.4, label="before RC (synthetic)")
        axes.plot(elapsed, filtered, linewidth=2, label="after RC")
        axes.plot(elapsed, wanted, linestyle="--", color="black", label="wanted signal")
        axes.set_ylabel("Voltage (V)")
        axes.grid(alpha=0.3)
    whole.set_title("Slow 0.5 Hz signal + 0.24 V of 50 Hz noise through 3.3 kΩ / 10 µF")
    whole.legend(loc="upper right", fontsize=8)
    zoom.set_xlim(2.3, 2.8)
    zoom.set_ylim(1.7, 2.3)
    zoom.set_title("Zoom 2.3 – 2.8 s around the peak: smaller ripple, and the orange peak comes a little late")
    zoom.set_xlabel("Time (s)")
    settled = elapsed >= 1.0
    ripple = filtered - simulate_lowpass(wanted, 1 / SIMULATION_RATE_HERTZ, LECTURE_TAU)
    noise_left = float(np.max(np.abs(ripple[settled])))
    lag_index = int(np.argmax(filtered[settled][: int(2 * SIMULATION_RATE_HERTZ)]))
    peak_time = float(elapsed[settled][lag_index])
    return [f"50Hz 잡음 진폭 {NOISE_VOLTS}V → 필터 뒤 약 {noise_left:.3f}V (이론 {NOISE_VOLTS * float(lowpass_ratio(NOISE_HERTZ, 4.8229)):.3f}V)",
            f"원하는 신호의 봉우리는 2.5초, 필터 출력의 봉우리는 {peak_time:.3f}초 (약 {number_text((peak_time - 2.5) * MILLI_PER_BASE)}ms 늦다)",
            "매끄러워졌지만 원래 신호와 똑같지는 않다. 잡음 감소와 지연을 함께 본다 (본문 11절)"]


def draw_tradeoff(figure: Figure) -> list[str]:
    noise_axes = figure.subplots()
    time_axes = noise_axes.twinx()
    taus = np.logspace(-3.5, 0, 300)
    cutoffs = 1 / (2 * np.pi * taus)
    noise_axes.plot(taus * MILLI_PER_BASE, lowpass_ratio(NOISE_HERTZ, cutoffs) * 100, color="tab:blue", linewidth=2.5,
                    label="50 Hz noise left (%)")
    time_axes.plot(taus * MILLI_PER_BASE, -taus * math.log(0.05) * MILLI_PER_BASE, color="tab:red", linewidth=2.5,
                   label="time to 95 % after a real step (ms)")
    time_axes.axhline(DEADLINE_SECONDS * MILLI_PER_BASE, color="tab:red", linestyle=":", label="20 ms deadline (example)")
    noise_axes.axvline(LECTURE_TAU * MILLI_PER_BASE, color="gray", linestyle="--")
    noise_axes.text(LECTURE_TAU * MILLI_PER_BASE * 1.1, 80, "τ = 33 ms", color="gray")
    for axes in (noise_axes, time_axes):
        axes.set_xscale("log")
    time_axes.set_yscale("log")
    noise_axes.set_ylim(0, 105)
    noise_axes.set_xlabel("Time constant τ (ms, log scale)")
    noise_axes.set_ylabel("50 Hz noise left (%)", color="tab:blue")
    time_axes.set_ylabel("Time to 95 % (ms, log)", color="tab:red")
    noise_axes.set_title("Stronger filtering = less noise, but a slower view of real changes")
    lines = noise_axes.get_lines()[:1] + time_axes.get_lines()[:2]
    noise_axes.legend(lines, [line.get_label() for line in lines], loc="center left", fontsize=8)
    facts = []
    for tau in (0.001, 0.0066, LECTURE_TAU, 0.1, 0.33):
        noise_left = float(lowpass_ratio(NOISE_HERTZ, 1 / (2 * math.pi * tau)))
        facts.append(f"τ {number_text(tau * MILLI_PER_BASE)}ms: 50Hz 잡음 {noise_left:.1%} 남음, 95% 응답 {number_text(-tau * math.log(0.05) * MILLI_PER_BASE)}ms")
    fastest_allowed = DEADLINE_SECONDS / -math.log(0.05)
    noise_at_fastest = float(lowpass_ratio(NOISE_HERTZ, 1 / (2 * math.pi * fastest_allowed)))
    return facts + [f"20ms 안에 95%로 반응하려면 τ ≤ {number_text(fastest_allowed * MILLI_PER_BASE)}ms이고, 그때 50Hz 잡음은"
                    f" {noise_at_fastest:.0%}가 남는다. 빠른 반응과 강한 잡음 억제를 1차 RC 하나로 함께 얻기 어렵다 (본문 08, 22절)"]


def draw_pwm_smoothing(figure: Figure) -> list[str]:
    panels = figure.subplots(len(PWM_FREQUENCIES_HERTZ), 1, sharex=True)
    average = LECTURE_SUPPLY_VOLTS * LECTURE_DUTY_RATIO
    facts = []
    for axes, pwm_hertz in zip(panels, PWM_FREQUENCIES_HERTZ):
        rate = max(SIMULATION_RATE_HERTZ, 200 * pwm_hertz)
        elapsed = np.arange(0, 0.3, 1 / rate)
        wave = pwm_wave(elapsed, pwm_hertz, LECTURE_DUTY_RATIO, LECTURE_SUPPLY_VOLTS)
        output = simulate_lowpass(np.concatenate(([0.0], wave)), 1 / rate, LECTURE_TAU)[1:]   # 커패시터는 0V에서 출발
        axes.plot(elapsed * MILLI_PER_BASE, wave, color="gray", alpha=0.4, linewidth=0.8, label="PWM 30 %")
        axes.plot(elapsed * MILLI_PER_BASE, output, color="tab:orange", linewidth=2, label="after RC")
        axes.axhline(average, color="black", linestyle="--", label="average 0.99 V")
        ripple = pwm_ripple_volts(LECTURE_SUPPLY_VOLTS, LECTURE_DUTY_RATIO, pwm_hertz, LECTURE_TAU)
        axes.set_title(f"PWM {number_text(pwm_hertz)} Hz: ripple ≈ {number_text(ripple * MILLI_PER_BASE)} mV", fontsize=10)
        axes.set_ylabel("V")
        axes.set_ylim(-0.1, 3.5)
        axes.grid(alpha=0.3)
        facts.append(f"PWM {number_text(pwm_hertz)}Hz: 리플 약 {number_text(ripple * MILLI_PER_BASE)}mV (평균 0.99V의 {ripple / average:.1%})")
    panels[0].legend(loc="upper right", fontsize=8, ncol=3)
    panels[-1].set_xlabel("Time (ms), τ = 33 ms")
    return facts + ["PWM 주기가 τ보다 훨씬 짧을수록 리플이 작아진다. 평균에 다가가는 데는 여전히 몇 τ가 걸린다 (본문 13절)"]


def draw_loaded_output(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 0.2, 500)
    combined = LECTURE_RESISTANCE_OHMS * LECTURE_LOAD_OHMS / (LECTURE_RESISTANCE_OHMS + LECTURE_LOAD_OHMS)
    loaded_final = LECTURE_SUPPLY_VOLTS * LECTURE_LOAD_OHMS / (LECTURE_RESISTANCE_OHMS + LECTURE_LOAD_OHMS)
    loaded_tau = combined * LECTURE_CAPACITANCE_FARADS
    axes.plot(elapsed * MILLI_PER_BASE, step_toward(LECTURE_SUPPLY_VOLTS, 0.0, LECTURE_TAU, elapsed), linewidth=2.5,
              label=f"no load: final 3.3 V, τ = {number_text(LECTURE_TAU * MILLI_PER_BASE)} ms")
    axes.plot(elapsed * MILLI_PER_BASE, step_toward(loaded_final, 0.0, loaded_tau, elapsed), linewidth=2.5,
              label=f"10 kΩ load: final {loaded_final:.2f} V, τ = {number_text(loaded_tau * MILLI_PER_BASE)} ms")
    axes.axhline(loaded_final, color="tab:orange", linestyle=":")
    axes.set_xlabel("Time after the input jumped to 3.3 V (ms)")
    axes.set_ylabel("Output (V)")
    axes.set_ylim(0, 3.6)
    axes.set_title("A load changes both the final voltage and the speed")
    axes.grid(alpha=0.3)
    axes.legend(loc="lower right")
    return [f"부하 10kΩ: 최종 {loaded_final:.2f}V (무부하 3.3V), τ {number_text(loaded_tau * MILLI_PER_BASE)}ms (무부하 33ms)",
            "부하가 커패시터와 병렬로 전하를 빼 가므로, 무부하 공식은 최종 전압과 속도를 모두 틀리게 예상한다 (본문 16절)"]


def draw_rc_versus_moving_average(figure: Figure) -> list[str]:
    axes = figure.subplots()
    sample_rate = 1000.0
    period = 1 / sample_rate
    elapsed = np.arange(0, 0.6, period)
    wanted = np.where(elapsed >= 0.2, 2.0, 1.0)
    raw = wanted + NOISE_VOLTS * np.sin(2 * np.pi * NOISE_HERTZ * elapsed)
    axes.plot(elapsed * MILLI_PER_BASE, raw, alpha=0.3, color="gray", label="input: step + 50 Hz noise (synthetic)")
    facts = []
    outputs = (("RC τ = 33 ms (before the ADC)", simulate_lowpass(raw, period, LECTURE_TAU)),
               ("moving average 20 samples = 20 ms", moving_average(raw, 20)),
               ("moving average 100 samples = 100 ms", moving_average(raw, 100)))
    for label, output in outputs:
        axes.plot(elapsed * MILLI_PER_BASE, output, linewidth=2, label=label)
        settled = (elapsed >= 0.45)
        noise_left = float(np.max(output[settled]) - np.min(output[settled])) / 2
        crossing = elapsed[(elapsed >= 0.2) & (output >= 1.95)]
        reach = f"{number_text((crossing[0] - 0.2) * MILLI_PER_BASE)}ms" if len(crossing) else "없음"
        facts.append(f"{label}: 남은 흔들림 ±{noise_left:.3f}V, 계단 뒤 1.95V(95%)를 처음 넘은 시점 {reach}")
    axes.set_xlabel("Time (ms), sampled at 1 kHz")
    axes.set_ylabel("Voltage (V)")
    axes.set_title("Analog RC vs digital moving average on the same noisy step")
    axes.grid(alpha=0.3)
    axes.legend(fontsize=8, loc="upper left")
    return facts + ["20ms 창은 50Hz 한 주기를 정확히 담아 이 잡음을 지운다. 잡음 주파수가 바뀌면 그렇지 않다",
                    "어느 쪽이든 강하게 거르면 계단이 늦게 보인다 (본문 18절)"]


FIGURES: dict[str, FigureEntry] = {
    "sensor-noise": FigureEntry("11, 20", "느린 센서 신호에 섞인 50Hz 잡음은 RC 뒤에 얼마나 남고, 얼마나 늦어지는가?",
                                draw_sensor_noise, (10, 7), "synthetic signal, ideal RC"),
    "tradeoff": FigureEntry("08, 22", "τ를 키우면 잡음은 얼마나 줄고 응답은 얼마나 느려지는가?", draw_tradeoff, (9, 5)),
    "pwm-smoothing": FigureEntry("13", "30% PWM을 RC에 넣으면 PWM 주파수에 따라 리플은?", draw_pwm_smoothing, (10, 7),
                                 "ideal PWM and RC, no load"),
    "loaded-output": FigureEntry("16", "출력에 10kΩ 부하를 달면 최종 전압과 속도는?", draw_loaded_output, (9, 5)),
    "rc-vs-moving-average": FigureEntry("18", "아날로그 RC와 디지털 이동평균은 같은 잡음과 계단을 어떻게 다루는가?",
                                        draw_rc_versus_moving_average, (10, 5), "synthetic signal"),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="잡음, PWM, 부하: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    pwm = commands.add_parser("pwm", help="PWM 평균과 RC 리플")
    pwm.add_argument("--high-volts", type=float, required=True)
    pwm.add_argument("--duty-percent", type=float, required=True)
    pwm.add_argument("--pwm-hertz", type=float, required=True)
    pwm.add_argument("--ohms", type=float, required=True)
    pwm.add_argument("--microfarads", type=float, required=True)
    load = commands.add_parser("load", help="부하가 있을 때 최종 전압과 시정수")
    load.add_argument("--supply-volts", type=float, required=True)
    load.add_argument("--ohms", type=float, required=True)
    load.add_argument("--microfarads", type=float, required=True)
    load.add_argument("--load-ohms", type=float, required=True)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "pwm":
            print("\n".join(pwm_report(options.high_volts, options.duty_percent, options.pwm_hertz, options.ohms,
                                       options.microfarads / MICRO_PER_BASE)))
        elif options.command_name == "load":
            print("\n".join(load_report(options.supply_volts, options.ohms, options.microfarads / MICRO_PER_BASE,
                                        options.load_ohms)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
