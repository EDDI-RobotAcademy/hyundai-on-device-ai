"""Lab 2: UART는 바이트만 나른다 — 바이트와 의미, 메시지 경계(줄바꿈·길이·체크섬), 수신 버퍼 넘침, 배선·전압 진단
(본문 01, 03, 07~09, 24, 27절).

명령:
  bytes [--text 'OK\\n']
        본문 07절: b"OK\\n" → 4F 4B 0A → OK. 같은 바이트를 다른 규칙으로 읽으면 다른 값이 된다
  framing [--seed N]
        read()는 메시지 단위로 돌아오지 않는다. 구분자가 없으면 메시지가 붙고, 줄바꿈 규칙이 있으면 다시 나눌 수 있다
  corrupt
        비트 하나가 바뀐 메시지: 줄바꿈만으로는 그대로 통과하고, 길이·체크섬을 붙인 패킷은 걸러낸다. 체크섬의 한계도 본다
  overrun [--baud B] [--buffer-bytes N] [--read-period-ms P] [--stall-ms S]
        수신 버퍼보다 빨리 쌓이면 바이트를 잃는다 (본문 09절 "일부 문자만 들어옴")
  wiring
        본문 09·24절의 증상을 배선·전압·설정·응답·해석 순서로 진단한 가상 사례 표
  explore [...] [--snapshot 파일.png]    Baud·읽기 주기·멈춤·버퍼 크기 → 버퍼 채움과 잃은 바이트
  animate [--read-period-ms P] [--buffer-bytes N] [--save 파일.gif]
        바이트가 수신 버퍼에 쌓이고, 프로그램이 읽어 줄바꿈으로 메시지를 나누는 모습
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. 시리얼 포트·GPIO에 접근하지 않는다. 패킷 형식(시작 바이트 0xAA, 길이, 합계 체크섬), 수신 버퍼 128바이트,
멈춤 40ms, 최대 줄 길이는 설명용 가정이다. 실제 UART FIFO·드라이버 버퍼 크기는 칩·OS 문서로 확인한다.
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
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-uart-frame-and-baud"))
sys.path.insert(1, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(2, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
import uart_frame_lab as frame_model  # noqa: E402  (Lab 1의 프레임·수신기 모델)
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from clock_model import require_positive, require_whole, time_text  # noqa: E402
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI = 1e-3
SECTION_07_MESSAGE = b"OK\n"                     # 본문 07절
TEMPERATURE_MESSAGE = b"TEMP:24.5\n"             # 본문 21절 예시 ③의 가상 메시지
LINE_FEED = 0x0A
ASSUMED_MAX_LINE_BYTES = 32                     # 줄바꿈 없이 이보다 길면 버린다 (가정한 상한)
PACKET_START = 0xAA                             # 가정한 패킷 시작 바이트
ASSUMED_BUFFER_BYTES = 128                      # 가정한 수신 버퍼 크기
DEFAULT_BAUD = 115200
DEFAULT_READ_PERIOD = 10e-3
DEFAULT_STALL_START = 100e-3
DEFAULT_STALL = 40e-3                           # 프로그램이 다른 일로 40ms 동안 읽지 못함 (가정)
OVERRUN_DURATION = 0.3
FRAMING_SEED = 7
ANIMATION_BAUD = 9600
ANIMATION_DURATION = 0.2
ANIMATION_FRAMES = 120
ANIMATION_STALL_START = 80e-3
ANIMATION_STALL = 30e-3

EXPLORE_CONTROLS = (
    ControlSpecification("baud", "Baud rate", 9600.0, 230400.0, float(DEFAULT_BAUD), 9600.0),
    ControlSpecification("read-period-ms", "Program reads every (ms)", 1.0, 50.0, DEFAULT_READ_PERIOD / MILLI, 1.0),
    ControlSpecification("stall-ms", "One stall, no reads (ms)", 0.0, 100.0, DEFAULT_STALL / MILLI, 5.0),
    ControlSpecification("buffer-bytes", "Receive buffer (bytes)", 16.0, 1024.0, float(ASSUMED_BUFFER_BYTES), 16.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("read-period-ms", "Program reads every (ms)", 2.0, 40.0, 10.0, 1.0),
    ControlSpecification("buffer-bytes", "Receive buffer (bytes)", 8.0, 64.0, 16.0, 1.0),
)


# --- 본문 07절: 바이트와 의미 ---
def hex_text(message: bytes) -> str:
    """b"OK\\n" → '4F 4B 0A' (본문 07절 message.hex(" ").upper()와 같다)."""
    return message.hex(" ").upper()


def bytes_report(message: bytes) -> list[str]:
    lines = [f"바이트 {len(message)}개: {hex_text(message)}",
             f"  ASCII로 읽으면: {message.decode('ascii', errors='replace')!r}",
             f"  10진수로 읽으면: {list(message)}"]
    if len(message) >= 2:
        lines.append(f"  앞 2바이트를 16비트 정수로 읽으면: 큰 바이트 먼저 {int.from_bytes(message[:2], 'big')}, "
                     f"작은 바이트 먼저 {int.from_bytes(message[:2], 'little')}")
    return lines + ["UART 하드웨어는 이 중 무엇이 맞는지 모른다. 의미는 송신·수신 프로그램이 정한 데이터 형식이 정한다 (본문 07절)"]


# --- 본문 07, 09절: 메시지 경계 ---
class LineFramer:
    """받은 조각을 이어 붙여 줄바꿈(LF)마다 메시지를 하나 낸다. 줄바꿈 없이 max_line_bytes를 넘으면 그 조각을 버린다(무한히 쌓지 않는다)."""

    def __init__(self, max_line_bytes: int = ASSUMED_MAX_LINE_BYTES) -> None:
        require_whole(1, max_line_bytes=max_line_bytes)
        self._max_line_bytes = max_line_bytes
        self._pending = bytearray()
        self.dropped_bytes = 0

    @property
    def pending(self) -> bytes:
        return bytes(self._pending)

    def feed(self, chunk: bytes) -> list[bytes]:
        lines = []
        for value in chunk:
            if value == LINE_FEED:
                lines.append(bytes(self._pending))
                self._pending.clear()
                continue
            self._pending.append(value)
            if len(self._pending) > self._max_line_bytes:
                self.dropped_bytes += len(self._pending)
                self._pending.clear()
        return lines


def split_randomly(stream: bytes, seed: int, largest_chunk: int = 7) -> list[bytes]:
    """read()가 돌려주는 조각을 흉내 낸다: 그때 버퍼에 있던 만큼(1~largest_chunk바이트)씩."""
    random = np.random.default_rng(seed)
    chunks = []
    position = 0
    while position < len(stream):
        size = int(random.integers(1, largest_chunk + 1))
        chunks.append(stream[position:position + size])
        position += size
    return chunks


def is_temperature_line(line: bytes) -> bool:
    """'TEMP:24.5' 꼴인가 (애니메이션에서 깨진 메시지를 표시할 때 쓴다)."""
    head, separator, value = line.partition(b":")
    return head == b"TEMP" and separator == b":" and value.replace(b".", b"", 1).isdigit() and value.count(b".") == 1


def temperature_messages(count: int, delimiter: bytes = b"\n") -> bytes:
    return b"".join(f"TEMP:{24.5 + 0.1 * index:.1f}".encode("ascii") + delimiter for index in range(count))


def framing_report(seed: int) -> list[str]:
    glued = temperature_messages(3, b"")
    framed = temperature_messages(3)
    glued_chunks = split_randomly(glued, seed)
    framed_chunks = split_randomly(framed, seed)
    framer = LineFramer()
    lines = [line for chunk in framed_chunks for line in framer.feed(chunk)]
    return ["보낸 메시지 3개: TEMP:24.5, TEMP:24.6, TEMP:24.7",
            f"구분자 없음 → 받은 바이트: {glued.decode()!r}",
            f"  read()가 돌려준 조각: {[chunk.decode() for chunk in glued_chunks]}",
            "  조각을 메시지로 착각하면 값이 잘린다. 조각을 모두 이어 붙여도 어디서 끊을지 규칙이 없다",
            f"줄바꿈(\\n)으로 끝냄 → 조각: {[chunk.decode() for chunk in framed_chunks]}",
            f"  줄바꿈마다 나누면: {[line.decode() for line in lines]}, 남은 조각 {framer.pending!r}",
            "UART는 메시지 경계를 모른다. 줄바꿈·길이 필드·시작 바이트 같은 상위 규칙을 정한다 (본문 07, 09절)"]


# --- 본문 07, 09절: 길이와 체크섬 ---
def checksum8(payload: bytes) -> int:
    """모든 바이트의 합의 아래 8비트 (가정한 단순 체크섬)."""
    return sum(payload) & 0xFF


def encode_packet(payload: bytes) -> bytes:
    """[0xAA][길이][payload...][체크섬] (가정한 형식)."""
    if not 1 <= len(payload) <= 255:
        raise ValueError(f"payload는 1~255바이트: {len(payload)}")
    return bytes([PACKET_START, len(payload)]) + payload + bytes([checksum8(payload)])


class PacketStatus(Enum):
    ACCEPTED = "accepted"
    BAD_CHECKSUM = "bad checksum"


@dataclass(frozen=True)
class DecodedPacket:
    payload: bytes
    status: PacketStatus


class PacketDecoder:
    """시작 바이트를 찾고, 길이만큼 모은 뒤 체크섬을 비교한다. 시작 바이트를 찾는 동안 버린 바이트 수를 센다."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self.skipped_bytes = 0

    def feed(self, chunk: bytes) -> list[DecodedPacket]:
        self._buffer.extend(chunk)
        packets = []
        while True:
            while self._buffer and self._buffer[0] != PACKET_START:
                self._buffer.pop(0)
                self.skipped_bytes += 1
            if len(self._buffer) < 2 or len(self._buffer) < 3 + self._buffer[1]:
                return packets
            length = self._buffer[1]
            payload = bytes(self._buffer[2:2 + length])
            status = PacketStatus.ACCEPTED if self._buffer[2 + length] == checksum8(payload) else PacketStatus.BAD_CHECKSUM
            packets.append(DecodedPacket(payload, status))
            del self._buffer[:3 + length]


