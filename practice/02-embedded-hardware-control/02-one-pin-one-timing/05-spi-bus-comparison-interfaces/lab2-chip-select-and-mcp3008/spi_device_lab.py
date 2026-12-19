"""Lab 2: SPI에는 공통 주소가 없다 — CS로 고르기, 둘을 동시에 고르면, 장치마다 다른 프레임, MCP3008 세 바이트 해석,
'모두 0xFF'의 여러 원인 (본문 07, 08, 17, 18, 22절).

명령:
  select [--cs0 0|1] [--cs1 0|1] [--miso-idle pull-up|pull-down|floating]
        CS 레벨에 따라 누가 MISO를 구동하는가, 컨트롤러가 받은 세 바이트 (본문 07절)
  contention
        CS0과 CS1을 동시에 LOW로: 두 장치가 MISO를 함께 구동하면 (본문 07절)
  frames
        MCP3008·SPI 플래시·SPI 디스플레이(가정)가 각각 정한 명령·주소·데이터 구조 (본문 08절)
  mcp3008 [--channel N] [--volts V]
        채널 → 보낼 세 바이트 [1, (8+ch)<<4, 0] → 가상 MCP3008의 응답 → 10비트 코드 → 전압 (본문 17, 18절)
  decode [--received 0x00 0x02 0x34] [--reference-volts 3.3]
        받은 세 바이트에서 10비트 코드 복원. & 0x03을 빼면 어떻게 되는가 (본문 18절)
  faults [--miso-idle ...]
        같은 증상(모두 0xFF, 0x00, 엉뚱한 값)을 만드는 서로 다른 원인 (본문 22절 사례 B)
  explore [...] [--snapshot 파일.png]    채널·입력 전압·CS0·CS1·MISO 대기 레벨을 바꾸며 파형과 받은 바이트를 본다
  animate [--channel N] [--volts V] [--save 파일.gif]    24클록 동안 10비트 코드가 MISO로 모이는 모습을 느리게
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. SPI 장치 파일·GPIO·MCP3008에 접근하지 않는다. 본문 19절 코드는 저장하지 않았고 실행하지 않았다.
- 본문 값: 명령 [1, (8 + channel) << 4, 0] → 채널 0이면 [1, 128, 0], 가상 응답 [0x00, 0x02, 0x34] → 564, 10비트 0~1023(본문 18절).
- 데이터시트(Microchip MCP3008)로 확인할 값: 코드 = 1024 × Vin / Vref(1023에서 멈춤), 단일 입력·차동 입력 비트와 채널 쌍 표,
  응답 비트 배치(정해지지 않은 비트 → 널 비트 0 → B9~B0).
- 설명용 가정: 기준 전압 3.3V, 채널 입력 전압(채널 0 = 1.82V → 564), 정해지지 않은 응답 비트를 0으로 읽음(본문 18절 가상 응답과 같게),
  선택되지 않은 장치는 MISO를 놓음(high-Z, 데이터시트로 확인), MISO 대기 레벨(풀업이면 0xFF),
  SPI 플래시의 읽기 명령 0x03 + 24비트 주소(흔한 형식, 데이터시트로 확인)와 내용, 디스플레이의 명령/데이터 구분 핀(D/C)과 바이트 값.
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Mapping, Sequence

from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, Rectangle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-spi-signals-and-modes"))
import spi_mode_lab as mode_model  # noqa: E402  (Lab 1: 모드·파형 그리기)
from animation_tool import ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command, run_animate_command  # noqa: E402
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
BITS_PER_BYTE = 8
ADC_BITS = 10
ADC_MAXIMUM_CODE = 2 ** ADC_BITS - 1            # 1023 (본문 18절)
ADC_CHANNELS = 8                                # MCP3008 단일 입력 8채널 (본문 17절)
ASSUMED_REFERENCE_VOLTS = 3.3
ASSUMED_CHANNEL_VOLTS = (1.82, 0.6, 3.3, 0.5, 1.0, 1.5, 2.5, 3.0)     # 채널 0: 1024 × 1.82 / 3.3 → 564
SECOND_ADC_VOLTS = (0.9, 2.0, 0.1, 1.2, 2.2, 0.3, 1.7, 2.9)          # 같은 버스의 두 번째 MCP3008 입력 (가정)
LECTURE_RECEIVED = (0x00, 0x02, 0x34)           # 본문 18절 가상 응답
TRANSFER_BYTES = 3
NULL_BIT_POSITION = 13                          # 24비트 중 널 비트 위치 (0부터). 그 뒤 B9~B0 (데이터시트로 확인)
DIFFERENTIAL_PAIRS = ((0, 1), (1, 0), (2, 3), (3, 2), (4, 5), (5, 4), (6, 7), (7, 6))   # (IN+, IN−), 데이터시트로 확인
FLASH_READ_COMMAND = 0x03                       # 흔한 SPI 플래시 읽기 명령 (데이터시트로 확인)
ASSUMED_FLASH_ADDRESS = 0x001000
ASSUMED_FLASH_CONTENT = {0x001000: 0x48, 0x001001: 0x69}      # 나머지 주소는 지운 상태 0xFF로 둔다 (가정)
ERASED_FLASH_BYTE = 0xFF
ASSUMED_DISPLAY_COMMAND = 0x2C                  # 디스플레이 '픽셀 쓰기' 명령이라고 가정한 값
ANIMATION_FRAMES = 120


class MisoIdle(Enum):
    """아무도 MISO를 구동하지 않을 때 컨트롤러가 읽는 값 (보드·풀업에 따라 다르다)."""
    PULL_UP = "pull-up"
    PULL_DOWN = "pull-down"
    FLOATING = "floating"

    def bit(self) -> int | None:
        return {MisoIdle.PULL_UP: 1, MisoIdle.PULL_DOWN: 0, MisoIdle.FLOATING: None}[self]


def require_channel(channel: int) -> int:
    if isinstance(channel, bool) or not isinstance(channel, int) or not 0 <= channel < ADC_CHANNELS:
        raise ValueError(f"MCP3008 채널은 0~7의 정수: {channel!r}")
    return channel


def require_byte(value: int, name: str = "byte") -> int:
    return mode_model.require_byte(value, name)


# --- 본문 18절: MCP3008 명령과 코드 ---
def mcp3008_command(channel: int) -> list[int]:
    """[시작 비트, 단일 입력 1 + 채널 3비트를 위쪽 4비트에, 클록용 0] (본문 18절)."""
    return [1, (8 + require_channel(channel)) << 4, 0]


def mcp3008_code(received: Sequence[int]) -> int:
    """rx[1]의 아래 2비트(B9 B8)를 8칸 올리고 rx[2](B7~B0)를 붙인다 (본문 18절)."""
    if len(received) != TRANSFER_BYTES:
        raise ValueError(f"받은 바이트는 {TRANSFER_BYTES}개: {list(received)}")
    for value in received:
        require_byte(value, "received byte")
    return ((received[1] & 0x03) << 8) | received[2]


def code_to_volts(code: int, reference_volts: float = ASSUMED_REFERENCE_VOLTS) -> float:
    """Vin = 코드 × Vref / 1024 (데이터시트로 확인). 564는 Vref 3.3V이면 약 1.818V."""
    if isinstance(code, bool) or not isinstance(code, int) or not 0 <= code <= ADC_MAXIMUM_CODE:
        raise ValueError(f"10비트 코드는 0~1023: {code!r}")
    if isinstance(reference_volts, bool) or not reference_volts > 0:
        raise ValueError(f"기준 전압은 0보다 커야 한다: {reference_volts!r}")
    return code * reference_volts / (ADC_MAXIMUM_CODE + 1)


def volts_to_code(volts: float, reference_volts: float = ASSUMED_REFERENCE_VOLTS) -> int:
    """변환: floor(1024 × Vin / Vref), 0~1023 (데이터시트로 확인)."""
    return max(0, min(ADC_MAXIMUM_CODE, math.floor((ADC_MAXIMUM_CODE + 1) * volts / reference_volts + 1e-9)))


@dataclass(frozen=True)
class Mcp3008Request:
    started: bool
    single_ended: bool
    channel_bits: int


def parse_mcp3008_request(sent: Sequence[int]) -> Mcp3008Request:
    """MCP3008이 MOSI에서 읽는 것: 첫 1비트가 시작, 그다음 SGL/DIFF, D2 D1 D0 (본문 18절 형식의 3바이트 기준)."""
    started = bool(sent[0] & 0x01)
    return Mcp3008Request(started, bool(sent[1] & 0x80), (sent[1] >> 4) & 0x07)


@dataclass(frozen=True)
class SimulatedMcp3008:
    """가상 MCP3008. 실제 부품이 아니다. 채널 전압은 가정값."""
    channel_volts: tuple[float, ...] = ASSUMED_CHANNEL_VOLTS
    reference_volts: float = ASSUMED_REFERENCE_VOLTS
    undefined_bit: int = 0              # 정해지지 않은 응답 비트를 무엇으로 읽는가 (가정: 0, 본문 18절 가상 응답과 같게)

    def converted_code(self, request: Mcp3008Request) -> int:
        if request.single_ended:
            return volts_to_code(self.channel_volts[request.channel_bits], self.reference_volts)
        positive, negative = DIFFERENTIAL_PAIRS[request.channel_bits]
        return volts_to_code(max(0.0, self.channel_volts[positive] - self.channel_volts[negative]), self.reference_volts)

    def response_bits(self, sent: Sequence[int]) -> list[int | None]:
        """24비트 응답. 시작 비트가 없으면 아무것도 구동하지 않는다(None)."""
        request = parse_mcp3008_request(sent)
        if not request.started:
            return [None] * (len(sent) * BITS_PER_BYTE)
        code = self.converted_code(request)
        bits: list[int | None] = [self.undefined_bit] * NULL_BIT_POSITION + [0]
        bits += [(code >> (ADC_BITS - 1 - index)) & 1 for index in range(ADC_BITS)]
        return (bits + [None] * (len(sent) * BITS_PER_BYTE))[:len(sent) * BITS_PER_BYTE]     # 3바이트 뒤는 이 모델에서 구동하지 않음


@dataclass(frozen=True)
class SimulatedFlash:
    """가상 SPI 플래시: 0x03 + 24비트 주소, 그 뒤 클록마다 내용을 내보낸다 (흔한 형식, 가정)."""
    content: Mapping[int, int] = field(default_factory=lambda: dict(ASSUMED_FLASH_CONTENT))

    def response_bits(self, sent: Sequence[int]) -> list[int | None]:
        bits: list[int | None] = [None] * (4 * BITS_PER_BYTE)     # 명령·주소 동안은 구동하지 않음(가정)
        if len(sent) < 4 or sent[0] != FLASH_READ_COMMAND:
            return [None] * (len(sent) * BITS_PER_BYTE)
        address = (sent[1] << 16) | (sent[2] << 8) | sent[3]
        for offset in range(len(sent) - 4):
            value = self.content.get(address + offset, ERASED_FLASH_BYTE)
            bits += list(mode_model.bits_msb_first(value))
        return bits


@dataclass(frozen=True)
class SimulatedDisplay:
    """가상 SPI 디스플레이: 받기만 하고 MISO를 구동하지 않는다. 명령/데이터는 별도 D/C 핀으로 구분한다 (가정)."""

    def response_bits(self, sent: Sequence[int]) -> list[int | None]:
        return [None] * (len(sent) * BITS_PER_BYTE)


Peripheral = SimulatedMcp3008 | SimulatedFlash | SimulatedDisplay


@dataclass(frozen=True)
class BusDevice:
    name: str
    chip_select: int                    # CS0 → 0, CS1 → 1
    peripheral: Peripheral
    powered: bool = True


@dataclass(frozen=True)
class BusRead:
    selected: tuple[str, ...]
    bits: tuple[int | None, ...]
    contention_bits: int                # 두 장치가 서로 다른 값을 구동한 비트 수

    def received(self) -> tuple[int | None, ...]:
        values = []
        for start in range(0, len(self.bits), BITS_PER_BYTE):
            chunk = self.bits[start:start + BITS_PER_BYTE]
            values.append(None if any(bit is None for bit in chunk) else mode_model.bits_value([int(bit) for bit in chunk]))
        return tuple(values)


def bus_transfer(devices: Sequence[BusDevice], chip_select_levels: Sequence[int], sent: Sequence[int],
                 miso_idle: MisoIdle = MisoIdle.PULL_UP, miso_connected: bool = True) -> BusRead:
    """CS가 LOW(0)인 장치만 참여한다 (Active-Low, 본문 07절). 둘 이상이 서로 다른 값을 내면 그 비트는 정할 수 없다(None)."""
    for value in sent:
        require_byte(value, "sent byte")
    selected = [device for device in devices if chip_select_levels[device.chip_select] == 0]
    outputs = [device.peripheral.response_bits(sent) for device in selected if device.powered]
    bits: list[int | None] = []
    contention = 0
    for index in range(len(sent) * BITS_PER_BYTE):
        driven = {output[index] for output in outputs if output[index] is not None} if miso_connected else set()
        if len(driven) > 1:
            contention += 1
            bits.append(None)
        elif driven:
            bits.append(driven.pop())
        else:
            bits.append(miso_idle.bit())
    return BusRead(tuple(device.name for device in selected), tuple(bits), contention)


def lecture_bus(channel_volts: Sequence[float] = ASSUMED_CHANNEL_VOLTS, adc_powered: bool = True) -> list[BusDevice]:
    """CS0 = MCP3008, CS1 = SPI 디스플레이 (본문 07절의 'ADC와 디스플레이' 예)."""
    return [BusDevice("MCP3008", 0, SimulatedMcp3008(tuple(channel_volts)), adc_powered),
            BusDevice("display", 1, SimulatedDisplay())]


def hex_bytes(values: Sequence[int | None]) -> str:
    return " ".join("??" if value is None else f"{value:02X}" for value in values)


# --- 보고 ---
def select_report(chip_select_levels: Sequence[int], miso_idle: MisoIdle) -> list[str]:
    command = mcp3008_command(0)
    read = bus_transfer(lecture_bus(), chip_select_levels, command, miso_idle)
    selected = ", ".join(read.selected) or "nobody"
    lines = [f"CS0(MCP3008) = {'LOW' if chip_select_levels[0] == 0 else 'HIGH'}, CS1(display) = "
             f"{'LOW' if chip_select_levels[1] == 0 else 'HIGH'}, MISO 대기 레벨: {miso_idle.value}",
             f"  보낸 바이트 {hex_bytes(command)} → 선택된 장치: {selected}",
             f"  받은 바이트 {hex_bytes(read.received())}"]
    values = read.received()
    if all(value is not None for value in values) and read.selected == ("MCP3008",):
        lines.append(f"  10비트 코드 {mcp3008_code([int(value) for value in values])}")
    return lines + ["CS가 LOW인 장치만 대화에 참여한다. SPI에는 I²C 같은 공통 장치 주소가 없다: CS가 곧 '누구와'다 (본문 07, 08절)",
                    "디스플레이는 MISO를 쓰지 않으므로(가정) 디스플레이만 고르면 MISO는 대기 레벨 그대로다"]


def two_adc_bus() -> list[BusDevice]:
    return [BusDevice("MCP3008 #1", 0, SimulatedMcp3008()), BusDevice("MCP3008 #2", 1, SimulatedMcp3008(SECOND_ADC_VOLTS))]


def contention_report() -> list[str]:
    sent = mcp3008_command(0)
    read = bus_transfer(two_adc_bus(), (0, 0), sent)
    return [f"CS0과 CS1을 동시에 LOW로: {', '.join(read.selected)}가 함께 MISO를 구동",
            f"  받은 바이트 {hex_bytes(read.received())}, 서로 다른 값을 낸 비트 {read.contention_bits}개",
            "SPI MISO는 보통 푸시풀 출력이다. I²C(오픈 드레인, 0이 이김)와 달리 두 출력이 부딪히면 값을 정할 수 없고 큰 전류가 흐를 수 있다",
            "한 번에 CS 하나만 LOW로 만든다. 같은 버스의 장치가 선택되지 않았을 때 MISO를 놓는지 데이터시트로 확인한다 (본문 07절)"]


def frames_report() -> list[str]:
    flash_sent = [FLASH_READ_COMMAND, (ASSUMED_FLASH_ADDRESS >> 16) & 0xFF, (ASSUMED_FLASH_ADDRESS >> 8) & 0xFF,
                  ASSUMED_FLASH_ADDRESS & 0xFF, 0x00, 0x00]
    flash = bus_transfer([BusDevice("flash", 0, SimulatedFlash())], (0, 1), flash_sent)
    adc = bus_transfer(lecture_bus(), (0, 1), mcp3008_command(0))
    return ["같은 SPI 선, 장치마다 다른 '말'(본문 08절)",
            f"  MCP3008      보냄 {hex_bytes(mcp3008_command(0))}: 시작 비트, 단일 입력 + 채널 0, 클록용 0",
            f"               받음 {hex_bytes(adc.received())}: 마지막 10비트가 변환 결과 → 코드 {mcp3008_code([int(v) for v in adc.received()])}",
            f"  SPI 플래시   보냄 {hex_bytes(flash_sent)}: 읽기 명령 0x03, 메모리 주소 0x{ASSUMED_FLASH_ADDRESS:06X}(24비트), 더미 2바이트",
            f"               받음 {hex_bytes(flash.received())}: 주소를 보내는 동안은 의미 없음, 그 뒤 메모리 내용",
            f"  디스플레이   D/C LOW로 명령 0x{ASSUMED_DISPLAY_COMMAND:02X}, D/C HIGH로 픽셀 바이트들: 받기만 하고 MISO를 쓰지 않는다 (가정)",
            "'주소'라는 말이 같아도 플래시의 메모리 주소, ADC의 채널 번호, 센서의 레지스터 주소는 그 장치가 정한 데이터 필드다. I²C 장치 주소가 아니다",
            "배선과 클록을 맞춰도 데이터시트 없이 값을 읽을 수 없다. 플래시 명령·디스플레이 값은 흔한 형식을 빌린 가정이다"]


def mcp3008_report(channel: int, volts: float) -> list[str]:
    channel_volts = list(ASSUMED_CHANNEL_VOLTS)
    if not 0.0 <= volts <= ASSUMED_REFERENCE_VOLTS:
        raise ValueError(f"입력 전압은 0~{ASSUMED_REFERENCE_VOLTS}V (기준 전압을 넘기지 않는다): {volts}")
    channel_volts[require_channel(channel)] = volts
    command = mcp3008_command(channel)
    read = bus_transfer(lecture_bus(channel_volts), (0, 1), command)
    received = [int(value) for value in read.received()]
    code = mcp3008_code(received)
    return [f"채널 {channel}, 입력 {volts:g}V (가정), 기준 {ASSUMED_REFERENCE_VOLTS}V (가정)",
            f"  보낼 바이트: [1, (8 + {channel}) << 4, 0] = {command} = {hex_bytes(command)}",
            f"    두 번째 바이트 {command[1]:08b}: 단일 입력 비트 1, 채널 {channel:03b}, 나머지 0",
            f"  가상 MCP3008의 응답: {hex_bytes(received)} = {' '.join(f'{value:08b}' for value in received)}",
            f"  코드 = ((0x{received[1]:02X} & 0x03) << 8) | 0x{received[2]:02X} = {code}",
            f"  전압으로: {code} × {ASSUMED_REFERENCE_VOLTS} / 1024 = {code_to_volts(code):.4f}V (식은 데이터시트로 확인)",
            "564 같은 코드는 그 자체로 온도나 전압이 아니다. 기준 전압과 센서의 식을 알아야 물리량이 된다 (본문 18절)"]


def decode_report(received: Sequence[int], reference_volts: float) -> list[str]:
    code = mcp3008_code(received)
    unmasked = ((received[1] << 8) | received[2])
    source = " (본문 18절 가상 응답)" if tuple(received) == LECTURE_RECEIVED else ""
    lines = [f"받은 바이트 {hex_bytes(received)}{source}",
             f"  rx[1] & 0x03 = {received[1]:08b} & 00000011 = {received[1] & 0x03:02b} → 위 2비트 B9 B8",
             f"  << 8 → {(received[1] & 0x03) << 8},  | rx[2] (0x{received[2]:02X} = {received[2]}) → 코드 {code}",
             f"  기준 {reference_volts:g}V라면 약 {code_to_volts(code, reference_volts):.4f}V"]
    if unmasked != code:
        lines.append(f"  & 0x03을 빼면 {unmasked}: 10비트 범위(0~1023)를 넘는다. 정해지지 않은 비트까지 값으로 읽었다")
    else:
        lines.append("  이 응답은 위쪽 비트가 0이라 & 0x03이 없어도 같은 값이 나온다. 정해지지 않은 비트가 1로 읽히면 어떻게 되는지 "
                     "--received 0x00 0xFA 0x34로 해 본다")
    return lines


@dataclass(frozen=True)
class FaultCase:
    name: str
    description: str
    received: tuple[int | None, ...]
    meaning: str
    figure_text: str                    # 그림용 영어 설명


def fault_cases(miso_idle: MisoIdle = MisoIdle.PULL_UP) -> list[FaultCase]:
    command = mcp3008_command(0)
    cases = []

    def add(name: str, description: str, read: BusRead, meaning: str, figure_text: str) -> None:
        cases.append(FaultCase(name, description, read.received(), meaning, figure_text))

    bus = lecture_bus()
    add("normal", "MCP3008 선택, 배선 정상", bus_transfer(bus, (0, 1), command, miso_idle), "코드 564 (가정 입력 1.82V)",
        "ADC selected, wiring fine: code 564 (1.82 V assumed)")
    add("cs-not-connected", "CS0 선이 빠져 장치가 선택되지 않음", bus_transfer(bus, (1, 1), command, miso_idle), "아무도 MISO를 구동하지 않음",
        "CS0 wire missing: nobody drives MISO")
    add("miso-open", "MISO 선이 끊어짐", bus_transfer(bus, (0, 1), command, miso_idle, miso_connected=False), "장치는 답했지만 도착하지 않음",
        "MISO wire broken: the answer never arrives")
    add("adc-unpowered", "MCP3008 전원 없음", bus_transfer(lecture_bus(adc_powered=False), (0, 1), command, miso_idle),
        "장치가 동작하지 않음 (전원 없는 칩에 신호를 넣지 않는다)", "ADC has no power: it does not answer")
    add("wrong-command", "단일 입력 비트를 빠뜨림 [1, 0 << 4, 0]", bus_transfer(bus, (0, 1), [1, 0x00, 0], miso_idle),
        "차동 입력 CH0−CH1로 해석됨 (값은 나오지만 다른 측정)", "single-ended bit missing: CH0 - CH1 measured instead")
    flash_read = bus_transfer([BusDevice("flash", 0, SimulatedFlash())], (0, 1), [FLASH_READ_COMMAND, 0x00, 0x20, 0x00, 0x00, 0x00],
                              miso_idle)
    add("flash-erased", "플래시의 지운 영역을 정상적으로 읽음", flash_read, "정상 통신. 지운 플래시는 0xFF를 읽는 것이 맞다",
        "flash, erased area read correctly: 0xFF is the right answer")
    return cases


def faults_report(miso_idle: MisoIdle) -> list[str]:
    lines = [f"MISO 대기 레벨: {miso_idle.value} (아무도 구동하지 않을 때 컨트롤러가 읽는 값, 보드마다 다르다)"]
    for case in fault_cases(miso_idle):
        lines.append(f"  {case.name:<17} {hex_bytes(case.received):<18} {case.description} → {case.meaning}")
    return lines + ["'모두 0xFF'는 CS 미연결·MISO 단선·전원 없음·정상(지운 플래시)에서 모두 나온다. 0xFF 하나로 단선이라고 단정하지 않는다 (본문 22절 B)",
                    "확인 순서: 장치 전원·GND → CS가 실제로 LOW가 되는가 → MISO 연결 → 명령 프레임(데이터시트) → 해석"]


# --- 그림 ---
def draw_bus_waveform(axes: Axes, sent: Sequence[int], read: BusRead, chip_select_levels: Sequence[int], until: float | None = None) -> None:
    bit_count = len(sent) * BITS_PER_BYTE
    mode = mode_model.MODES[0]
    edges = mode_model.edge_directions(mode, bit_count)
    mosi_bits = [bit for value in sent for bit in mode_model.bits_msb_first(value)]
    mosi = mode_model.drive_line(mosi_bits, mode, edges)
    miso: list[int | None] = [read.bits[0]] + [read.bits[min(index // 2, bit_count - 1)] if index < 2 * bit_count else None
                                               for index in range(1, 2 * bit_count + 1)]
    intervals = 2 * bit_count + 1
    rows = (("CS0", 7.5, [1] + [chip_select_levels[0]] * intervals + [1], "tab:purple"),
            ("CS1", 6.0, [1] + [chip_select_levels[1]] * intervals + [1], "tab:pink"),
            ("SCLK", 4.5, [0] + [index % 2 for index in range(intervals)] + [0], "black"),
            ("MOSI", 3.0, [None, *mosi, None], "tab:blue"),
            ("MISO", 1.5, [None, *miso, None], "tab:orange"))
    for name, offset, levels, color in rows:
        mode_model.draw_levels(axes, offset, levels, color, until)
        axes.text(-1.3, offset + 0.4, name, ha="right", va="center", fontsize=9, color=color, fontweight="bold")
    for byte_index in range(1, len(sent)):
        axes.axvline(2 * BITS_PER_BYTE * byte_index + 0.5, color="gray", linestyle="--", linewidth=0.8)
    axes.set_xlim(-3.5, intervals + 1.5)
    axes.set_ylim(0.9, 8.7)
    axes.set_yticks([])
    axes.set_xticks([])


def draw_chip_select_bus(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    axes.add_patch(Rectangle((0.3, 1.0), 2.4, 4.6, facecolor="#dbe9f6", edgecolor="tab:blue"))
    axes.text(1.5, 5.8, "Controller", ha="center", fontweight="bold")
    for x, name, note in ((7.0, "MCP3008 (ADC)", "CS0"), (10.2, "Display (assumed)", "CS1")):
        axes.add_patch(Rectangle((x, 1.0), 2.4, 2.4, facecolor="#fde7d2", edgecolor="tab:orange"))
        axes.text(x + 1.2, 3.6, f"{name}\nselected by {note}", ha="center", fontsize=9)
    for y, name, color in ((5.0, "SCLK", "black"), (4.5, "MOSI", "tab:blue"), (4.0, "MISO", "tab:orange")):
        axes.plot([2.7, 8.2 if name == "MISO" else 11.4], [y, y], color=color, linewidth=2)
        axes.text(2.9, y + 0.1, name, fontsize=8, color=color)
        for x in ((8.2,) if name == "MISO" else (8.2, 11.4)):       # 디스플레이는 MISO를 쓰지 않는다 (가정)
            axes.plot([x, x], [y, 3.4], color=color, linewidth=0.8, alpha=0.6)
    axes.add_patch(FancyArrowPatch((2.7, 2.4), (7.0, 2.4), arrowstyle="-|>", mutation_scale=14, color="tab:purple", linewidth=2))
    axes.text(4.0, 2.5, "CS0 (LOW = talk to the ADC)", fontsize=8, color="tab:purple")
    axes.plot([2.7, 6.2, 6.2, 9.8, 9.8, 10.2], [1.6, 1.6, 0.6, 0.6, 1.6, 1.6], color="tab:pink", linewidth=2)
    axes.text(4.0, 1.7, "CS1 (LOW = talk to the display)", fontsize=8, color="tab:pink")
    table = ["CS0 LOW,  CS1 HIGH → ADC answers on MISO", "CS0 HIGH, CS1 LOW  → display listens (no MISO)",
             "CS0 HIGH, CS1 HIGH → nobody: MISO shows its idle level", "CS0 LOW,  CS1 LOW  → do not: two parts may drive MISO"]
    for row, text in enumerate(table):
        axes.text(0.3, -0.2 - row * 0.45, text, fontsize=9, family="monospace")
    axes.set_xlim(0, 13)
    axes.set_ylim(-2.0, 6.3)
    axes.set_title("Shared SCLK / MOSI / MISO, one CS line per peripheral (active LOW). No common address in SPI.", fontsize=10)
    return select_report((0, 1), MisoIdle.PULL_UP)[1:3] + select_report((1, 1), MisoIdle.PULL_UP)[2:3]


def draw_miso_contention(figure: Figure) -> list[str]:
    grid = figure.subplots(2, 1)
    sent = mcp3008_command(0)
    first_bits = SimulatedMcp3008().response_bits(sent)
    second_bits = SimulatedMcp3008(SECOND_ADC_VOLTS).response_bits(sent)
    read = bus_transfer(two_adc_bus(), (0, 0), sent)
    positions = list(range(24))
    for axes, (title, bits_list) in zip(grid, (("SPI: two push-pull outputs on MISO (CS0 and CS1 both LOW)",
                                                 (("ADC #1 drives", first_bits), ("ADC #2 drives", second_bits), ("controller reads", read.bits))),
                                                ("I2C for comparison: open drain, any device pulling LOW wins (wired AND)",
                                                 (("device A", [1, 0, 1, 1, 0, 1, 0, 0]), ("device B", [1, 1, 0, 1, 0, 0, 1, 0]),
                                                  ("bus reads", [1, 0, 0, 1, 0, 0, 0, 0]))))):
        for row, (label, bits) in enumerate(bits_list):
            for index, bit in enumerate(bits):
                if index >= len(positions):
                    break
                color = "lightgray" if bit is None else ("tab:green" if bit == 1 else "tab:blue")
                if label == "controller reads" and bit is None:
                    color = "tab:red"
                axes.add_patch(Rectangle((index, row), 0.92, 0.8, facecolor=color, alpha=0.45))
                axes.text(index + 0.46, row + 0.4, "?" if bit is None else str(bit), ha="center", va="center", fontsize=8)
            axes.text(-0.3, row + 0.4, label, ha="right", va="center", fontsize=8)
        axes.set_xlim(-6, 25)
        axes.set_ylim(3.2, -0.2)
        axes.set_axis_off()
        axes.set_title(title, fontsize=10, loc="left")
    grid[0].text(0, 3.1, "gray ? = not driven (bus idle level shows through), red ? = the two outputs disagree: value unknown, "
                 "large current may flow", fontsize=8)
    return contention_report()[:3]


def draw_byte_boxes(axes: Axes, y: float, values: Sequence[int], labels: Sequence[str], colors: Sequence[str], x: float = 0.0) -> None:
    for index, (value, label, color) in enumerate(zip(values, labels, colors)):
        axes.add_patch(Rectangle((x + index * 1.6, y), 1.5, 0.7, facecolor=color, alpha=0.35, edgecolor="gray"))
        axes.text(x + index * 1.6 + 0.75, y + 0.45, f"0x{value:02X}", ha="center", fontsize=9, family="monospace")
        axes.text(x + index * 1.6 + 0.75, y + 0.12, label, ha="center", fontsize=7)


def draw_device_defined_frames(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    command = mcp3008_command(0)
    axes.text(0, 6.3, "MCP3008 (ADC): start bit, single-ended + channel, then clocks", fontsize=10, fontweight="bold")
    draw_byte_boxes(axes, 5.4, command, ["start", "SGL + ch 0", "clocks"], ["tab:blue", "tab:green", "lightgray"])
    flash_sent = [FLASH_READ_COMMAND, 0x00, 0x10, 0x00, 0x00, 0x00]
    axes.text(0, 4.3, "SPI flash (common format, check the datasheet): command, 24-bit memory address, then data", fontsize=10,
              fontweight="bold")
    draw_byte_boxes(axes, 3.4, flash_sent, ["read cmd", "address", "address", "address", "data out", "data out"],
                    ["tab:blue", "tab:orange", "tab:orange", "tab:orange", "lightgray", "lightgray"])
    axes.text(0, 2.3, "SPI display (assumed): a D/C pin tells command from pixel data; nothing comes back on MISO", fontsize=10,
              fontweight="bold")
    draw_byte_boxes(axes, 1.4, [ASSUMED_DISPLAY_COMMAND, 0xF8, 0x00, 0xF8, 0x00], ["D/C LOW", "D/C HIGH", "D/C HIGH", "D/C HIGH",
                                                                                   "D/C HIGH"],
                    ["tab:blue", "tab:purple", "tab:purple", "tab:purple", "tab:purple"])
    axes.text(0, 0.4, "'Address' here is a field the peripheral defines (memory address, channel, register) — not an I2C device address.",
              fontsize=9, color="tab:red")
    axes.set_xlim(-0.3, 11)
    axes.set_ylim(0, 6.9)
    axes.set_title("Same SPI wires, different languages: each peripheral defines its own command / address / data", fontsize=11)
    return frames_report()[1:6]


def draw_mcp3008_transaction(figure: Figure) -> list[str]:
    axes = figure.subplots()
    command = mcp3008_command(0)
    read = bus_transfer(lecture_bus(), (0, 1), command)
    draw_bus_waveform(axes, command, read, (0, 1))
    notes = ((15, "start", "tab:blue", 3.0), (17, "SGL", "tab:green", 3.0), (19, "D2", "tab:green", 3.0), (21, "D1", "tab:green", 3.0),
             (23, "D0", "tab:green", 3.0), (27, "null 0", "gray", 1.5), (29, "B9", "tab:orange", 1.5), (31, "B8", "tab:orange", 1.5),
             (40, "B7 ... B0", "tab:orange", 1.5))
    for x, text, color, offset in notes:
        axes.text(x, offset + 1.05, text, ha="center", fontsize=8, color=color)
    received = read.received()
    for index, value in enumerate(received):
        axes.text(16 * index + 8, 0.3, f"rx[{index}] = 0x{value:02X}", ha="center", fontsize=9, family="monospace")
        axes.text(16 * index + 8, 9.0, f"tx[{index}] = 0x{command[index]:02X}", ha="center", fontsize=9, family="monospace")
    axes.set_ylim(-0.2, 9.5)
    axes.set_title("MCP3008 channel 0, Mode 0, 24 clocks: the 10-bit result arrives in the last 10 bits (input 1.82 V assumed)", fontsize=10)
    return mcp3008_report(0, ASSUMED_CHANNEL_VOLTS[0])[1:5]


def draw_mcp3008_bit_assembly(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    received = LECTURE_RECEIVED
    code = mcp3008_code(received)
    for byte_index, value in enumerate(received):
        for bit_index, bit in enumerate(mode_model.bits_msb_first(value)):
            used = (byte_index == 1 and bit_index >= 6) or byte_index == 2
            x = byte_index * 4.4 + bit_index * 0.5
            axes.add_patch(Rectangle((x, 4.0), 0.46, 0.6, facecolor="tab:orange" if used else "lightgray", alpha=0.5 if used else 0.4))
            axes.text(x + 0.23, 4.3, str(bit), ha="center", va="center", fontsize=9, family="monospace")
        axes.text(byte_index * 4.4 + 2.0, 4.85, f"rx[{byte_index}] = 0x{value:02X}", ha="center", fontsize=9)
    axes.text(4.4 + 2.0, 3.5, "& 0x03 keeps only B9 B8", ha="center", fontsize=9, color="tab:orange")
    for bit_index, bit in enumerate(format(code, "010b")):
        x = 3.4 + bit_index * 0.5
        axes.add_patch(Rectangle((x, 1.8), 0.46, 0.6, facecolor="tab:orange", alpha=0.5))
        axes.text(x + 0.23, 2.1, bit, ha="center", va="center", fontsize=9, family="monospace")
        axes.text(x + 0.23, 1.55, f"B{9 - bit_index}", ha="center", fontsize=7)
    axes.add_patch(FancyArrowPatch((6.9, 3.9), (4.0, 2.5), arrowstyle="-|>", mutation_scale=14, color="gray"))
    axes.add_patch(FancyArrowPatch((10.8, 3.9), (6.6, 2.5), arrowstyle="-|>", mutation_scale=14, color="gray"))
    axes.text(3.4, 0.9, f"(({received[1]:#04x} & 0x03) << 8) | {received[2]:#04x} = {code}    (10-bit code 0..1023; "
              f"about {code_to_volts(code):.3f} V if Vref = 3.3 V)", fontsize=10)
    axes.text(0, 5.5, "Virtual response from lecture section 18, not a measurement", fontsize=9, color="gray")
    axes.set_xlim(-0.3, 13.5)
    axes.set_ylim(0.5, 5.9)
    axes.set_title("Rebuilding the 10-bit ADC code from three received bytes", fontsize=11)
    return decode_report(received, ASSUMED_REFERENCE_VOLTS)[:4]


def draw_all_ff_diagnosis(figure: Figure) -> list[str]:
    axes = figure.subplots()
    cases = fault_cases(MisoIdle.PULL_UP)
    for row, case in enumerate(cases):
        for index, value in enumerate(case.received[:TRANSFER_BYTES]):
            color = "tab:red" if value == 0xFF else ("lightgray" if value is None else "tab:green")
            axes.add_patch(Rectangle((index * 1.3, row), 1.2, 0.8, facecolor=color, alpha=0.4))
            axes.text(index * 1.3 + 0.6, row + 0.4, "??" if value is None else f"{value:02X}", ha="center", va="center", fontsize=9,
                      family="monospace")
        axes.text(4.2, row + 0.4, case.figure_text, va="center", fontsize=9)
        axes.text(-0.2, row + 0.4, case.name, ha="right", va="center", fontsize=8)
    axes.set_xlim(-3.5, 16)
    axes.set_ylim(len(cases), -0.3)
    axes.set_axis_off()
    axes.set_title("Same symptom, different causes: received bytes with a MISO pull-up (red = 0xFF)", fontsize=11)
    return faults_report(MisoIdle.PULL_UP)[1:7]


FIGURES: dict[str, FigureEntry] = {
    "chip-select-bus": FigureEntry("07", "같은 선을 쓰는 두 장치 중 누구와 대화하는가?", draw_chip_select_bus, (11, 6), "display assumed"),
    "miso-contention": FigureEntry("07", "CS 둘을 동시에 LOW로 하면?", draw_miso_contention, (13, 5), "simulated outputs"),
    "device-defined-frames": FigureEntry("08", "SPI의 '주소'는 누가 정하는가?", draw_device_defined_frames, (11, 6),
                                         "flash and display formats assumed"),
    "mcp3008-transaction": FigureEntry("17, 18", "MCP3008의 24클록에는 무엇이 실려 있는가?", draw_mcp3008_transaction, (14, 5.5),
                                       "input voltage assumed, bit layout to check"),
    "mcp3008-bit-assembly": FigureEntry("18", "세 바이트에서 10비트 값을 어떻게 꺼내는가?", draw_mcp3008_bit_assembly, (11, 5),
                                        "virtual response from the lecture"),
    "all-ff-diagnosis": FigureEntry("22", "모두 0xFF면 단선인가?", draw_all_ff_diagnosis, (13, 4.5), "simulated cases"),
}


# --- explore ---
EXPLORE_CONTROLS = (
    ControlSpecification("channel", "MCP3008 channel", 0.0, 7.0, 0.0, 1.0),
    ControlSpecification("input-volts", "Input on that channel (V)", 0.0, ASSUMED_REFERENCE_VOLTS, ASSUMED_CHANNEL_VOLTS[0], 0.01),
    ControlSpecification("chip-select-0", "CS0 level (ADC)", 0.0, 1.0, 0.0, 1.0),
    ControlSpecification("chip-select-1", "CS1 level (2nd ADC)", 0.0, 1.0, 1.0, 1.0),
    ControlSpecification("miso-pull-up", "MISO pull-up 1 / down 0", 0.0, 1.0, 1.0, 1.0),
)
EXPLORE_TITLE = "SPI chip-select explorer: CS0 = MCP3008, CS1 = a second MCP3008 (assumed inputs); who drives MISO? (simulation)"


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    channel = int(values["channel"])
    channel_volts = list(ASSUMED_CHANNEL_VOLTS)
    channel_volts[channel] = values["input-volts"]
    levels = (int(values["chip-select-0"]), int(values["chip-select-1"]))
    idle = MisoIdle.PULL_UP if values["miso-pull-up"] >= 0.5 else MisoIdle.PULL_DOWN
    devices = [BusDevice("MCP3008", 0, SimulatedMcp3008(tuple(channel_volts))), BusDevice("2nd ADC", 1, SimulatedMcp3008(SECOND_ADC_VOLTS))]
    command = mcp3008_command(channel)
    read = bus_transfer(devices, levels, command, idle)
    wave_axes, byte_axes = plot_axes
    draw_bus_waveform(wave_axes, command, read, levels)
    wave_axes.set_title("Mode 0, 24 clocks; dashed lines separate the three bytes", fontsize=9, loc="left")
    received = read.received()
    byte_axes.set_axis_off()
    for index, value in enumerate(received):
        byte_axes.add_patch(Rectangle((index * 1.6, 0.2), 1.5, 0.6, facecolor="lightgray" if value is None else "tab:orange", alpha=0.4))
        byte_axes.text(index * 1.6 + 0.75, 0.5, "??" if value is None else f"0x{value:02X}", ha="center", va="center", fontsize=10)
    byte_axes.set_xlim(-0.2, 8)
    byte_axes.set_ylim(0, 1)
    byte_axes.set_title("Bytes the controller received", fontsize=9, loc="left")
    lines = [f"Sent     {hex_bytes(command)}", f"Selected {', '.join(read.selected) or 'nobody'}", f"Received {hex_bytes(received)}", ""]
    if read.contention_bits:
        lines += [f"Clash on {read.contention_bits} bits!", "Two outputs fight on MISO"]
    elif read.selected == ("MCP3008",) and all(value is not None for value in received):
        code = mcp3008_code([int(value) for value in received])
        lines += [f"Code     {code}", f"Volts    {code_to_volts(code):.3f} V", f"(true    {values['input-volts']:.3f} V)"]
    else:
        lines += ["No ADC result:", "MISO shows idle level" if not read.selected or read.selected == ("flash",) else ""]
    return lines + ["", "CS LOW = selected", "Only one CS LOW at a time"]


# --- animate ---
ANIMATION_CONTROLS = (
    ControlSpecification("channel", "MCP3008 channel", 0.0, 7.0, 0.0, 1.0),
    ControlSpecification("volts", "Input voltage (V)", 0.0, ASSUMED_REFERENCE_VOLTS, ASSUMED_CHANNEL_VOLTS[0], 0.01),
)
ANIMATION_TITLE = "MCP3008 read in slow motion: 24 clocks, the 10-bit code arrives at the end (simulation)"


def build_adc_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    channel = int(values["channel"])
    channel_volts = list(ASSUMED_CHANNEL_VOLTS)
    channel_volts[channel] = values["volts"]
    command = mcp3008_command(channel)
    read = bus_transfer(lecture_bus(channel_volts), (0, 1), command)
    bit_count = TRANSFER_BYTES * BITS_PER_BYTE
    wave_axes = figure.add_axes((0.08, 0.40, 0.88, 0.48))
    code_axes = figure.add_axes((0.08, 0.15, 0.88, 0.18))
    span = 2 * bit_count + 3.0

    def update(frame: int) -> list[str]:
        now = -1.0 + span * frame / (ANIMATION_FRAMES - 1)
        wave_axes.clear()
        draw_bus_waveform(wave_axes, command, read, (0, 1), until=now)
        wave_axes.axvline(now, color="black", linewidth=1)
        wave_axes.set_title(f"Channel {channel}, input {values['volts']:.2f} V (simulated); tx {hex_bytes(command)}", fontsize=9, loc="left")
        clocks = max(0, min(bit_count, int((now + 1) // 2)))
        received_bits = read.bits[:clocks]
        code_axes.clear()
        code_axes.set_axis_off()
        for index in range(bit_count):
            bit = received_bits[index] if index < clocks else None
            useful = index > NULL_BIT_POSITION
            color = "tab:orange" if useful and index < clocks else ("lightgray" if index >= clocks else "whitesmoke")
            code_axes.add_patch(Rectangle((index * 0.5, 0.3), 0.46, 0.5, facecolor=color, alpha=0.6, edgecolor="gray"))
            code_axes.text(index * 0.5 + 0.23, 0.55, "" if bit is None else str(bit), ha="center", va="center", fontsize=8)
        code_axes.set_xlim(-0.2, 12.5)
        code_axes.set_ylim(0, 1.2)
        code_axes.set_title("MISO bits so far (orange: the 10 result bits B9..B0)", fontsize=9, loc="left")
        if clocks == bit_count:
            code = mcp3008_code([int(value) for value in read.received()])
            state = f"done: rx {hex_bytes(read.received())} → code {code} → {code_to_volts(code):.3f} V"
        else:
            state = f"{clocks}/{bit_count} clocks"
        return [state, "Reference 3.3 V and input voltage are assumptions; bit layout from the MCP3008 datasheet (check). No hardware used."]

    return update, ANIMATION_FRAMES


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="SPI CS 선택·장치별 프레임·MCP3008 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    select = commands.add_parser("select", help="CS 레벨 → 누가 MISO를 구동하는가")
    select.add_argument("--cs0", type=int, choices=(0, 1), default=0)
    select.add_argument("--cs1", type=int, choices=(0, 1), default=1)
    select.add_argument("--miso-idle", choices=[idle.value for idle in MisoIdle], default=MisoIdle.PULL_UP.value)
    commands.add_parser("contention", help="CS 두 개를 동시에 LOW로")
    commands.add_parser("frames", help="장치마다 다른 명령·주소·데이터")
    adc = commands.add_parser("mcp3008", help="채널 → 명령 → 응답 → 코드 → 전압")
    adc.add_argument("--channel", type=int, default=0)
    adc.add_argument("--volts", type=float, default=ASSUMED_CHANNEL_VOLTS[0])
    decode = commands.add_parser("decode", help="받은 세 바이트 → 10비트 코드")
    decode.add_argument("--received", nargs="+", default=[f"0x{value:02X}" for value in LECTURE_RECEIVED])
    decode.add_argument("--reference-volts", type=float, default=ASSUMED_REFERENCE_VOLTS)
    faults = commands.add_parser("faults", help="같은 증상의 서로 다른 원인")
    faults.add_argument("--miso-idle", choices=[idle.value for idle in MisoIdle], default=MisoIdle.PULL_UP.value)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "MCP3008 24클록을 느리게 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "select":
            print("\n".join(select_report((options.cs0, options.cs1), MisoIdle(options.miso_idle))))
        elif options.command_name == "contention":
            print("\n".join(contention_report()))
        elif options.command_name == "frames":
            print("\n".join(frames_report()))
        elif options.command_name == "mcp3008":
            print("\n".join(mcp3008_report(options.channel, options.volts)))
        elif options.command_name == "decode":
            print("\n".join(decode_report([mode_model.parse_byte(text) for text in options.received], options.reference_volts)))
        elif options.command_name == "faults":
            print("\n".join(faults_report(MisoIdle(options.miso_idle))))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_adc_scene))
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
