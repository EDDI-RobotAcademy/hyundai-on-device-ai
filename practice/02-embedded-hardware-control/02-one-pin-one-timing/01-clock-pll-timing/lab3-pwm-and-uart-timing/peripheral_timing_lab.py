"""Lab 3: 주변장치도 클록으로 시간을 만든다 — PWM 주파수·분해능, UART 비트 시간·클록 오차, Raspberry Pi UART (본문 07, 11, 12, 16, 22절).

명령:
  pwm --source-hertz f --pwm-hertz f [--duty-percent d [d ...]]
        PWM 한 주기, HIGH·LOW 시간, 한 주기의 카운트 수와 최대 듀티 분해능(비트)
  uart --baud b [--data-bits 8] [--parity-bits 0] [--stop-bits 1] [--bytes n [n ...]]
        비트 시간, 프레임 시간, n바이트의 순수 신호 시간 (본문 12절: 115200 8N1 → 8.68µs, 86.8µs)
  receive --byte 0x41 --error-percent e [e ...]
        송신 클록이 e% 빠르거나 느릴 때 수신기가 읽은 값 (비트 중앙 1회 샘플 모델)
  pl011 --uart-clock-hertz f --baud b [b ...]
        Raspberry Pi PL011 UART의 정수·분수 분주(IBRD, FBRD)와 실제 보율·오차
  mini-uart --core-hertz f --baud b [--changed-core-hertz f]
        Raspberry Pi mini UART: 보율이 코어 클록에 묶여 있을 때 코어 클록이 바뀌면 보율도 바뀐다
  explore [...] [--snapshot 파일.png]      PWM 주파수·듀티와 UART 클록 오차를 슬라이더로
  animate [--byte b] [--error-percent e] [--save 파일.gif]   UART 한 프레임을 느리게 보내고 받는다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

모델과 가정:
- PWM은 '입력 클록을 세는 카운터 하나' 모델이다 (카운터 클록 80MHz는 설명용 가정). ESP32 LEDC·Raspberry Pi PWM의 실제 분주 규칙은 각 문서를 따른다.
- UART 수신은 '시작 비트의 하강 에지에서 맞춘 뒤 각 비트 중앙에서 한 번 읽는' 이상적 모델이다. 실제 수신기는 과샘플링을 쓴다.
- PL011 식: BAUDDIV = UARTCLK / (16 × 보율) = IBRD + FBRD/64 (ARM PL011 문서). mini UART 식: 보율 = 코어 클록 / (8 × (레지스터 + 1))
  (BCM2835 주변장치 문서). UART 클록 48MHz, 코어 클록 250·400MHz는 설명용 가정이다. 보드의 실제 값은 Lab 1 pi_clock_probe.py --vcgencmd로 읽는다.
장비·GPIO·시리얼 포트에 접근하지 않는다.
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
CHAPTER = HERE.parents[2]
sys.path.insert(0, str(LESSON / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(CHAPTER / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from clock_model import (frequency_text, period_seconds, require_finite, require_positive, require_whole,  # noqa: E402
                         time_text, whole_from_float)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
KILO = 1e3
MEGA = 1e6
MICRO = 1e-6
ASSUMED_PWM_COUNTER_HERTZ = 80e6        # 설명용 가정
LECTURE_BAUD = 115200
FRAME_8N1_BITS = 10
PL011_OVERSAMPLING = 16
PL011_FRACTION_STEPS = 64
MINI_UART_DIVISOR_FACTOR = 8
ASSUMED_PL011_CLOCK_HERTZ = 48e6        # 설명용 가정 (보드에서 vcgencmd measure_clock uart로 확인)
ASSUMED_CORE_HERTZ = 250e6              # 설명용 가정
ASSUMED_CHANGED_CORE_HERTZ = 400e6      # 설명용 가정
EXAMPLE_BYTE = 0x41                     # 'A'
EXPLORE_CONTROLS = (
    ControlSpecification("pwm-kilohertz", "PWM frequency (kHz)", 0.5, 500.0, 1.0, 0.5),
    ControlSpecification("duty-percent", "Duty (%)", 0.0, 100.0, 25.0, 0.1),
    ControlSpecification("error-percent", "UART TX clock error (%)", -8.0, 8.0, 0.0, 0.1),
    ControlSpecification("byte", "UART byte value", 0.0, 255.0, 65.0, 1.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("byte", "UART byte value", 0.0, 255.0, 65.0, 1.0),
    ControlSpecification("error-percent", "TX clock error (%)", -8.0, 8.0, 0.0, 0.1),
)
ANIMATION_FRAMES_PER_BIT = 8
ANIMATION_HOLD_FRAMES = 12


# --- PWM ---
def pwm_period_counts(source_hertz: float, pwm_hertz: float) -> float:
    require_positive(source_hertz=source_hertz, pwm_hertz=pwm_hertz)
    return source_hertz / pwm_hertz


def pwm_resolution_bits(source_hertz: float, pwm_hertz: float) -> int:
    """한 주기에 셀 수 있는 카운트 수 안에 들어가는 가장 큰 2의 거듭제곱의 지수 (floor(log2(카운트)))."""
    counts = pwm_period_counts(source_hertz, pwm_hertz)
    if counts < 2:
        raise ValueError(f"PWM {frequency_text(pwm_hertz)}은(는) 입력 클록 {frequency_text(source_hertz)}로 1비트도 만들 수 없다")
    return int(math.floor(math.log2(counts) + 1e-12))


def quantized_duty(duty_ratio: float, bits: int) -> float:
    """2^bits 단계로 나타낼 수 있는 가장 가까운 듀티."""
    require_finite(duty_ratio=duty_ratio)
    require_whole(1, bits=bits)
    if not 0 <= duty_ratio <= 1:
        raise ValueError(f"듀티는 0~1: {duty_ratio}")
    steps = 2 ** bits
    return round(duty_ratio * steps) / steps


def pwm_report(source_hertz: float, pwm_hertz: float, duty_percents: Sequence[float]) -> list[str]:
    period = period_seconds(pwm_hertz)
    bits = pwm_resolution_bits(source_hertz, pwm_hertz)
    lines = [f"PWM {frequency_text(pwm_hertz)}: 한 주기 {time_text(period)}",
             f"카운터 입력 {frequency_text(source_hertz)}: 한 주기에 {number_text(pwm_period_counts(source_hertz, pwm_hertz))}카운트 → "
             f"최대 {bits}비트 ({2 ** bits}단계, 한 단계 {100 / 2 ** bits:.4g}%)"]
    for duty in duty_percents:
        require_finite(duty_percent=duty)
        if not 0 <= duty <= 100:
            raise ValueError(f"듀티는 0~100%: {duty}")
        actual = quantized_duty(duty / 100, bits)
        lines.append(f"듀티 {duty:g}%: HIGH {time_text(period * duty / 100)}, LOW {time_text(period * (1 - duty / 100))}"
                     + ("" if math.isclose(actual, duty / 100) else f" (실제로는 {actual * 100:.5g}%)"))
    return lines + ["주파수를 올리면 한 주기의 카운트가 줄어 분해능이 떨어진다. 둘을 아무 값으로나 동시에 정할 수 없다 (본문 11절)"]


# --- UART ---
def uart_frame_bits(data_bits: int = 8, parity_bits: int = 0, stop_bits: int = 1) -> int:
    require_whole(5, data_bits=data_bits)
    require_whole(0, parity_bits=parity_bits)
    require_whole(1, stop_bits=stop_bits)
    if data_bits > 9 or parity_bits > 1 or stop_bits > 2:
        raise ValueError("데이터 5~9비트, 패리티 0~1비트, 정지 1~2비트")
    return 1 + data_bits + parity_bits + stop_bits


def uart_report(baud: float, data_bits: int, parity_bits: int, stop_bits: int, byte_counts: Sequence[int]) -> list[str]:
    require_positive(baud=baud)
    frame_bits = uart_frame_bits(data_bits, parity_bits, stop_bits)
    bit_time = 1 / baud
    lines = [f"{number_text(baud)} baud: 한 비트 {time_text(bit_time)}",
             f"한 프레임 = 시작 1 + 데이터 {data_bits} + 패리티 {parity_bits} + 정지 {stop_bits} = {frame_bits}비트 → "
             f"{time_text(frame_bits * bit_time)}"]
    for count in byte_counts:
        require_whole(1, byte_count=count)
        lines.append(f"{count}바이트: 순수 신호 시간 {time_text(count * frame_bits * bit_time)} (대기·버퍼·프로토콜 처리는 별도)")
    return lines


@dataclass(frozen=True)
class UartReception:
    transmitted_bits: tuple[int, ...]    # 시작, 데이터(LSB 먼저), 정지
    sample_positions: tuple[float, ...]  # 수신기가 읽은 시각 (송신 비트 단위, 0 = 시작 비트의 하강 에지)
    sampled_bits: tuple[int, ...]
    received_byte: int
    framing_error: bool                  # 정지 비트 자리에서 0을 읽었다

    @property
    def correct(self) -> bool:
        return not self.framing_error and self.received_byte == byte_from_bits(self.transmitted_bits)


def frame_bits_8n1(byte: int) -> tuple[int, ...]:
    require_whole(0, byte=byte)
    if byte > 255:
        raise ValueError(f"byte는 0~255: {byte}")
    return (0, *((byte >> index) & 1 for index in range(8)), 1)


def byte_from_bits(frame: Sequence[int]) -> int:
    return sum(bit << index for index, bit in enumerate(frame[1:9]))


def receive_8n1(byte: int, tx_error_ratio: float) -> UartReception:
    """송신 클록이 (1 + e)배 빠르면 송신 비트 하나가 1/(1 + e)로 짧다. 수신기는 자기 비트 시간의 (k + 0.5)에서 읽는다."""
    require_finite(tx_error_ratio=tx_error_ratio)
    if not -0.5 < tx_error_ratio < 0.5:
        raise ValueError(f"클록 오차는 -50% ~ 50%: {tx_error_ratio}")
    frame = frame_bits_8n1(byte)
    positions = tuple((index + 0.5) * (1 + tx_error_ratio) for index in range(len(frame)))
    sampled = tuple(frame[int(math.floor(position))] if position < len(frame) else 1 for position in positions)   # 프레임 뒤는 쉬는 상태(1)
    return UartReception(frame, positions, sampled, byte_from_bits(sampled), sampled[-1] == 0)


def byte_text(value: int) -> str:
    return f"0x{value:02X} ({chr(value)!r})" if 32 <= value < 127 else f"0x{value:02X}"


def receive_report(byte: int, error_percents: Sequence[float]) -> list[str]:
    lines = [f"보낸 값 {byte_text(byte)}, 8N1, 비트 중앙에서 한 번 읽는 이상적 수신기"]
    for error in error_percents:
        reception = receive_8n1(byte, error / 100)
        last = reception.sample_positions[-1] - (len(reception.transmitted_bits) - 0.5)
        verdict = ("정상" if reception.correct else
                   "프레이밍 오류 (정지 비트 자리에서 0)" if reception.framing_error else "깨진 문자 (오류 표시 없이)")
        lines.append(f"송신 클록 {error:+g}%: 마지막 샘플이 {last:+.3f}비트 밀림 → 받은 값 {byte_text(reception.received_byte)}, {verdict}")
    bound = 0.5 / (FRAME_8N1_BITS - 0.5)
    return lines + [f"이 모델에서 10비트 프레임은 마지막 샘플이 반 비트 넘게 밀리면 틀린다: 송수신 클록 차이 약 ±{bound * 100:.2f}%",
                    "실제 허용 범위는 송신·수신 양쪽 오차, 과샘플링, 신호 모양에 따라 더 좁다. 깨진 문자는 코드가 아니라 클록·보율부터 확인한다 (본문 12, 22절)"]


# --- Raspberry Pi UART ---
@dataclass(frozen=True)
class Pl011Divisor:
    integer_part: int      # IBRD
    fraction_part: int     # FBRD (0~63)
    actual_baud: float

    def error_ratio(self, baud: float) -> float:
        return self.actual_baud / baud - 1


def pl011_divisor(uart_clock_hertz: float, baud: float) -> Pl011Divisor:
    """BAUDDIV = UARTCLK / (16 × baud), IBRD = 정수 부분, FBRD = round(소수 부분 × 64). 64가 되면 올림한다."""
    require_positive(uart_clock_hertz=uart_clock_hertz, baud=baud)
    divisor = uart_clock_hertz / (PL011_OVERSAMPLING * baud)
    integer_part = int(math.floor(divisor))
    fraction_part = int(math.floor((divisor - integer_part) * PL011_FRACTION_STEPS + 0.5))
    if fraction_part == PL011_FRACTION_STEPS:
        integer_part, fraction_part = integer_part + 1, 0
    if integer_part < 1:
        raise ValueError(f"UART 클록 {frequency_text(uart_clock_hertz)}로는 {number_text(baud)} baud를 만들 수 없다 (IBRD < 1)")
    actual = uart_clock_hertz / (PL011_OVERSAMPLING * (integer_part + fraction_part / PL011_FRACTION_STEPS))
    return Pl011Divisor(integer_part, fraction_part, actual)


def pl011_report(uart_clock_hertz: float, bauds: Sequence[float]) -> list[str]:
    lines = [f"PL011, UARTCLK {frequency_text(uart_clock_hertz)} (보드에서 vcgencmd measure_clock uart로 확인한다)"]
    for baud in bauds:
        divisor = pl011_divisor(uart_clock_hertz, baud)
        lines.append(f"{number_text(baud)} baud: IBRD {divisor.integer_part}, FBRD {divisor.fraction_part} → 실제 "
                     f"{divisor.actual_baud:.1f} baud ({divisor.error_ratio(baud) * 100:+.3f}%)")
    return lines + ["분수 분주 덕분에 오차가 작다. 그래도 UARTCLK가 바뀌면 같은 IBRD·FBRD의 보율도 바뀐다"]


def mini_uart_register(core_hertz: float, baud: float) -> int:
    """보율 = 코어 클록 / (8 × (레지스터 + 1)) → 레지스터 = round(코어 클록 / (8 × 보율)) - 1."""
    require_positive(core_hertz=core_hertz, baud=baud)
    register = round(core_hertz / (MINI_UART_DIVISOR_FACTOR * baud)) - 1
    if register < 0:
        raise ValueError(f"코어 클록 {frequency_text(core_hertz)}로는 {number_text(baud)} baud를 만들 수 없다")
    return register


def mini_uart_baud(core_hertz: float, register: int) -> float:
    require_positive(core_hertz=core_hertz)
    require_whole(0, register=register)
    return core_hertz / (MINI_UART_DIVISOR_FACTOR * (register + 1))


def mini_uart_report(core_hertz: float, baud: float, changed_core_hertz: float) -> list[str]:
    register = mini_uart_register(core_hertz, baud)
    planned = mini_uart_baud(core_hertz, register)
    changed = mini_uart_baud(changed_core_hertz, register)
    reception = receive_8n1(EXAMPLE_BYTE, changed / baud - 1) if abs(changed / baud - 1) < 0.5 else None
    lines = [f"mini UART: 코어 클록 {frequency_text(core_hertz)}에서 {number_text(baud)} baud → 레지스터 {register}, "
             f"실제 {planned:.0f} baud ({(planned / baud - 1) * 100:+.3f}%)",
             f"레지스터는 그대로 두고 코어 클록이 {frequency_text(changed_core_hertz)}로 바뀌면 → {changed:.0f} baud "
             f"({(changed / baud - 1) * 100:+.1f}%)"]
    if reception is not None:
        lines.append(f"  상대가 {number_text(baud)} baud로 읽으면 {byte_text(EXAMPLE_BYTE)} → {byte_text(reception.received_byte)}"
                     + (", 프레이밍 오류" if reception.framing_error else ""))
    return lines + ["CPU·코어 클록이 바뀌면 주변장치의 시간도 바뀔 수 있다. Raspberry Pi 공식 문서(UART 설정)에서 mini UART와 코어 클록의 관계, "
                    "PL011을 쓰는 방법을 확인한다. 코어 클록 값은 설명용 가정이다 (본문 07, 16, 18절)"]


# --- 그림 ---
def draw_pwm_period_and_duty(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 3e-3, 6000)
    for row, (duty, color) in enumerate(((0.25, "tab:blue"), (0.75, "tab:orange"))):
        wave = (np.mod(elapsed * 1000, 1.0) < duty).astype(float)
        axes.plot(elapsed * 1000, wave * 0.8 + (1 - row) * 1.2, color=color, linewidth=1.6)
        axes.text(3.05, (1 - row) * 1.2 + 0.4, f"duty {duty * 100:g} %\nHIGH {duty:g} ms\nLOW {1 - duty:g} ms", fontsize=9,
                  color=color, va="center")
    axes.annotate("", (2.0, 2.15), (1.0, 2.15), arrowprops={"arrowstyle": "<->"})
    axes.text(1.5, 2.2, "1 period = 1 ms (1 kHz)", ha="center", fontsize=9)
    axes.set_xlim(0, 3.6)
    axes.set_ylim(-0.2, 2.5)
    axes.set_yticks([])
    axes.set_xlabel("Time (ms)")
    axes.set_title("The timer makes the period; the compare value makes the HIGH time")
    axes.grid(alpha=0.3, axis="x")
    return pwm_report(ASSUMED_PWM_COUNTER_HERTZ, 1000, [25, 75])[:4]


def draw_pwm_frequency_versus_resolution(figure: Figure) -> list[str]:
    axes = figure.subplots()
    frequencies = np.logspace(1, 7, 400)
    bits = [pwm_resolution_bits(ASSUMED_PWM_COUNTER_HERTZ, frequency) for frequency in frequencies]
    axes.step(frequencies, bits, where="post", color="tab:blue", linewidth=2)
    facts = []
    for frequency in (1e3, 20e3, 1e6):
        resolution = pwm_resolution_bits(ASSUMED_PWM_COUNTER_HERTZ, frequency)
        axes.plot(frequency, resolution, "o", color="tab:red")
        axes.annotate(f"{frequency_text(frequency)}: {resolution} bits", (frequency, resolution), textcoords="offset points",
                      xytext=(6, 6), fontsize=9)
        facts.append(f"{frequency_text(frequency)}: 한 주기 {number_text(pwm_period_counts(ASSUMED_PWM_COUNTER_HERTZ, frequency))}"
                     f"카운트 → {resolution}비트 ({2 ** resolution}단계)")
    axes.set_xscale("log")
    axes.set_xlabel("PWM frequency (Hz, log)")
    axes.set_ylabel("Max duty resolution (bits)")
    axes.set_title("One counter at 80 MHz (assumed): faster PWM = fewer duty steps")
    axes.grid(alpha=0.3, which="both")
    return facts + ["카운터 하나 모델이다. ESP32 LEDC·Raspberry Pi PWM의 실제 조합은 각 문서의 클록·분주 규칙을 따른다 (본문 11절)"]


def frame_wave(frame: Sequence[int], bit_seconds: float, points_per_bit: int = 50) -> tuple[np.ndarray, np.ndarray]:
    elapsed = np.linspace(-1, len(frame) + 1, (len(frame) + 2) * points_per_bit) * bit_seconds
    index = np.floor(elapsed / bit_seconds).astype(int)
    level = np.where((index >= 0) & (index < len(frame)), np.array(frame)[np.clip(index, 0, len(frame) - 1)], 1)
    return elapsed, level.astype(float)


def draw_uart_frame(figure: Figure) -> list[str]:
    axes = figure.subplots()
    frame = frame_bits_8n1(EXAMPLE_BYTE)
    bit_seconds = 1 / LECTURE_BAUD
    elapsed, level = frame_wave(frame, bit_seconds)
    axes.plot(elapsed / MICRO, level, color="tab:blue", linewidth=2, drawstyle="steps-post")
    names = ["start"] + [f"D{index}" for index in range(8)] + ["stop"]
    for index, (name, bit) in enumerate(zip(names, frame)):
        axes.text((index + 0.5) * bit_seconds / MICRO, 1.25, f"{name}\n{bit}", ha="center", fontsize=8)
        axes.axvline(index * bit_seconds / MICRO, color="gray", linewidth=0.5)
    axes.annotate("", (bit_seconds / MICRO, -0.25), (0, -0.25), arrowprops={"arrowstyle": "<->"})
    axes.text(bit_seconds / 2 / MICRO, -0.45, "8.68 µs", ha="center", fontsize=8)
    axes.annotate("", (FRAME_8N1_BITS * bit_seconds / MICRO, -0.7), (0, -0.7), arrowprops={"arrowstyle": "<->"})
    axes.text(FRAME_8N1_BITS * bit_seconds / 2 / MICRO, -0.9, "1 frame = 10 bits = 86.8 µs", ha="center", fontsize=9)
    axes.set_ylim(-1.1, 1.7)
    axes.set_yticks([0, 1], ["LOW", "HIGH (idle)"])
    axes.set_xlabel("Time (µs)")
    axes.set_title("UART 115200 baud, 8N1, byte 0x41 'A' (data bits go out LSB first)")
    return uart_report(LECTURE_BAUD, 8, 0, 1, [1])[:2] + ["0x41 = 0100 0001 → 선에는 D0부터: 1 0 0 0 0 0 1 0"]


def draw_uart_clock_error(figure: Figure) -> list[str]:
    errors = (0.0, 3.0, 6.0, -6.0)
    axes_list = figure.subplots(len(errors), 1, sharex=True)
    facts = []
    for axes, error in zip(axes_list, errors):
        reception = receive_8n1(EXAMPLE_BYTE, error / 100)
        tx_bit = 1 / (1 + error / 100)                    # 수신기 비트 시간 단위로 본 송신 비트 길이
        elapsed, level = frame_wave(reception.transmitted_bits, tx_bit)
        axes.plot(elapsed, level, color="tab:blue", linewidth=1.6, drawstyle="steps-post")
        sample_times = [(index + 0.5) for index in range(FRAME_8N1_BITS)]
        colors = ["tab:green" if read == sent else "tab:red"
                  for read, sent in zip(reception.sampled_bits, reception.transmitted_bits)]
        axes.scatter(sample_times, reception.sampled_bits, color=colors, zorder=3, s=30)
        axes.vlines(sample_times, -0.1, 1.1, color="gray", linewidth=0.5, linestyle=":")
        verdict = "OK" if reception.correct else ("framing error" if reception.framing_error else "wrong byte, no error flag")
        axes.text(10.6, 0.5, f"TX {error:+g} %\nread {byte_text(reception.received_byte)}\n{verdict}", fontsize=8, va="center")
        axes.set_yticks([])
        axes.set_xlim(-0.5, 13)
        facts.append(receive_report(EXAMPLE_BYTE, [error])[1])
    axes_list[-1].set_xlabel("Time in receiver bit periods (dots: receiver samples at the middle of its own bits)")
    axes_list[0].set_title("Sender clock off by a few percent: the samples slide toward the bit edges", fontsize=10)
    return facts + [receive_report(EXAMPLE_BYTE, [])[1]]


def draw_pi_uart_clocks(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2)
    bauds = (9600, 19200, 57600, 115200, 230400, 460800, 921600)
    errors = [pl011_divisor(ASSUMED_PL011_CLOCK_HERTZ, baud).error_ratio(baud) * 100 for baud in bauds]
    left.bar([str(baud) for baud in bauds], errors, color="tab:blue")
    left.axhline(0, color="black", linewidth=0.8)
    left.set_ylabel("Baud error (%)")
    left.set_xlabel("Requested baud")
    left.set_title("PL011, UARTCLK 48 MHz (assumed): integer + 1/64 divisor", fontsize=10)
    left.tick_params(axis="x", rotation=45)
    left.grid(alpha=0.3, axis="y")
    register = mini_uart_register(ASSUMED_CORE_HERTZ, LECTURE_BAUD)
    cores = np.linspace(150e6, 500e6, 300)
    right.plot(cores / MEGA, [mini_uart_baud(core, register) / LECTURE_BAUD * 100 - 100 for core in cores], color="tab:red",
               linewidth=2, label=f"mini UART, register fixed at {register}")
    bound = 0.5 / (FRAME_8N1_BITS - 0.5) * 100
    right.axhspan(-bound, bound, color="tab:green", alpha=0.15, label=f"ideal-model limit ±{bound:.2f} %")
    for core in (ASSUMED_CORE_HERTZ, ASSUMED_CHANGED_CORE_HERTZ):
        error = mini_uart_baud(core, register) / LECTURE_BAUD * 100 - 100
        right.plot(core / MEGA, error, "o", color="black")
        right.annotate(f"{core / MEGA:g} MHz: {error:+.1f} %", (core / MEGA, error), textcoords="offset points", xytext=(6, -12),
                       fontsize=8)
    right.set_xlabel("Core (VPU) clock (MHz)")
    right.set_ylabel("Baud error vs 115200 (%)")
    right.set_title("mini UART baud follows the core clock", fontsize=10)
    right.legend(fontsize=8, loc="upper left")
    right.grid(alpha=0.3)
    return [*pl011_report(ASSUMED_PL011_CLOCK_HERTZ, [9600, 115200, 921600])[1:],
            *mini_uart_report(ASSUMED_CORE_HERTZ, LECTURE_BAUD, ASSUMED_CHANGED_CORE_HERTZ)[:3],
            "클록 값(48MHz, 250·400MHz)은 설명용 가정이다. 내 보드의 값은 pi_clock_probe.py --vcgencmd로 읽는다"]


FIGURES: dict[str, FigureEntry] = {
    "pwm-period-and-duty": FigureEntry("11", "1kHz PWM에서 듀티 25%와 75%는 몇 ms인가?", draw_pwm_period_and_duty, (11, 3.8),
                                       "ideal PWM"),
    "pwm-frequency-vs-resolution": FigureEntry("11", "PWM 주파수를 올리면 듀티 분해능은 어떻게 되는가?",
                                               draw_pwm_frequency_versus_resolution, (11, 4), "one-counter model, assumed 80 MHz"),
    "uart-8n1-frame": FigureEntry("12", "115200 8N1 한 프레임은 얼마나 걸리는가?", draw_uart_frame, (12, 4), "ideal UART waveform"),
    "uart-clock-error": FigureEntry("12, 22", "송신 클록이 몇 % 틀리면 문자가 깨지는가?", draw_uart_clock_error, (12, 6.5),
                                    "ideal mid-bit sampling receiver"),
    "pi-uart-clocks": FigureEntry("07, 12, 16, 18", "Raspberry Pi UART의 보율은 어느 클록에 달려 있는가?", draw_pi_uart_clocks,
                                  (13, 4.5), "assumed clock values, PL011 and BCM2835 mini UART formulas"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    pwm_hertz = values["pwm-kilohertz"] * KILO
    duty = values["duty-percent"] / 100
    error = values["error-percent"] / 100
    byte = whole_from_float("byte", values["byte"])
    bits = pwm_resolution_bits(ASSUMED_PWM_COUNTER_HERTZ, pwm_hertz)
    actual_duty = quantized_duty(duty, bits)
    period = period_seconds(pwm_hertz)
    pwm_axes, uart_axes = plot_axes
    elapsed = np.linspace(0, 2 * period, 4000)
    pwm_axes.plot(elapsed / period, (np.mod(elapsed / period, 1.0) < actual_duty).astype(float), color="tab:orange", linewidth=1.6)
    pwm_axes.set_xlim(0, 2)
    pwm_axes.set_ylim(-0.2, 1.3)
    pwm_axes.set_xlabel(f"Time (PWM periods, 1 period = {time_text(period)})")
    pwm_axes.set_ylabel("PWM")
    pwm_axes.grid(alpha=0.3)
    reception = receive_8n1(byte, error)
    elapsed_bits, level = frame_wave(reception.transmitted_bits, 1 / (1 + error))
    uart_axes.plot(elapsed_bits, level, color="tab:blue", linewidth=1.6, drawstyle="steps-post")
    sample_times = [index + 0.5 for index in range(FRAME_8N1_BITS)]
    colors = ["tab:green" if read == sent else "tab:red" for read, sent in zip(reception.sampled_bits, reception.transmitted_bits)]
    uart_axes.scatter(sample_times, reception.sampled_bits, color=colors, zorder=3, s=30)
    uart_axes.set_xlim(-0.5, 11)
    uart_axes.set_ylim(-0.2, 1.3)
    uart_axes.set_xlabel("Time (receiver bit periods)")
    uart_axes.set_ylabel("UART line")
    uart_axes.grid(alpha=0.3)
    verdict = "OK" if reception.correct else ("FRAMING ERROR" if reception.framing_error else "WRONG BYTE")
    return ["PWM (80 MHz counter)", f"  freq     {frequency_text(pwm_hertz)}", f"  period   {time_text(period)}",
            f"  bits     {bits} ({2 ** bits} steps)", f"  duty     {actual_duty * 100:.4g} %",
            f"  HIGH     {time_text(period * actual_duty)}", "",
            "UART 8N1", f"  sent     {byte_text(byte)}", f"  TX err   {error * 100:+.1f} %",
            f"  drift    {reception.sample_positions[-1] - 9.5:+.3f} bit", f"  read     {byte_text(reception.received_byte)}",
            f"  result   {verdict}"]


EXPLORE_TITLE = "Peripheral timing explorer: PWM frequency vs resolution, UART clock error (ideal models)"


# --- animate: UART 한 프레임 ---
def build_uart_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    byte = whole_from_float("byte", values["byte"])
    error = values["error-percent"] / 100
    reception = receive_8n1(byte, error)
    tx_bit = 1 / (1 + error)
    elapsed, level = frame_wave(reception.transmitted_bits, tx_bit)
    axes = figure.add_axes((0.08, 0.35, 0.86, 0.5))
    axes.plot(elapsed, level, color="tab:blue", alpha=0.15, drawstyle="steps-post")
    line = axes.plot([], [], color="tab:blue", linewidth=2, drawstyle="steps-post")[0]
    cursor = axes.axvline(0, color="black", linewidth=1)
    dots = axes.scatter([], [], s=40, zorder=3)
    for index in range(FRAME_8N1_BITS):
        axes.axvline(index * tx_bit, color="tab:blue", linewidth=0.4, alpha=0.4)
        axes.axvline(index, color="tab:green", linewidth=0.4, linestyle=":", alpha=0.6)
    axes.set_xlim(-1, 11)
    axes.set_ylim(-0.3, 1.5)
    axes.set_yticks([0, 1], ["LOW", "HIGH"])
    axes.set_xlabel("Time (receiver bit periods; blue lines: sender bit edges, green dotted: receiver bit edges)")
    received_text = figure.text(0.08, 0.2, "", family="monospace", fontsize=11)
    total_frames = (FRAME_8N1_BITS + 1) * ANIMATION_FRAMES_PER_BIT + ANIMATION_HOLD_FRAMES

    def update(frame: int) -> list[str]:
        now = min(frame / ANIMATION_FRAMES_PER_BIT, FRAME_8N1_BITS + 0.5) - 0.5
        shown = elapsed <= now
        line.set_data(elapsed[shown], level[shown])
        cursor.set_xdata([now, now])
        taken = [index for index in range(FRAME_8N1_BITS) if index + 0.5 <= now + 1e-9]
        offsets = np.array([[index + 0.5, reception.sampled_bits[index]] for index in taken]).reshape(-1, 2)
        dots.set_offsets(offsets)
        dots.set_color(["tab:green" if reception.sampled_bits[index] == reception.transmitted_bits[index] else "tab:red"
                        for index in taken])
        read = "".join(str(reception.sampled_bits[index]) for index in taken)
        sent = "".join(str(bit) for bit in reception.transmitted_bits)
        received_text.set_text(f"sent bits (start, D0..D7, stop): {sent}\nread so far:                     {read}")
        done = len(taken) == FRAME_8N1_BITS
        result = ("OK" if reception.correct else "FRAMING ERROR" if reception.framing_error else "WRONG BYTE") if done else "..."
        return [f"sent {byte_text(byte)}, sender clock {error * 100:+.1f} %, receiver samples the middle of its own bit times",
                f"received {byte_text(reception.received_byte) if done else '...'}   {result}"]

    return update, total_frames


ANIMATION_TITLE = "UART 8N1 in slow motion: sender and receiver each keep their own bit time"


def byte_argument(text: str) -> int:
    """'0x41'이나 '65'를 정수로. 형식이 틀리면 argparse가 사용법과 함께 거절한다 (종료 코드 2)."""
    return int(text, 0)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PWM·UART 타이밍과 Raspberry Pi UART 클록: 계산, 그림, 슬라이더 창, 느린 애니메이션")
    commands = parser.add_subparsers(dest="command_name", required=True)
    pwm = commands.add_parser("pwm", help="PWM 주기·듀티·분해능 (본문 11절)")
    pwm.add_argument("--source-hertz", type=float, default=ASSUMED_PWM_COUNTER_HERTZ)
    pwm.add_argument("--pwm-hertz", type=float, required=True)
    pwm.add_argument("--duty-percent", type=float, nargs="*", default=[25.0, 75.0])
    uart = commands.add_parser("uart", help="비트·프레임 시간 (본문 12절)")
    uart.add_argument("--baud", type=float, required=True)
    uart.add_argument("--data-bits", type=int, default=8)
    uart.add_argument("--parity-bits", type=int, default=0)
    uart.add_argument("--stop-bits", type=int, default=1)
    uart.add_argument("--bytes", type=int, nargs="*", default=[1])
    receive = commands.add_parser("receive", help="송신 클록 오차에 따른 수신 결과")
    receive.add_argument("--byte", type=byte_argument, default=EXAMPLE_BYTE, help="0x41, 65 처럼 쓴다")
    receive.add_argument("--error-percent", type=float, nargs="+", required=True)
    pl011 = commands.add_parser("pl011", help="Raspberry Pi PL011 분주와 보율 오차")
    pl011.add_argument("--uart-clock-hertz", type=float, default=ASSUMED_PL011_CLOCK_HERTZ)
    pl011.add_argument("--baud", type=float, nargs="+", required=True)
    mini = commands.add_parser("mini-uart", help="Raspberry Pi mini UART와 코어 클록")
    mini.add_argument("--core-hertz", type=float, default=ASSUMED_CORE_HERTZ)
    mini.add_argument("--baud", type=float, default=LECTURE_BAUD)
    mini.add_argument("--changed-core-hertz", type=float, default=ASSUMED_CHANGED_CORE_HERTZ)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "UART 한 프레임을 느리게 보낸다 (--save면 GIF로 저장)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "pwm":
            print("\n".join(pwm_report(options.source_hertz, options.pwm_hertz, options.duty_percent)))
        elif options.command_name == "uart":
            print("\n".join(uart_report(options.baud, options.data_bits, options.parity_bits, options.stop_bits, options.bytes)))
        elif options.command_name == "receive":
            print("\n".join(receive_report(options.byte, options.error_percent)))
        elif options.command_name == "pl011":
            print("\n".join(pl011_report(options.uart_clock_hertz, options.baud)))
        elif options.command_name == "mini-uart":
            print("\n".join(mini_uart_report(options.core_hertz, options.baud, options.changed_core_hertz)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_uart_scene))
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