def flip_bit(message: bytes, byte_index: int, bit_index: int) -> bytes:
    if not 0 <= byte_index < len(message) or not 0 <= bit_index < 8:
        raise ValueError("뒤집을 바이트·비트 위치가 범위를 벗어났다")
    changed = bytearray(message)
    changed[byte_index] ^= 1 << bit_index
    return bytes(changed)


@dataclass(frozen=True)
class CorruptionCase:
    label: str
    received_text: bytes            # 줄바꿈 규칙으로 받은 메시지 (줄바꿈 제외)
    packet_status: PacketStatus


def corruption_cases() -> list[CorruptionCase]:
    """'2'(0x32)의 비트 2가 바뀌면 '6'(0x36). 같이 '5'(0x35)의 비트 2가 바뀌면 '1'(0x31): 합이 같아 합계 체크섬이 놓친다."""
    body = TEMPERATURE_MESSAGE[:-1]
    variants = (("no error", body),
                ("1 bit flipped ('2'→'6')", flip_bit(body, 5, 2)),
                ("2 bits flipped, sum unchanged ('2'→'6', '5'→'1')", flip_bit(flip_bit(body, 5, 2), 8, 2)))
    cases = []
    for label, wire_body in variants:
        line = LineFramer().feed(wire_body + b"\n")[0]
        packet = encode_packet(body)
        packet = packet[:2] + wire_body + packet[-1:]          # 체크섬은 보낸 쪽이 원래 내용으로 계산했다
        cases.append(CorruptionCase(label, line, PacketDecoder().feed(packet)[0].status))
    return cases


