"""Lab 4: 코드는 판단의 시작 — 코드 → 전압 → 온도, 기준 전압을 잘못 알 때, 데이터량, 측정 대상에 맞는 샘플링 (본문 05, 16, 21, 25절).

명령:
  temperature --code C [--reference-volts 3.3] [--bits 12] [--zero-celsius-volts 0.5] [--volts-per-celsius 0.01]
        코드 → 구간 가운데 전압 → 온도, 1 LSB가 몇 °C인지
  budget --channels N --sample-hertz F --bits B [--storage-bytes 2] [--timestamp-bytes 0] [--seconds 1]
        초당 원시 비트·바이트, 저장 바이트, 하루 저장량
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

온도 센서(0°C에서 0.50V, 1°C마다 0.01V)는 본문 21절의 **교육용 가상 센서**다. 배터리 전압 강하는 합성 데이터다.
실제 센서·ADC에 접근하지 않는다.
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
sys.path.insert(0, str(LESSON / "lab1-sampling-and-aliasing"))
sys.path.insert(1, str(LESSON.parent / "01-voltage-current-resistance" / "lab1-ohms-law"))
from adc_model import (LECTURE_BITS, LECTURE_REFERENCE_VOLTS, MILLI_PER_BASE, code_count, ideal_code, lsb_volts,  # noqa: E402
                       midpoint_volts, require_positive)
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
ZERO_CELSIUS_VOLTS = 0.50          # 본문 21절의 가상 센서
VOLTS_PER_CELSIUS = 0.01
ACTUAL_REFERENCE_VOLTS = 3.0       # 본문 16절: 실제 범위가 0~3.0V인데 3.3V로 계산했다면
SECONDS_PER_DAY = 86400
BYTES_PER_MEGABYTE = 1e6
BATTERY_VOLTS = 3.7                # 합성 데이터: 평소 전압, 순간 강하 전압과 시각
DIP_VOLTS = 3.2
DIP_START_SECONDS = 0.415
DIP_SECONDS = 0.030
BATTERY_RATES_HERTZ = (1.0, 10.0, 100.0)


def to_celsius(volts: np.ndarray | float) -> np.ndarray | float:
    return (volts - ZERO_CELSIUS_VOLTS) / VOLTS_PER_CELSIUS


def temperature_report(code: int, reference_volts: float = LECTURE_REFERENCE_VOLTS, bits: int = LECTURE_BITS,
                       zero_celsius_volts: float = ZERO_CELSIUS_VOLTS, volts_per_celsius: float = VOLTS_PER_CELSIUS) -> list[str]:
    require_positive(volts_per_celsius=volts_per_celsius)
    if not math.isfinite(zero_celsius_volts):
        raise ValueError(f"zero_celsius_volts는 유한한 숫자여야 한다: {zero_celsius_volts}")
    largest = code_count(bits) - 1
    if not 0 <= code <= largest:
        raise ValueError(f"{bits}비트 코드는 0~{largest}: {code}")
    step = lsb_volts(reference_volts, bits)
    volts = float(midpoint_volts(code, reference_volts, bits))
    celsius = (volts - zero_celsius_volts) / volts_per_celsius
    lines = [f"① 코드 {code} ({bits}비트, 범위 0~{number_text(reference_volts)} V라고 가정)",
             f"② 전압 ≈ ({code} + 0.5) × {step * MILLI_PER_BASE:.4f} mV = {volts:.4f} V",
             f"③ 온도 = ({volts:.4f} - {number_text(zero_celsius_volts)}) / {number_text(volts_per_celsius)} = {celsius:.2f} °C",
             f"1 LSB = {step * MILLI_PER_BASE:.3f} mV = {step / volts_per_celsius:.3f} °C"]
    if code in (0, largest):
        lines.append("→ 범위 끝 코드: 실제 전압이 범위를 벗어났을 수 있다. 이 온도를 믿지 않는다 (본문 15절)")
    lines.append("②는 기준 전압·감쇠·보정에, ③은 센서의 환산식에 기대는 가정이다. 둘을 따로 확인한다 (본문 19, 21절)")
    return lines


def budget_report(channels: int, sample_hertz: float, bits: int, storage_bytes: int = 2, timestamp_bytes: int = 0,
                  seconds: float = 1.0) -> list[str]:
    require_positive(sample_hertz=sample_hertz, seconds=seconds)
    if channels < 1 or bits < 1 or storage_bytes < 1 or timestamp_bytes < 0:
        raise ValueError("channels·bits·storage_bytes는 1 이상, timestamp_bytes는 0 이상이어야 한다")
    if storage_bytes * 8 < bits:
        raise ValueError(f"{bits}비트를 {storage_bytes}바이트({storage_bytes * 8}비트)에 담을 수 없다")
    raw_bits = channels * sample_hertz * bits
    stored_per_second = sample_hertz * (channels * storage_bytes + timestamp_bytes)
    return [f"원시: {channels}채널 × {number_text(sample_hertz)} 샘플/s × {bits}비트 = {number_text(raw_bits)} bit/s"
            f" = {number_text(raw_bits / 8)} B/s",
            f"저장: {number_text(sample_hertz)} × ({channels} × {storage_bytes} B + 타임스탬프 {timestamp_bytes} B)"
            f" = {number_text(stored_per_second)} B/s (원시의 {stored_per_second / (raw_bits / 8):.2f}배)",
            f"{number_text(seconds)}초 동안 {number_text(stored_per_second * seconds)} B, 하루 {stored_per_second * SECONDS_PER_DAY / BYTES_PER_MEGABYTE:.1f} MB",
            "헤더·파일 형식·네트워크 프로토콜이 더해지면 실제 양은 더 크다 (본문 25절)"]


# --- 그림 ---
def draw_temperature_chain(figure: Figure) -> list[str]:
    axes = figure.subplots()
    true_celsius = np.linspace(20, 30, 2000)
    volts = ZERO_CELSIUS_VOLTS + VOLTS_PER_CELSIUS * true_celsius
    axes.plot(true_celsius, true_celsius, color="black", linestyle=":", label="perfect")
    facts = []
    for bits, color in ((8, "tab:red"), (10, "tab:orange"), (12, "tab:blue")):
        estimated = to_celsius(midpoint_volts(ideal_code(volts, LECTURE_REFERENCE_VOLTS, bits), LECTURE_REFERENCE_VOLTS, bits))
        step = lsb_volts(LECTURE_REFERENCE_VOLTS, bits) / VOLTS_PER_CELSIUS
        axes.plot(true_celsius, estimated, color=color, linewidth=2, label=f"{bits}-bit: 1 LSB = {step:.3f} °C")
        facts.append(f"{bits}비트: 1 LSB = {step:.3f}°C")
    axes.set_xlabel("True temperature (°C)")
    axes.set_ylabel("Temperature computed from the code (°C)")
    axes.set_title("Virtual sensor 0.50 V at 0 °C, +0.01 V/°C, ideal 0 – 3.3 V ADC")
    axes.legend()
    axes.grid(alpha=0.3)
    code = ideal_code(0.75, LECTURE_REFERENCE_VOLTS, LECTURE_BITS)
    volts_back = float(midpoint_volts(code, LECTURE_REFERENCE_VOLTS, LECTURE_BITS))
    return facts + [f"25°C → 0.75V → 12비트 코드 {code} → {volts_back:.4f}V → {float(to_celsius(volts_back)):.2f}°C",
                    "센서가 0.01V/°C로 작으면 ADC 범위 3.3V 중 일부만 쓴다. 0~100°C는 0.5~1.5V뿐이다",
                    "실제 센서는 제품마다 특성이 다르다. 이 식은 가상 센서의 가정이다 (본문 21절)"]


def draw_reference_mismatch(figure: Figure) -> list[str]:
    axes = figure.subplots()
    true_celsius = np.linspace(0, 100, 1000)
    volts = ZERO_CELSIUS_VOLTS + VOLTS_PER_CELSIUS * true_celsius
    codes = ideal_code(volts, ACTUAL_REFERENCE_VOLTS, LECTURE_BITS)          # ADC는 실제로 0~3.0V 기준으로 코드를 만든다
    right = to_celsius(midpoint_volts(codes, ACTUAL_REFERENCE_VOLTS, LECTURE_BITS))
    wrong = to_celsius(midpoint_volts(codes, LECTURE_REFERENCE_VOLTS, LECTURE_BITS))   # 프로그램은 3.3V라고 믿는다
    axes.plot(true_celsius, right - true_celsius, linewidth=2, label="converted with the real range 0 – 3.0 V")
    axes.plot(true_celsius, wrong - true_celsius, linewidth=2, label="converted assuming 0 – 3.3 V")
    axes.set_xlabel("True temperature (°C)")
    axes.set_ylabel("Computed - true (°C)")
    axes.set_title("Same codes, wrong reference assumption: the error grows with temperature")
    axes.legend()
    axes.grid(alpha=0.3)
    facts = []
    for celsius in (0.0, 25.0, 100.0):
        code = ideal_code(ZERO_CELSIUS_VOLTS + VOLTS_PER_CELSIUS * celsius, ACTUAL_REFERENCE_VOLTS, LECTURE_BITS)
        mistaken = float(to_celsius(midpoint_volts(code, LECTURE_REFERENCE_VOLTS, LECTURE_BITS)))
        facts.append(f"실제 {number_text(celsius)}°C → 코드 {code} → 3.3V로 계산하면 {mistaken:.1f}°C ({mistaken - celsius:+.1f}°C)")
    return facts + ["ADC 숫자는 정상인데 온도가 틀린 경우: 코드 → 전압 단계의 가정을 먼저 본다 (본문 16, 26절)"]


DATA_SCENARIOS = (("1 ch, 1 kHz, 12-bit raw", 1, 1000.0, 1.5, 0),
                  ("stored as 16-bit", 1, 1000.0, 2.0, 0),
                  ("+ 8-byte timestamp", 1, 1000.0, 2.0, 8),
                  ("4 ch, 10 kHz, 16-bit + timestamp", 4, 10000.0, 2.0, 8),
                  ("temperature: 1 ch, 1 Hz + timestamp", 1, 1.0, 2.0, 8))


def draw_data_budget(figure: Figure) -> list[str]:
    axes = figure.subplots()
    labels = [scenario[0] for scenario in DATA_SCENARIOS]
    per_second = [rate * (channels * sample_bytes + timestamp) for _, channels, rate, sample_bytes, timestamp in DATA_SCENARIOS]
    per_day = [value * SECONDS_PER_DAY / BYTES_PER_MEGABYTE for value in per_second]
    bars = axes.barh(labels, per_day, color="tab:blue")
    for bar, value, day in zip(bars, per_second, per_day):
        axes.text(day * 1.15, bar.get_y() + bar.get_height() / 2, f"{number_text(value)} B/s, {number_text(day)} MB/day", va="center",
                  fontsize=8)
    axes.set_xscale("log")
    axes.set_xlim(0.1, 1e6)
    axes.invert_yaxis()
    axes.set_xlabel("Stored per day (MB, log scale)")
    axes.set_title("How fast you sample and how you store it decide the data size")
    axes.grid(alpha=0.3, axis="x")
    facts = [f"{label}: {number_text(value)} B/s, 하루 {number_text(day)} MB" for label, value, day in zip(labels, per_second, per_day)]
    return facts + ["본문 25절: 12비트 1채널 1kHz의 원시 값은 1,500 B/s. 저장 형식과 타임스탬프로 몇 배가 된다"]


def draw_battery_dip(figure: Figure) -> list[str]:
    panels = figure.subplots(len(BATTERY_RATES_HERTZ), 1, sharex=True)
    elapsed = np.linspace(0, 1, 20001)

    def battery(moments: np.ndarray) -> np.ndarray:
        inside = (moments >= DIP_START_SECONDS) & (moments < DIP_START_SECONDS + DIP_SECONDS)
        return np.where(inside, DIP_VOLTS, BATTERY_VOLTS)

    facts = []
    for axes, rate in zip(panels, BATTERY_RATES_HERTZ):
        sample_times = np.arange(0, 1, 1 / rate)
        readings = battery(sample_times)
        caught = int(np.sum(readings < BATTERY_VOLTS))
        axes.plot(elapsed, battery(elapsed), color="tab:blue", alpha=0.5, label="battery voltage (synthetic)")
        axes.plot(sample_times, readings, "o", color="tab:red", markersize=5, label="samples")
        axes.set_ylim(3.0, 3.9)
        axes.set_ylabel("V")
        chance = min(1.0, DIP_SECONDS * rate)
        axes.set_title(f"{number_text(rate)} Hz: {caught} sample(s) inside the 30 ms dip "
                       f"(chance to catch it with random timing {chance:.0%})", fontsize=10)
        axes.grid(alpha=0.3)
        facts.append(f"{number_text(rate)}Hz: 강하 안에 든 샘플 {caught}개, 시작 시각이 무작위라면 잡을 확률 {chance:.0%}")
    panels[0].legend(loc="lower left", fontsize=8)
    panels[-1].set_xlabel("Time (s)")
    return facts + ["배터리처럼 '대체로 느리지만 순간 강하가 있는' 신호는 평균 변화 속도가 아니라 놓치면 안 되는 사건의 길이로 샘플링을 정한다 (본문 05절)"]


FIGURES: dict[str, FigureEntry] = {
    "temperature-chain": FigureEntry("21", "가상 온도 센서에서 8·10·12비트 ADC는 온도를 얼마나 세밀하게 보는가?", draw_temperature_chain,
                                     (9, 5), "virtual sensor from the lecture, ideal ADC"),
    "reference-mismatch": FigureEntry("16, 26", "ADC 범위가 0~3.0V인데 3.3V로 계산하면 온도는 얼마나 틀리는가?",
                                      draw_reference_mismatch, (9, 5), "virtual sensor from the lecture, ideal ADC"),
    "data-budget": FigureEntry("25", "샘플링 속도·채널·저장 형식에 따라 하루 데이터량은?", draw_data_budget, (10, 4.5)),
    "battery-dip": FigureEntry("05", "30ms 동안의 배터리 전압 강하를 1·10·100Hz 샘플링은 잡는가?", draw_battery_dip, (10, 7),
                               "synthetic battery voltage"),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="코드에서 측정값으로: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    temperature = commands.add_parser("temperature", help="코드 → 전압 → 온도")
    temperature.add_argument("--code", type=int, required=True)
    temperature.add_argument("--reference-volts", type=float, default=LECTURE_REFERENCE_VOLTS)
    temperature.add_argument("--bits", type=int, default=LECTURE_BITS)
    temperature.add_argument("--zero-celsius-volts", type=float, default=ZERO_CELSIUS_VOLTS)
    temperature.add_argument("--volts-per-celsius", type=float, default=VOLTS_PER_CELSIUS)
    budget = commands.add_parser("budget", help="데이터량")
    budget.add_argument("--channels", type=int, required=True)
    budget.add_argument("--sample-hertz", type=float, required=True)
    budget.add_argument("--bits", type=int, required=True)
    budget.add_argument("--storage-bytes", type=int, default=2)
    budget.add_argument("--timestamp-bytes", type=int, default=0)
    budget.add_argument("--seconds", type=float, default=1.0)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "temperature":
            print("\n".join(temperature_report(options.code, options.reference_volts, options.bits, options.zero_celsius_volts,
                                               options.volts_per_celsius)))
        elif options.command_name == "budget":
            print("\n".join(budget_report(options.channels, options.sample_hertz, options.bits, options.storage_bytes,
                                          options.timestamp_bytes, options.seconds)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
