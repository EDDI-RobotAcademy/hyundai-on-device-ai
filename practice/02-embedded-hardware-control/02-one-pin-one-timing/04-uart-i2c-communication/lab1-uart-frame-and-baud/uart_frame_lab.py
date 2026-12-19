"""Lab 1: UART 한 문자는 선 위에서 어떻게 보이는가 — 병렬·직렬, 8N1 프레임, LSB 먼저, Baud Rate, 수신기의 샘플링과
Baud 불일치 (본문 02, 04~06, 09, 25, 27절).

명령:
  frame [--text A] [--format 8N1]
        문자 → 바이트 값 → 이진수 → 선 위의 비트 순서(시작 비트, LSB부터 데이터, 패리티, 정지 비트)
  baud [--baud B [B ...]] [--format 8N1] [--message TEXT]
        1비트 시간, 한 프레임 시간, 이상적 최대 바이트/초 (본문 06절 표), 메시지 하나를 보내는 시간
  mismatch [--text Hello] [--transmit-baud 9600] [--receive-baud R [R ...]]
        송신과 수신의 Baud가 다르면 수신기가 무엇을 읽는가 (본문 09절 "글자가 깨짐")
  tolerance [--format 8N1]
        Baud가 몇 % 어긋날 때까지 256가지 바이트를 모두 바르게 받는가 (이 Lab의 수신기 모델)
  explore [...] [--snapshot 파일.png]    문자·Baud 오차·정지 비트·패리티를 바꾸며 수신기의 샘플 위치를 본다
  animate [--character-code C] [--mismatch-percent P] [--save 파일.gif]
        문자 하나가 비트 단위로 나가고, 수신기가 비트 가운데를 찍어 바이트를 다시 만드는 모습
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. 시리얼 포트·GPIO에 접근하지 않는다. 수신기 모델(1/16비트 간격으로 시작 에지를 찾고 각 비트의 가운데를
한 번 읽는다)은 설명용 단순화다. 실제 UART의 샘플링 방식·허용 오차는 칩 문서로 확인한다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (FRAME_MILLISECONDS, ControlSpecification, ExplorerUnavailable, SceneUpdate,  # noqa: E402
                            add_animate_command, run_animate_command)
from clock_model import require_positive, time_text  # noqa: E402
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MICRO = 1e-6
MILLI = 1e-3
LECTURE_BAUDS = (9600, 115200)                  # 본문 06절 표
LECTURE_MESSAGE = "TEMP:24.5\n"                  # 본문 21절 예시 ③이 보내는 가상 메시지 (코드는 저장하지 않음)
DEFAULT_TEXT = "Hello"
SEARCH_STEPS_PER_BIT = 16                       # 수신기가 시작 에지를 찾는 간격: 1/16비트 (모델 가정)
LEAD_IDLE_BITS = 1.5                            # 첫 시작 비트 앞의 대기(HIGH) 구간
TOLERANCE_STEP_PERCENT = 0.1
TOLERANCE_LIMIT_PERCENT = 12.0
DEFAULT_RECEIVE_BAUDS = (9600, 9888, 10080, 10560, 4800, 115200)   # 0%, +3%, +5%, +10%, 절반, 12배
ANIMATION_FRAMES = 120

EXPLORE_CONTROLS = (
    ControlSpecification("character-code", "Character code (ASCII)", 32.0, 126.0, float(ord("A")), 1.0),
    ControlSpecification("mismatch-percent", "Receiver baud error (%)", -12.0, 12.0, 0.0, 0.5),
    ControlSpecification("stop-bits", "Stop bits", 1.0, 2.0, 1.0, 1.0),
    ControlSpecification("parity", "Parity 0=N 1=E 2=O", 0.0, 2.0, 0.0, 1.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("character-code", "Character code (ASCII)", 32.0, 126.0, float(ord("A")), 1.0),
    ControlSpecification("mismatch-percent", "Receiver baud error (%)", -12.0, 12.0, 0.0, 0.5),
)


# --- 본문 04절: 프레임 형식 ---
class Parity(Enum):
    NONE = "N"
    EVEN = "E"
    ODD = "O"


@dataclass(frozen=True)
class FrameFormat:
    """한 프레임: 시작 비트 1개 + 데이터 비트 + (패리티 1개) + 정지 비트. 8N1 = 데이터 8, 패리티 없음, 정지 1."""
    data_bits: int = 8
    parity: Parity = Parity.NONE
    stop_bits: int = 1

    def __post_init__(self) -> None:
        if isinstance(self.data_bits, bool) or self.data_bits not in (5, 6, 7, 8):
            raise ValueError(f"데이터 비트는 5~8: {self.data_bits!r}")
        if isinstance(self.stop_bits, bool) or self.stop_bits not in (1, 2):
            raise ValueError(f"정지 비트는 1 또는 2: {self.stop_bits!r}")

    def bits_per_frame(self) -> int:
        return 1 + self.data_bits + (0 if self.parity is Parity.NONE else 1) + self.stop_bits

    def label(self) -> str:
        return f"{self.data_bits}{self.parity.value}{self.stop_bits}"

    def bit_names(self) -> list[str]:
        names = ["Start", *(f"D{index}" for index in range(self.data_bits))]
        if self.parity is not Parity.NONE:
            names.append("Par")
        return names + ["Stop"] * self.stop_bits


EIGHT_N_ONE = FrameFormat()


def parse_format(text: str) -> FrameFormat:
    """'8N1', '7E1', '8N2' 같은 표기를 읽는다."""
    if len(text) != 3 or not text[0].isdigit() or not text[2].isdigit() or text[1].upper() not in "NEO":
        raise ValueError(f"프레임 형식은 '8N1'처럼 데이터 비트·패리티(N/E/O)·정지 비트: {text!r}")
    return FrameFormat(int(text[0]), Parity(text[1].upper()), int(text[2]))


def require_byte(value: int, frame_format: FrameFormat) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < 2 ** frame_format.data_bits:
        raise ValueError(f"{frame_format.data_bits}비트 데이터는 0~{2 ** frame_format.data_bits - 1}: {value!r}")


def parity_bit(value: int, parity: Parity) -> int:
    """짝수(E): 1의 개수를 짝수로 만드는 비트, 홀수(O): 홀수로 만드는 비트."""
    ones = bin(value).count("1") % 2
    if parity is Parity.EVEN:
        return ones
    if parity is Parity.ODD:
        return 1 - ones
    raise ValueError("패리티 없음(N)에는 패리티 비트가 없다")


def frame_bits(value: int, frame_format: FrameFormat = EIGHT_N_ONE) -> list[int]:
    """선 위에 나가는 순서: 시작 0, 데이터 LSB(D0)부터, (패리티), 정지 1 (본문 04, 05절)."""
    require_byte(value, frame_format)
    bits = [0] + [(value >> index) & 1 for index in range(frame_format.data_bits)]
    if frame_format.parity is not Parity.NONE:
        bits.append(parity_bit(value, frame_format.parity))
    return bits + [1] * frame_format.stop_bits


def character_lines(text: str, frame_format: FrameFormat) -> list[str]:
    lines = []
    for character in text:
        value = ord(character)
        if value >= 2 ** frame_format.data_bits:
            raise ValueError(f"{character!r}(코드 {value})는 {frame_format.data_bits}비트에 들어가지 않는다")
        bits = frame_bits(value, frame_format)
        data = bits[1:1 + frame_format.data_bits]
        tail = bits[1 + frame_format.data_bits:]
        lines.append(f"  {character!r}: 0x{value:02X} = {value:0{frame_format.data_bits}b} (MSB→LSB) → 선 위: "
                     f"시작 {bits[0]} | 데이터(LSB부터) {' '.join(map(str, data))} | "
                     f"{'패리티 ' + str(tail[0]) + ' | ' if frame_format.parity is not Parity.NONE else ''}"
                     f"정지 {' '.join(map(str, tail[-frame_format.stop_bits:]))}")
    return lines


def frame_report(text: str, frame_format: FrameFormat) -> list[str]:
    if not text:
        raise ValueError("--text가 비어 있다")
    return [f"{frame_format.label()}: 한 프레임 {frame_format.bits_per_frame()}비트. 대기 중인 선은 HIGH(1)",
            *character_lines(text, frame_format),
            "선에는 글자가 아니라 시간에 따른 HIGH·LOW가 흐른다. 'A'는 사람이 읽는 문자, 0x41은 바이트 값이다 (본문 05절)"]


# --- 본문 06절: Baud Rate ---
def bit_time(baud: float) -> float:
    require_positive(baud=baud)
    return 1 / baud


def frame_time(baud: float, frame_format: FrameFormat = EIGHT_N_ONE) -> float:
    return frame_format.bits_per_frame() * bit_time(baud)


def bytes_per_second(baud: float, frame_format: FrameFormat = EIGHT_N_ONE) -> float:
    """쉬지 않고 프레임을 붙여 보낼 때의 이상적 최대값. 메시지 사이 대기·처리 시간은 뺀 값 (본문 06절)."""
    require_positive(baud=baud)
    return baud / frame_format.bits_per_frame()


def baud_report(bauds: Sequence[float], frame_format: FrameFormat, message: str) -> list[str]:
    payload = message.encode("ascii")
    lines = [f"{frame_format.label()} (한 바이트 {frame_format.bits_per_frame()}비트), 메시지 {message!r} = {len(payload)}바이트"]
    for baud in bauds:
        lines.append(f"  {baud:>9,g} baud: 1비트 {time_text(bit_time(baud))}, 한 바이트 {time_text(frame_time(baud, frame_format))}, "
                     f"최대 약 {bytes_per_second(baud, frame_format):,.0f} Byte/s, 메시지 하나 {time_text(len(payload) * frame_time(baud, frame_format))}")
    return lines + ["초당 9600비트는 초당 9600바이트가 아니다. 시작·정지 비트도 시간을 쓴다 (본문 06절)"]


# --- 선 위의 신호와 수신기 ---
@dataclass(frozen=True)
class LineSignal:
    """송신기가 만든 선의 레벨. 시작 시각 전과 마지막 비트 뒤는 대기 상태 HIGH(1)다."""
    bit_levels: np.ndarray
    bit_period: float
    start_time: float

    def end_time(self) -> float:
        return self.start_time + len(self.bit_levels) * self.bit_period

    def level_at(self, moments: np.ndarray | float) -> np.ndarray:
        position = np.floor((np.asarray(moments, dtype=float) - self.start_time) / self.bit_period + 1e-9).astype(int)
        inside = (position >= 0) & (position < len(self.bit_levels))
        return np.where(inside, self.bit_levels[np.clip(position, 0, len(self.bit_levels) - 1)], 1)

    def step_points(self, trailing_bits: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
        """그리기용 (시각, 레벨): 대기 HIGH → 비트들 → 대기 HIGH."""
        times = np.concatenate([[0.0], self.start_time + self.bit_period * np.arange(len(self.bit_levels)),
                                [self.end_time(), self.end_time() + trailing_bits * self.bit_period]])
        levels = np.concatenate([[1], self.bit_levels, [1, 1]])
        return times, levels


def transmit(payload: bytes, baud: float, frame_format: FrameFormat = EIGHT_N_ONE,
             lead_idle_bits: float = LEAD_IDLE_BITS) -> LineSignal:
    """프레임을 쉬지 않고 이어 붙여 보낸다 (가장 빡빡한 경우)."""
    if not payload:
        raise ValueError("보낼 바이트가 없다")
    bits = [bit for value in payload for bit in frame_bits(value, frame_format)]
    return LineSignal(np.array(bits, dtype=int), bit_time(baud), lead_idle_bits * bit_time(baud))


@dataclass(frozen=True)
class ReceivedFrame:
    value: int
    start_edge_time: float
    sample_times: np.ndarray        # 시작 비트 가운데부터 마지막 정지 비트 가운데까지 수신기가 읽은 시각
    sampled_bits: np.ndarray
    framing_error: bool             # 정지 비트 자리에서 1이 아닌 값을 읽었다
    parity_error: bool


def receive(signal: LineSignal, receive_baud: float, frame_format: FrameFormat = EIGHT_N_ONE) -> list[ReceivedFrame]:
    """수신기 모델: 1/16비트 간격(자기 Baud 기준)으로 HIGH→LOW를 찾는다. 찾으면 그 시각부터 자기 비트 시간으로
    시작 비트의 가운데(0.5비트)를 다시 읽어 LOW인지 확인하고, 이어서 각 비트의 가운데를 한 번씩 읽는다.
    정지 비트를 읽은 뒤 다시 HIGH→LOW를 찾는다. 수신기는 송신기의 Baud를 모른다."""
    receive_bit = bit_time(receive_baud)
    step = receive_bit / SEARCH_STEPS_PER_BIT
    total_bits = frame_format.bits_per_frame()
    limit = signal.end_time() + total_bits * receive_bit
    frames: list[ReceivedFrame] = []
    moment = 0.0
    while moment < limit:
        grid = moment + step * np.arange(0, int((limit - moment) / step) + 2)
        levels = signal.level_at(grid)
        falls = np.flatnonzero((levels[:-1] == 1) & (levels[1:] == 0))
        if len(falls) == 0:
            break
        edge = float(grid[falls[0] + 1])
        sample_times = edge + receive_bit * (np.arange(total_bits) + 0.5)
        sampled = signal.level_at(sample_times)
        if sampled[0] != 0:                          # 잡음처럼 짧은 LOW: 시작 비트가 아니다
            moment = float(sample_times[0])
            continue
        data = sampled[1:1 + frame_format.data_bits]
        value = int(sum(int(bit) << index for index, bit in enumerate(data)))
        parity_error = (frame_format.parity is not Parity.NONE
                        and int(sampled[1 + frame_format.data_bits]) != parity_bit(value, frame_format.parity))
        framing_error = bool(np.any(sampled[-frame_format.stop_bits:] != 1))
        frames.append(ReceivedFrame(value, edge, sample_times, sampled, framing_error, parity_error))
        moment = float(sample_times[-1])
    return frames


def received_text(frames: Sequence[ReceivedFrame]) -> str:
    """받은 바이트를 사람이 볼 수 있게: 인쇄 가능한 ASCII는 그대로, 나머지는 \\xNN."""
    return "".join(chr(frame.value) if 32 <= frame.value < 127 else f"\\x{frame.value:02x}" for frame in frames)


def mismatch_lines(text: str, transmit_baud: float, receive_bauds: Sequence[float],
                   frame_format: FrameFormat = EIGHT_N_ONE) -> list[str]:
    payload = text.encode("ascii")
    signal = transmit(payload, transmit_baud, frame_format)
    lines = [f"송신: {text!r} = {payload.hex(' ').upper()} at {transmit_baud:g} baud {frame_format.label()} (프레임을 쉬지 않고 이어 보냄)"]
    for receive_baud in receive_bauds:
        frames = receive(signal, receive_baud, frame_format)
        errors = sum(frame.framing_error for frame in frames)
        parity_errors = sum(frame.parity_error for frame in frames)
        verdict = "같음" if bytes(frame.value for frame in frames) == payload and errors == 0 else "다름"
        lines.append(f"  수신 {receive_baud:>7g} baud ({(receive_baud / transmit_baud - 1) * 100:+6.1f}%): "
                     f"{len(frames)}바이트 '{received_text(frames)}', 정지 비트 오류 {errors}"
                     f"{f', 패리티 오류 {parity_errors}' if frame_format.parity is not Parity.NONE else ''} → {verdict}")
    return lines + ["비동기는 '속도를 맞추지 않아도 된다'가 아니다. 클록선 없이 같은 속도를 약속한다는 뜻이다 (본문 04, 27절)"]


def correct_fraction(mismatch_percent: float, frame_format: FrameFormat = EIGHT_N_ONE, transmit_baud: float = 9600.0) -> float:
    """0~255 모든 값을 이어 보냈을 때 값과 정지 비트를 모두 바르게 받은 비율 (수신기 모델 기준)."""
    payload = bytes(range(2 ** frame_format.data_bits))
    frames = receive(transmit(payload, transmit_baud, frame_format), transmit_baud * (1 + mismatch_percent / 100), frame_format)
    good = sum(1 for frame, value in zip(frames, payload) if frame.value == value and not frame.framing_error
               and not frame.parity_error)
    return good / max(len(payload), len(frames))      # 없는 바이트가 생겨도(프레임 수가 늘어도) 100%가 아니다


def tolerance_limits(frame_format: FrameFormat = EIGHT_N_ONE) -> tuple[float, float]:
    """0%에서 시작해 양쪽으로 0.1%씩 넓혀, 모든 값을 바르게 받는 마지막 오차 (음수 쪽, 양수 쪽)."""
    limits = []
    for direction in (-1, 1):
        last_good = 0.0
        steps = int(round(TOLERANCE_LIMIT_PERCENT / TOLERANCE_STEP_PERCENT))
        for index in range(1, steps + 1):
            percent = round(direction * index * TOLERANCE_STEP_PERCENT, 6)
            if correct_fraction(percent, frame_format) < 1.0:
                break
            last_good = percent
        limits.append(last_good)
    return limits[0], limits[1]


def tolerance_report(frame_format: FrameFormat) -> list[str]:
    slower, faster = tolerance_limits(frame_format)
    last_center = frame_format.bits_per_frame() - 0.5
    return [f"{frame_format.label()}: 0x00~0x{2 ** frame_format.data_bits - 1:02X}를 이어 보내고, 수신 Baud를 0.1%씩 바꿔 본다 (이 Lab의 수신기 모델)",
            f"  모두 바르게 받는 범위: {slower:+.1f}% ~ {faster:+.1f}%",
            f"  이유: 마지막 정지 비트의 가운데({last_center:g}비트 뒤)까지 샘플 위치가 비트 가운데에서 계속 밀린다. "
            f"반 비트(0.5)를 넘기 전에 끝나야 한다 → 대략 ±0.5 ÷ {last_center:g} ≈ {0.5 / last_center * 100:.1f}%. "
            "수신기가 시작 에지를 최대 1/16비트 늦게 알아채므로 수신기가 느린 쪽(음수)이 더 좁다",
            "실제 허용 오차는 양쪽 오차의 합, 칩의 샘플링 방식, 신호 품질에 따라 다르다. 칩 문서로 확인한다"]


# --- 그림 ---
def draw_line_signal(axes: Axes, signal: LineSignal, scale: float, color: str = "tab:blue", offset: float = 0.0,
                     label: str | None = None) -> None:
    times, levels = signal.step_points()
    axes.step(times / scale, levels + offset, where="post", color=color, linewidth=1.8, label=label)


def draw_serial_vs_parallel(figure: Figure) -> list[str]:
    parallel_axes, serial_axes = figure.subplots(1, 2, width_ratios=[1, 2.2])
    value = ord("A")
    for index in range(8):
        bit = (value >> index) & 1
        parallel_axes.step([0, 1, 2, 3], [index * 1.5, index * 1.5 + bit, index * 1.5, index * 1.5], where="post", color="tab:green")
        parallel_axes.text(-0.15, index * 1.5 + 0.3, f"D{index} = {bit}", ha="right", fontsize=8)
    parallel_axes.set_xlim(-1.4, 3)
    parallel_axes.set_yticks([])
    parallel_axes.set_xticks([1, 2], ["", ""])
    parallel_axes.set_xlabel("one time slot")
    parallel_axes.set_title("Parallel: 8 data wires, one slot", fontsize=10)
    signal = transmit(b"A", 9600)
    draw_line_signal(serial_axes, signal, MILLI)
    for index, name in enumerate(EIGHT_N_ONE.bit_names()):
        center = signal.start_time + (index + 0.5) * signal.bit_period
        serial_axes.text(center / MILLI, 1.15, f"{name}\n{signal.bit_levels[index]}", ha="center", fontsize=8)
    serial_axes.set_ylim(-0.2, 1.6)
    serial_axes.set_yticks([0, 1])
    serial_axes.set_xlabel("Time (ms) at 9600 baud")
    serial_axes.set_title("Serial (UART): one TX wire, bits one after another", fontsize=10)
    serial_axes.grid(alpha=0.3)
    return [f"'A' 병렬: 데이터선 8개에 한 번. 직렬: 선 1개에 {EIGHT_N_ONE.bits_per_frame()}비트를 차례로 "
            f"({time_text(frame_time(9600))} at 9600 baud)", "직렬은 선이 적은 대신 시작·끝 표시와 읽는 시각의 약속이 필요하다"]


def draw_uart_frame_letter_a(figure: Figure) -> list[str]:
    axes = figure.subplots()
    signal = transmit(b"A", 9600)
    draw_line_signal(axes, signal, MICRO)
    names = EIGHT_N_ONE.bit_names()
    colors = {"Start": "tab:red", "Stop": "tab:green"}
    for index, name in enumerate(names):
        left = signal.start_time + index * signal.bit_period
        axes.axvspan(left / MICRO, (left + signal.bit_period) / MICRO, color=colors.get(name, "tab:blue"), alpha=0.08)
        axes.text((left + signal.bit_period / 2) / MICRO, 1.25, name, ha="center", fontsize=9)
        axes.text((left + signal.bit_period / 2) / MICRO, -0.35, str(signal.bit_levels[index]), ha="center", fontsize=11,
                  fontweight="bold")
    axes.text(signal.start_time / 2 / MICRO, 1.25, "Idle", ha="center", fontsize=9)
    axes.annotate("data goes out LSB (D0) first:\n0x41 = 0100 0001 → 1 0 0 0 0 0 1 0", (signal.start_time / MICRO + 300, 0.5),
                  fontsize=9, ha="left")
    axes.set_ylim(-0.6, 1.5)
    axes.set_yticks([0, 1], ["LOW 0", "HIGH 1"])
    axes.set_xlabel("Time (us) at 9600 baud, one bit = 104.17 us")
    axes.set_title("UART 8N1 frame of 'A' (0x41): Start 0, D0..D7, Stop 1", fontsize=11)
    axes.grid(alpha=0.3, axis="x")
    return frame_report("A", EIGHT_N_ONE)[:2]


def draw_baud_rate_comparison(figure: Figure) -> list[str]:
    rows = figure.subplots(2, 1, sharex=True)
    window = frame_time(9600) * 1.25
    for axes, baud in zip(rows, LECTURE_BAUDS):
        count = max(1, int((window - LEAD_IDLE_BITS / baud) // frame_time(baud)))
        payload = (LECTURE_MESSAGE.encode("ascii") * 4)[:count]
        signal = transmit(payload, baud)
        draw_line_signal(axes, signal, MILLI)
        axes.set_title(f"{baud:,} baud: bit {time_text(bit_time(baud))}, byte {time_text(frame_time(baud))}, "
                       f"{count} byte(s) in this window ({payload!r})", fontsize=9, loc="left")
        axes.set_ylim(-0.2, 1.3)
        axes.set_yticks([0, 1])
        axes.grid(alpha=0.3)
    rows[-1].set_xlim(0, window / MILLI)
    rows[-1].set_xlabel("Time (ms)")
    return baud_report(LECTURE_BAUDS, EIGHT_N_ONE, LECTURE_MESSAGE)[1:3]


def draw_sample_positions(axes: Axes, signal: LineSignal, frames: Sequence[ReceivedFrame], scale: float) -> None:
    for frame in frames:
        axes.plot(frame.sample_times / scale, frame.sampled_bits, "o", color="tab:red", markersize=5)
        for moment in frame.sample_times:
            axes.axvline(moment / scale, color="tab:red", alpha=0.25, linewidth=0.8)


def draw_receiver_sampling(figure: Figure) -> list[str]:
    percents = (0.0, 4.0, 10.0)
    rows = figure.subplots(len(percents), 1, sharex=True)
    signal = transmit(b"A", 9600)
    facts = []
    for axes, percent in zip(rows, percents):
        frames = receive(signal, 9600 * (1 + percent / 100))
        draw_line_signal(axes, signal, MICRO)
        draw_sample_positions(axes, signal, frames, MICRO)
        first = frames[0] if frames else None
        summary = "nothing" if first is None else (f"read 0x{first.value:02X} ('{received_text([first])}'), "
                                                   f"stop bit {'OK' if not first.framing_error else 'ERROR'}")
        axes.set_title(f"receiver baud {percent:+g}% vs sender: {summary}", fontsize=9, loc="left")
        axes.set_ylim(-0.2, 1.3)
        axes.set_yticks([0, 1])
        facts.append(f"수신 {percent:+g}%: {summary}")
    rows[-1].set_xlabel("Time (us); red dots = where the receiver reads each bit (its own clock)")
    return facts


def draw_baud_mismatch_sweep(figure: Figure) -> list[str]:
    axes = figure.subplots()
    percents = np.round(np.arange(-TOLERANCE_LIMIT_PERCENT, TOLERANCE_LIMIT_PERCENT + 1e-9, 0.25), 2)
    for frame_format, color in ((EIGHT_N_ONE, "tab:blue"), (FrameFormat(8, Parity.EVEN, 2), "tab:orange")):
        fractions = [correct_fraction(float(percent), frame_format) * 100 for percent in percents]
        slower, faster = tolerance_limits(frame_format)
        axes.plot(percents, fractions, ".-", color=color, label=f"{frame_format.label()}: all correct from {slower:+.1f}% to {faster:+.1f}%")
        axes.axvspan(slower, faster, color=color, alpha=0.08)
    axes.set_xlabel("Receiver baud error vs sender (%)")
    axes.set_ylabel("Bytes 0x00..0xFF received correctly (%)")
    axes.set_title("How far can the two baud rates drift apart? (this lab's receiver model)", fontsize=11)
    axes.legend(fontsize=9)
    axes.grid(alpha=0.3)
    return tolerance_report(EIGHT_N_ONE)[1:2] + tolerance_report(FrameFormat(8, Parity.EVEN, 2))[1:2]


FIGURES: dict[str, FigureEntry] = {
    "serial-vs-parallel": FigureEntry("02", "8비트를 선 8개로 보내는 것과 선 1개로 보내는 것은 어떻게 다른가?",
                                      draw_serial_vs_parallel, (13, 4.4), "simulated waveform"),
    "uart-frame-letter-a": FigureEntry("04, 05", "'A'는 선 위에서 어떤 순서의 HIGH·LOW인가?", draw_uart_frame_letter_a, (12, 4.4),
                                       "lecture example"),
    "baud-rate-comparison": FigureEntry("06", "9600과 115200 baud는 같은 시간에 몇 바이트를 보내는가?", draw_baud_rate_comparison,
                                        (12, 5), "lecture numbers, ideal frames"),
    "receiver-sampling": FigureEntry("04, 09", "수신기의 Baud가 다르면 어느 자리를 읽는가?", draw_receiver_sampling, (12, 6.5),
                                     "receiver model"),
    "baud-mismatch-sweep": FigureEntry("09, 27", "Baud가 몇 % 어긋나면 글자가 깨지는가?", draw_baud_mismatch_sweep, (11, 5),
                                       "receiver model, all 256 byte values"),
}


# --- explore ---
def explore_format(values: Mapping[str, float]) -> FrameFormat:
    parity = (Parity.NONE, Parity.EVEN, Parity.ODD)[int(values["parity"])]
    return FrameFormat(8, parity, int(values["stop-bits"]))


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    frame_format = explore_format(values)
    value = int(values["character-code"])
    percent = values["mismatch-percent"]
    signal = transmit(bytes([value]), 9600, frame_format)
    frames = receive(signal, 9600 * (1 + percent / 100), frame_format)
    wave_axes, offset_axes = plot_axes
    draw_line_signal(wave_axes, signal, MICRO)
    draw_sample_positions(wave_axes, signal, frames, MICRO)
    for index, name in enumerate(frame_format.bit_names()):
        wave_axes.text((signal.start_time + (index + 0.5) * signal.bit_period) / MICRO, 1.12, name, ha="center", fontsize=7)
    wave_axes.set_ylim(-0.2, 1.35)
    wave_axes.set_yticks([0, 1])
    wave_axes.set_title("Sender at 9600 baud (blue) and receiver reads (red)", fontsize=9, loc="left")
    names = frame_format.bit_names()
    if frames:
        first = frames[0]
        positions = (first.sample_times - signal.start_time) / signal.bit_period - (np.arange(len(names)) + 0.5)
        colors = np.where(np.abs(positions) < 0.5, "tab:blue", "tab:red")
        offset_axes.bar(np.arange(len(names)), positions, color=colors)
        offset_axes.scatter(np.arange(len(names)), positions, color=colors, s=14, zorder=3)     # 0일 때도 보이게
    offset_axes.axhline(0.5, color="black", linestyle="--", linewidth=0.8)
    offset_axes.axhline(-0.5, color="black", linestyle="--", linewidth=0.8)
    offset_axes.set_xticks(np.arange(len(names)), names, fontsize=7)
    offset_axes.set_ylim(-1.2, 1.2)
    offset_axes.set_ylabel("Read position − bit center (bits)", fontsize=8)
    offset_axes.grid(alpha=0.3, axis="y")
    sent = "".join(map(str, signal.bit_levels))
    if not frames:
        return [f"Sent '{chr(value)}' 0x{value:02X}", f"Format {frame_format.label()}", "Received nothing"]
    first = frames[0]
    return [f"Sent    '{chr(value)}' 0x{value:02X}", f"Format  {frame_format.label()}", f"Rx baud {9600 * (1 + percent / 100):.0f}", "",
            "Wire bits (sent):", f"  {sent}", "Receiver read:", f"  {''.join(str(int(bit)) for bit in first.sampled_bits)}", "",
            f"Got     0x{first.value:02X} '{received_text([first])}'", f"Stop    {'OK' if not first.framing_error else 'ERROR'}",
            f"Parity  {'-' if frame_format.parity is Parity.NONE else ('ERROR' if first.parity_error else 'OK')}",
            f"Frames  {len(frames)}", "", "Red bars: read outside", "the bit it meant to read"]


EXPLORE_TITLE = "UART receiver explorer: one character at 9600 baud, receiver clock off by a few percent (simulation)"


# --- animate ---
def build_frame_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    value = int(values["character-code"])
    percent = values["mismatch-percent"]
    signal = transmit(bytes([value]), 9600)
    frames = receive(signal, 9600 * (1 + percent / 100))
    span = signal.end_time() + 1.5 * signal.bit_period
    axes = figure.add_axes((0.07, 0.3, 0.88, 0.55))
    times, levels = signal.step_points()
    wire = axes.step([], [], where="post", color="tab:blue", linewidth=2)[0]
    reads = axes.plot([], [], "o", color="tab:red", markersize=8)[0]
    cursor = axes.axvline(0, color="black", linewidth=1)
    for index, name in enumerate(EIGHT_N_ONE.bit_names()):
        axes.text((signal.start_time + (index + 0.5) * signal.bit_period) / MICRO, 1.2, name, ha="center", fontsize=8)
    axes.set_xlim(0, span / MICRO)
    axes.set_ylim(-0.3, 1.4)
    axes.set_yticks([0, 1], ["LOW", "HIGH"])
    axes.set_xlabel(f"Time (us) — slowed down about {ANIMATION_FRAMES * FRAME_MILLISECONDS * MILLI / span:,.0f}x")
    axes.set_title(f"TX line sending '{chr(value)}' (0x{value:02X}) at 9600 baud 8N1; red = receiver reads at "
                   f"{9600 * (1 + percent / 100):.0f} baud", fontsize=9, loc="left")
    axes.grid(alpha=0.3, axis="x")
    first = frames[0] if frames else None

    def update(frame: int) -> list[str]:
        now = span * frame / (ANIMATION_FRAMES - 1)
        shown = times <= now
        wire.set_data(np.append(times[shown], now) / MICRO, np.append(levels[shown], signal.level_at(now)))
        cursor.set_xdata([now / MICRO] * 2)
        if first is None:
            return [f"t = {now / MICRO:7.1f} us   receiver found no start bit", "Simulated line; no serial port used."]
        done = first.sample_times <= now
        reads.set_data(first.sample_times[done] / MICRO, first.sampled_bits[done])
        bits = "".join(str(int(bit)) for bit in first.sampled_bits[done])
        if np.all(done):
            result = (f"done: data bits (LSB first) {bits[1:9]} → 0x{first.value:02X} '{received_text([first])}', "
                      f"stop {'OK' if not first.framing_error else 'ERROR'}")
        else:
            result = f"receiver has read {int(np.count_nonzero(done))}/10 bits: {bits or '-'}"
        return [f"t = {now / MICRO:7.1f} us   {result}", "Simulated line; no serial port or GPIO used."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "UART in slow motion: start bit, 8 data bits LSB first, stop bit (simulation)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="UART 프레임·Baud Rate·수신기 샘플링 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    frame = commands.add_parser("frame", help="문자 → 바이트 → 선 위의 비트 순서")
    frame.add_argument("--text", default="A")
    frame.add_argument("--format", default="8N1")
    baud = commands.add_parser("baud", help="본문 06절 표: 비트 시간·바이트 시간·최대 바이트/초")
    baud.add_argument("--baud", type=float, nargs="+", default=list(LECTURE_BAUDS))
    baud.add_argument("--format", default="8N1")
    baud.add_argument("--message", default=LECTURE_MESSAGE)
    mismatch = commands.add_parser("mismatch", help="송신·수신 Baud가 다를 때 받는 값")
    mismatch.add_argument("--text", default=DEFAULT_TEXT)
    mismatch.add_argument("--transmit-baud", type=float, default=9600.0)
    mismatch.add_argument("--receive-baud", type=float, nargs="+", default=list(DEFAULT_RECEIVE_BAUDS))
    mismatch.add_argument("--format", default="8N1")
    tolerance = commands.add_parser("tolerance", help="모든 바이트를 바르게 받는 Baud 오차 범위")
    tolerance.add_argument("--format", default="8N1")
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "문자 하나가 비트 단위로 나가고 수신기가 읽는 모습 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def ascii_text(text: str, option: str) -> str:
    if not text or not text.isascii():
        raise ValueError(f"{option}는 비어 있지 않은 ASCII 문자열: {text!r}")
    return text


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "frame":
            print("\n".join(frame_report(ascii_text(options.text, "--text"), parse_format(options.format))))
        elif options.command_name == "baud":
            message = options.message.encode().decode("unicode_escape")      # 명령줄의 \n을 줄바꿈으로
            print("\n".join(baud_report(options.baud, parse_format(options.format), ascii_text(message, "--message"))))
        elif options.command_name == "mismatch":
            for baud in options.receive_baud:
                require_positive(receive_baud=baud)
            print("\n".join(mismatch_lines(ascii_text(options.text, "--text"), options.transmit_baud, options.receive_baud,
                                           parse_format(options.format))))
        elif options.command_name == "tolerance":
            print("\n".join(tolerance_report(parse_format(options.format))))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_frame_scene))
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
