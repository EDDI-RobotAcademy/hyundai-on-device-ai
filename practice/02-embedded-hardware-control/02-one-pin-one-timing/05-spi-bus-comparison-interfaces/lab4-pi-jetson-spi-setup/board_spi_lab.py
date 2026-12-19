"""Lab 4: 같은 40핀, 다른 설정 — Raspberry Pi 4 SPI0와 Jetson Orin Nano J12의 핀, 세 종류의 번호,
SPI 활성화와 /dev/spidevB.C, Python에서 핀까지의 계층, 가상 장치로 MCP3008 읽기, 장애 진단 (본문 12~16, 19, 20, 22, 24, 25절).

명령:
  pins [--board raspberry-pi-4|jetson-orin-nano]
        SPI0 신호의 물리 핀 번호와 BCM GPIO / 캐리어보드 표기 (본문 12, 14절)
  numbers
        물리 핀 번호, Linux SPI 버스·CS 번호, 장치 내부 채널: '0번'이 세 번 나온다 (본문 20절)
  setup [--board ...] [--progress nothing|enabled|rebooted] [--jetson-bus B]
        SPI 활성화 → 재부팅 → ls -l /dev/spidev* 의 가상 결과 (본문 13, 15절)
  stack
        Python → spidev → /dev/spidevB.C → 커널 드라이버 → SPI 컨트롤러 → 핀 → 주변장치 (본문 16절)
  read [--board ...] [--progress ...] [--bus B] [--chip-select C] [--channel N] [--mode M] [--speed-hertz F] [--jetson-bus B]
        가상 SPI 포트로 MCP3008 한 채널 읽기: 본문 19절의 흐름을 장치 없이 따라간다
  diagnose
        본문 22절 사례 A~D와 5V 연결: 증상, 계층, 확인할 것, 가상 재현
  boards
        본문 24절: Raspberry Pi 4와 Jetson Orin Nano에서 달라지는 지점
  explore [...] [--snapshot 파일.png]    보드·설정 단계·여는 버스·CS·모드·클록을 바꾸며 어디서 막히는지 본다
  animate [--board-number 0|1] [--channel N] [--save 파일.gif]    xfer2 한 번이 계층을 내려가 핀을 지나 돌아오는 모습
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. SPI 장치 파일·GPIO·MCP3008에 접근하지 않는다.
- raspi-config, jetson-io.py, apt 명령과 본문 19절 코드는 실행하지 않았고 저장하지 않았다. `SimulatedSpiPort`는 spidev가 아니다.
- 본문 값: Raspberry Pi 4 SPI0 핀(19 MOSI/GPIO10, 21 MISO/GPIO9, 23 SCLK/GPIO11, 24 CE0/GPIO8, 26 CE1/GPIO7, GND 예: 6),
  Jetson Orin Nano Developer Kit J12(19 SPI0_MOSI, 21 SPI0_MISO, 23 SPI0_SCK, 24 SPI0_CS0*, 26 SPI0_CS1*, GND 예: 6), 3.3V 신호,
  /dev/spidev0.0·0.1(Raspberry Pi, 보통), open(0, 0)·500kHz·Mode 0(본문 19절), 'ADC 코드: 564'는 예시 형식.
- 설명용 가정: Jetson에서 SPI를 켠 뒤 보이는 버스 번호(기본 1). 실제 번호는 보드·JetPack·Device Tree에 따라 다르므로 ls -l /dev/spidev*로 확인한다.
- 데이터시트로 확인할 값: MCP3008이 지원하는 SPI 모드(0과 3), 최대 클록(VDD 2.7V에서 1.35MHz로 가정).
- 고속 실패를 '한 비트 늦게 읽는다'로 표현한 것은 설명용 모델이다. 실제 증상은 배선·전압·장치에 따라 다르다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Mapping, Sequence

from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab2-chip-select-and-mcp3008"))
sys.path.insert(1, str(HERE.parents[1] / "04-uart-i2c-communication" / "lab4-bus-speed-and-system"))
import spi_device_lab as device_model  # noqa: E402  (Lab 2: 가상 MCP3008과 버스)
import bus_timing_lab as earlier_bus_model  # noqa: E402  (E2-04 Lab 4: Raspberry Pi 4 40핀 표)
from animation_tool import ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command, run_animate_command  # noqa: E402
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
SECTION_19_SPEED_HERTZ = 500_000
SECTION_19_MODE = 0
MCP3008_SUPPORTED_MODES = (0, 3)                # 데이터시트로 확인
ASSUMED_MCP3008_MAX_HERTZ = 1.35e6              # VDD 2.7V일 때의 데이터시트 값으로 가정 (전원 전압마다 다르다)
ASSUMED_JETSON_BUS = 1                          # 설명용 가정. 실제는 ls -l /dev/spidev*로 확인
NULL_BIT_MASK = 0x04                            # 세 바이트 응답에서 널 비트는 rx[1]의 비트 2 (Lab 2 비트 배치, 데이터시트로 확인)
CHIP_SELECT_COUNT = 2
ANIMATION_FRAMES = 120


class Board(Enum):
    RASPBERRY_PI_4 = "raspberry-pi-4"
    JETSON_ORIN_NANO = "jetson-orin-nano"

    def title(self) -> str:
        return {Board.RASPBERRY_PI_4: "Raspberry Pi 4 Model B", Board.JETSON_ORIN_NANO: "Jetson Orin Nano Developer Kit"}[self]

    def enable_step(self) -> str:
        return {Board.RASPBERRY_PI_4: "sudo raspi-config → Interface Options → SPI",
                Board.JETSON_ORIN_NANO: "sudo /opt/nvidia/jetson-io/jetson-io.py → 40핀 헤더 SPI (pinmux·Device Tree)"}[self]


class SetupProgress(Enum):
    NOTHING = "nothing"
    ENABLED = "enabled"             # 설정은 저장했지만 아직 재부팅 전
    REBOOTED = "rebooted"


@dataclass(frozen=True)
class HeaderSignal:
    signal: str
    physical_pin: int
    board_name: str                 # Raspberry Pi: BCM GPIO 이름, Jetson: 캐리어보드 표기


PI_SPI0_SIGNALS = (                             # 본문 12절
    HeaderSignal("MOSI", 19, "GPIO10"), HeaderSignal("MISO", 21, "GPIO9"), HeaderSignal("SCLK", 23, "GPIO11"),
    HeaderSignal("CE0", 24, "GPIO8"), HeaderSignal("CE1", 26, "GPIO7"), HeaderSignal("GND", 6, "GND"),
)
JETSON_J12_SIGNALS = (                          # 본문 14절
    HeaderSignal("MOSI", 19, "SPI0_MOSI"), HeaderSignal("MISO", 21, "SPI0_MISO"), HeaderSignal("SCLK", 23, "SPI0_SCK"),
    HeaderSignal("CS0", 24, "SPI0_CS0*"), HeaderSignal("CS1", 26, "SPI0_CS1*"), HeaderSignal("GND", 6, "GND"),
)
SIGNAL_COLORS = {"MOSI": "tab:blue", "MISO": "tab:orange", "SCLK": "black", "CE0": "tab:purple", "CE1": "tab:pink",
                 "CS0": "tab:purple", "CS1": "tab:pink", "GND": "gray"}

STACK_LAYERS = (                                # 본문 16절
    ("Python program", "read_adc(0): builds [1, 128, 0], decodes the reply"),
    ("spidev library", "open(bus, cs), mode, max_speed_hz, xfer2()"),
    ("/dev/spidevB.C", "character device the kernel exposes to user space"),
    ("Linux SPI driver", "queues the transfer, applies mode and clock"),
    ("SoC SPI controller", "hardware that actually toggles SCLK and shifts bits"),
    ("Header pins", "19 MOSI, 21 MISO, 23 SCLK, 24 CS0 (+ GND)"),
    ("MCP3008", "decides what the bytes mean (datasheet)"),
)
BOARD_DIFFERENCES = (                           # 본문 24절
    ("SPI 사용 시작", "Raspberry Pi OS에서 SPI0 활성화", "Jetson-IO / pinmux·Device Tree 확인"),
    ("대표 물리 핀", "19·21·23·24·26", "J12 19·21·23·24·26"),
    ("GPIO/컨트롤러 명칭", "BCM GPIO·SPI0", "캐리어보드 SPI0 신호·Jetson 내부 컨트롤러"),
    ("Linux 장치 이름", "흔히 /dev/spidev0.0", "장치 구성에 따라 B.C가 달라질 수 있음"),
    ("소프트웨어", "Linux spidev·드라이버", "Linux spidev·드라이버·Jetson 설정"),
    ("실수하기 쉬운 지점", "물리 핀과 BCM 번호 혼동", "핀 기능 설정 누락·버스 번호 가정"),
)


def board_signals(board: Board) -> tuple[HeaderSignal, ...]:
    return PI_SPI0_SIGNALS if board is Board.RASPBERRY_PI_4 else JETSON_J12_SIGNALS


# --- 본문 12, 14절: 핀 ---
def pins_report(board: Board) -> list[str]:
    lines = [f"{board.title()} — SPI0 (본문 {'12' if board is Board.RASPBERRY_PI_4 else '14'}절)"]
    for signal in board_signals(board):
        lines.append(f"  {signal.signal:<5} 물리 핀 {signal.physical_pin:>2}   {signal.board_name}")
    if board is Board.RASPBERRY_PI_4:
        for signal in PI_SPI0_SIGNALS[:5]:
            header_name = earlier_bus_model.HEADER_PINS[signal.physical_pin]
            if header_name.split()[0] != signal.board_name:
                raise AssertionError(f"핀 표 불일치: {signal}")      # 두 표가 어긋나면 그림을 믿을 수 없다
        lines.append(f"물리 핀 19는 GPIO10이다. BCM GPIO19는 물리 핀 {earlier_bus_model.physical_pin(19)}이다 (본문 12, 25절)")
    else:
        lines += ["위치는 Raspberry Pi와 비슷하지만 Linux 이름과 초기 설정은 다를 수 있다. 신호는 3.3V 수준이며 5V 논리를 직접 연결하지 않는다",
                  "공식 개발보드 캐리어보드 기준이다. 타사 캐리어보드·다른 핀은 NVIDIA 핀아웃 문서로 확인한다 (본문 14절)"]
    return lines


def numbers_report() -> list[str]:
    command = device_model.mcp3008_command(0)
    return ["'0번'은 어느 계층의 번호인가 (본문 20절)",
            "  물리 핀 번호       보드 헤더의 실제 위치        19번 핀 = MOSI (BCM GPIO10, GPIO19가 아니다)",
            "  Linux SPI 번호     커널이 노출하는 버스·CS      /dev/spidev0.0 = 버스 0, CS 0 → spidev open(0, 0)",
            f"  장치 내부 채널     주변장치 프로토콜의 데이터   MCP3008 채널 0 → 보낼 바이트 {command} (두 번째 바이트 0x{command[1]:02X})",
            "Jetson에서는 같은 물리 핀 19라도 /dev/spidevB.C의 B가 0일 필요가 없다. MCP3008 채널 0은 Linux SPI 장치 0과 상관없다"]


# --- 본문 13, 15절: 설정과 장치 파일 ---
def require_bus_number(bus: int, name: str = "bus") -> int:
    if isinstance(bus, bool) or not isinstance(bus, int) or bus < 0:
        raise ValueError(f"{name}는 0 이상의 정수: {bus!r}")
    return bus


def simulated_device_files(board: Board, progress: SetupProgress, jetson_bus: int = ASSUMED_JETSON_BUS) -> list[str]:
    """가상 ls -l /dev/spidev* 결과. 설정을 저장했어도 재부팅 전에는 보이지 않는다고 본다 (본문 13, 15절의 '재부팅 뒤 확인')."""
    if progress is not SetupProgress.REBOOTED:
        return []
    bus = 0 if board is Board.RASPBERRY_PI_4 else require_bus_number(jetson_bus, "jetson_bus")
    return [f"/dev/spidev{bus}.{chip_select}" for chip_select in range(CHIP_SELECT_COUNT)]


def setup_report(board: Board, progress: SetupProgress, jetson_bus: int) -> list[str]:
    steps = [("1. 배선", "전원을 끈 상태에서 19·21·23·24 + GND, 3.3V 신호인지 확인", True),
             ("2. 활성화", board.enable_step(), progress is not SetupProgress.NOTHING),
             ("3. 재부팅", "안내에 따라 재부팅", progress is SetupProgress.REBOOTED)]
    lines = [f"{board.title()}: 설정 단계 '{progress.value}' (가상)"]
    for name, text, done in steps:
        lines.append(f"  [{'x' if done else ' '}] {name}  {text}")
    files = simulated_device_files(board, progress, jetson_bus)
    lines.append("  $ ls -l /dev/spidev*  (가상 결과)")
    lines.append("    " + ("  ".join(files) if files else "ls: cannot access '/dev/spidev*': No such file or directory"))
    if board is Board.JETSON_ORIN_NANO and files:
        lines.append(f"  버스 번호(B = {jetson_bus})는 이 시뮬레이션의 가정이다. 실제 보드에서 나온 이름을 그대로 쓴다 (본문 15절)")
    return lines + ["/dev/spidev*가 보인다는 것은 커널이 SPI를 열어 줬다는 뜻일 뿐, 센서 통신 성공은 아니다 (본문 13절)",
                    "카메라 CSI 설정과 40핀 SPI 설정은 다른 작업이다 (본문 15절)"]


def stack_report() -> list[str]:
    lines = ["Python에서 xfer2([1, 128, 0])를 부르면 (본문 16절)"]
    for index, (layer, role) in enumerate(STACK_LAYERS):
        lines.append(f"  {index + 1}. {layer:<20} {role}")
    return lines + ["Python 인터프리터가 비트 파형을 하나씩 만드는 것이 아니다. 파형은 SoC의 SPI 컨트롤러가 만든다",
                    "spidev는 바이트를 옮겨 줄 뿐 MCP3008 프로토콜을 해석하지 않는다. 모드·클록·비트 수를 맞추지 않으면 장치 파일이 있어도 값이 틀린다"]


# --- 본문 19절: 가상 포트 ---
class SimulatedSpiPort:
    """spidev.SpiDev를 흉내 낸 가상 포트. 실제 장치 파일에 접근하지 않는다.

    open(bus, chip_select) → 가상 장치 파일이 있어야 열린다.
    xfer2(data) → 같은 길이의 받은 바이트. 열기 전·닫은 뒤에 부르면 RuntimeError.
    """

    def __init__(self, device_files: Sequence[str], bus_devices: Sequence[device_model.BusDevice],
                 miso_connected: bool = True) -> None:
        self.device_files = tuple(device_files)
        self.bus_devices = tuple(bus_devices)
        self.miso_connected = miso_connected
        self.max_speed_hz = SECTION_19_SPEED_HERTZ
        self.mode = SECTION_19_MODE
        self.opened_path: str | None = None
        self.transfer_log: list[tuple[list[int], list[int]]] = []

    def open(self, bus: int, chip_select: int) -> None:
        path = f"/dev/spidev{require_bus_number(bus)}.{require_bus_number(chip_select, 'chip_select')}"
        if path not in self.device_files:
            raise FileNotFoundError(f"{path} 장치 파일이 없다 (보이는 장치 파일: {', '.join(self.device_files) or '없음'})")
        self.opened_path = path

    def chip_select(self) -> int:
        if self.opened_path is None:
            raise RuntimeError("open()을 먼저 불러야 한다")
        return int(self.opened_path.rsplit(".", 1)[1])

    def xfer2(self, data: Sequence[int]) -> list[int]:
        levels = [1] * CHIP_SELECT_COUNT
        levels[self.chip_select()] = 0
        read = device_model.bus_transfer(self.bus_devices, levels, list(data), device_model.MisoIdle.PULL_UP, self.miso_connected)
        bits = list(read.bits)
        if self.max_speed_hz > ASSUMED_MCP3008_MAX_HERTZ:
            bits = [device_model.MisoIdle.PULL_UP.bit(), *bits[:-1]]       # 설명용 모델: 출력이 늦어 한 비트 앞 값을 읽는다
        received = [None if any(bit is None for bit in bits[index:index + 8]) else
                    int("".join(str(bit) for bit in bits[index:index + 8]), 2) for index in range(0, len(bits), 8)]
        if any(value is None for value in received):
            raise RuntimeError("MISO 값을 정할 수 없다 (두 장치가 동시에 구동)")
        result = [int(value) for value in received]
        self.transfer_log.append((list(data), result))
        return result

    def close(self) -> None:
        self.opened_path = None


class ReadOutcome(Enum):
    CODE = "code"                               # 정상 범위의 결과
    TIMING_UNRELIABLE = "timing-unreliable"     # 값은 나왔지만 모드·클록 때문에 믿을 수 없다
    NULL_BIT_NOT_ZERO = "null-bit-not-zero"     # 널 비트가 1: MCP3008의 응답이 아니다
    NO_DEVICE_FILE = "no-device-file"


@dataclass(frozen=True)
class ReadScenario:
    board: Board = Board.RASPBERRY_PI_4
    progress: SetupProgress = SetupProgress.REBOOTED
    bus: int = 0
    chip_select: int = 0
    channel: int = 0
    mode: int = SECTION_19_MODE
    speed_hertz: float = SECTION_19_SPEED_HERTZ
    jetson_bus: int = ASSUMED_JETSON_BUS
    miso_connected: bool = True
    channel_volts: tuple[float, ...] = device_model.ASSUMED_CHANNEL_VOLTS


@dataclass(frozen=True)
class ReadResult:
    outcome: ReadOutcome
    device_files: tuple[str, ...]
    received: tuple[int, ...] | None
    code: int | None
    message: str


def read_adc_code(port: SimulatedSpiPort, channel: int) -> int:
    """본문 19절 read_adc와 같은 일을 가상 포트로 한다."""
    received = port.xfer2(device_model.mcp3008_command(channel))
    return device_model.mcp3008_code(received)


def simulate_read(scenario: ReadScenario) -> ReadResult:
    if scenario.mode not in range(4):
        raise ValueError(f"SPI 모드는 0~3: {scenario.mode}")
    if not scenario.speed_hertz > 0:
        raise ValueError(f"클록은 0보다 커야 한다: {scenario.speed_hertz}")
    files = simulated_device_files(scenario.board, scenario.progress, scenario.jetson_bus)
    bus_devices = [device_model.BusDevice("MCP3008", 0, device_model.SimulatedMcp3008(tuple(scenario.channel_volts))),
                   device_model.BusDevice("display", 1, device_model.SimulatedDisplay())]
    port = SimulatedSpiPort(files, bus_devices, scenario.miso_connected)
    try:
        port.open(scenario.bus, scenario.chip_select)
    except FileNotFoundError as error:
        return ReadResult(ReadOutcome.NO_DEVICE_FILE, tuple(files), None, None, str(error))
    port.max_speed_hz = scenario.speed_hertz
    port.mode = scenario.mode
    try:
        code = read_adc_code(port, scenario.channel)
    finally:
        port.close()
    received = tuple(port.transfer_log[-1][1])
    if received[1] & NULL_BIT_MASK:
        return ReadResult(ReadOutcome.NULL_BIT_NOT_ZERO, tuple(files), received, code,
                          f"널 비트가 1이다: MCP3008의 응답으로 볼 수 없다. 계산상 코드 값({code})이 나오지만 믿지 않는다 (전원·CS·MISO 확인)")
    if scenario.mode not in MCP3008_SUPPORTED_MODES:
        return ReadResult(ReadOutcome.TIMING_UNRELIABLE, tuple(files), received, code,
                          f"Mode {scenario.mode}: MCP3008이 지원하지 않는 모드(데이터시트로 확인). 값이 맞아 보여도 읽는 순간이 비트가 바뀌는 순간과 겹친다 (Lab 1 mismatch)")
    if scenario.speed_hertz > ASSUMED_MCP3008_MAX_HERTZ:
        return ReadResult(ReadOutcome.TIMING_UNRELIABLE, tuple(files), received, code,
                          f"{scenario.speed_hertz / 1e3:g}kHz: 장치 최대 클록(가정 {ASSUMED_MCP3008_MAX_HERTZ / 1e6:g}MHz)을 넘었다. 이 모델에서는 한 비트씩 밀린다")
    return ReadResult(ReadOutcome.CODE, tuple(files), received, code, f"ADC 코드: {code}")


def read_report(scenario: ReadScenario) -> list[str]:
    result = simulate_read(scenario)
    lines = [f"{scenario.board.title()}, 설정 '{scenario.progress.value}', 가상 장치 파일: {', '.join(result.device_files) or '없음'}",
             f"  port.open({scenario.bus}, {scenario.chip_select}); mode = {scenario.mode}; max_speed_hz = {scenario.speed_hertz:g}"]
    if result.received is not None:
        lines.append(f"  xfer2({device_model.mcp3008_command(scenario.channel)}) → {list(result.received)} = {device_model.hex_bytes(result.received)}")
    lines.append(f"  결과({result.outcome.value}): {result.message}")
    if scenario.chip_select == 1 and result.received is not None:
        lines.append("  CE1에는 MCP3008이 없다(가정: 디스플레이). MISO를 아무도 구동하지 않아 풀업 값이 읽혔다")
    return lines + ["가상 포트의 결과다. 실제 장비에서는 입력 전압에 따라 코드가 바뀐다 (본문 19절)"]


# --- 본문 22절: 진단 ---
@dataclass(frozen=True)
class DiagnosisCase:
    label: str
    symptom: str
    layer: str
    checks: str
    scenario: ReadScenario | None


DIAGNOSIS_CASES = (
    DiagnosisCase("A", "/dev/spidev*가 보이지 않는다", "2 버스 설정", "SPI 활성화, 핀 기능(pinmux), 커널 드라이버, Device Tree, 재부팅",
                  ReadScenario(progress=SetupProgress.ENABLED)),
    DiagnosisCase("A'", "Jetson에서 Pi 코드 open(0, 0)이 실패한다", "2 버스 설정", "ls -l /dev/spidev*로 실제 B.C를 확인. 버스 번호를 가정하지 않는다",
                  ReadScenario(board=Board.JETSON_ORIN_NANO)),
    DiagnosisCase("B", "수신 바이트가 계속 0xFF(또는 0x00)", "1 전기", "장치 전원·GND·CS·MISO 연결, 장치 동작 상태. 0xFF가 곧 단선은 아니다",
                  ReadScenario(miso_connected=False)),
    DiagnosisCase("C", "값이 한 비트씩 밀리거나 이상하다", "3 프로토콜", "CPOL·CPHA 모드, 비트 순서, 클록, 명령 프레임 구조",
                  ReadScenario(mode=1)),
    DiagnosisCase("D", "저속에서는 되는데 고속에서 실패", "1 전기 / 3 프로토콜", "클록을 낮춰 본다. 배선 길이, 접지, 전압, 장치 최대 클록",
                  ReadScenario(speed_hertz=4e6)),
    DiagnosisCase("5V", "값이 안 나와 5V를 연결해 본다", "1 전기", "하지 않는다: 3.3V GPIO에 높은 전압은 장치를 손상시킬 수 있다", None),
)


def diagnose_report() -> list[str]:
    lines = ["계층 순서: 1 전기 → 2 버스 설정 → 3 프로토콜 → 4 소프트웨어·해석 (본문 22절)"]
    for case in DIAGNOSIS_CASES:
        lines.append(f"  사례 {case.label:<3} {case.symptom}  [{case.layer}]")
        lines.append(f"         확인: {case.checks}")
        if case.scenario is not None:
            result = simulate_read(case.scenario)
            shown = device_model.hex_bytes(result.received) if result.received is not None else "열지 못함"
            lines.append(f"         가상 재현: {shown} → {result.message}")
    return lines + ["잘못된 방법: 원인 확인 없이 5V를 연결하거나 GPIO에 높은 전압을 넣는 것 (본문 22절)"]


def boards_report() -> list[str]:
    lines = [f"{'판단 항목':<12} | {'Raspberry Pi 4 Model B':<28} | Jetson Orin Nano Developer Kit"]
    for row in BOARD_DIFFERENCES:
        lines.append(f"{row[0]:<12} | {row[1]:<28} | {row[2]}")
    return lines + ["Jetson이 AI 추론에 강하다는 사실만으로 SPI 센서 통신이 더 빠르거나 정확해지지는 않는다 (본문 24절)",
                    "Jetson도 Pi처럼 /dev/spidev0.0을 쓰면 된다? 실제 장치 파일 번호와 pinmux를 확인해야 한다 (본문 25절)"]


# --- 그림 ---
def draw_header(axes: Axes, signals: Sequence[HeaderSignal], pin_names: Mapping[int, str] | None, title: str) -> None:
    highlighted = {signal.physical_pin: signal for signal in signals}
    for pin in range(1, 41):
        row, column = (pin - 1) // 2, (pin - 1) % 2
        x, y = column * 1.0, -row * 0.55
        signal = highlighted.get(pin)
        color = SIGNAL_COLORS[signal.signal] if signal else "#dddddd"
        axes.add_patch(Circle((x, y), 0.2, facecolor=color, edgecolor="black", linewidth=0.5))
        axes.text(x, y, str(pin), ha="center", va="center", fontsize=6, color="white" if signal and signal.signal != "GND" else "black")
        side_x, alignment = (x - 0.35, "right") if column == 0 else (x + 0.35, "left")
        if signal:
            axes.text(side_x, y, f"{signal.signal} ({signal.board_name})", ha=alignment, va="center", fontsize=8, color=color,
                      fontweight="bold")
        elif pin_names is not None:
            axes.text(side_x, y, pin_names[pin], ha=alignment, va="center", fontsize=6, color="gray")
    axes.set_xlim(-3.6, 4.6)
    axes.set_ylim(-11.2, 0.6)
    axes.set_aspect("equal")
    axes.set_axis_off()
    axes.set_title(title, fontsize=10)


def draw_pi_spi0_pins(figure: Figure) -> list[str]:
    axes = figure.subplots()
    draw_header(axes, PI_SPI0_SIGNALS, earlier_bus_model.HEADER_PINS, "Raspberry Pi 4: SPI0 on the 40-pin header (physical pin number in the circle)")
    axes.text(-3.5, -11.0, f"Physical pin 19 = GPIO10. BCM GPIO19 is physical pin {earlier_bus_model.physical_pin(19)}.", fontsize=8,
              color="tab:red")
    return pins_report(Board.RASPBERRY_PI_4)[1:7]


def draw_jetson_j12_spi_pins(figure: Figure) -> list[str]:
    axes = figure.subplots()
    draw_header(axes, JETSON_J12_SIGNALS, None, "Jetson Orin Nano DevKit J12: SPI0 pins from the lecture (others: check NVIDIA pinout)")
    axes.text(-3.5, -11.0, "3.3 V signals. Same positions as the Pi, but Linux names and setup can differ.", fontsize=8, color="tab:red")
    return pins_report(Board.JETSON_ORIN_NANO)[1:7]


def draw_three_kinds_of_numbers(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    rows = (("Physical pin number", "where on the header", "pin 19 = MOSI (GPIO10, not GPIO19)", "tab:blue"),
            ("Linux SPI bus . CS", "what the kernel exposes", "/dev/spidev0.0 → open(0, 0) on the Pi; Jetson: B may differ", "tab:green"),
            ("Device channel / command", "data inside the peripheral's protocol", "MCP3008 channel 0 → [1, 128, 0]", "tab:orange"))
    for index, (name, meaning, example, color) in enumerate(rows):
        y = 3.6 - index * 1.4
        axes.add_patch(FancyBboxPatch((0.2, y - 0.45), 11.4, 0.9, boxstyle="round,pad=0.05", facecolor=color, alpha=0.15, edgecolor=color))
        axes.text(0.5, y + 0.1, name, fontsize=11, fontweight="bold", color=color, va="center")
        axes.text(0.5, y - 0.25, meaning, fontsize=8, color="gray", va="center")
        axes.text(4.8, y, example, fontsize=10, va="center", family="monospace")
    axes.text(0.2, -0.3, "The digit 0 appears in all three rows. Always ask: which layer's number is this? (lecture section 20)", fontsize=10,
              color="tab:red")
    axes.set_xlim(0, 12)
    axes.set_ylim(-0.7, 4.4)
    axes.set_title("Three kinds of numbers that all look like '0'", fontsize=11)
    return numbers_report()[1:4]


def draw_setup_flow_pi_vs_jetson(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    columns = ((Board.RASPBERRY_PI_4, ("wire 19/21/23/24 + GND", "raspi-config: enable SPI", "reboot", "ls -l /dev/spidev*",
                                       "/dev/spidev0.0, /dev/spidev0.1", "open(0, 0), check the reply")),
               (Board.JETSON_ORIN_NANO, ("wire J12 19/21/23/24 + GND", "jetson-io.py: header SPI (pinmux)", "reboot", "ls -l /dev/spidev*",
                                         f"/dev/spidevB.0 (here B = {ASSUMED_JETSON_BUS}, assumed)", "open(B, 0), check the reply")))
    for column, (board, steps) in enumerate(columns):
        x = 0.3 + column * 6.2
        axes.text(x + 2.6, 6.6, board.title(), ha="center", fontsize=11, fontweight="bold")
        for index, step in enumerate(steps):
            y = 5.8 - index * 1.05
            color = "#fde7d2" if index == 4 else "#eef3f9"
            axes.add_patch(FancyBboxPatch((x, y - 0.35), 5.2, 0.7, boxstyle="round,pad=0.05", facecolor=color, edgecolor="gray"))
            axes.text(x + 2.6, y, step, ha="center", va="center", fontsize=9)
            if index:
                axes.add_patch(FancyArrowPatch((x + 2.6, y + 0.7), (x + 2.6, y + 0.37), arrowstyle="-|>", mutation_scale=10, color="gray"))
    axes.text(6.25, -0.4, "Device files are the kernel's answer, not proof that the sensor works. Do not copy the bus number between boards.",
              ha="center", fontsize=9, color="tab:red")
    axes.set_xlim(0, 12.5)
    axes.set_ylim(-0.7, 7.0)
    axes.set_title("Enabling SPI: similar pins, different paths (simulated outputs)", fontsize=11)
    return setup_report(Board.JETSON_ORIN_NANO, SetupProgress.REBOOTED, ASSUMED_JETSON_BUS)[1:6]


def draw_stack(axes: Axes, highlight: int | None = None, failed: int | None = None) -> None:
    for index, (layer, role) in enumerate(STACK_LAYERS):
        y = len(STACK_LAYERS) - 1 - index
        color = "#eef3f9"
        if failed is not None and index == failed:
            color = "#f6c6c6"
        elif failed is not None and index < failed:
            color = "#d5ecd4"
        elif highlight is not None and index == highlight:
            color = "#ffe08a"
        axes.add_patch(FancyBboxPatch((0.1, y + 0.1), 3.2, 0.75, boxstyle="round,pad=0.03", facecolor=color, edgecolor="gray"))
        axes.text(1.7, y + 0.48, layer, ha="center", va="center", fontsize=9, fontweight="bold")
        axes.text(3.5, y + 0.48, role, va="center", fontsize=8)
    axes.set_xlim(0, 10)
    axes.set_ylim(-0.1, len(STACK_LAYERS) + 0.1)
    axes.set_axis_off()


def draw_python_to_pins_stack(figure: Figure) -> list[str]:
    axes = figure.subplots()
    draw_stack(axes)
    axes.add_patch(FancyArrowPatch((9.3, 6.5), (9.3, 0.5), arrowstyle="-|>", mutation_scale=16, color="tab:blue"))
    axes.text(9.45, 3.5, "tx", color="tab:blue", fontsize=9)
    axes.add_patch(FancyArrowPatch((9.8, 0.5), (9.8, 6.5), arrowstyle="-|>", mutation_scale=16, color="tab:orange"))
    axes.text(9.95, 3.0, "rx", color="tab:orange", fontsize=9)
    axes.set_xlim(0, 10.5)
    axes.set_title("What happens below spi.xfer2([1, 128, 0]) (lecture section 16)", fontsize=11)
    return stack_report()[1:8]


def draw_spi_fault_diagnosis(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    layers = ("1 electrical", "2 bus setup", "3 protocol", "4 software")
    column_x = (7.4, 8.6, 9.8, 11.0)
    for x, name in zip(column_x, layers):
        axes.add_patch(Rectangle((x - 0.55, -0.2), 1.1, 6.7, facecolor="#eef3f9", edgecolor="none"))
        axes.text(x, 6.6, name, ha="center", va="bottom", fontsize=9, fontweight="bold")
    english = {"A": ("no /dev/spidev*", "enable SPI, pinmux, driver, Device Tree, reboot", (1,)),
               "A'": ("Pi code open(0, 0) fails on Jetson", "ls -l /dev/spidev*; never assume the bus", (1,)),
               "B": ("always 0xFF (or 0x00)", "power, GND, CS, MISO; 0xFF is not always a broken wire", (0,)),
               "C": ("values shifted or strange", "CPOL/CPHA, bit order, clock, command frame", (2,)),
               "D": ("works slow, fails fast", "lower the clock; wire length, ground, voltage, max clock", (0, 2)),
               "5V": ("'try 5 V'", "never: 3.3 V GPIO can be damaged", (0,))}
    for row, case in enumerate(DIAGNOSIS_CASES):
        symptom, checks, case_layers = english[case.label]
        y = 5.9 - row * 1.1
        result = simulate_read(case.scenario) if case.scenario is not None else None
        shown = "not simulated" if result is None else (device_model.hex_bytes(result.received) if result.received is not None
                                                        else "open() fails")
        color = "tab:red" if case.label == "5V" else "black"
        axes.text(0.1, y, f"{case.label}: {symptom}", fontsize=10, fontweight="bold", color=color, va="center")
        axes.text(0.1, y - 0.35, f"check: {checks}", fontsize=8, color="gray", va="center")
        axes.text(0.1, y - 0.65, f"simulated: {shown}", fontsize=8, family="monospace", va="center")
        for layer in case_layers:
            axes.plot(column_x[layer], y - 0.3, "o", markersize=12, color="tab:red" if case.label == "5V" else "tab:orange")
    axes.set_xlim(0, 11.8)
    axes.set_ylim(-0.5, 7.0)
    axes.set_title("SPI troubleshooting: start from the lowest layer (lecture section 22). Dot = layer to check first", fontsize=11)
    return diagnose_report()[1:6]

FIGURES: dict[str, FigureEntry] = {
    "pi-spi0-pins": FigureEntry("12", "Raspberry Pi 4에서 SPI0는 어느 핀인가?", draw_pi_spi0_pins, (8, 9.5), "lecture table, official pinout"),
    "jetson-j12-spi-pins": FigureEntry("14", "Jetson Orin Nano J12에서 SPI0는 어느 핀인가?", draw_jetson_j12_spi_pins, (8, 9.5),
                                       "lecture pins only"),
    "three-kinds-of-numbers": FigureEntry("20", "'0번'은 어느 계층의 번호인가?", draw_three_kinds_of_numbers, (12, 4.5), "lecture table"),
    "setup-flow-pi-vs-jetson": FigureEntry("13, 15", "Pi와 Jetson에서 SPI를 켜는 길은 어떻게 다른가?", draw_setup_flow_pi_vs_jetson, (13, 6.5),
                                           "Jetson bus number assumed"),
    "python-to-pins-stack": FigureEntry("16", "xfer2() 아래에서는 무슨 일이 일어나는가?", draw_python_to_pins_stack, (12, 5.5), "concept"),
    "spi-fault-diagnosis": FigureEntry("22", "SPI가 안 될 때 무엇부터 보는가?", draw_spi_fault_diagnosis, (13, 7.5), "simulated reproductions"),
}


# --- explore ---
EXPLORE_CONTROLS = (
    ControlSpecification("board-number", "Board: 0 Pi 4 / 1 Jetson", 0.0, 1.0, 0.0, 1.0),
    ControlSpecification("setup-progress", "Setup: 0 none / 1 enabled / 2 rebooted", 0.0, 2.0, 2.0, 1.0),
    ControlSpecification("open-bus", "open(bus, ...)", 0.0, 3.0, 0.0, 1.0),
    ControlSpecification("open-chip-select", "open(..., cs)", 0.0, 1.0, 0.0, 1.0),
    ControlSpecification("spi-mode", "spi.mode", 0.0, 3.0, 0.0, 1.0),
    ControlSpecification("speed-kilohertz", "max_speed_hz (kHz)", 100.0, 4000.0, 500.0, 100.0),
)
EXPLORE_TITLE = f"Raspberry Pi / Jetson SPI explorer: where does the read stop? (simulation; Jetson bus {ASSUMED_JETSON_BUS} is assumed)"
PROGRESS_ORDER = (SetupProgress.NOTHING, SetupProgress.ENABLED, SetupProgress.REBOOTED)


def explorer_scenario(values: Mapping[str, float]) -> ReadScenario:
    return ReadScenario(board=Board.RASPBERRY_PI_4 if values["board-number"] < 0.5 else Board.JETSON_ORIN_NANO,
                        progress=PROGRESS_ORDER[int(values["setup-progress"])], bus=int(values["open-bus"]),
                        chip_select=int(values["open-chip-select"]), mode=int(values["spi-mode"]),
                        speed_hertz=values["speed-kilohertz"] * 1e3)


def failed_layer(result: ReadResult, scenario: ReadScenario) -> int | None:
    if result.outcome is ReadOutcome.NO_DEVICE_FILE:
        return 2                                                    # /dev/spidevB.C
    if result.outcome is ReadOutcome.TIMING_UNRELIABLE:
        return 6 if scenario.mode not in MCP3008_SUPPORTED_MODES else 5
    if result.outcome is ReadOutcome.NULL_BIT_NOT_ZERO:
        return 5 if scenario.chip_select == 0 else 6               # 핀(배선) 또는 그 CS에 MCP3008이 없음
    return None


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    scenario = explorer_scenario(values)
    result = simulate_read(scenario)
    stack_axes, byte_axes = plot_axes
    failed = failed_layer(result, scenario)
    draw_stack(stack_axes, failed=failed if failed is not None else len(STACK_LAYERS))
    stack_axes.set_title("green = passed, red = where it goes wrong", fontsize=9, loc="left")
    byte_axes.set_axis_off()
    received = result.received or ()
    for index in range(device_model.TRANSFER_BYTES):
        value = received[index] if index < len(received) else None
        byte_axes.add_patch(Rectangle((index * 1.6, 0.2), 1.5, 0.6, facecolor="lightgray" if value is None else "tab:orange", alpha=0.4))
        byte_axes.text(index * 1.6 + 0.75, 0.5, "--" if value is None else f"0x{value:02X}", ha="center", va="center", fontsize=10)
    byte_axes.set_xlim(-0.2, 8)
    byte_axes.set_ylim(0, 1)
    byte_axes.set_title("xfer2() reply", fontsize=9, loc="left")
    files = result.device_files
    status = {ReadOutcome.CODE: f"code {result.code}", ReadOutcome.TIMING_UNRELIABLE: f"code {result.code} (unreliable)",
              ReadOutcome.NULL_BIT_NOT_ZERO: "not an MCP3008 reply", ReadOutcome.NO_DEVICE_FILE: "open() failed"}[result.outcome]
    return [scenario.board.title().replace(" Developer Kit", ""), f"setup: {scenario.progress.value}", "ls /dev/spidev*:",
            *(f"  {path}" for path in files or ("(nothing)",)), f"open({scenario.bus}, {scenario.chip_select})",
            f"mode {scenario.mode}, {scenario.speed_hertz / 1e3:g} kHz", "", f"Result: {status}"]


# --- animate ---
ANIMATION_CONTROLS = (
    ControlSpecification("board-number", "Board: 0 Pi 4 / 1 Jetson", 0.0, 1.0, 0.0, 1.0),
    ControlSpecification("channel", "MCP3008 channel", 0.0, 7.0, 0.0, 1.0),
)
ANIMATION_TITLE = "One xfer2() call: down the software stack, 24 clocks on the pins, and back up (simulation)"


def build_stack_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    board = Board.RASPBERRY_PI_4 if values["board-number"] < 0.5 else Board.JETSON_ORIN_NANO
    channel = int(values["channel"])
    bus = 0 if board is Board.RASPBERRY_PI_4 else ASSUMED_JETSON_BUS
    result = simulate_read(ReadScenario(board=board, bus=bus, channel=channel))
    command = device_model.mcp3008_command(channel)
    stack_axes = figure.add_axes((0.05, 0.12, 0.6, 0.75))
    bit_axes = figure.add_axes((0.68, 0.12, 0.3, 0.75))
    layer_count = len(STACK_LAYERS)
    down_frames, wire_frames = 40, 40

    def update(frame: int) -> list[str]:
        stack_axes.clear()
        bit_axes.clear()
        bit_axes.set_axis_off()
        if frame < down_frames:
            layer = min(layer_count - 1, frame * layer_count // down_frames)
            phase = f"tx {command} going down: {STACK_LAYERS[layer][0]}"
            clocks = 0
        elif frame < down_frames + wire_frames:
            layer = layer_count - 2
            clocks = min(24, (frame - down_frames + 1) * 24 // wire_frames)
            phase = f"SoC SPI controller drives the pins: clock {clocks}/24"
        else:
            layer = max(0, layer_count - 1 - (frame - down_frames - wire_frames) * layer_count // (ANIMATION_FRAMES - down_frames - wire_frames))
            clocks = 24
            phase = f"rx {device_model.hex_bytes(result.received or ())} going up: {STACK_LAYERS[layer][0]}"
        draw_stack(stack_axes, highlight=layer)
        stack_axes.set_title(f"{board.title()}: spi.open({bus}, 0)" + (" (bus assumed)" if board is Board.JETSON_ORIN_NANO else ""),
                             fontsize=9, loc="left")
        tx_bits = [bit for value in command for bit in device_model.mode_model.bits_msb_first(value)]
        rx_bits = [bit for value in (result.received or ()) for bit in device_model.mode_model.bits_msb_first(value)]
        for index in range(24):
            y = 23 - index
            shown = index < clocks
            bit_axes.text(0.1, y, str(tx_bits[index]) if shown else "·", fontsize=8, color="tab:blue", family="monospace")
            bit_axes.text(0.6, y, str(rx_bits[index]) if shown else "·", fontsize=8, color="tab:orange", family="monospace")
        bit_axes.text(0.1, 24.5, "MOSI", fontsize=8, color="tab:blue")
        bit_axes.text(0.6, 24.5, "MISO", fontsize=8, color="tab:orange")
        bit_axes.set_xlim(0, 1)
        bit_axes.set_ylim(-1, 25.5)
        done = frame == ANIMATION_FRAMES - 1
        return [phase, f"ADC code: {result.code}  (simulated; a real board reads its own input voltage)" if done else
                "The Python program waits while the kernel and the SPI controller do the work."]

    return update, ANIMATION_FRAMES


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Raspberry Pi 4 · Jetson Orin Nano SPI 설정과 진단 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    boards = [board.value for board in Board]
    pins = commands.add_parser("pins", help="SPI0 핀 표")
    pins.add_argument("--board", choices=boards, default=Board.RASPBERRY_PI_4.value)
    commands.add_parser("numbers", help="세 종류의 번호")
    setup = commands.add_parser("setup", help="활성화 → 재부팅 → 장치 파일")
    setup.add_argument("--board", choices=boards, default=Board.RASPBERRY_PI_4.value)
    setup.add_argument("--progress", choices=[progress.value for progress in SetupProgress], default=SetupProgress.REBOOTED.value)
    setup.add_argument("--jetson-bus", type=int, default=ASSUMED_JETSON_BUS)
    commands.add_parser("stack", help="Python에서 핀까지")
    read = commands.add_parser("read", help="가상 포트로 MCP3008 읽기")
    read.add_argument("--board", choices=boards, default=Board.RASPBERRY_PI_4.value)
    read.add_argument("--progress", choices=[progress.value for progress in SetupProgress], default=SetupProgress.REBOOTED.value)
    read.add_argument("--bus", type=int, default=0)
    read.add_argument("--chip-select", type=int, default=0)
    read.add_argument("--channel", type=int, default=0)
    read.add_argument("--mode", type=int, default=SECTION_19_MODE)
    read.add_argument("--speed-hertz", type=float, default=SECTION_19_SPEED_HERTZ)
    read.add_argument("--jetson-bus", type=int, default=ASSUMED_JETSON_BUS)
    commands.add_parser("diagnose", help="본문 22절 사례")
    commands.add_parser("boards", help="본문 24절 비교")
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "xfer2 한 번을 느리게 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "pins":
            print("\n".join(pins_report(Board(options.board))))
        elif options.command_name == "numbers":
            print("\n".join(numbers_report()))
        elif options.command_name == "setup":
            print("\n".join(setup_report(Board(options.board), SetupProgress(options.progress), options.jetson_bus)))
        elif options.command_name == "stack":
            print("\n".join(stack_report()))
        elif options.command_name == "read":
            scenario = ReadScenario(Board(options.board), SetupProgress(options.progress), options.bus, options.chip_select, options.channel,
                                    options.mode, options.speed_hertz, options.jetson_bus)
            print("\n".join(read_report(scenario)))
        elif options.command_name == "diagnose":
            print("\n".join(diagnose_report()))
        elif options.command_name == "boards":
            print("\n".join(boards_report()))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_stack_scene))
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
