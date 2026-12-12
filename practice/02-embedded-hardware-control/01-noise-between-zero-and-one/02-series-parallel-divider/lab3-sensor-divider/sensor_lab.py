"""Lab 3: 온도·빛 → 센서 저항 → 분압 Vout → ADC 숫자 → 프로그램의 해석 (본문 19절).

명령:
  chain --celsius T [--position bottom|top] [--fixed-ohms R] [--input-volts V] [--bits N]
        서미스터 모델로 한 단계씩 계산하고, ADC 숫자에서 온도를 거꾸로 구해 얼마나 틀리는지 보인다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

센서 숫자는 sensor_model.py의 설명용 가정값, ADC는 이상적인 N비트 변환기(기준 전압 = Vin)다.
실제 보드: Raspberry Pi 4에는 GPIO에서 아날로그 전압을 읽는 내장 범용 ADC가 없다 (외부 ADC가 필요하다).
ESP32·Jetson 계열은 모델과 보드 사양서로 입력 범위와 정확도를 확인한다. 이 파일은 장치에 접근하지 않는다.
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
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from sensor_model import (SensorPosition, light_sensor_ohms, sensor_output_volts, thermistor_celsius,  # noqa: E402
                          thermistor_ohms)

DEFAULT_OUTPUT = HERE / "figures"
DEFAULT_INPUT_VOLTS = 3.3
DEFAULT_FIXED_OHMS = 10000.0
DEFAULT_BITS = 10
MAXIMUM_BITS = 24
TEMPERATURE_RANGE_CELSIUS = (-20.0, 100.0)


def ideal_adc_codes(volts: np.ndarray | float, reference_volts: float, bits: int) -> np.ndarray:
    """이상적인 ADC: 아래로 내림, 범위 밖은 자름 (연습 문제 adc_code와 같은 규칙, 배열용)."""
    levels = 2 ** bits
    return np.clip(np.floor(np.asarray(volts, dtype=float) / reference_volts * levels), 0, levels - 1).astype(int)


def resistance_from_output(output_volts: float, input_volts: float, fixed_ohms: float, position: SensorPosition) -> float:
    if not 0 < output_volts < input_volts:
        raise ValueError(f"Vout {output_volts:.4g}V가 0V 또는 Vin이다: 센서가 끊겼거나 붙었는지 구분할 수 없다")
    if position is SensorPosition.BOTTOM:
        return fixed_ohms * output_volts / (input_volts - output_volts)
    return fixed_ohms * (input_volts - output_volts) / output_volts


def chain_report(celsius: float, position: SensorPosition = SensorPosition.BOTTOM, fixed_ohms: float = DEFAULT_FIXED_OHMS,
                 input_volts: float = DEFAULT_INPUT_VOLTS, bits: int = DEFAULT_BITS) -> list[str]:
    for name, value in (("celsius", celsius), ("fixed_ohms", fixed_ohms), ("input_volts", input_volts)):
        if not math.isfinite(value):
            raise ValueError(f"{name}이(가) 유한한 숫자가 아니다: {value}")
    if not TEMPERATURE_RANGE_CELSIUS[0] <= celsius <= TEMPERATURE_RANGE_CELSIUS[1]:
        raise ValueError(f"이 모델은 {TEMPERATURE_RANGE_CELSIUS[0]:g} ~ {TEMPERATURE_RANGE_CELSIUS[1]:g}°C만 다룬다: {celsius}")
    if fixed_ohms <= 0 or input_volts <= 0 or not 1 <= bits <= MAXIMUM_BITS:
        raise ValueError("고정 저항과 Vin은 0보다 크고, 비트 수는 1 ~ 24여야 한다")
    sensor = float(thermistor_ohms(celsius))
    output = float(sensor_output_volts(input_volts, sensor, fixed_ohms, position))
    code = int(ideal_adc_codes(output, input_volts, bits))
    step = input_volts / 2 ** bits
    lines = [f"1. 온도 {number_text(celsius)}°C → 서미스터 {number_text(sensor)} Ω (가정 모델: 25°C 10kΩ, B 3950K)",
             f"2. 분압 Vout = {number_text(output)} V (센서 {position.value}, 고정 {number_text(fixed_ohms)} Ω, Vin {number_text(input_volts)} V)",
             f"3. {bits}비트 ADC 숫자 = floor({number_text(output)} ÷ {number_text(input_volts)} × {2 ** bits}) = {code}"
             f" (한 칸 {number_text(step * 1000)} mV)"]
    estimated_volts = code * step
    try:
        estimated_ohms = resistance_from_output(estimated_volts, input_volts, fixed_ohms, position)
        estimated_celsius = thermistor_celsius(estimated_ohms)
    except ValueError as error:
        return lines + [f"4. 숫자 {code} → {number_text(estimated_volts)} V: 해석 불가 ({error})"]
    return lines + [f"4. 프로그램의 해석: 숫자 {code} → {number_text(estimated_volts)} V → 센서 {number_text(estimated_ohms)} Ω"
                    f" → 온도 {estimated_celsius:.2f}°C",
                    f"5. 실제와의 차이 {estimated_celsius - celsius:+.2f}°C (ADC 칸 크기 때문. 센서·저항 오차는 아직 없다)"]


# --- 그림 ---
def draw_signal_chain(figure: Figure) -> list[str]:
    panels = figure.subplots(2, 2).flatten()
    celsius = np.linspace(*TEMPERATURE_RANGE_CELSIUS, 600)
    sensor = thermistor_ohms(celsius)
    output = sensor_output_volts(DEFAULT_INPUT_VOLTS, sensor, DEFAULT_FIXED_OHMS, SensorPosition.BOTTOM)
    codes = ideal_adc_codes(output, DEFAULT_INPUT_VOLTS, DEFAULT_BITS)
    volts_per_celsius = np.abs(np.gradient(output, celsius))
    celsius_per_code = (DEFAULT_INPUT_VOLTS / 2 ** DEFAULT_BITS) / volts_per_celsius
    panels[0].plot(celsius, sensor / 1000, color="tab:red")
    panels[0].set_yscale("log")
    panels[0].set_ylabel("Thermistor (kΩ, log)")
    panels[0].set_title("① temperature → resistance")
    panels[1].plot(celsius, output, color="tab:orange")
    panels[1].set_ylabel("Vout (V)")
    panels[1].set_title("② resistance → Vout (sensor bottom, 10 kΩ top)")
    panels[2].step(celsius, codes, where="post", color="tab:blue")
    panels[2].set_ylabel("ADC code (10-bit)")
    panels[2].set_title("③ voltage → number the program sees")
    panels[3].plot(celsius, celsius_per_code, color="tab:green")
    panels[3].set_yscale("log")
    panels[3].set_ylabel("°C per ADC step (log)")
    panels[3].set_title("④ °C per step: finest where ② is steepest")
    for axes in panels:
        axes.set_xlabel("Temperature (°C)")
        axes.grid(alpha=0.3, which="both")
    facts = []
    for sample in (0.0, 25.0, 50.0, 100.0):
        sample_ohms = float(thermistor_ohms(sample))
        sample_volts = float(sensor_output_volts(DEFAULT_INPUT_VOLTS, sample_ohms, DEFAULT_FIXED_OHMS, SensorPosition.BOTTOM))
        nearby_volts = float(sensor_output_volts(DEFAULT_INPUT_VOLTS, float(thermistor_ohms(sample + 0.01)),
                                                 DEFAULT_FIXED_OHMS, SensorPosition.BOTTOM))
        step_celsius = (DEFAULT_INPUT_VOLTS / 2 ** DEFAULT_BITS) / (abs(nearby_volts - sample_volts) / 0.01)
        facts.append(f"{sample:g}°C: {number_text(sample_ohms)}Ω → {sample_volts:.3f}V → 숫자 "
                     f"{int(ideal_adc_codes(sample_volts, DEFAULT_INPUT_VOLTS, DEFAULT_BITS))} (한 칸 ≈ {step_celsius:.2f}°C)")
    return facts + ["온도가 오르면 저항↓ → Vout↓ → 숫자↓. 곡선이 휘어 있어 온도마다 한 칸이 뜻하는 °C가 다르다"]


def draw_sensor_position(figure: Figure) -> list[str]:
    axes = figure.subplots()
    celsius = np.linspace(*TEMPERATURE_RANGE_CELSIUS, 400)
    sensor = thermistor_ohms(celsius)
    facts = []
    for position, color in ((SensorPosition.BOTTOM, "tab:blue"), (SensorPosition.TOP, "tab:red")):
        output = sensor_output_volts(DEFAULT_INPUT_VOLTS, sensor, DEFAULT_FIXED_OHMS, position)
        axes.plot(celsius, output, color=color, linewidth=2.5, label=f"thermistor at {position.value}")
        cold, hot = (sensor_output_volts(DEFAULT_INPUT_VOLTS, float(thermistor_ohms(value)), DEFAULT_FIXED_OHMS, position)
                     for value in (0.0, 50.0))
        facts.append(f"센서 {position.value}: 0°C {cold:.2f}V → 50°C {hot:.2f}V ({'올라간다' if hot > cold else '내려간다'})")
    axes.axhline(DEFAULT_INPUT_VOLTS / 2, linestyle=":", color="gray")
    axes.axvline(25, linestyle=":", color="gray")
    axes.set_xlabel("Temperature (°C)")
    axes.set_ylabel("Vout to GND (V)")
    axes.set_ylim(0, 3.4)
    axes.set_title("Same sensor, same fixed resistor: position decides the direction")
    axes.grid(alpha=0.3)
    axes.legend()
    return facts + ["두 곡선은 25°C(센서 = 고정 저항 = 10kΩ)에서 1.65V로 만난다. 프로그램의 '높으면 덥다' 규칙은 배치에 따라 바뀐다"]


FIXED_CHOICES_OHMS = (1000.0, 10000.0, 100000.0)


def draw_fixed_resistor_choice(figure: Figure) -> list[str]:
    axes = figure.subplots()
    lux = np.logspace(-1, 4, 400)
    sensor = light_sensor_ohms(lux)
    facts = []
    for fixed in FIXED_CHOICES_OHMS:
        output = sensor_output_volts(DEFAULT_INPUT_VOLTS, sensor, fixed, SensorPosition.TOP)
        axes.plot(lux, output, linewidth=2.5, label=f"fixed {number_text(fixed / 1000)} kΩ (bottom)")
        dark, bright = (float(sensor_output_volts(DEFAULT_INPUT_VOLTS, float(light_sensor_ohms(value)), fixed, SensorPosition.TOP))
                        for value in (1.0, 1000.0))
        facts.append(f"고정 {number_text(fixed / 1000)}kΩ: 1 lux {dark:.2f}V → 1000 lux {bright:.2f}V (폭 {bright - dark:.2f}V)")
    axes.set_xscale("log")
    axes.set_xlabel("Light (lux, log scale, illustrative sensor model)")
    axes.set_ylabel("Vout (V)")
    axes.set_ylim(0, 3.4)
    axes.set_title("The fixed resistor decides which brightness range is easy to read")
    axes.grid(alpha=0.3, which="both")
    axes.legend()
    return facts + ["곡선이 가파른 구간에서 밝기 차이가 큰 전압 차이가 된다. 고정 저항은 읽고 싶은 범위의 센서 저항 근처로 고른다"]


STAIRCASE_BITS = (3, 6, 10)
STEP_SIZE_BITS = (3, 6, 8, 10, 12, 16)


def draw_adc_staircase(figure: Figure) -> list[str]:
    staircase, step_axes = figure.subplots(1, 2)
    volts = np.linspace(0, DEFAULT_INPUT_VOLTS, 4000)
    facts = []
    for bits in STAIRCASE_BITS:
        step = DEFAULT_INPUT_VOLTS / 2 ** bits
        rebuilt = ideal_adc_codes(volts, DEFAULT_INPUT_VOLTS, bits) * step
        staircase.plot(volts, rebuilt, drawstyle="steps-post", label=f"{bits}-bit")
    staircase.plot(volts, volts, color="black", linestyle=":", label="input")
    staircase.set_xlabel("Input voltage (V)")
    staircase.set_ylabel("Voltage rebuilt from the code (V)")
    staircase.set_title("ADC turns a smooth voltage into steps")
    staircase.legend()
    steps_millivolts = [DEFAULT_INPUT_VOLTS / 2 ** bits * 1000 for bits in STEP_SIZE_BITS]
    bars = step_axes.bar([f"{bits}-bit" for bits in STEP_SIZE_BITS], steps_millivolts, color="tab:blue")
    step_axes.bar_label(bars, labels=[number_text(value) for value in steps_millivolts])
    step_axes.set_yscale("log")
    step_axes.set_ylim(0.01, 2000)
    step_axes.set_ylabel("One step (mV, log) = 3.3 V / 2^bits")
    step_axes.set_title("Each extra bit halves the step")
    for bits, millivolts in zip(STEP_SIZE_BITS, steps_millivolts):
        facts.append(f"{bits}비트: {2 ** bits}칸, 한 칸 {number_text(millivolts)} mV (숫자로 되돌린 전압은 최대 한 칸까지 낮다)")
    return facts + ["비트가 늘면 칸이 촘촘해진다. 실제 ADC는 잡음·기준 전압 오차가 더해지므로 사양서를 확인한다"]


FIGURES: dict[str, FigureEntry] = {
    "signal-chain": FigureEntry("19", "온도가 프로그램의 숫자가 되기까지 각 단계에서 무엇이 바뀌는가?", draw_signal_chain, (11, 7),
                                "illustrative thermistor model, ideal 10-bit ADC"),
    "sensor-position": FigureEntry("10, 19", "센서를 위에 두느냐 아래에 두느냐에 따라 Vout의 방향은?", draw_sensor_position, (9, 5),
                                   "illustrative thermistor model"),
    "fixed-resistor-choice": FigureEntry("19", "광센서와 짝지을 고정 저항을 바꾸면 잘 읽히는 밝기 범위는?",
                                         draw_fixed_resistor_choice, (9, 5), "illustrative light sensor model"),
    "adc-staircase": FigureEntry("19", "ADC 비트 수에 따라 전압이 얼마나 거칠게 숫자가 되는가?", draw_adc_staircase, (11, 4.5),
                                 "ideal ADC, reference 3.3 V"),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="센서 분압과 ADC: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    chain = commands.add_parser("chain", help="온도 → 저항 → 전압 → 숫자 → 다시 온도")
    chain.add_argument("--celsius", type=float, required=True)
    chain.add_argument("--position", choices=[position.value for position in SensorPosition], default="bottom")
    chain.add_argument("--fixed-ohms", type=float, default=DEFAULT_FIXED_OHMS)
    chain.add_argument("--input-volts", type=float, default=DEFAULT_INPUT_VOLTS)
    chain.add_argument("--bits", type=int, default=DEFAULT_BITS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "chain":
            print("\n".join(chain_report(options.celsius, SensorPosition(options.position), options.fixed_ohms,
                                         options.input_volts, options.bits)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