def corrupt_report() -> list[str]:
    lines = [f"보낸 값: {TEMPERATURE_MESSAGE!r} → 패킷 {hex_text(encode_packet(TEMPERATURE_MESSAGE[:-1]))} "
             f"(시작 0xAA, 길이, 내용, 합계 체크섬 0x{checksum8(TEMPERATURE_MESSAGE[:-1]):02X})"]
    for case in corruption_cases():
        lines.append(f"  {case.label}: 줄바꿈 규칙 → {case.received_text.decode()!r} 그대로 받음 / 체크섬 패킷 → {case.packet_status.value}")
    return lines + ["줄바꿈은 경계만 정한다. 내용이 맞는지는 체크섬으로 확인한다. 합계 체크섬은 놓치는 경우가 있어 실제 프로토콜은 CRC를 많이 쓴다",
                    "체크섬이 맞아도 '센서 값이 맞다'는 뜻은 아니다. 보낸 그대로 도착했다는 뜻일 뿐이다 (본문 24, 29절)"]


# --- 본문 09절: 수신 버퍼 넘침 ---
@dataclass(frozen=True)
class BufferRun:
    arrival_times: np.ndarray
    fill_after_arrival: np.ndarray       # 바이트가 도착한 직후의 버퍼 채움
    lost_mask: np.ndarray                # 버퍼가 가득 차서 잃은 바이트
    read_times: np.ndarray
    capacity: int

    def lost(self) -> int:
        return int(np.count_nonzero(self.lost_mask))

    def peak(self) -> int:
        return int(self.fill_after_arrival.max()) if len(self.fill_after_arrival) else 0


def read_times_with_stall(read_period: float, duration: float, stall_start: float, stall: float) -> np.ndarray:
    """read_period마다 읽되 [stall_start, stall_start + stall) 동안은 읽지 못하고, 멈춤이 끝나면 바로 한 번 읽는다."""
    regular = read_period * np.arange(1, int(duration / read_period + 1e-9) + 1)
    if stall <= 0:
        return regular
    kept = regular[(regular < stall_start) | (regular >= stall_start + stall)]
    return np.unique(np.append(kept, stall_start + stall))


def simulate_receive_buffer(baud: float, capacity: int, read_period: float, stall: float,
                            stall_start: float = DEFAULT_STALL_START, duration: float = OVERRUN_DURATION) -> BufferRun:
    """송신기는 쉬지 않고 바이트를 보낸다(8N1). 프로그램은 읽을 때마다 버퍼를 모두 비운다. 가득 차면 새 바이트를 잃는다."""
    require_positive(baud=baud, read_period=read_period, duration=duration)
    require_whole(1, capacity=capacity)
    if stall < 0:
        raise ValueError(f"멈춤 시간은 0 이상: {stall}")
    arrivals = frame_model.frame_time(baud) * np.arange(1, int(duration / frame_model.frame_time(baud)) + 1)
    reads = read_times_with_stall(read_period, duration, stall_start, stall)
    fill = np.empty(len(arrivals), dtype=int)
    lost = np.zeros(len(arrivals), dtype=bool)
    level = 0
    read_index = 0
    for index, moment in enumerate(arrivals):
        while read_index < len(reads) and reads[read_index] <= moment:
            level = 0
            read_index += 1
        if level >= capacity:
            lost[index] = True
        else:
            level += 1
        fill[index] = level
    return BufferRun(arrivals, fill, lost, reads, capacity)


def overrun_report(baud: float, capacity: int, read_period: float, stall: float) -> list[str]:
    run = simulate_receive_buffer(baud, capacity, read_period, stall)
    normal = simulate_receive_buffer(baud, capacity, read_period, 0.0)
    per_read = frame_model.bytes_per_second(baud) * read_period
    return [f"{baud:g} baud 8N1 = 최대 {frame_model.bytes_per_second(baud):,.0f} Byte/s, 버퍼 {capacity}바이트(가정), "
            f"{time_text(read_period)}마다 읽음 → 한 번에 약 {per_read:.1f}바이트",
            f"  멈춤 없음: 최대 채움 {normal.peak()}/{capacity}, 잃은 바이트 {normal.lost()}",
            f"  {DEFAULT_STALL_START / MILLI:g}ms부터 {time_text(stall)} 동안 읽지 못함: 최대 채움 {run.peak()}/{capacity}, "
            f"잃은 바이트 {run.lost()} / {len(run.arrival_times)}",
            "평소에 충분해도 한 번 길게 멈추면 넘친다. 읽기 주기·버퍼 크기·멈춤(긴 delay, 긴 ISR)을 함께 본다 (본문 09절)"]


# --- 본문 03, 08, 09, 24절: 배선·전압·설정 진단 ---
class Power(Enum):
    ON = "on"
    OFF = "off"


class TransmitTarget(Enum):
    """송신 장치의 TX를 수신 장치의 어느 핀에 이었는가."""
    RECEIVE_PIN = "RX"
    TRANSMIT_PIN = "TX"


class Ground(Enum):
    SHARED = "shared"
    MISSING = "missing"


class SignalStandard(Enum):
    """송신 장치가 내는 신호의 전기 규격. 범위는 대표값이다. 실제 값은 장치·규격 문서로 확인한다."""
    GPIO_3V3 = "3.3V logic UART (0 V / 3.3 V)"
    LOGIC_5V = "5V logic UART (0 V / 5 V)"
    RS232 = "RS-232 (about ±3..15 V, logic 1 is negative)"


