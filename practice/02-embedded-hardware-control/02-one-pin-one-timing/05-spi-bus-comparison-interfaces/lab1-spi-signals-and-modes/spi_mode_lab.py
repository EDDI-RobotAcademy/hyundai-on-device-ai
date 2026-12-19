"""Lab 1: SPI는 클록에 맞춰 비트를 맞바꾼다 — 네 신호, 전이중 교환, Mode 0~3, 모드 불일치, 클록과 전송 시간
(본문 02~06, 10절).

명령:
  signals
        SCLK·MOSI·MISO·CS의 방향과 다른 이름(SDI·SDO·CE 등) (본문 03절)
  exchange [--send 0xAC] [--reply 0x69]
        한 바이트 동안 컨트롤러와 주변장치의 시프트 레지스터가 비트를 맞바꾸는 과정 (본문 04절)
  modes
        CPOL·CPHA → 유휴 클록, 샘플링 에지, 데이터가 바뀌는 에지 (본문 06절)
  mismatch [--send 0xAC] [--reply 0x69]
        컨트롤러 모드 × 주변장치 모드 16가지: 양쪽이 받은 값과 '경계에서 읽은' 비트 (본문 06, 22절 사례 C)
  wire-time [--clock-hertz F ...] [--bytes N ...]
        클록과 바이트 수로 계산한 이론 전송 시간 (본문 05, 10절)
  explore [...] [--snapshot 파일.png]    두 장치의 모드와 바이트를 바꾸며 파형과 읽은 값을 본다
  animate [--mode M] [--send-value V] [--reply-value V] [--save 파일.gif]
        클록 한 번마다 두 레지스터의 비트가 한 칸씩 자리를 바꾸는 모습을 느리게
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. SPI 장치 파일·GPIO·주변장치에 접근하지 않는다.
- 본문 값: 보내는 바이트 10101100(본문 04절), 1MHz에서 1비트 1µs·1바이트 8µs·3바이트 24µs(본문 05, 10절),
  Mode 0~3의 CPOL·CPHA 표(본문 06절), 본문 19절 예제의 500kHz.
- 설명용 가정:
  · 데이터는 MSB부터 보낸다(흔한 설정. 실제 순서는 장치 데이터시트로 확인).
  · 주변장치가 내보내는 바이트 0x69.
  · 출력은 에지 바로 뒤에 아주 조금 늦게 바뀐다(전파 지연 > 0). 그래서 상대가 데이터를 바꾸는 바로 그 에지에서 읽으면
    '바뀌기 전 값'을 읽는 것으로 계산한다. 이런 읽기는 '경계 읽기'로 표시한다. 실제 회로에서는 타이밍 여유가 없어 결과를 믿을 수 없다.
  · 주변장치 모델은 정해진 한 모드만 따른다(Mode 0과 Mode 3을 함께 지원하는 장치도 있다. 데이터시트로 확인).
  · 아직 내보낼 비트가 없거나 다 보낸 뒤의 데이터선은 '정해지지 않음(?)'으로 둔다.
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
from matplotlib.patches import FancyArrowPatch, Rectangle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (FRAME_MILLISECONDS, ControlSpecification, ExplorerUnavailable, SceneUpdate,  # noqa: E402
                            add_animate_command, run_animate_command)
from clock_model import require_positive, require_whole, time_text  # noqa: E402
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MICRO = 1e-6
BITS_PER_BYTE = 8
LECTURE_SEND_BYTE = 0b10101100                  # 본문 04절
ASSUMED_REPLY_BYTE = 0b01101001                 # 주변장치가 내보내는 바이트 (가정)
LECTURE_CLOCK_HERTZ = 1_000_000.0               # 본문 05, 10절
SECTION_19_CLOCK_HERTZ = 500_000.0              # 본문 19절 예제의 max_speed_hz
DEFAULT_WIRE_CLOCKS = (100e3, SECTION_19_CLOCK_HERTZ, LECTURE_CLOCK_HERTZ, 8e6)
DEFAULT_WIRE_BYTES = (1, 3)
ANIMATION_FRAMES = 120

# (신호, 방향, 역할, 다른 이름) — 본문 03절
SIGNALS = (
    ("SCLK / SCK", "controller → peripheral", "clock: when to put and read each bit", "SCK, SCLK, CLK"),
    ("MOSI", "controller → peripheral", "data out of the controller", "SDI / DIN on the peripheral"),
    ("MISO", "peripheral → controller", "data into the controller", "SDO / DOUT on the peripheral"),
    ("CS / SS / CE", "controller → peripheral", "which peripheral takes part (usually active LOW)", "CE0, CE1 on Raspberry Pi"),
)


class Edge(Enum):
    RISING = "rising"
    FALLING = "falling"

    def opposite(self) -> Edge:
        return Edge.FALLING if self is Edge.RISING else Edge.RISING


@dataclass(frozen=True)
class SpiMode:
    """SPI 모드 번호 = CPOL × 2 + CPHA (본문 06절)."""
    number: int

    def __post_init__(self) -> None:
        if isinstance(self.number, bool) or not isinstance(self.number, int) or not 0 <= self.number <= 3:
            raise ValueError(f"SPI 모드는 0~3의 정수: {self.number!r}")

    @property
    def clock_polarity(self) -> int:
        return self.number >> 1

    @property
    def clock_phase(self) -> int:
        return self.number & 1

    def sample_edge(self) -> Edge:
        """CPHA = 0이면 첫 번째(앞) 에지, 1이면 두 번째(뒤) 에지에서 읽는다. 앞 에지는 CPOL = 0이면 상승이다."""
        return Edge.RISING if self.clock_polarity == self.clock_phase else Edge.FALLING

    def shift_edge(self) -> Edge:
        """다음 비트를 내놓는 에지: 읽는 에지의 반대."""
        return self.sample_edge().opposite()

    def label(self) -> str:
        return f"Mode {self.number}"


MODES = tuple(SpiMode(number) for number in range(4))


def require_byte(value: int, name: str = "value") -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFF:
        raise ValueError(f"{name}는 0~255(0x00~0xFF)의 정수: {value!r}")
    return value


def bits_msb_first(value: int, count: int = BITS_PER_BYTE) -> tuple[int, ...]:
    require_byte(value)
    return tuple((value >> (count - 1 - index)) & 1 for index in range(count))


def bits_value(bits: Sequence[int]) -> int:
    value = 0
    for bit in bits:
        value = (value << 1) | bit
    return value


# --- 본문 04절: 두 시프트 레지스터의 맞바꿈 ---
def shift_register_steps(controller_byte: int, peripheral_byte: int) -> list[tuple[int, int]]:
    """클록 k번 뒤 (컨트롤러 레지스터, 주변장치 레지스터). MSB가 나가고 상대의 비트가 LSB로 들어온다. k = 0..8."""
    require_byte(controller_byte, "controller_byte")
    require_byte(peripheral_byte, "peripheral_byte")
    steps = []
    for clocks in range(BITS_PER_BYTE + 1):
        controller = ((controller_byte << clocks) | (peripheral_byte >> (BITS_PER_BYTE - clocks))) & 0xFF
        peripheral = ((peripheral_byte << clocks) | (controller_byte >> (BITS_PER_BYTE - clocks))) & 0xFF
        steps.append((controller, peripheral))
    return steps


def exchange_report(controller_byte: int, peripheral_byte: int) -> list[str]:
    steps = shift_register_steps(controller_byte, peripheral_byte)
    lines = [f"컨트롤러가 0x{controller_byte:02X} ({controller_byte:08b})를 보내는 동안 주변장치도 0x{peripheral_byte:02X} "
             f"({peripheral_byte:08b})를 내보낸다 (MSB부터, 같은 모드)",
             "  클록  컨트롤러 레지스터  주변장치 레지스터   이번 클록에 MOSI / MISO"]
    for clocks, (controller, peripheral) in enumerate(steps):
        moved = "" if clocks == 0 else (f"{bits_msb_first(controller_byte)[clocks - 1]} / "
                                        f"{bits_msb_first(peripheral_byte)[clocks - 1]}")
        lines.append(f"  {clocks:>4}  {controller:08b}          {peripheral:08b}           {moved}")
    return lines + ["8번의 클록이 끝나면 두 레지스터의 내용이 서로 바뀌어 있다. 보내는 일과 받는 일이 같은 클록에서 일어난다 = 전이중 (본문 04절)",
                    "주변장치가 내보낸 바이트가 '의미 있는 값'인지는 그 장치의 데이터시트가 정한다. 첫 바이트 동안의 MISO는 무의미할 수 있다"]


# --- 본문 06절: 모드 ---
def modes_report() -> list[str]:
    lines = ["모드  CPOL  CPHA  유휴 클록  읽는 에지  비트를 바꾸는 에지"]
    for mode in MODES:
        lines.append(f"  {mode.number}     {mode.clock_polarity}     {mode.clock_phase}    {'HIGH' if mode.clock_polarity else 'LOW':<8}  "
                     f"{mode.sample_edge().value:<9} {mode.shift_edge().value}")
    return lines + ["규칙 하나로 정리된다: CPOL과 CPHA가 같으면 상승 에지, 다르면 하강 에지에서 읽는다",
                    "순서: 데이터시트에서 주변장치 모드 확인 → 컨트롤러 모드를 맞춤 → 낮은 클록에서 값을 검증 (본문 06절)"]


# --- 파형과 읽기 ---
def edge_directions(clock_mode: SpiMode, bit_count: int) -> list[Edge]:
    """컨트롤러가 만드는 클록의 에지 2 × bit_count개. 유휴가 LOW면 첫 에지는 상승."""
    first = Edge.RISING if clock_mode.clock_polarity == 0 else Edge.FALLING
    return [first if index % 2 == 0 else first.opposite() for index in range(2 * bit_count)]


def drive_line(bits: Sequence[int], sender: SpiMode, edges: Sequence[Edge]) -> list[int | None]:
    """보내는 쪽 모드대로 데이터선 값을 구간별로 만든다. 구간 0 = CS가 LOW가 된 뒤 첫 에지까지, 구간 j = j번 에지 뒤.

    CPHA = 0이면 CS가 LOW가 될 때 첫 비트를 내놓고, CPHA = 1이면 첫 '바꾸는 에지'에서 내놓는다.
    """
    position = 0 if sender.clock_phase == 0 else -1

    def level(index: int) -> int | None:
        return bits[index] if 0 <= index < len(bits) else None

    values = [level(position)]
    for edge in edges:
        if edge is sender.shift_edge():
            position += 1
        values.append(level(position))
    return values


@dataclass(frozen=True)
class Sample:
    edge_number: int                 # 1부터
    value: int | None
    at_change: bool                  # 보내는 쪽이 바로 이 에지에서 비트를 바꾼다 (타이밍 여유 없음)


@dataclass(frozen=True)
class Reception:
    samples: tuple[Sample, ...]
    bit_count: int

    def bits(self) -> tuple[int | None, ...]:
        return tuple(sample.value for sample in self.samples)

    def value(self) -> int | None:
        bits = self.bits()
        if len(bits) < self.bit_count or any(bit is None for bit in bits):
            return None
        return bits_value([int(bit) for bit in bits])

    def boundary_reads(self) -> int:
        return sum(sample.at_change for sample in self.samples)

    def bits_text(self) -> str:
        return "".join("?" if bit is None else str(bit) for bit in self.bits()).ljust(self.bit_count, "-")


def sample_line(values: Sequence[int | None], receiver: SpiMode, sender: SpiMode, edges: Sequence[Edge],
                bit_count: int) -> Reception:
    """받는 쪽은 자기 모드의 '읽는 에지'에서 에지 직전 값을 읽는다. 처음 bit_count번만 센다."""
    samples = []
    for number, edge in enumerate(edges, start=1):
        if edge is receiver.sample_edge() and len(samples) < bit_count:
            samples.append(Sample(number, values[number - 1], edge is sender.shift_edge()))
    return Reception(tuple(samples), bit_count)


class Verdict(Enum):
    CORRECT = "correct"
    BOUNDARY = "correct, but read at the switching edge"
    WRONG = "wrong"


@dataclass(frozen=True)
class Exchange:
    controller_mode: SpiMode
    peripheral_mode: SpiMode
    controller_byte: int             # MOSI로 보낸 값
    peripheral_byte: int             # MISO로 보낸 값
    edges: tuple[Edge, ...]
    mosi: tuple[int | None, ...]
    miso: tuple[int | None, ...]
    peripheral_received: Reception
    controller_received: Reception

    def verdict(self, reception: Reception, expected: int) -> Verdict:
        if reception.value() != expected:
            return Verdict.WRONG
        return Verdict.BOUNDARY if reception.boundary_reads() else Verdict.CORRECT

    def controller_verdict(self) -> Verdict:
        return self.verdict(self.controller_received, self.peripheral_byte)

    def peripheral_verdict(self) -> Verdict:
        return self.verdict(self.peripheral_received, self.controller_byte)


def exchange(controller_byte: int, peripheral_byte: int, controller_mode: SpiMode, peripheral_mode: SpiMode) -> Exchange:
    """한 바이트 트랜잭션. 클록은 컨트롤러가 자기 모드로 만든다. 주변장치는 자기 모드대로 그 클록을 해석한다."""
    edges = edge_directions(controller_mode, BITS_PER_BYTE)
    mosi = drive_line(bits_msb_first(require_byte(controller_byte, "controller_byte")), controller_mode, edges)
    miso = drive_line(bits_msb_first(require_byte(peripheral_byte, "peripheral_byte")), peripheral_mode, edges)
    return Exchange(controller_mode, peripheral_mode, controller_byte, peripheral_byte, tuple(edges), tuple(mosi), tuple(miso),
                    sample_line(mosi, peripheral_mode, controller_mode, edges, BITS_PER_BYTE),
                    sample_line(miso, controller_mode, peripheral_mode, edges, BITS_PER_BYTE))


def hex_or_unknown(value: int | None) -> str:
    return "??" if value is None else f"0x{value:02X}"


def mismatch_report(controller_byte: int, peripheral_byte: int) -> list[str]:
    lines = [f"컨트롤러 → 0x{controller_byte:02X} (MOSI), 주변장치 → 0x{peripheral_byte:02X} (MISO). "
             "칸: 컨트롤러가 받은 값 / 주변장치가 받은 값. * = 경계 읽기 포함, ✗ = 틀림",
             "  컨트롤러\\주변장치   " + "   ".join(f"{mode.label():<13}" for mode in MODES)]
    for controller_mode in MODES:
        cells = []
        for peripheral_mode in MODES:
            result = exchange(controller_byte, peripheral_byte, controller_mode, peripheral_mode)
            marks = {Verdict.CORRECT: " ", Verdict.BOUNDARY: "*", Verdict.WRONG: "✗"}
            cells.append(f"{hex_or_unknown(result.controller_received.value())}{marks[result.controller_verdict()]}/"
                         f"{hex_or_unknown(result.peripheral_received.value())}{marks[result.peripheral_verdict()]}".ljust(13))
        lines.append(f"  {controller_mode.label():<18}" + "   ".join(cells))
    shifted = exchange(controller_byte, peripheral_byte, MODES[3], MODES[0])
    return lines + [f"예: 주변장치 Mode 0, 컨트롤러 Mode 3 → 컨트롤러가 읽은 비트 {shifted.controller_received.bits_text()} "
                    f"(보낸 비트 {peripheral_byte:08b}): 한 비트씩 밀렸다 (본문 22절 사례 C)",
                    "같은 모드끼리(대각선)만 양쪽 모두 깨끗하게 받는다. '*'는 값이 맞아도 타이밍 여유가 0이라 실제 회로에서는 믿을 수 없다",
                    "이 표는 한 모드만 따르는 장치 모델이다. 여러 모드를 지원하는 장치도 있으니 데이터시트로 확인한다"]


# --- 본문 05, 10절: 이론 전송 시간 ---
def wire_time(clock_hertz: float, byte_count: int) -> float:
    """단일 데이터선 SPI에서 1클록 = 1비트. 호출·CS 제어·드라이버·장치 변환 시간은 포함하지 않는다."""
    require_positive(clock_hertz=clock_hertz)
    require_whole(1, byte_count=byte_count)
    return byte_count * BITS_PER_BYTE / clock_hertz


def wire_time_report(clocks: Sequence[float], byte_counts: Sequence[int]) -> list[str]:
    lines = ["      클록      1비트  " + "  ".join(f"{count}바이트".rjust(9) for count in byte_counts)]
    for clock in clocks:
        require_positive(clock_hertz=clock)
        lines.append(f"  {clock / 1e3:>7g}kHz {time_text(1 / clock):>9}  "
                     + "  ".join(f"{time_text(wire_time(clock, count)):>10}" for count in byte_counts))
    return lines + ["비트를 클록으로 밀어내는 데 드는 이론 하한이다. 프로그램 호출, CS 제어, 드라이버, 장치 내부 변환 시간은 빠져 있다 (본문 05, 10절)",
                    "실제 Raspberry Pi나 Jetson에서 잰 값이 아니다. 실제 지연은 Lab 3에서 단계별로 나눠 본다"]


def signals_report() -> list[str]:
    lines = ["신호            방향                       역할 / 다른 이름"]
    for name, direction, role, other in SIGNALS:
        lines.append(f"  {name:<14} {direction:<26} {role} / {other}")
    return lines + ["보통 공통 GND도 필요하다. 전원 핀은 SPI 데이터선이 아니라 장치를 동작시키는 별도 연결이다 (본문 03절)",
                    "이름만 보고 연결하지 않는다: 데이터의 방향을 확인한다. 3.3V 핀에 5V 논리 출력을 바로 연결하지 않는다 (본문 03, 11절)"]


# --- 그림 ---
ROW_OFFSETS = {"CS": 6.0, "SCLK": 4.5, "MOSI": 3.0, "MISO": 1.5}
LINE_COLORS = {"CS": "tab:purple", "SCLK": "black", "MOSI": "tab:blue", "MISO": "tab:orange"}
VERDICT_COLORS = {Verdict.CORRECT: "tab:green", Verdict.BOUNDARY: "tab:orange", Verdict.WRONG: "tab:red"}


def line_levels(result: Exchange) -> dict[str, list[float | None]]:
    """구간별 레벨: 앞 대기 1구간 + 트랜잭션 2n+1구간 + 뒤 대기 1구간. 시각: 구간 k는 [k − 1, k)."""
    cpol = result.controller_mode.clock_polarity
    intervals = len(result.edges) + 1
    clock = [cpol] + [cpol ^ (index % 2) for index in range(intervals)] + [cpol]
    return {"CS": [1] + [0] * intervals + [1], "SCLK": clock,
            "MOSI": [None, *result.mosi, None], "MISO": [None, *result.miso, None]}


def draw_levels(axes: Axes, offset: float, levels: Sequence[float | None], color: str, until: float | None = None) -> None:
    """None(정해지지 않음)은 가운데 회색 점선. until까지만 그린다."""
    for index, level in enumerate(levels):
        start, end = index - 1.0, float(index)
        if until is not None:
            if start >= until:
                break
            end = min(end, until)
        if level is None:
            axes.plot([start, end], [offset + 0.4] * 2, color="gray", linestyle=":", linewidth=1.2)
            continue
        axes.plot([start, end], [offset + level * 0.8] * 2, color=color, linewidth=1.8)
        if index + 1 < len(levels) and levels[index + 1] is not None and levels[index + 1] != level and (until is None or end < until):
            axes.plot([end, end], [offset + level * 0.8, offset + levels[index + 1] * 0.8], color=color, linewidth=1.8)


def draw_transaction(axes: Axes, result: Exchange, until: float | None = None, show_samples: bool = True) -> None:
    levels = line_levels(result)
    for name, offset in ROW_OFFSETS.items():
        draw_levels(axes, offset, levels[name], LINE_COLORS[name], until)
        axes.text(-1.3, offset + 0.4, name, ha="right", va="center", fontsize=9, color=LINE_COLORS[name], fontweight="bold")
    if show_samples:
        for reception, line_name, sender_byte in ((result.peripheral_received, "MOSI", result.controller_byte),
                                                  (result.controller_received, "MISO", result.peripheral_byte)):
            expected = bits_msb_first(sender_byte)
            for index, sample in enumerate(reception.samples):
                if until is not None and sample.edge_number > until:
                    continue
                level = 0.4 if sample.value is None else sample.value * 0.8
                good = sample.value == expected[index]
                color = "tab:red" if not good else ("tab:orange" if sample.at_change else "tab:green")
                axes.plot(sample.edge_number, ROW_OFFSETS[line_name] + level, "o", color=color, markersize=6, zorder=3)
                axes.axvline(sample.edge_number, ymin=0.02, ymax=0.98, color=color, alpha=0.15, linewidth=1)
    axes.set_xlim(-2.6, len(result.edges) + 2)
    axes.set_ylim(0.9, 7.2)
    axes.set_yticks([])
    axes.set_xticks(range(1, len(result.edges) + 1))
    axes.tick_params(axis="x", labelsize=7)
    axes.grid(alpha=0.2, axis="x")


def draw_four_signals(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    axes.add_patch(Rectangle((0.5, 0.8), 2.6, 4.4, facecolor="#dbe9f6", edgecolor="tab:blue"))
    axes.add_patch(Rectangle((7.4, 0.8), 2.6, 4.4, facecolor="#fde7d2", edgecolor="tab:orange"))
    axes.text(1.8, 5.5, "Controller\n(Raspberry Pi / Jetson)", ha="center", fontsize=10, fontweight="bold")
    axes.text(8.7, 5.5, "Peripheral\n(ADC, flash, display ...)", ha="center", fontsize=10, fontweight="bold")
    rows = ((4.6, "SCLK", "→", "SCK / CLK"), (3.6, "MOSI", "→", "SDI / DIN"), (2.6, "MISO", "←", "SDO / DOUT"), (1.6, "CS", "→", "CS / SS / CE"))
    for y, name, direction, other in rows:
        start, end = (3.1, 7.4) if direction == "→" else (7.4, 3.1)
        axes.add_patch(FancyArrowPatch((start, y), (end, y), arrowstyle="-|>", mutation_scale=16, color=LINE_COLORS[name], linewidth=2))
        axes.text(2.9, y, name, ha="right", va="center", fontsize=10, fontweight="bold")
        axes.text(7.6, y, other, ha="left", va="center", fontsize=9)
    axes.plot([3.1, 7.4], [1.0, 1.0], color="gray", linewidth=2)
    axes.text(5.25, 1.1, "common GND (reference, not a data line)", ha="center", fontsize=8, color="gray")
    axes.text(5.25, 0.25, "Check the direction, not only the name. The controller makes the clock and chooses the peripheral with CS.",
              ha="center", fontsize=9)
    axes.set_xlim(0, 10.5)
    axes.set_ylim(0, 6.4)
    axes.set_title("SPI: four signals and their directions (lecture section 03)", fontsize=11)
    return signals_report()[1:5]


def draw_register(axes: Axes, value: int, x: float, y: float, own_bits: int, own_color: str, other_color: str, label: str) -> None:
    """8칸 레지스터. 왼쪽 own_bits칸은 원래 값의 비트, 나머지는 상대에게서 들어온 비트."""
    for index, bit in enumerate(bits_msb_first(value)):
        color = own_color if index < own_bits else other_color
        axes.add_patch(Rectangle((x + index * 0.5, y), 0.48, 0.5, facecolor=color, alpha=0.35, edgecolor="gray"))
        axes.text(x + index * 0.5 + 0.24, y + 0.25, str(bit), ha="center", va="center", fontsize=9, family="monospace")
    axes.text(x - 0.15, y + 0.25, label, ha="right", va="center", fontsize=8)


def draw_full_duplex_exchange(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    steps = shift_register_steps(LECTURE_SEND_BYTE, ASSUMED_REPLY_BYTE)
    for clocks, (controller, peripheral) in enumerate(steps):
        y = 8.2 - clocks * 0.95
        axes.text(0.2, y + 0.25, f"after {clocks} clock{'s' if clocks != 1 else ''}", va="center", fontsize=8)
        draw_register(axes, controller, 3.0, y, BITS_PER_BYTE - clocks, "tab:blue", "tab:orange", "controller")
        draw_register(axes, peripheral, 9.0, y, BITS_PER_BYTE - clocks, "tab:orange", "tab:blue", "peripheral")
    axes.text(3.0, 9.0, f"controller starts with 0x{LECTURE_SEND_BYTE:02X} (lecture section 04)", fontsize=9, color="tab:blue")
    axes.text(9.0, 9.0, f"peripheral starts with 0x{ASSUMED_REPLY_BYTE:02X} (assumed)", fontsize=9, color="tab:orange")
    axes.text(7.0, -0.6, "Each clock: the MSB leaves on MOSI / MISO and the other side's bit enters at the LSB. "
              "After 8 clocks the bytes have swapped.", ha="center", fontsize=9)
    axes.set_xlim(0, 13.5)
    axes.set_ylim(-1.0, 9.5)
    axes.set_title("Full duplex: two shift registers swap their contents in 8 clocks", fontsize=11)
    report = exchange_report(LECTURE_SEND_BYTE, ASSUMED_REPLY_BYTE)
    return [report[0], report[2], report[-3], report[-2]]


def draw_mode0_waveform(figure: Figure) -> list[str]:
    axes = figure.subplots()
    result = exchange(LECTURE_SEND_BYTE, ASSUMED_REPLY_BYTE, MODES[0], MODES[0])
    draw_transaction(axes, result)
    for index, bit in enumerate(bits_msb_first(LECTURE_SEND_BYTE)):
        axes.text(2 * index + 0.5, ROW_OFFSETS["MOSI"] + 1.0, str(bit), ha="center", fontsize=8, color="tab:blue")
    for index, bit in enumerate(bits_msb_first(ASSUMED_REPLY_BYTE)):
        axes.text(2 * index + 0.5, ROW_OFFSETS["MISO"] + 1.0, str(bit), ha="center", fontsize=8, color="tab:orange")
    axes.set_xlabel("Clock edge number (dots: where the receiver reads; Mode 0 reads on the rising edge, data changes on the falling edge)")
    axes.set_title(f"Mode 0: CS goes LOW, then 8 clocks. MOSI = 0x{LECTURE_SEND_BYTE:02X} (lecture), MISO = 0x{ASSUMED_REPLY_BYTE:02X} (assumed)",
                   fontsize=10)
    return [f"MOSI에서 주변장치가 읽은 비트 {result.peripheral_received.bits_text()}, MISO에서 컨트롤러가 읽은 비트 "
            f"{result.controller_received.bits_text()}", modes_report()[1]]


def draw_four_modes(figure: Figure) -> list[str]:
    grid = figure.subplots(2, 2)
    for axes, mode in zip(grid.flat, MODES):
        result = exchange(LECTURE_SEND_BYTE, ASSUMED_REPLY_BYTE, mode, mode)
        levels = line_levels(result)
        draw_levels(axes, 1.5, levels["SCLK"], "black")
        draw_levels(axes, 0.0, levels["MOSI"], "tab:blue")
        for sample in result.peripheral_received.samples:
            axes.axvline(sample.edge_number, color="tab:green", alpha=0.35, linewidth=2)
        axes.set_yticks([0.4, 1.9], ["MOSI", "SCLK"])
        axes.set_xlim(-1, len(result.edges) + 2)
        axes.set_ylim(-0.3, 2.6)
        axes.set_title(f"{mode.label()}: CPOL {mode.clock_polarity}, CPHA {mode.clock_phase} → idle "
                       f"{'HIGH' if mode.clock_polarity else 'LOW'}, read on {mode.sample_edge().value} edge", fontsize=9, loc="left")
        axes.tick_params(axis="x", labelsize=7)
    figure.supxlabel("Clock edge number (green: where the peripheral reads MOSI)", fontsize=9)
    return modes_report()[1:6]


def draw_mode_mismatch_matrix(figure: Figure) -> list[str]:
    axes = figure.subplots()
    for row, controller_mode in enumerate(MODES):
        for column, peripheral_mode in enumerate(MODES):
            result = exchange(LECTURE_SEND_BYTE, ASSUMED_REPLY_BYTE, controller_mode, peripheral_mode)
            verdict = result.controller_verdict()
            axes.add_patch(Rectangle((column, row), 0.96, 0.96, facecolor=VERDICT_COLORS[verdict], alpha=0.35))
            axes.text(column + 0.48, row + 0.32, f"read {hex_or_unknown(result.controller_received.value())}", ha="center", fontsize=9)
            axes.text(column + 0.48, row + 0.62, result.controller_received.bits_text(), ha="center", fontsize=9, family="monospace")
    for verdict, color in VERDICT_COLORS.items():
        axes.bar(0, 0, color=color, alpha=0.35, label=verdict.value)
    axes.set_xticks([index + 0.48 for index in range(4)], [f"peripheral {mode.label()}" for mode in MODES])
    axes.set_yticks([index + 0.48 for index in range(4)], [f"controller {mode.label()}" for mode in MODES])
    axes.set_xlim(0, 4)
    axes.set_ylim(4, 0)
    axes.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.08), ncols=3)
    axes.set_title(f"What the controller reads on MISO when the peripheral sends 0x{ASSUMED_REPLY_BYTE:02X} ({ASSUMED_REPLY_BYTE:08b})",
                   fontsize=10)
    return mismatch_report(LECTURE_SEND_BYTE, ASSUMED_REPLY_BYTE)[-4:-1]


def draw_wire_time_vs_clock(figure: Figure) -> list[str]:
    axes = figure.subplots()
    clocks = np.logspace(5, 7.3, 200)
    for count, color in ((1, "tab:blue"), (3, "tab:orange"), (32, "tab:green")):
        axes.loglog(clocks / 1e6, count * BITS_PER_BYTE / clocks / MICRO, color=color, label=f"{count} byte{'s' if count > 1 else ''}")
    axes.plot(LECTURE_CLOCK_HERTZ / 1e6, wire_time(LECTURE_CLOCK_HERTZ, 3) / MICRO, "o", color="black")
    axes.annotate("1 MHz, 3 bytes: 24 us (lecture section 10)", (1.0, 24.0), xytext=(12, 12), textcoords="offset points", fontsize=9)
    axes.plot(SECTION_19_CLOCK_HERTZ / 1e6, wire_time(SECTION_19_CLOCK_HERTZ, 3) / MICRO, "s", color="gray")
    axes.annotate("500 kHz (section 19 example): 48 us", (0.5, 48.0), xytext=(-20, 14), textcoords="offset points", fontsize=8)
    axes.set_xlabel("SPI clock (MHz)")
    axes.set_ylabel("Time to clock the bits out (us)")
    axes.set_title("Theoretical lower bound: bits ÷ clock. Driver calls, CS handling and conversion time are not included", fontsize=10)
    axes.legend(fontsize=9)
    axes.grid(alpha=0.3, which="both")
    return wire_time_report([SECTION_19_CLOCK_HERTZ, LECTURE_CLOCK_HERTZ], list(DEFAULT_WIRE_BYTES))[1:4]


FIGURES: dict[str, FigureEntry] = {
    "spi-four-signals": FigureEntry("03", "SPI의 네 신호는 어느 방향으로 흐르는가?", draw_four_signals, (11, 5.5), "signal roles"),
    "full-duplex-exchange": FigureEntry("04", "보내면서 동시에 받는다는 것은 무슨 뜻인가?", draw_full_duplex_exchange, (11, 7),
                                        "reply byte assumed"),
    "mode0-waveform": FigureEntry("05", "Mode 0에서는 언제 비트를 읽는가?", draw_mode0_waveform, (13, 5), "reply byte assumed"),
    "four-modes": FigureEntry("06", "Mode 0~3은 무엇이 다른가?", draw_four_modes, (13, 6.5), "idealized waveforms"),
    "mode-mismatch-matrix": FigureEntry("06, 22", "모드가 다르면 무엇을 읽는가?", draw_mode_mismatch_matrix, (11, 6.5),
                                        "single-mode peripheral model"),
    "wire-time-vs-clock": FigureEntry("05, 10", "클록이 빠르면 몇 µs 걸리는가?", draw_wire_time_vs_clock, (11, 5.5), "bits ÷ clock only"),
}


# --- explore ---
EXPLORE_CONTROLS = (
    ControlSpecification("controller-mode", "Controller mode", 0.0, 3.0, 0.0, 1.0),
    ControlSpecification("peripheral-mode", "Peripheral mode", 0.0, 3.0, 0.0, 1.0),
    ControlSpecification("send-value", "MOSI byte (0-255)", 0.0, 255.0, float(LECTURE_SEND_BYTE), 1.0),
    ControlSpecification("reply-value", "MISO byte (0-255)", 0.0, 255.0, float(ASSUMED_REPLY_BYTE), 1.0),
)
EXPLORE_TITLE = "SPI mode explorer: the controller makes the clock, each side reads on its own edge (simulation)"


def draw_bit_table(axes: Axes, result: Exchange) -> None:
    rows = (("sent on MOSI", bits_msb_first(result.controller_byte), None),
            ("peripheral read", result.peripheral_received.bits(), bits_msb_first(result.controller_byte)),
            ("sent on MISO", bits_msb_first(result.peripheral_byte), None),
            ("controller read", result.controller_received.bits(), bits_msb_first(result.peripheral_byte)))
    for row, (label, bits, expected) in enumerate(rows):
        axes.text(-0.2, row + 0.5, label, ha="right", va="center", fontsize=8)
        for column in range(BITS_PER_BYTE):
            bit = bits[column] if column < len(bits) else None
            wrong = expected is not None and bit != expected[column]
            color = "tab:red" if wrong else ("whitesmoke" if expected is None else "tab:green")
            axes.add_patch(Rectangle((column, row + 0.1), 0.92, 0.8, facecolor=color, alpha=0.35 if expected is not None else 1.0,
                                     edgecolor="gray"))
            axes.text(column + 0.46, row + 0.5, "?" if bit is None else str(bit), ha="center", va="center", fontsize=9)
    axes.set_xlim(-2.2, BITS_PER_BYTE)
    axes.set_ylim(4.1, -0.1)
    axes.set_axis_off()


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    controller_mode = SpiMode(int(values["controller-mode"]))
    peripheral_mode = SpiMode(int(values["peripheral-mode"]))
    result = exchange(int(values["send-value"]), int(values["reply-value"]), controller_mode, peripheral_mode)
    wave_axes, table_axes = plot_axes
    draw_transaction(wave_axes, result)
    wave_axes.set_title(f"Clock from the controller ({controller_mode.label()}); dots: green ok, orange at switching edge, red wrong",
                        fontsize=9, loc="left")
    draw_bit_table(table_axes, result)
    return [f"Controller {controller_mode.label()}", f"  reads on {controller_mode.sample_edge().value}",
            f"Peripheral {peripheral_mode.label()}", f"  reads on {peripheral_mode.sample_edge().value}", "",
            f"MOSI sent      0x{result.controller_byte:02X}", f"Peripheral got {hex_or_unknown(result.peripheral_received.value())}",
            f"  {result.peripheral_verdict().value[:22]}", "",
            f"MISO sent      0x{result.peripheral_byte:02X}", f"Controller got {hex_or_unknown(result.controller_received.value())}",
            f"  {result.controller_verdict().value[:22]}", "",
            f"Switching-edge reads {result.peripheral_received.boundary_reads() + result.controller_received.boundary_reads()}",
            "", "Same mode on both sides", "is the only safe choice."]


# --- animate ---
ANIMATION_CONTROLS = (
    ControlSpecification("mode", "SPI mode (both sides)", 0.0, 3.0, 0.0, 1.0),
    ControlSpecification("send-value", "MOSI byte (0-255)", 0.0, 255.0, float(LECTURE_SEND_BYTE), 1.0),
    ControlSpecification("reply-value", "MISO byte (0-255)", 0.0, 255.0, float(ASSUMED_REPLY_BYTE), 1.0),
)
ANIMATION_TITLE = "SPI in slow motion: every clock moves one bit each way (simulation)"


def build_exchange_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    mode = SpiMode(int(values["mode"]))
    send_value, reply_value = int(values["send-value"]), int(values["reply-value"])
    result = exchange(send_value, reply_value, mode, mode)
    span = len(result.edges) + 2.0
    wave_axes = figure.add_axes((0.08, 0.42, 0.88, 0.46))
    register_axes = figure.add_axes((0.08, 0.15, 0.88, 0.22))
    sample_edges = [sample.edge_number for sample in result.controller_received.samples]
    steps = shift_register_steps(send_value, reply_value)

    def update(frame: int) -> list[str]:
        now = -1.0 + span * frame / (ANIMATION_FRAMES - 1)
        wave_axes.clear()
        draw_transaction(wave_axes, result, until=now)
        wave_axes.axvline(now, color="black", linewidth=1)
        wave_axes.set_title(f"{mode.label()} on both sides; time runs left to right — slowed down: one clock takes about "
                            f"{ANIMATION_FRAMES * FRAME_MILLISECONDS / 1000 / BITS_PER_BYTE:.1f} s here (1 us at 1 MHz)",
                            fontsize=9, loc="left")
        clocks = sum(1 for edge in sample_edges if edge <= now)
        register_axes.clear()
        register_axes.set_axis_off()
        controller, peripheral = steps[clocks]
        draw_register(register_axes, controller, 1.6, 0.9, BITS_PER_BYTE - clocks, "tab:blue", "tab:orange", "controller")
        draw_register(register_axes, peripheral, 7.6, 0.9, BITS_PER_BYTE - clocks, "tab:orange", "tab:blue", "peripheral")
        register_axes.set_xlim(0, 12)
        register_axes.set_ylim(0, 1.8)
        state = "done: the two bytes swapped" if clocks == BITS_PER_BYTE else f"{clocks}/8 bits moved each way"
        return [f"edge {min(max(0.0, now), float(len(result.edges))):4.1f}/{len(result.edges)}   {state}   controller 0x{controller:02X}, peripheral 0x{peripheral:02X}",
                "MSB first (assumed). The MISO byte is an assumed example. Simulated lines; no SPI device used."]

    return update, ANIMATION_FRAMES


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="SPI 신호·전이중·모드·전송 시간 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("signals", help="네 신호의 방향과 다른 이름")
    for name, help_text in (("exchange", "시프트 레지스터 맞바꿈"), ("mismatch", "모드 16가지 조합")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--send", default=f"0x{LECTURE_SEND_BYTE:02X}", help="컨트롤러가 MOSI로 보내는 바이트")
        command.add_argument("--reply", default=f"0x{ASSUMED_REPLY_BYTE:02X}", help="주변장치가 MISO로 보내는 바이트 (가정)")
    commands.add_parser("modes", help="CPOL·CPHA → 읽는 에지")
    wire = commands.add_parser("wire-time", help="클록·바이트 수 → 이론 전송 시간")
    wire.add_argument("--clock-hertz", type=float, nargs="+", default=list(DEFAULT_WIRE_CLOCKS))
    wire.add_argument("--bytes", type=int, nargs="+", default=list(DEFAULT_WIRE_BYTES))
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "한 바이트가 클록마다 맞바뀌는 모습 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def parse_byte(text: str) -> int:
    try:
        value = int(text, 0)
    except ValueError as error:
        raise ValueError(f"바이트는 0xAC, 0b10101100, 172처럼: {text!r}") from error
    return require_byte(value)


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "signals":
            print("\n".join(signals_report()))
        elif options.command_name == "exchange":
            print("\n".join(exchange_report(parse_byte(options.send), parse_byte(options.reply))))
        elif options.command_name == "modes":
            print("\n".join(modes_report()))
        elif options.command_name == "mismatch":
            print("\n".join(mismatch_report(parse_byte(options.send), parse_byte(options.reply))))
        elif options.command_name == "wire-time":
            print("\n".join(wire_time_report(options.clock_hertz, options.bytes)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_exchange_scene))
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
