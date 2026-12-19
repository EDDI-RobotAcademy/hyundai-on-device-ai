"""Lab 3: I²C는 두 선을 함께 쓴다 — 오픈 드레인, START·STOP, 7비트 주소와 R/W, ACK·NACK, 장치 주소 vs 레지스터 주소,
MPU-6050 WHO_AM_I 읽기, 주소 충돌 (본문 10~17, 21, 22, 25, 27절).

명령:
  address [--address 0x68]
        7비트 주소, 주소 뒤에 R/W를 붙인 첫 바이트(0xD0 쓰기, 0xD1 읽기). 라이브러리에는 7비트 주소를 넘긴다
  open-drain
        장치는 선을 LOW로 당기거나 놓기만 한다. 하나라도 당기면 LOW, 모두 놓으면 풀업이 HIGH (본문 11절)
  whoami [--ad0 low|high] [--address 0x68]
        본문 16절 9단계를 가상 버스에서 한 비트씩 만든다: START → 주소+W → ACK → 0x75 → ACK → Repeated START → 주소+R → ACK·데이터 → NACK·STOP
  scan
        가상 버스 구성별로 주소를 훑는다(0x08~0x77). 같은 주소의 장치 두 개는 목록에서 하나로 보인다
  conflict
        같은 주소 0x68에 장치 두 개: 둘 다 ACK하고, 데이터는 두 값의 AND가 된다 (본문 17절)
  nack
        ACK가 오지 않는 가상 사례: 주소 틀림, 8비트 주소를 넘김, 전원 없음, 풀업 없음 (본문 14절)
  explore [...] [--snapshot 파일.png]    읽을 주소·AD0·두 번째 장치·레지스터·풀업을 바꾸며 버스 파형과 결과를 본다
  animate [--ad0-level L] [--target-address A] [--save 파일.gif]
        WHO_AM_I 읽기를 SCL 한 클록씩 느리게: 지금 SDA를 누가 잡고 있는가
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. I²C 버스·GPIO·센서에 접근하지 않는다. 본문 21·22절 코드는 저장하지 않고 실행하지 않았다.
MPU-6050의 0x68/0x69, WHO_AM_I 0x75 → 0x68은 본문의 값이다(실제 제품은 데이터시트로 확인). 가상 온도 센서(0x48)와
충돌용 가상 장치 B(0x68, 0x75 → 0x3C)는 설명용 가정이다. 없는 레지스터를 읽으면 0x00을 준다는 것도 이 모델의 단순화다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
LARGEST_ADDRESS = 0x7F
FIRST_SCAN_ADDRESS = 0x08                       # 흔히 0x08~0x77을 훑는다 (예약 주소 제외). 라이브러리 문서로 확인
LAST_SCAN_ADDRESS = 0x77
MPU_ADDRESS_AD0_LOW = 0x68                      # 본문 13, 17절
MPU_ADDRESS_AD0_HIGH = 0x69
WHO_AM_I_REGISTER = 0x75                        # 본문 15, 16절
MPU_WHO_AM_I_VALUE = 0x68                       # 본문 16절: 정상 MPU-6050이면 보통 0x68
ASSUMED_TEMPERATURE_ADDRESS = 0x48              # 가상 온도 센서 (가정)
ASSUMED_TEMPERATURE_REGISTERS = {0x00: 0x19}    # 25°C를 정수로 준다고 가정
ASSUMED_DEVICE_B_REGISTERS = {WHO_AM_I_REGISTER: 0x3C}   # 충돌 예의 가상 장치 B (가정)
CONTROLLER = "controller"
RELEASED = "released (pull-up makes HIGH)"
ANIMATION_FRAMES = 140

EXPLORE_CONTROLS = (
    ControlSpecification("target-address", "Address to read (7-bit)", float(FIRST_SCAN_ADDRESS), float(LAST_SCAN_ADDRESS),
                         float(MPU_ADDRESS_AD0_LOW), 1.0),
    ControlSpecification("ad0-level", "MPU-6050 AD0 pin (0/1)", 0.0, 1.0, 0.0, 1.0),
    ControlSpecification("second-device-address", "Second device addr (0=none)", 0.0, float(LAST_SCAN_ADDRESS),
                         float(ASSUMED_TEMPERATURE_ADDRESS), 1.0),
    ControlSpecification("register", "Register to read", 0.0, 127.0, float(WHO_AM_I_REGISTER), 1.0),
    ControlSpecification("pull-up", "Pull-up resistors (0/1)", 0.0, 1.0, 1.0, 1.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("ad0-level", "MPU-6050 AD0 pin (0/1)", 0.0, 1.0, 0.0, 1.0),
    ControlSpecification("target-address", "Address to read (7-bit)", float(FIRST_SCAN_ADDRESS), float(LAST_SCAN_ADDRESS),
                         float(MPU_ADDRESS_AD0_LOW), 1.0),
)


# --- 본문 11절: 오픈 드레인 ---
class Drive(Enum):
    RELEASE = "release"
    PULL_LOW = "pull low"


class PullUp(Enum):
    PRESENT = "present"
    MISSING = "missing"


class BusLevel(Enum):
    LOW = 0
    HIGH = 1
    FLOATING = "floating"           # 아무도 당기지 않고 풀업도 없다: 값이 정해지지 않는다


def bus_level(drives: Sequence[Drive], pull_up: PullUp = PullUp.PRESENT) -> BusLevel:
    """하나라도 LOW로 당기면 LOW. 모두 놓으면 풀업이 있을 때만 HIGH (본문 11절)."""
    if any(drive is Drive.PULL_LOW for drive in drives):
        return BusLevel.LOW
    return BusLevel.HIGH if pull_up is PullUp.PRESENT else BusLevel.FLOATING


def open_drain_report() -> list[str]:
    lines = ["장치 A, 장치 B → 버스 (풀업 있음 / 없음)"]
    for first in Drive:
        for second in Drive:
            lines.append(f"  {first.value:<9} {second.value:<9} → {bus_level([first, second]).name:<5} / "
                         f"{bus_level([first, second], PullUp.MISSING).name}")
    return lines + ["장치는 3.3V를 밀어 올리지 않는다. 놓으면 풀업 저항이 HIGH를 만든다. 그래서 여러 장치가 같은 선을 써도 부딪히지 않는다 (본문 11, 27절)",
                    "풀업이 없으면 '모두 놓음'이 HIGH가 되지 않는다. START도 ACK 구분도 할 수 없다"]


# --- 본문 13절: 7비트 주소와 R/W ---
class Direction(Enum):
    WRITE = 0
    READ = 1


def require_address(address: int) -> None:
    if isinstance(address, bool) or not isinstance(address, int):
        raise ValueError(f"주소는 정수: {address!r}")
    if not 0 <= address <= LARGEST_ADDRESS:
        hint = f" (0x{address:02X}는 R/W까지 붙인 8비트 첫 바이트 같다. 7비트 주소는 0x{address >> 1:02X})" if address <= 0xFF else ""
        raise ValueError(f"7비트 주소는 0x00~0x7F: 0x{address:X}{hint}")


def address_byte(address: int, direction: Direction) -> int:
    """전송상의 첫 바이트 = 7비트 주소를 왼쪽으로 한 칸 + R/W (본문 13절)."""
    require_address(address)
    return (address << 1) | direction.value


def split_address_byte(first_byte: int) -> tuple[int, Direction]:
    if isinstance(first_byte, bool) or not isinstance(first_byte, int) or not 0 <= first_byte <= 0xFF:
        raise ValueError(f"첫 바이트는 0~255: {first_byte!r}")
    return first_byte >> 1, Direction(first_byte & 1)


def parse_address(text: str) -> int:
    try:
        return int(text, 0)
    except ValueError as error:
        raise ValueError(f"주소는 0x68 또는 104처럼: {text!r}") from error


def address_report(address: int) -> list[str]:
    require_address(address)
    write = address_byte(address, Direction.WRITE)
    read = address_byte(address, Direction.READ)
    return [f"7비트 주소 0x{address:02X} = {address:07b}",
            f"  쓰기 첫 바이트: {address:07b} + R/W 0 = {write:08b} = 0x{write:02X}",
            f"  읽기 첫 바이트: {address:07b} + R/W 1 = {read:08b} = 0x{read:02X}",
            "  I²C는 바이트를 MSB부터 보낸다 (UART는 LSB부터였다: Lab 1). 그다음 9번째 클록이 ACK/NACK이다",
            f"MicroPython·Linux SMBus 라이브러리에는 7비트 주소 0x{address:02X}를 넘긴다. 0x{write:02X}를 넘기면 다른(또는 없는) 주소다 (본문 13절)"]


# --- 가상 장치와 버스 ---
class Power(Enum):
    ON = "on"
    OFF = "off"


@dataclass(frozen=True)
class SimulatedDevice:
    """가상 I²C 주변장치. 주소가 맞으면 ACK하고, 레지스터 번호를 받은 뒤 읽으면 그 값을 낸다(없는 레지스터는 0x00, 모델 단순화)."""
    name: str
    address: int
    registers: Mapping[int, int] = field(default_factory=dict)
    power: Power = Power.ON

    def __post_init__(self) -> None:
        require_address(self.address)
        object.__setattr__(self, "registers", dict(self.registers))     # 바깥에서 넘긴 dict를 바꿔도 장치가 변하지 않게

    def register_value(self, register: int) -> int:
        return self.registers.get(register, 0x00)


class AddressPin(Enum):
    LOW = 0
    HIGH = 1


def mpu6050(ad0: AddressPin = AddressPin.LOW, power: Power = Power.ON) -> SimulatedDevice:
    address = MPU_ADDRESS_AD0_HIGH if ad0 is AddressPin.HIGH else MPU_ADDRESS_AD0_LOW
    return SimulatedDevice("MPU-6050", address, {WHO_AM_I_REGISTER: MPU_WHO_AM_I_VALUE}, power)


def temperature_sensor() -> SimulatedDevice:
    return SimulatedDevice("temp sensor (assumed)", ASSUMED_TEMPERATURE_ADDRESS, ASSUMED_TEMPERATURE_REGISTERS)


def device_b(address: int = MPU_ADDRESS_AD0_LOW) -> SimulatedDevice:
    return SimulatedDevice("device B (assumed)", address, ASSUMED_DEVICE_B_REGISTERS)


class EventKind(Enum):
    START = "START"
    REPEATED_START = "Sr"
    STOP = "STOP"
    BYTE = "byte"
    ACK = "ACK"
    NACK = "NACK"


@dataclass(frozen=True)
class BusEvent:
    kind: EventKind
    driver: str                      # 이 구간에 SDA를 잡는 쪽 (NACK·놓음은 풀업이 HIGH를 만든다)
    value: int = 0
    note: str = ""
    step: int = 0                    # 본문 16절 단계 번호 (해당할 때)


class Outcome(Enum):
    COMPLETED = "completed"
    ADDRESS_NACK = "no ACK for the address"
    BUS_NOT_HIGH = "bus never goes HIGH (no pull-up)"


@dataclass(frozen=True)
class Transaction:
    events: tuple[BusEvent, ...]
    data: bytes
    outcome: Outcome
    responders: tuple[str, ...]


def responders_for(devices: Sequence[SimulatedDevice], address: int) -> list[SimulatedDevice]:
    return [device for device in devices if device.address == address and device.power is Power.ON]


def read_register(devices: Sequence[SimulatedDevice], address: int, register: int, count: int = 1,
                  pull_up: PullUp = PullUp.PRESENT) -> Transaction:
    """본문 16절 흐름: START, 주소+W, ACK, 레지스터, ACK, Repeated START, 주소+R, ACK, 데이터…, NACK, STOP.
    같은 주소의 장치가 여럿이면 모두 응답하고, 데이터 비트는 선 위에서 AND가 된다(오픈 드레인)."""
    require_address(address)
    if isinstance(register, bool) or not isinstance(register, int) or not 0 <= register <= 0xFF:
        raise ValueError(f"레지스터 번호는 0~255: {register!r}")
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError(f"읽을 바이트 수는 1 이상: {count!r}")
    if pull_up is PullUp.MISSING:
        return Transaction((), b"", Outcome.BUS_NOT_HIGH, ())
    responders = responders_for(devices, address)
    names = tuple(device.name for device in responders)
    answer = " + ".join(names)
    events = [BusEvent(EventKind.START, CONTROLLER, step=1),
              BusEvent(EventKind.BYTE, CONTROLLER, address_byte(address, Direction.WRITE), f"0x{address:02X}+W", 2)]
    if not responders:
        events += [BusEvent(EventKind.NACK, RELEASED, note="NACK: no device", step=3), BusEvent(EventKind.STOP, CONTROLLER)]
        return Transaction(tuple(events), b"", Outcome.ADDRESS_NACK, names)
    events += [BusEvent(EventKind.ACK, answer, step=3),
               BusEvent(EventKind.BYTE, CONTROLLER, register, f"reg 0x{register:02X}", 4),
               BusEvent(EventKind.ACK, answer, step=5),
               BusEvent(EventKind.REPEATED_START, CONTROLLER, step=6),
               BusEvent(EventKind.BYTE, CONTROLLER, address_byte(address, Direction.READ), f"0x{address:02X}+R", 7),
               BusEvent(EventKind.ACK, answer, step=8)]
    data = []
    for offset in range(count):
        value = 0xFF
        for device in responders:
            value &= device.register_value((register + offset) & 0xFF)      # 오픈 드레인: 누구든 0이면 0
        data.append(value)
        events.append(BusEvent(EventKind.BYTE, answer, value, f"data 0x{value:02X}", 8))
        last = offset == count - 1
        events.append(BusEvent(EventKind.NACK, RELEASED, step=9) if last else BusEvent(EventKind.ACK, CONTROLLER, step=8))
    events.append(BusEvent(EventKind.STOP, CONTROLLER, step=9))
    return Transaction(tuple(events), bytes(data), Outcome.COMPLETED, names)


def scan(devices: Sequence[SimulatedDevice], pull_up: PullUp = PullUp.PRESENT) -> list[int]:
    """주소마다 START + 주소+W를 보내고 ACK가 온 주소 목록 (i2c.scan()이 하는 일의 단순화)."""
    if pull_up is PullUp.MISSING:
        return []
    return [address for address in range(FIRST_SCAN_ADDRESS, LAST_SCAN_ADDRESS + 1) if responders_for(devices, address)]


def hex_list(addresses: Sequence[int]) -> str:
    return str([f"0x{address:02x}" for address in addresses])


def whoami_report(ad0: AddressPin, address: int) -> list[str]:
    devices = [mpu6050(ad0), temperature_sensor()]
    transaction = read_register(devices, address, WHO_AM_I_REGISTER)
    lines = [f"가상 버스: MPU-6050(AD0 {ad0.name} → 0x{devices[0].address:02X}), 가상 온도 센서 0x{ASSUMED_TEMPERATURE_ADDRESS:02X}. "
             f"0x{address:02X}의 레지스터 0x{WHO_AM_I_REGISTER:02X}를 읽는다"]
    for event in transaction.events:
        what = {EventKind.BYTE: f"{event.note:<12} {event.value:08b}", EventKind.ACK: "ACK  (SDA LOW)",
                EventKind.NACK: "NACK (SDA HIGH)"}.get(event.kind, event.kind.value)
        lines.append(f"  {'단계 ' + str(event.step) if event.step else '':<5} {what:<26} SDA: {event.driver}")
    if transaction.outcome is Outcome.COMPLETED:
        lines.append(f"결과: WHO_AM_I: 0x{transaction.data[0]:02X} (시뮬레이션. 본문 21·22절 출력 예와 같은 값이지만 장비에서 잰 것이 아니다)")
    else:
        lines.append(f"결과: {transaction.outcome.value} → 라이브러리는 보통 오류(예외)를 낸다")
    return lines + ["0x68은 장치 주소, 0x75는 그 장치 안의 레지스터 주소, 1은 읽을 바이트 수다 (본문 15, 21절)"]


@dataclass(frozen=True)
class BusSetup:
    name: str
    devices: tuple[SimulatedDevice, ...]
    pull_up: PullUp = PullUp.PRESENT


SCAN_SETUPS = (
    BusSetup("MPU-6050 (AD0 low) + temp sensor", (mpu6050(), temperature_sensor())),
    BusSetup("MPU-6050 (AD0 high) + temp sensor", (mpu6050(AddressPin.HIGH), temperature_sensor())),
    BusSetup("MPU-6050 without power + temp sensor", (mpu6050(power=Power.OFF), temperature_sensor())),
    BusSetup("two devices at 0x68 + temp sensor", (mpu6050(), device_b(), temperature_sensor())),
    BusSetup("no pull-up resistors", (mpu6050(), temperature_sensor()), PullUp.MISSING),
)


def scan_report() -> list[str]:
    lines = [f"가상 버스마다 0x{FIRST_SCAN_ADDRESS:02X}~0x{LAST_SCAN_ADDRESS:02X}를 훑는다 (시뮬레이션)"]
    for setup in SCAN_SETUPS:
        found = scan(setup.devices, setup.pull_up)
        lines.append(f"  {setup.name:<38} 장치 {len(setup.devices)}개 → 발견된 주소: {hex_list(found)}")
    return lines + ["주소 목록은 '그 주소에서 누군가 ACK했다'만 알려 준다. 같은 주소의 장치가 둘이어도 하나로 보인다 (본문 17절)",
                    "풀업이 없으면 이 모델은 아무것도 찾지 못한다. 실제 증상은 회로에 따라 다르므로 측정으로 확인한다"]


def conflict_report() -> list[str]:
    alone_a = read_register([mpu6050()], MPU_ADDRESS_AD0_LOW, WHO_AM_I_REGISTER)
    alone_b = read_register([device_b()], MPU_ADDRESS_AD0_LOW, WHO_AM_I_REGISTER)
    both = read_register([mpu6050(), device_b()], MPU_ADDRESS_AD0_LOW, WHO_AM_I_REGISTER)
    fixed = read_register([mpu6050(AddressPin.HIGH), device_b()], MPU_ADDRESS_AD0_HIGH, WHO_AM_I_REGISTER)
    acknowledged = [event.driver for event in both.events if event.kind is EventKind.ACK][0]
    return [f"0x68 레지스터 0x75: MPU-6050만 → 0x{alone_a.data[0]:02X} ({alone_a.data[0]:08b}), 장치 B만 → 0x{alone_b.data[0]:02X} "
            f"({alone_b.data[0]:08b})",
            f"  둘 다 0x68: ACK는 정상으로 보임({acknowledged}). 읽은 값 0x{both.data[0]:02X} ({both.data[0]:08b}) = 두 값의 AND",
            f"  MPU-6050의 AD0를 HIGH로 → 0x69에서 0x{fixed.data[0]:02X}, 장치 B는 0x68에 그대로",
            "ACK가 왔다고 값이 맞는 것은 아니다. 주소 선택 핀, 별도 버스, I²C 멀티플렉서를 검토한다 (본문 14, 17절)"]


@dataclass(frozen=True)
class NackCase:
    name: str
    devices: tuple[SimulatedDevice, ...]
    address: int
    pull_up: PullUp = PullUp.PRESENT


NACK_CASES = (
    NackCase("wiring and address right", (mpu6050(),), MPU_ADDRESS_AD0_LOW),
    NackCase("AD0 is HIGH but code reads 0x68", (mpu6050(AddressPin.HIGH),), MPU_ADDRESS_AD0_LOW),
    NackCase("MPU-6050 has no power", (mpu6050(power=Power.OFF),), MPU_ADDRESS_AD0_LOW),
    NackCase("no pull-up resistors", (mpu6050(),), MPU_ADDRESS_AD0_LOW, PullUp.MISSING),
)


def nack_report() -> list[str]:
    lines = ["ACK가 오지 않을 때 (본문 14절의 원인 목록 일부를 가상 버스로)"]
    for case in NACK_CASES:
        transaction = read_register(case.devices, case.address, WHO_AM_I_REGISTER, pull_up=case.pull_up)
        result = f"0x{transaction.data[0]:02X}" if transaction.data else transaction.outcome.value
        lines.append(f"  {case.name:<34} 0x{case.address:02X} 읽기 → {result}")
    try:
        require_address(address_byte(MPU_ADDRESS_AD0_LOW, Direction.WRITE))
    except ValueError as error:
        lines.append(f"  8비트 첫 바이트 0xD0을 주소로 넘김    → 이 도구는 거절: {error}")
    return lines + ["배선(SDA↔SDA, SCL↔SCL)·GND·신호 전압·장치 준비 상태도 같은 증상을 낸다. 코드보다 전원·배선부터 본다 (본문 14, 24절)"]


# --- 파형 ---
@dataclass(frozen=True)
class Waveform:
    """반 클록 단위의 구간들. times[i]부터 times[i + 1]까지 SCL = scl[i], SDA = sda[i], 그때 SDA를 잡은 쪽 = drivers[i]."""
    times: np.ndarray
    scl: np.ndarray
    sda: np.ndarray
    drivers: tuple[str, ...]
    labels: tuple[tuple[float, float, str, int], ...]      # (시작, 끝, 글자, 본문 16절 단계)


def waveform(events: Sequence[BusEvent]) -> Waveform:
    segments: list[tuple[float, int, int, str]] = [(2.0, 1, 1, "idle")]
    labels = []
    clock = 2.0
    for event in events:
        start = clock
        if event.kind is EventKind.START:
            pieces = [(1.0, 1, 1, CONTROLLER), (1.0, 1, 0, CONTROLLER), (1.0, 0, 0, CONTROLLER)]
        elif event.kind is EventKind.REPEATED_START:
            pieces = [(1.0, 0, 1, CONTROLLER), (1.0, 1, 1, CONTROLLER), (1.0, 1, 0, CONTROLLER), (1.0, 0, 0, CONTROLLER)]
        elif event.kind is EventKind.STOP:
            pieces = [(1.0, 0, 0, CONTROLLER), (1.0, 1, 0, CONTROLLER), (1.0, 1, 1, CONTROLLER), (1.0, 1, 1, "idle")]
        else:
            bits = [(event.value >> (7 - index)) & 1 for index in range(8)] if event.kind is EventKind.BYTE else \
                [0 if event.kind is EventKind.ACK else 1]
            pieces = [piece for bit in bits for piece in ((1.0, 0, bit, event.driver), (2.0, 1, bit, event.driver), (1.0, 0, bit, event.driver))]
        segments += pieces
        clock += sum(piece[0] for piece in pieces)
        text = event.note or event.kind.value
        labels.append((start, clock, text, event.step))
    segments.append((2.0, 1, 1, "idle"))
    durations = np.array([segment[0] for segment in segments])
    times = np.concatenate([[0.0], np.cumsum(durations)])
    return Waveform(times, np.array([segment[1] for segment in segments]), np.array([segment[2] for segment in segments]),
                    tuple(segment[3] for segment in segments), tuple(labels))


def driver_color(driver: str) -> str:
    if driver == CONTROLLER:
        return "tab:blue"
    if driver in ("idle", RELEASED):
        return "tab:gray"
    return "tab:orange"


def draw_waveform(axes: Axes, wave: Waveform, until: float | None = None, show_steps: bool = True) -> None:
    end = wave.times[-1] if until is None else until
    for index in range(len(wave.scl)):
        left, right = wave.times[index], min(wave.times[index + 1], end)
        if left >= end:
            break
        axes.plot([left, right], [2.2 + wave.scl[index]] * 2, color="black", linewidth=1.5)
        axes.plot([left, right], [wave.sda[index]] * 2, color=driver_color(wave.drivers[index]), linewidth=2.2)
        if index + 1 < len(wave.scl) and wave.times[index + 1] < end:
            axes.plot([right, right], [2.2 + wave.scl[index], 2.2 + wave.scl[index + 1]], color="black", linewidth=1.5)
            axes.plot([right, right], [wave.sda[index], wave.sda[index + 1]], color="gray", linewidth=1)
    for number, (start, stop, text, step) in enumerate(wave.labels):
        if start >= end:
            break
        axes.axvline(start, color="gray", linewidth=0.5, alpha=0.5)
        axes.text((start + stop) / 2, 1.45 if number % 2 == 0 else 1.2, text, ha="center", fontsize=7)   # 짧은 구간끼리 겹치지 않게
        if show_steps and step:
            axes.text((start + stop) / 2, 1.75, f"({step})", ha="center", fontsize=7, color="tab:purple")
    axes.set_yticks([0.5, 2.7], ["SDA", "SCL"])
    axes.set_ylim(-0.3, 3.5)
    axes.set_xlim(0, wave.times[-1])
    axes.set_xticks([])


# --- 그림 ---
def draw_open_drain_wired_and(figure: Figure) -> list[str]:
    rows = figure.subplots(4, 1, sharex=True)
    slots = np.arange(9)
    device_a = [Drive.RELEASE, Drive.PULL_LOW, Drive.PULL_LOW, Drive.RELEASE, Drive.RELEASE, Drive.RELEASE, Drive.PULL_LOW,
                Drive.RELEASE, Drive.RELEASE]
    device_b_drives = [Drive.RELEASE, Drive.RELEASE, Drive.PULL_LOW, Drive.PULL_LOW, Drive.RELEASE, Drive.RELEASE, Drive.RELEASE,
                       Drive.RELEASE, Drive.PULL_LOW]
    for axes, drives, title in ((rows[0], device_a, "device A: pull low (1) / release (0)"),
                                (rows[1], device_b_drives, "device B: pull low (1) / release (0)")):
        axes.step(slots, [1 if drive is Drive.PULL_LOW else 0 for drive in drives], where="post", color="tab:orange")
        axes.set_title(title, fontsize=9, loc="left")
        axes.set_yticks([0, 1])
    with_pull_up = [bus_level([first, second]) for first, second in zip(device_a, device_b_drives)]
    rows[2].step(slots, [level.value for level in with_pull_up], where="post", color="tab:blue", linewidth=2)
    rows[2].set_title("bus line WITH pull-up: LOW if anyone pulls (wired-AND)", fontsize=9, loc="left")
    rows[2].set_yticks([0, 1], ["LOW", "HIGH"])
    without = [bus_level([first, second], PullUp.MISSING) for first, second in zip(device_a, device_b_drives)]
    for slot, level in enumerate(without):
        if level is BusLevel.FLOATING:
            rows[3].axvspan(slot, slot + 1, color="tab:red", alpha=0.15)
            rows[3].text(slot + 0.5, 0.5, "?", ha="center", va="center", color="tab:red")
        else:
            rows[3].plot([slot, slot + 1], [0, 0], color="tab:blue", linewidth=2)
    rows[3].set_title("bus line WITHOUT pull-up: nobody makes HIGH (red = undefined)", fontsize=9, loc="left")
    rows[3].set_yticks([0, 1], ["LOW", "HIGH"])
    rows[3].set_xlabel("Time slot")
    for axes in rows:
        axes.set_ylim(-0.2, 1.2)
        axes.grid(alpha=0.3)
    return open_drain_report()[1:5]


def draw_start_stop_conditions(figure: Figure) -> list[str]:
    axes = figure.subplots()
    events = [BusEvent(EventKind.START, CONTROLLER), BusEvent(EventKind.BYTE, CONTROLLER, address_byte(0x68, Direction.WRITE), "0x68+W"),
              BusEvent(EventKind.ACK, "MPU-6050"), BusEvent(EventKind.STOP, CONTROLLER)]
    wave = waveform(events)
    draw_waveform(axes, wave, show_steps=False)
    start_edge = wave.labels[0][0] + 1
    stop_edge = wave.labels[-1][0] + 2
    for moment, text in ((start_edge, "START:\nSDA falls while SCL is HIGH"), (stop_edge, "STOP:\nSDA rises while SCL is HIGH")):
        axes.annotate(text, (moment, 0.5), xytext=(moment + (3 if moment < 10 else -14), 2.0), fontsize=8,
                      arrowprops={"arrowstyle": "->", "color": "tab:red"})
    axes.text(wave.labels[1][0] + 8, -0.25, "data bits: SDA changes only while SCL is LOW, is stable while SCL is HIGH", fontsize=8)
    axes.set_title("I²C START, one address byte (MSB first) + ACK, STOP. Blue = controller drives SDA, orange = device",
                   fontsize=10)
    return ["START: SCL HIGH일 때 SDA HIGH→LOW, STOP: SCL HIGH일 때 SDA LOW→HIGH (본문 12절)",
            "데이터 비트는 SCL이 HIGH인 동안 바뀌지 않는다. START·STOP은 의도된 예외다"]


def draw_address_byte(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    rows = ((Direction.WRITE, 1.4), (Direction.READ, 0.2))
    for direction, y in rows:
        value = address_byte(MPU_ADDRESS_AD0_LOW, direction)
        bits = [(value >> (7 - index)) & 1 for index in range(8)]
        for index, bit in enumerate(bits):
            color = "tab:blue" if index < 7 else "tab:green"
            axes.add_patch(FancyBboxPatch((index, y), 0.9, 0.7, boxstyle="round,pad=0.02", facecolor=color, alpha=0.3))
            axes.text(index + 0.45, y + 0.35, str(bit), ha="center", va="center", fontsize=14)
        axes.add_patch(FancyBboxPatch((8.2, y), 1.2, 0.7, boxstyle="round,pad=0.02", facecolor="tab:orange", alpha=0.3))
        axes.text(8.8, y + 0.35, "ACK 0", ha="center", va="center", fontsize=10)
        axes.text(9.8, y + 0.35, f"first byte = 0x{value:02X} ({direction.name.lower()})", va="center", fontsize=11)
    for index in range(7):
        axes.text(index + 0.45, 2.3, f"A{6 - index}", ha="center", fontsize=9)
    axes.text(7.45, 2.3, "R/W", ha="center", fontsize=9)
    axes.text(8.8, 2.3, "9th clock", ha="center", fontsize=9)
    axes.text(3.2, 2.65, "7-bit address 0x68 = 110 1000", ha="center", fontsize=11, color="tab:blue")
    axes.set_xlim(-0.2, 14)
    axes.set_ylim(0, 3)
    axes.set_title("Pass 0x68 to the library. 0xD0 / 0xD1 are address + R/W on the wire, not the address", fontsize=11)
    return address_report(MPU_ADDRESS_AD0_LOW)[1:3]


def draw_whoami_transaction(figure: Figure) -> list[str]:
    axes = figure.subplots()
    transaction = read_register([mpu6050(), temperature_sensor()], MPU_ADDRESS_AD0_LOW, WHO_AM_I_REGISTER)
    draw_waveform(axes, waveform(transaction.events))
    axes.set_title("Reading MPU-6050 WHO_AM_I (section 16 steps in purple). Blue = controller drives SDA, orange = MPU-6050, "
                   "gray = released", fontsize=9)
    return [f"단계 {event.step}: {event.note or event.kind.value} ({event.driver})" for event in transaction.events[:3]] + \
        [f"읽은 값 0x{transaction.data[0]:02X}"]


def draw_address_conflict(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    values = (("MPU-6050 alone", MPU_WHO_AM_I_VALUE), ("device B alone (assumed)", ASSUMED_DEVICE_B_REGISTERS[WHO_AM_I_REGISTER]),
              ("both at 0x68: what the bus shows", MPU_WHO_AM_I_VALUE & ASSUMED_DEVICE_B_REGISTERS[WHO_AM_I_REGISTER]))
    for row, (label, value) in enumerate(values):
        y = 2.4 - row * 1.0
        for index in range(8):
            bit = (value >> (7 - index)) & 1
            differs = ((MPU_WHO_AM_I_VALUE ^ ASSUMED_DEVICE_B_REGISTERS[WHO_AM_I_REGISTER]) >> (7 - index)) & 1
            axes.add_patch(FancyBboxPatch((index, y), 0.9, 0.7, boxstyle="round,pad=0.02",
                                          facecolor="tab:red" if differs and row == 2 else ("tab:orange" if row < 2 else "tab:blue"),
                                          alpha=0.3))
            axes.text(index + 0.45, y + 0.35, str(bit), ha="center", va="center", fontsize=13)
        axes.text(8.3, y + 0.35, f"0x{value:02X}  {label}", va="center", fontsize=11)
    axes.text(0, -0.2, "Both devices ACK, so the controller sees nothing wrong. Where they disagree (red), a 0 wins: open drain.",
              fontsize=10)
    axes.set_xlim(-0.2, 15)
    axes.set_ylim(-0.4, 3.3)
    axes.set_title("Two devices answer at 0x68, register 0x75", fontsize=11)
    return conflict_report()[:2]


def draw_device_vs_register_address(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    axes.plot([0.5, 11.5], [4.2, 4.2], color="tab:blue", linewidth=2)
    axes.plot([0.5, 11.5], [3.8, 3.8], color="black", linewidth=2)
    axes.text(0.3, 4.2, "SDA", ha="right", va="center", fontsize=9)
    axes.text(0.3, 3.8, "SCL", ha="right", va="center", fontsize=9)
    axes.add_patch(FancyBboxPatch((0.6, 4.6), 2.4, 1.0, boxstyle="round,pad=0.05", facecolor="tab:blue", alpha=0.2))
    axes.text(1.8, 5.1, "Raspberry Pi\n(controller)", ha="center", va="center", fontsize=9)
    axes.plot([1.3, 1.3], [4.2, 4.6], color="tab:blue")
    axes.plot([2.3, 2.3], [3.8, 4.6], color="black")
    for x, name, address, highlight in ((4.0, "temp sensor\n(assumed)", ASSUMED_TEMPERATURE_ADDRESS, False),
                                        (7.5, "MPU-6050", MPU_ADDRESS_AD0_LOW, True)):
        axes.add_patch(FancyBboxPatch((x, 0.2), 3.0, 3.2, boxstyle="round,pad=0.05",
                                      facecolor="tab:orange" if highlight else "whitesmoke", alpha=0.25 if highlight else 1.0,
                                      edgecolor="gray"))
        axes.plot([x + 1.0, x + 1.0], [3.4, 4.2], color="tab:blue")
        axes.plot([x + 2.0, x + 2.0], [3.4, 3.8], color="black")
        axes.text(x + 1.5, 3.0, f"{name}\ndevice address 0x{address:02X}", ha="center", va="top", fontsize=9)
    registers = (("0x3B", "ACCEL_XOUT_H"), ("0x6B", "PWR_MGMT_1"), ("0x75", "WHO_AM_I → 0x68"))
    for row, (number, name) in enumerate(registers):
        y = 1.5 - row * 0.4
        axes.text(7.7, y, f"{number}  {name}", fontsize=8, family="monospace",
                  color="tab:red" if number == "0x75" else "black", fontweight="bold" if number == "0x75" else "normal")
    axes.text(7.7, 1.9, "registers (drawers):", fontsize=8)
    axes.set_xlim(-0.5, 12)
    axes.set_ylim(0, 6)
    axes.set_title("Device address picks the house on the bus; register address picks the drawer inside "
                   "(MPU-6050 register names: check the datasheet)", fontsize=10)
    return ["0x68 장치와 통신한다 ≠ 그 장치의 0x75 레지스터를 읽는다 (본문 15절)"]


FIGURES: dict[str, FigureEntry] = {
    "open-drain-wired-and": FigureEntry("11", "여러 장치가 한 선을 쓰는데 왜 부딪히지 않는가?", draw_open_drain_wired_and, (12, 7),
                                        "logic model"),
    "start-stop-conditions": FigureEntry("12", "START와 STOP은 데이터 비트와 어떻게 다른가?", draw_start_stop_conditions, (13, 4.2),
                                         "simulated bus waveform"),
    "address-byte-0x68": FigureEntry("13, 14", "0x68, 0xD0, 0xD1은 어떤 관계인가?", draw_address_byte, (12, 3.6), "lecture example"),
    "whoami-transaction": FigureEntry("16", "WHO_AM_I 한 바이트를 읽는 동안 SDA는 누가 잡는가?", draw_whoami_transaction, (16, 4.4),
                                      "simulated bus, lecture steps"),
    "address-conflict": FigureEntry("17", "같은 주소의 장치가 둘이면 무엇을 읽는가?", draw_address_conflict, (12, 4),
                                    "assumed device B"),
    "device-vs-register-address": FigureEntry("15", "장치 주소와 레지스터 주소는 무엇이 다른가?", draw_device_vs_register_address,
                                              (12, 5), "concept diagram"),
}


# --- explore ---
def explore_devices(values: Mapping[str, float]) -> list[SimulatedDevice]:
    devices = [mpu6050(AddressPin(int(values["ad0-level"])))]
    second = int(values["second-device-address"])
    if second:
        devices.append(SimulatedDevice("second (assumed)", second, {WHO_AM_I_REGISTER: ASSUMED_DEVICE_B_REGISTERS[WHO_AM_I_REGISTER],
                                                                    0x00: ASSUMED_TEMPERATURE_REGISTERS[0x00]}))
    return devices


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    devices = explore_devices(values)
    pull_up = PullUp.PRESENT if int(values["pull-up"]) else PullUp.MISSING
    address = int(values["target-address"])
    register = int(values["register"])
    transaction = read_register(devices, address, register, pull_up=pull_up)
    axes = plot_axes[0]
    if transaction.events:
        draw_waveform(axes, waveform(transaction.events))
    else:
        axes.text(0.5, 0.5, "No pull-up: released lines never become HIGH.\nThe controller cannot even make a START.",
                  ha="center", va="center", transform=axes.transAxes, fontsize=11, color="tab:red")
        axes.set_yticks([])
        axes.set_xticks([])
    axes.set_title("SDA/SCL of this read. Blue = controller, orange = device(s), gray = released", fontsize=9, loc="left")
    lines = [f"Devices:"] + [f"  {device.name[:16]} 0x{device.address:02X}" for device in devices]
    lines += ["", f"Scan:  {', '.join(f'0x{found:02X}' for found in scan(devices, pull_up)) or 'nothing'}", "",
              f"Read 0x{address:02X} reg 0x{register:02X}", f"First byte 0x{address_byte(address, Direction.WRITE):02X}/"
              f"0x{address_byte(address, Direction.READ):02X}"]
    if transaction.outcome is Outcome.COMPLETED:
        lines += [f"ACK from {len(transaction.responders)} device(s)", f"Data  0x{transaction.data[0]:02X}"]
        if len(transaction.responders) > 1:
            lines.append("Conflict: AND of values")
    else:
        lines += [transaction.outcome.value]
    return lines


EXPLORE_TITLE = "I²C bus explorer: device address, AD0 pin, a second device, register and pull-ups (simulation)"


# --- animate ---
def build_transaction_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    ad0 = AddressPin(int(values["ad0-level"]))
    address = int(values["target-address"])
    transaction = read_register([mpu6050(ad0), temperature_sensor()], address, WHO_AM_I_REGISTER)
    wave = waveform(transaction.events)
    axes = figure.add_axes((0.04, 0.3, 0.93, 0.55))
    axes.set_title(f"Reading register 0x75 from address 0x{address:02X} (MPU-6050 AD0 {ad0.name} → 0x{mpu6050(ad0).address:02X})",
                   fontsize=9, loc="left")
    steps = {1: "START", 2: "address + W", 3: "device ACK", 4: "register 0x75", 5: "device ACK", 6: "Repeated START",
             7: "address + R", 8: "device ACK, then device sends data", 9: "controller NACK, STOP"}
    end_time = float(wave.times[-1])

    def update(frame: int) -> list[str]:
        now = end_time * frame / (ANIMATION_FRAMES - 1)
        axes.clear()
        draw_waveform(axes, wave, max(now, 1e-9))
        axes.axvline(now, color="black", linewidth=1)
        index = int(np.searchsorted(wave.times, now, side="right")) - 1
        index = min(max(index, 0), len(wave.drivers) - 1)
        current = [label for label in wave.labels if label[0] <= now]
        step = current[-1][3] if current else 0
        driver = wave.drivers[index]
        status = f"step {step}: {steps[step]}" if step else "bus idle (both lines released → HIGH)"
        result = ""
        if frame == ANIMATION_FRAMES - 1:
            result = (f"   result WHO_AM_I: 0x{transaction.data[0]:02X}" if transaction.data
                      else f"   result: {transaction.outcome.value}")
        return [f"{status}   SDA held by: {driver}{result}",
                "I²C sends MSB first; ACK = receiver pulls SDA LOW on the 9th clock. Simulated bus; no I²C hardware used."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "I²C in slow motion: reading MPU-6050 WHO_AM_I clock by clock (simulation)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="I²C 오픈 드레인·주소·ACK·WHO_AM_I·주소 충돌 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    address = commands.add_parser("address", help="7비트 주소와 R/W를 붙인 첫 바이트")
    address.add_argument("--address", default="0x68")
    commands.add_parser("open-drain", help="풀업과 오픈 드레인 진리표")
    whoami = commands.add_parser("whoami", help="본문 16절 WHO_AM_I 읽기를 비트 단위로")
    whoami.add_argument("--ad0", choices=("low", "high"), default="low")
    whoami.add_argument("--address", default="0x68")
    commands.add_parser("scan", help="가상 버스 구성별 주소 훑기")
    commands.add_parser("conflict", help="같은 주소의 장치 두 개")
    commands.add_parser("nack", help="ACK가 오지 않는 사례")
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "WHO_AM_I 읽기를 클록 단위로 느리게 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "address":
            print("\n".join(address_report(parse_address(options.address))))
        elif options.command_name == "open-drain":
            print("\n".join(open_drain_report()))
        elif options.command_name == "whoami":
            print("\n".join(whoami_report(AddressPin.HIGH if options.ad0 == "high" else AddressPin.LOW, parse_address(options.address))))
        elif options.command_name == "scan":
            print("\n".join(scan_report()))
        elif options.command_name == "conflict":
            print("\n".join(conflict_report()))
        elif options.command_name == "nack":
            print("\n".join(nack_report()))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 1, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_transaction_scene))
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