class ByteOrder(Enum):
    MATCHED = "matched"
    SWAPPED = "swapped"


class StepStatus(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    HOLD = "보류"       # 앞 단계가 실패해 아직 확인할 의미가 없다


DIAGNOSIS_STEPS = ("1 전원", "2 배선", "3 전압", "4 설정", "5 응답", "6 해석")   # 본문 24절 순서
RECEIVER_TOLERANCE_VOLTS = 3.3                  # Raspberry Pi GPIO는 3.3V 논리 (본문 08절). 정확한 한계는 문서로 확인


@dataclass(frozen=True)
class LinkSetup:
    """송신 장치 → Raspberry Pi(수신, 3.3V GPIO UART) 한 방향 연결의 가상 사례."""
    name: str
    symptom: str
    sender_power: Power = Power.ON
    transmit_target: TransmitTarget = TransmitTarget.RECEIVE_PIN
    ground: Ground = Ground.SHARED
    signal: SignalStandard = SignalStandard.GPIO_3V3
    sender_baud: int = 115200
    receiver_baud: int = 115200
    byte_order: ByteOrder = ByteOrder.MATCHED


@dataclass(frozen=True)
class Diagnosis:
    statuses: tuple[StepStatus, ...]
    finding: str

    def first_failure(self) -> str:
        for step, status in zip(DIAGNOSIS_STEPS, self.statuses):
            if status is StepStatus.FAIL:
                return step
        return "-"


def diagnose_link(setup: LinkSetup) -> Diagnosis:
    """본문 24절 순서로 확인한다. 실패한 단계 뒤는 보류한다(원인을 하나씩 좁힌다)."""
    checks = (
        (setup.sender_power is Power.ON, "송신 장치에 전원이 없다"),
        (setup.transmit_target is TransmitTarget.RECEIVE_PIN and setup.ground is Ground.SHARED,
         "TX가 상대 TX에 연결됨: 출력끼리 만나고 RX에는 아무것도 오지 않는다" if setup.transmit_target is TransmitTarget.TRANSMIT_PIN
         else "공통 GND가 없다: 수신 쪽은 HIGH·LOW를 잴 기준이 없다"),
        (setup.signal is SignalStandard.GPIO_3V3,
         f"{setup.signal.value}: 3.3V GPIO 수신 핀에 직접 연결 금지. 레벨 변환이 필요하다"),
        (setup.sender_baud == setup.receiver_baud, f"Baud 불일치 {setup.sender_baud} vs {setup.receiver_baud}"),
        (True, ""),
        (setup.byte_order is ByteOrder.MATCHED, "바이트 순서를 서로 다르게 해석한다"),
    )
    statuses: list[StepStatus] = []
    finding = "정상: 보낸 메시지를 그대로 받는다"
    for passed, message in checks:
        if statuses and statuses[-1] in (StepStatus.FAIL, StepStatus.HOLD):
            statuses.append(StepStatus.HOLD)
            continue
        statuses.append(StepStatus.PASS if passed else StepStatus.FAIL)
        if not passed:
            finding = message
    return Diagnosis(tuple(statuses), finding)


def receiver_view(setup: LinkSetup) -> str:
    """수신 쪽에서 보이는 것 (시뮬레이션할 수 있는 경우만). 위험한 전압과 기준 없는 신호는 시뮬레이션하지 않는다."""
    diagnosis = diagnose_link(setup)
    step = diagnosis.first_failure()
    if step in ("1 전원", "2 배선") and setup.ground is Ground.SHARED:
        return "아무 바이트도 들어오지 않는다"
    if step == "2 배선":
        return "예측할 수 없다: 기준이 없는 전압은 시뮬레이션하지 않는다"
    if step == "3 전압":
        return "연결하지 않는다: 수신 핀이 손상될 수 있다 (시뮬레이션하지 않음)"
    if step == "4 설정":
        frames = frame_model.receive(frame_model.transmit(TEMPERATURE_MESSAGE, setup.sender_baud), setup.receiver_baud)
        shown = frame_model.received_text(frames[:10])
        return f"글자가 깨진다: '{shown}'{' …' if len(frames) > 10 else ''} ({len(frames)}바이트, 보낸 것은 {len(TEMPERATURE_MESSAGE)}바이트)"
    if step == "6 해석":
        sent = 245                                          # 24.5°C를 0.1°C 단위 정수로 보낸다 (가정한 형식)
        wire = sent.to_bytes(2, "little")
        return f"바이트 {hex_text(wire)}는 도착하지만 큰 바이트 먼저로 읽어 {int.from_bytes(wire, 'big') / 10:g}°C"
    return f"'{TEMPERATURE_MESSAGE.decode().strip()}' 그대로"


LINK_CASES = (
    LinkSetup("normal", "정상"),
    LinkSetup("sender-off", "아무 데이터도 들어오지 않음", sender_power=Power.OFF),
    LinkSetup("tx-to-tx", "아무 데이터도 들어오지 않음", transmit_target=TransmitTarget.TRANSMIT_PIN),
    LinkSetup("ground-missing", "아무 데이터도 없거나 불규칙", ground=Ground.MISSING),
    LinkSetup("five-volt", "(연결 전 확인)", signal=SignalStandard.LOGIC_5V),
    LinkSetup("rs-232", "(연결 전 확인)", signal=SignalStandard.RS232),
    LinkSetup("baud-mismatch", "글자가 깨짐", sender_baud=9600, receiver_baud=115200),
    LinkSetup("baud-mismatch-small", "글자가 깨짐", sender_baud=115200, receiver_baud=124800),
    LinkSetup("byte-order", "바이트는 오지만 값이 틀림", byte_order=ByteOrder.SWAPPED),
)


def wiring_report() -> list[str]:
    lines = ["가상 사례: 송신 장치 → Raspberry Pi RX (3.3V GPIO UART). 진단 순서는 본문 24절 (" + " → ".join(DIAGNOSIS_STEPS) + ")"]
    for setup in LINK_CASES:
        diagnosis = diagnose_link(setup)
        marks = " ".join(f"{status.value:>4}" for status in diagnosis.statuses)
        lines.append(f"  {setup.name:<20} [{marks}] 처음 실패: {diagnosis.first_failure():<5} {diagnosis.finding}")
        lines.append(f"  {'':<20} 수신 쪽: {receiver_view(setup)}")
    return lines + ["코드를 고치기 전에 전원·배선·전압부터 본다. 'UART는 비동기'여도 Baud·프레임 설정은 같아야 한다 (본문 24, 27절)",
                    "'수신 버퍼 넘침'(일부 문자만 들어옴)은 overrun 명령, '메시지가 붙어 보임'은 framing 명령에서 본다"]


# --- 그림 ---
def draw_byte_boxes(axes: Axes, message: bytes, y: float, labels: Sequence[str], color: str) -> None:
    for index, label in enumerate(labels):
        axes.add_patch(FancyBboxPatch((index * 1.2, y), 1.0, 0.6, boxstyle="round,pad=0.02", facecolor=color, alpha=0.25))
        axes.text(index * 1.2 + 0.5, y + 0.3, label, ha="center", va="center", fontsize=11, family="monospace")


def draw_bytes_vs_meaning(figure: Figure) -> list[str]:
    top_axes, wave_axes = figure.subplots(2, 1, height_ratios=[1, 1.2])
    message = SECTION_07_MESSAGE
    draw_byte_boxes(top_axes, message, 1.6, ["O", "K", "\\n (LF)"], "tab:green")
    draw_byte_boxes(top_axes, message, 0.8, [f"0x{value:02X}" for value in message], "tab:blue")
    draw_byte_boxes(top_axes, message, 0.0, [f"{value:08b}" for value in message], "tab:purple")
    for y, text in ((1.9, "what people read"), (1.1, "byte values (section 07)"), (0.3, "bits, MSB → LSB")):
        top_axes.text(3.7, y, text, va="center", fontsize=10)
    top_axes.set_xlim(-0.2, 6)
    top_axes.set_ylim(-0.2, 2.4)
    top_axes.set_axis_off()
    top_axes.set_title('b"OK\\n": the same three bytes, three views', fontsize=11)
    signal = frame_model.transmit(message, DEFAULT_BAUD)
    frame_model.draw_line_signal(wave_axes, signal, 1e-6)
    for index, value in enumerate(message):
        left = signal.start_time + index * 10 * signal.bit_period
        wave_axes.axvspan(left * 1e6, (left + 10 * signal.bit_period) * 1e6, color=("tab:green", "tab:orange", "tab:gray")[index], alpha=0.1)
        wave_axes.text((left + 5 * signal.bit_period) * 1e6, 1.2, f"frame {index + 1}: 0x{value:02X}", ha="center", fontsize=9)
    wave_axes.set_ylim(-0.2, 1.45)
    wave_axes.set_yticks([0, 1])
    wave_axes.set_xlabel(f"Time (us) at {DEFAULT_BAUD} baud 8N1: what actually travels on the TX wire")
    wave_axes.grid(alpha=0.3, axis="x")
    return bytes_report(message)[:2]


def draw_message_framing(figure: Figure) -> list[str]:
    rows = figure.subplots(2, 1)
    for axes, (title, stream) in zip(rows, (("No delimiter: where does one message end?", temperature_messages(3, b"")),
                                            ("Newline at the end of each message", temperature_messages(3)))):
        chunks = split_randomly(stream, FRAMING_SEED)
        position = 0
        for index, chunk in enumerate(chunks):
            axes.add_patch(FancyBboxPatch((position, 0.55), len(chunk) - 0.1, 0.35, boxstyle="round,pad=0.02",
                                          facecolor=("tab:blue", "tab:orange")[index % 2], alpha=0.3))
            axes.text(position + len(chunk) / 2, 0.72, chunk.decode().replace("\n", "\\n"), ha="center", va="center",
                      fontsize=9, family="monospace")
            position += len(chunk)
        axes.text(-0.5, 0.72, "read() pieces", ha="right", va="center", fontsize=9)
        framer = LineFramer()
        lines = [line for chunk in chunks for line in framer.feed(chunk)]
        if lines:
            position = 0
            for line in lines:
                axes.add_patch(FancyBboxPatch((position, 0.05), len(line) + 0.9, 0.35, boxstyle="round,pad=0.02",
                                              facecolor="tab:green", alpha=0.3))
                axes.text(position + (len(line) + 1) / 2, 0.22, line.decode(), ha="center", va="center", fontsize=9,
                          family="monospace")
                position += len(line) + 1
            axes.text(-0.5, 0.22, "split at \\n", ha="right", va="center", fontsize=9)
        else:
            axes.text(len(stream) / 2, 0.22, "no rule to split: 'TEMP:24.5TEMP:24.6TEMP:24.7' is one blob", ha="center",
                      fontsize=10, color="tab:red")
        axes.set_xlim(-9, len(stream) + 1)
        axes.set_ylim(0, 1)
        axes.set_axis_off()
        axes.set_title(title, fontsize=10, loc="left")
    return framing_report(FRAMING_SEED)[2:6:3]


def draw_checksum_catches_flip(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    cases = corruption_cases()
    headers = ("What happened on the wire", "Newline rule gives", "Packet with checksum")
    columns = (0.0, 0.42, 0.7)
    for column, header in zip(columns, headers):
        axes.text(column, 0.9, header, fontsize=11, fontweight="bold", transform=axes.transAxes)
    for row, case in enumerate(cases):
        y = 0.68 - row * 0.25
        good = case.packet_status is PacketStatus.ACCEPTED
        correct_value = case.received_text == TEMPERATURE_MESSAGE[:-1]
        axes.text(columns[0], y, case.label, fontsize=10, transform=axes.transAxes)
        axes.text(columns[1], y, f"'{case.received_text.decode()}'", fontsize=11, family="monospace",
                  color="tab:green" if correct_value else "tab:red", transform=axes.transAxes)
        axes.text(columns[2], y, case.packet_status.value + ("" if good == correct_value else "  (missed!)"), fontsize=11,
                  color="tab:green" if good == correct_value else "tab:red", transform=axes.transAxes)
    axes.set_title(f"Sent 'TEMP:24.5'. Packet = AA, length, bytes, sum checksum (assumed format)", fontsize=11)
    return corrupt_report()[2:4]


def draw_receive_buffer_overrun(figure: Figure) -> list[str]:
    rows = figure.subplots(2, 1, sharex=True)
    facts = []
    for axes, baud in zip(rows, (9600, DEFAULT_BAUD)):
        run = simulate_receive_buffer(baud, ASSUMED_BUFFER_BYTES, DEFAULT_READ_PERIOD, DEFAULT_STALL)
        axes.step(run.arrival_times / MILLI, run.fill_after_arrival, where="post", color="tab:blue", label="bytes waiting in buffer")
        axes.plot(run.arrival_times[run.lost_mask] / MILLI, run.fill_after_arrival[run.lost_mask], "x", color="tab:red",
                  markersize=3, label=f"lost: {run.lost()} bytes")
        axes.axhline(ASSUMED_BUFFER_BYTES, color="black", linestyle="--", linewidth=0.8, label=f"buffer {ASSUMED_BUFFER_BYTES} B (assumed)")
        axes.axvspan(DEFAULT_STALL_START / MILLI, (DEFAULT_STALL_START + DEFAULT_STALL) / MILLI, color="gray", alpha=0.15)
        axes.set_title(f"{baud} baud ({frame_model.bytes_per_second(baud):,.0f} B/s), program reads every "
                       f"{DEFAULT_READ_PERIOD / MILLI:g} ms, gray = {DEFAULT_STALL / MILLI:g} ms with no reads", fontsize=9, loc="left")
        axes.set_ylabel("Bytes")
        axes.set_ylim(0, ASSUMED_BUFFER_BYTES * 1.25)
        axes.legend(fontsize=8, loc="upper right")
        axes.grid(alpha=0.3)
        facts.append(overrun_report(baud, ASSUMED_BUFFER_BYTES, DEFAULT_READ_PERIOD, DEFAULT_STALL)[2].strip())
    rows[-1].set_xlabel("Time (ms)")
    return facts


def draw_link_diagram(axes: Axes, setup: LinkSetup) -> None:
    axes.set_xlim(0, 10)
    axes.set_ylim(0, 6)
    axes.set_axis_off()
    for x, name in ((0.3, "Sender"), (6.7, "Raspberry Pi")):
        axes.add_patch(FancyBboxPatch((x, 0.8), 3.0, 4.0, boxstyle="round,pad=0.05", facecolor="whitesmoke", edgecolor="gray"))
        axes.text(x + 1.5, 5.2, name, ha="center", fontsize=9)
    for y, left, right in ((4.0, "TX", "RX"), (2.8, "RX", "TX"), (1.4, "GND", "GND")):
        axes.text(3.1, y, left, ha="right", va="center", fontsize=8)
        axes.text(6.9, y, right, ha="left", va="center", fontsize=8)
    diagnosis = diagnose_link(setup)
    if setup.transmit_target is TransmitTarget.RECEIVE_PIN:
        axes.annotate("", (6.8, 4.0), (3.2, 4.0), arrowprops={"arrowstyle": "->", "color": "tab:blue"})
    else:
        axes.plot([3.2, 5.0, 5.0, 6.8], [4.0, 4.0, 2.8, 2.8], color="tab:red")
    if setup.ground is Ground.SHARED:
        axes.plot([3.2, 6.8], [1.4, 1.4], color="black")
    else:
        axes.plot([3.2, 4.4], [1.4, 1.4], color="black")
        axes.plot([5.6, 6.8], [1.4, 1.4], color="black")
        axes.text(5.0, 1.4, "?", ha="center", va="center", color="tab:red", fontsize=12)
    if setup.sender_power is Power.OFF:
        axes.text(1.8, 3.0, "power off", ha="center", color="tab:red", fontsize=8)
    if setup.signal is not SignalStandard.GPIO_3V3:
        axes.text(5.0, 4.4, setup.signal.name.replace("_", " "), ha="center", color="tab:red", fontsize=8)
    if setup.sender_baud != setup.receiver_baud:
        axes.text(1.8, 2.0, f"{setup.sender_baud}", ha="center", fontsize=8, color="tab:red")
        axes.text(8.2, 2.0, f"{setup.receiver_baud}", ha="center", fontsize=8, color="tab:red")
    if setup.byte_order is ByteOrder.SWAPPED:
        axes.text(8.2, 2.0, "reads big-endian", ha="center", fontsize=7, color="tab:red")
    status = diagnosis.first_failure()
    axes.set_title(f"{setup.name}: {'OK' if status == '-' else 'first fail = step ' + status[0]}", fontsize=9,
                   color="tab:green" if status == "-" else "tab:red")


def draw_uart_wiring_cases(figure: Figure) -> list[str]:
    grid = figure.subplots(3, 3)
    for axes, setup in zip(grid.flat, LINK_CASES):
        draw_link_diagram(axes, setup)
    return wiring_report()[1:5]


def draw_signal_levels(figure: Figure) -> list[str]:
    axes = figure.subplots()
    entries = (("3.3V GPIO UART", 0.0, 3.3, "tab:green"), ("5V logic UART", 0.0, 5.0, "tab:orange"),
               ("RS-232 '1' (mark)", -15.0, -3.0, "tab:red"), ("RS-232 '0' (space)", 3.0, 15.0, "tab:red"))
    for row, (label, low, high, color) in enumerate(entries):
        axes.barh(row, high - low, left=low, color=color, alpha=0.5)
        axes.text(high + 0.3, row, f"{low:g} .. {high:g} V", va="center", fontsize=9)
    axes.axvline(RECEIVER_TOLERANCE_VOLTS, color="black", linestyle="--")
    axes.text(RECEIVER_TOLERANCE_VOLTS + 0.2, 3.55, "Raspberry Pi GPIO is 3.3 V logic:\nnothing above 3.3 V, nothing negative",
              fontsize=9)
    axes.axvline(0, color="gray", linewidth=0.8)
    axes.set_yticks(range(len(entries)), [entry[0] for entry in entries])
    axes.set_xlim(-17, 19)
    axes.set_ylim(-0.6, 4.2)
    axes.set_xlabel("Voltage on the signal wire (V); typical ranges — check the actual standard and datasheets")
    axes.set_title("Same idea (serial bytes), different electrical signals: connect only through a proper level converter",
                   fontsize=10)
    axes.grid(alpha=0.3, axis="x")
    return [f"{setup.name}: {receiver_view(setup)}" for setup in LINK_CASES if setup.signal is not SignalStandard.GPIO_3V3]


FIGURES: dict[str, FigureEntry] = {
    "bytes-vs-meaning": FigureEntry("05, 07", "b\"OK\\n\"은 선 위에서 무엇이고, 의미는 누가 정하는가?", draw_bytes_vs_meaning, (12, 6.5),
                                    "lecture example"),
    "message-framing": FigureEntry("07, 09", "read()로 받은 조각이 메시지인가?", draw_message_framing, (13, 4.6),
                                   "random read() pieces (seeded)"),
    "checksum-catches-flip": FigureEntry("07, 09", "비트 하나가 바뀌면 누가 알아채는가?", draw_checksum_catches_flip, (12, 3.6),
                                         "assumed packet format"),
    "receive-buffer-overrun": FigureEntry("09", "평소엔 괜찮은데 왜 가끔 글자가 빠지는가?", draw_receive_buffer_overrun, (12, 6),
                                          "assumed buffer size and stall"),
    "uart-wiring-cases": FigureEntry("03, 09, 24", "증상을 어떤 순서로 좁히는가?", draw_uart_wiring_cases, (13, 8),
                                     "hypothetical cases"),
    "signal-levels": FigureEntry("08", "3.3V UART, 5V UART, RS-232는 같은 선에 꽂아도 되는가?", draw_signal_levels, (12, 4.6),
                                 "typical ranges, check standards"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    baud = values["baud"]
    read_period = values["read-period-ms"] * MILLI
    stall = values["stall-ms"] * MILLI
    capacity = int(values["buffer-bytes"])
    run = simulate_receive_buffer(baud, capacity, read_period, stall)
    fill_axes, lost_axes = plot_axes
    fill_axes.step(run.arrival_times / MILLI, run.fill_after_arrival, where="post", color="tab:blue")
    fill_axes.axhline(capacity, color="black", linestyle="--", linewidth=0.8)
    if stall > 0:
        for axes in plot_axes:
            axes.axvspan(DEFAULT_STALL_START / MILLI, (DEFAULT_STALL_START + stall) / MILLI, color="gray", alpha=0.15)
    fill_axes.set_ylabel("Bytes in buffer")
    fill_axes.set_ylim(0, capacity * 1.2)
    fill_axes.set_title("Receive buffer fill (dashed = size). Gray = program does not read", fontsize=9, loc="left")
    lost_axes.step(run.arrival_times / MILLI, np.cumsum(run.lost_mask), where="post", color="tab:red")
    lost_axes.set_ylabel("Bytes lost (total)")
    lost_axes.set_xlabel("Time (ms)")
    for axes in plot_axes:
        axes.grid(alpha=0.3)
    rate = frame_model.bytes_per_second(baud)
    return [f"Baud     {baud:,.0f}", f"Rate     {rate:,.0f} B/s", f"Per read {rate * read_period:.1f} B", f"In stall {rate * stall:.0f} B", "",
            f"Buffer   {capacity} B", f"Peak     {run.peak()} B", f"Lost     {run.lost()} B", f"Arrived  {len(run.arrival_times)} B", "",
            "OK" if run.lost() == 0 else "Overrun: bytes lost", "", "Fix: read more often,", "bigger buffer, or",
            "never block for long"]


EXPLORE_TITLE = "UART receive buffer explorer: bytes keep coming whether or not the program reads (simulation)"


# --- animate ---
def build_buffer_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    read_period = values["read-period-ms"] * MILLI
    capacity = int(values["buffer-bytes"])
    stream = temperature_messages(40)
    run = simulate_receive_buffer(ANIMATION_BAUD, capacity, read_period, ANIMATION_STALL, ANIMATION_STALL_START, ANIMATION_DURATION)
    count = len(run.arrival_times)
    stream = stream[:count]
    timeline_axes = figure.add_axes((0.06, 0.62, 0.9, 0.22))
    buffer_axes = figure.add_axes((0.06, 0.36, 0.9, 0.16))
    message_axes = figure.add_axes((0.06, 0.16, 0.9, 0.14))
    timeline_axes.set_xlim(0, ANIMATION_DURATION / MILLI)
    timeline_axes.set_ylim(0, 1)
    timeline_axes.set_yticks([])
    timeline_axes.axvspan(ANIMATION_STALL_START / MILLI, (ANIMATION_STALL_START + ANIMATION_STALL) / MILLI, color="gray", alpha=0.15)
    timeline_axes.set_title(f"Bytes arriving at {ANIMATION_BAUD} baud (red = lost). Triangles = program reads. Gray = busy, no reads",
                            fontsize=9, loc="left")
    timeline_axes.set_xlabel("Time (ms) — slowed down about 50x", fontsize=8)
    arrived = timeline_axes.plot([], [], "|", color="tab:blue", markersize=14)[0]
    lost = timeline_axes.plot([], [], "|", color="tab:red", markersize=14)[0]
    reads = timeline_axes.plot([], [], "v", color="black", markersize=6)[0]
    buffer_axes.set_xlim(0, capacity)
    buffer_axes.set_ylim(0, 1)
    buffer_axes.set_yticks([])
    buffer_axes.set_xticks([])
    buffer_axes.set_title(f"Receive buffer: {capacity} bytes", fontsize=9, loc="left")
    cells = [buffer_axes.add_patch(FancyBboxPatch((index + 0.08, 0.15), 0.84, 0.7, boxstyle="square,pad=0", facecolor="white",
                                                  edgecolor="gray")) for index in range(capacity)]
    letters = [buffer_axes.text(index + 0.5, 0.5, "", ha="center", va="center", fontsize=7, family="monospace") for index in range(capacity)]
    message_axes.set_axis_off()
    message_text = message_axes.text(0, 0.5, "", fontsize=9, family="monospace", va="center")

    def update(frame: int) -> list[str]:
        now = ANIMATION_DURATION * frame / (ANIMATION_FRAMES - 1)
        done = run.arrival_times <= now
        arrived.set_data(run.arrival_times[done & ~run.lost_mask] / MILLI, [0.5] * int(np.count_nonzero(done & ~run.lost_mask)))
        lost.set_data(run.arrival_times[done & run.lost_mask] / MILLI, [0.5] * int(np.count_nonzero(done & run.lost_mask)))
        past_reads = run.read_times[run.read_times <= now]
        reads.set_data(past_reads / MILLI, [0.9] * len(past_reads))
        last_read = float(past_reads[-1]) if len(past_reads) else -1.0
        kept = [stream[index] for index in range(count) if done[index] and not run.lost_mask[index]]
        kept_times = [run.arrival_times[index] for index in range(count) if done[index] and not run.lost_mask[index]]
        waiting = [value for value, moment in zip(kept, kept_times) if moment > last_read]
        delivered = bytes(value for value, moment in zip(kept, kept_times) if moment <= last_read)
        for index in range(capacity):
            filled = index < len(waiting)
            cells[index].set_facecolor("tab:blue" if filled else "white")
            cells[index].set_alpha(0.35 if filled else 1.0)
            letters[index].set_text(chr(waiting[index]).replace("\n", "\u21b5") if filled else "")
        framer = LineFramer()
        lines = framer.feed(delivered)
        broken = [line for line in lines if not is_temperature_line(line)]
        message_text.set_text("Program got lines: " + "  ".join(line.decode(errors="replace") for line in lines[-5:])
                              + "\nBroken lines:      " + ("  ".join(line.decode(errors="replace") for line in broken[-3:]) or "none"))
        return [f"t = {now / MILLI:6.1f} ms   arrived {int(np.count_nonzero(done))} B, waiting {len(waiting)}/{capacity}, "
                f"lost {int(np.count_nonzero(done & run.lost_mask))}, complete lines {len(lines)}",
                "Lost bytes break messages: the line framer then joins pieces of two messages. Simulation only."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "UART receive buffer in slow motion: bytes pile up between reads (simulation)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="UART 메시지 경계·체크섬·버퍼·배선 진단 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    byte_view = commands.add_parser("bytes", help="본문 07절: 바이트와 의미")
    byte_view.add_argument("--text", default="OK\\n", help="ASCII 문자열 (\\n은 줄바꿈)")
    framing = commands.add_parser("framing", help="구분자 없음 vs 줄바꿈")
    framing.add_argument("--seed", type=int, default=FRAMING_SEED)
    commands.add_parser("corrupt", help="비트 하나가 바뀐 메시지와 체크섬")
    overrun = commands.add_parser("overrun", help="수신 버퍼 넘침")
    overrun.add_argument("--baud", type=float, default=float(DEFAULT_BAUD))
    overrun.add_argument("--buffer-bytes", type=int, default=ASSUMED_BUFFER_BYTES)
    overrun.add_argument("--read-period-ms", type=float, default=DEFAULT_READ_PERIOD / MILLI)
    overrun.add_argument("--stall-ms", type=float, default=DEFAULT_STALL / MILLI)
    commands.add_parser("wiring", help="본문 09·24절 증상의 가상 진단 표")
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "수신 버퍼에 쌓이고 줄 단위로 읽히는 모습 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "bytes":
            text = options.text.encode("ascii", errors="strict").decode("unicode_escape") if options.text.isascii() else ""
            if not text:
                raise ValueError(f"--text는 비어 있지 않은 ASCII 문자열: {options.text!r}")
            print("\n".join(bytes_report(text.encode("latin-1"))))
        elif options.command_name == "framing":
            print("\n".join(framing_report(options.seed)))
        elif options.command_name == "corrupt":
            print("\n".join(corrupt_report()))
        elif options.command_name == "overrun":
            print("\n".join(overrun_report(options.baud, options.buffer_bytes, options.read_period_ms * MILLI, options.stall_ms * MILLI)))
        elif options.command_name == "wiring":
            print("\n".join(wiring_report()))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_buffer_scene))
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
