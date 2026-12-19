"""Lab 4: 빠르기만 하면 좋은가 — I²C 풀업과 상승 시간, 통신 오버헤드와 센서 주기, Raspberry Pi 핀 번호,
센서(I²C) → Raspberry Pi → ESP32(UART) 시스템의 시간 예산, 받은 바이트의 해석 (본문 11, 18~20, 23, 24, 26절).

명령:
  rise-time [--pull-up-ohms R ...] [--capacitance-pf C ...]
        상승 시간 t_r = ln(0.7/0.3) × R × C. 100kHz·400kHz에서 HIGH 구간 안에 0.7 VDD에 닿는가
  pull-up [--capacitance-pf C] [--module-pull-up-ohms R ...]
        풀업 저항의 아래 한계(LOW로 당길 때 전류)와 위 한계(상승 시간). 모듈 풀업이 여러 개면 병렬로 작아진다
  overhead
        I²C 레지스터 읽기의 START·주소·ACK·STOP과 UART 시작·정지 비트: 같은 클록에서 실제 데이터 비율 (본문 23절)
  rate [--read-hertz F ...]
        센서 데이터를 몇 Hz로 읽을 수 있는가: 버스 사용률, 따라가지 못할 때 쌓이는 속도 (본문 23절)
  system
        MPU-6050 →(I²C)→ Raspberry Pi →(UART)→ ESP32 → PWM의 시간 예산, 버스 속도 두 가지 (본문 26절)
  pins
        Raspberry Pi 4 40핀 헤더: BCM GPIO 번호와 물리 핀 번호 (본문 20절)
  interpret [--high 0x40] [--low 0x00]
        두 바이트를 16비트 값으로: 바이트 순서·부호를 다르게 읽으면 (본문 24절 6단계 '해석')
  explore [...] [--snapshot 파일.png]    풀업·버스 정전용량·클록을 바꾸며 SCL 파형과 상승 시간을 본다
  animate [--i2c-kilohertz K] [--uart-baud B] [--save 파일.gif]
        온도 변화가 센서 → I²C → 판단 → UART → ESP32 → PWM으로 전해지는 시간을 느리게
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. I²C·UART·GPIO·센서에 접근하지 않는다.
- I²C 규격 값(상승 시간 한계 Standard-mode 1000ns, Fast-mode 300ns, HIGH 판정 0.7 VDD, LOW 0.4V에서 3mA)은 NXP UM10204의 값이다. 수업 전 원문으로 확인한다.
- 버스 정전용량, 모듈 풀업, START·Sr·STOP을 각 1비트 시간으로 센 것, 판단 1ms, ESP32 해석 0.2ms, 명령 메시지 형식,
  1kHz PWM은 설명용 가정이다.
- MPU-6050의 14바이트 연속 읽기(가속도·온도·자이로)와 ±2g에서 16384 LSB/g는 데이터시트로 확인할 값이다.
- Raspberry Pi 4 핀 배치는 본문 20절과 공식 핀아웃 문서로 확인한다.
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
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (FRAME_MILLISECONDS, ControlSpecification, ExplorerUnavailable, SceneUpdate,  # noqa: E402
                            add_animate_command, run_animate_command)
from clock_model import require_positive, require_whole, time_text  # noqa: E402
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
NANO = 1e-9
MICRO = 1e-6
MILLI = 1e-3
PICO = 1e-12
SUPPLY_VOLTS = 3.3                              # Raspberry Pi I²C는 3.3V 논리 (본문 11, 20절)
RISE_FACTOR = math.log(0.7 / 0.3)               # 30% → 70% 상승 시간 = ln(0.7/0.3) × RC ≈ 0.8473 RC
HIGH_FRACTION = 0.7                             # HIGH로 읽히는 하한 0.7 VDD (I²C 규격, 확인할 값)
LOW_FRACTION = 0.3
STANDARD_MODE_HERTZ = 100e3                     # 본문 18절
FAST_MODE_HERTZ = 400e3
RISE_LIMIT_SECONDS = {STANDARD_MODE_HERTZ: 1000 * NANO, FAST_MODE_HERTZ: 300 * NANO}   # UM10204 (확인할 값)
LOW_LEVEL_VOLTS = 0.4                           # LOW 출력 0.4V에서 3mA를 당길 수 있어야 한다 (UM10204, 확인할 값)
SINK_AMPERES = 3e-3
RISE_CASES = ((10e3, 200 * PICO), (4.7e3, 100 * PICO), (2.2e3, 100 * PICO))       # 가정한 풀업·정전용량 조합
DEFAULT_CAPACITANCE = 100 * PICO
ASSUMED_MODULE_PULL_UPS = (10e3, 10e3)          # 센서 모듈 두 개에 각각 10kΩ 풀업이 있다고 가정
START_STOP_BIT_TIMES = 1                        # START, Repeated START, STOP을 각각 1비트 시간으로 센다 (모델)
WHO_AM_I_BYTES = 1
MPU_BURST_BYTES = 14                            # MPU-6050 가속도 6 + 온도 2 + 자이로 6 (데이터시트로 확인)
UART_BITS_PER_BYTE = 10                         # 8N1 (Lab 1)
SENSOR_RATE_HERTZ = 100.0                       # 본문 23절: 100Hz → 10ms
DEFAULT_READ_RATES = (100.0, 500.0, 1000.0, 2000.0)
ASSUMED_FIFO_BYTES = 1024                       # 가정한 센서 FIFO 크기
COMMAND_MESSAGE = b"FAN:75\n"                   # Raspberry Pi → ESP32 명령 (가정한 형식)
ASSUMED_COMPUTE_SECONDS = 1 * MILLI
ASSUMED_PARSE_SECONDS = 0.2 * MILLI
PWM_PERIOD_SECONDS = 1 * MILLI                  # ESP32 PWM 1kHz, 새 듀티는 다음 주기부터 (가정)
SYSTEM_CONFIGURATIONS = ((FAST_MODE_HERTZ, 115200), (STANDARD_MODE_HERTZ, 9600))
ACCELERATION_LSB_PER_G = 16384                  # MPU-6050 ±2g 설정 (데이터시트로 확인)
ANIMATION_FRAMES = 120
ANIMATION_SAMPLE_WAIT = 6.5 * MILLI             # 애니메이션 예: 온도 변화 뒤 다음 센서 샘플까지

# Raspberry Pi 4 40핀 헤더 (물리 핀 → 이름). 본문 20절의 6개 핀과 공식 핀아웃 문서로 확인한다
HEADER_PINS: dict[int, str] = {
    1: "3V3", 2: "5V", 3: "GPIO2 SDA1", 4: "5V", 5: "GPIO3 SCL1", 6: "GND", 7: "GPIO4", 8: "GPIO14 TXD", 9: "GND", 10: "GPIO15 RXD",
    11: "GPIO17", 12: "GPIO18", 13: "GPIO27", 14: "GND", 15: "GPIO22", 16: "GPIO23", 17: "3V3", 18: "GPIO24", 19: "GPIO10",
    20: "GND", 21: "GPIO9", 22: "GPIO25", 23: "GPIO11", 24: "GPIO8", 25: "GND", 26: "GPIO7", 27: "GPIO0", 28: "GPIO1",
    29: "GPIO5", 30: "GND", 31: "GPIO6", 32: "GPIO12", 33: "GPIO13", 34: "GND", 35: "GPIO19", 36: "GPIO16", 37: "GPIO26",
    38: "GPIO20", 39: "GND", 40: "GPIO21",
}
LECTURE_PINS = (("3.3V", None, 1), ("I²C SDA1", 2, 3), ("I²C SCL1", 3, 5), ("GND", None, 6), ("UART TXD", 14, 8), ("UART RXD", 15, 10))

EXPLORE_CONTROLS = (
    ControlSpecification("pull-up-kilohms", "Pull-up (kOhm)", 0.5, 20.0, 4.7, 0.1),
    ControlSpecification("capacitance-pf", "Bus capacitance (pF)", 10.0, 400.0, 100.0, 10.0),
    ControlSpecification("clock-kilohertz", "SCL clock (kHz)", 50.0, 1000.0, 400.0, 50.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("i2c-kilohertz", "I2C clock (kHz)", 100.0, 1000.0, 400.0, 100.0),
    ControlSpecification("uart-baud", "UART baud", 9600.0, 230400.0, 115200.0, 9600.0),
)


# --- 본문 18절: 상승 시간 ---
def rise_time(pull_up_ohms: float, capacitance_farads: float) -> float:
    """30% → 70% VDD 상승 시간. 장치가 선을 놓으면 풀업 R이 버스 정전용량 C를 충전한다."""
    require_positive(pull_up_ohms=pull_up_ohms, capacitance_farads=capacitance_farads)
    return RISE_FACTOR * pull_up_ohms * capacitance_farads


def time_to_fraction(fraction: float, pull_up_ohms: float, capacitance_farads: float) -> float:
    """0V에서 놓았을 때 fraction × VDD에 닿는 시간 = −RC ln(1 − fraction)."""
    if not 0 < fraction < 1:
        raise ValueError(f"fraction은 0과 1 사이: {fraction}")
    require_positive(pull_up_ohms=pull_up_ohms, capacitance_farads=capacitance_farads)
    return -pull_up_ohms * capacitance_farads * math.log(1 - fraction)


@dataclass(frozen=True)
class ClockCheck:
    clock_hertz: float
    rise: float
    rise_limit: float | None            # 규격 한계가 있는 속도(100k·400k)에서만
    high_time: float                    # SCL HIGH 구간 (단순화: 듀티 50%)
    time_to_high: float                 # 놓은 뒤 0.7 VDD에 닿는 시간

    def within_rise_limit(self) -> bool | None:
        return None if self.rise_limit is None else self.rise <= self.rise_limit

    def reaches_high(self) -> bool:
        return self.time_to_high < self.high_time


def clock_check(pull_up_ohms: float, capacitance_farads: float, clock_hertz: float) -> ClockCheck:
    require_positive(clock_hertz=clock_hertz)
    return ClockCheck(clock_hertz, rise_time(pull_up_ohms, capacitance_farads), RISE_LIMIT_SECONDS.get(clock_hertz),
                      0.5 / clock_hertz, time_to_fraction(HIGH_FRACTION, pull_up_ohms, capacitance_farads))


def ohms_text(ohms: float) -> str:
    return f"{ohms / 1e3:.3g}kΩ" if ohms >= 1e3 else f"{ohms:.0f}Ω"


def check_text(check: ClockCheck) -> str:
    limit = check.within_rise_limit()
    verdict = "" if limit is None else (f"규격 한계 {time_text(check.rise_limit)} 안" if limit else f"규격 한계 {time_text(check.rise_limit)} 초과")
    return (f"{check.clock_hertz / 1e3:g}kHz: HIGH 구간 {time_text(check.high_time)} 중 0.7 VDD까지 {time_text(check.time_to_high)} "
            f"({'닿음' if check.reaches_high() else '못 닿음 → HIGH로 읽히지 않을 수 있다'}){', ' + verdict if verdict else ''}")


def rise_time_report(pull_ups: Sequence[float], capacitances: Sequence[float]) -> list[str]:
    lines = [f"t_r = ln(0.7/0.3) × R × C ≈ {RISE_FACTOR:.4f} RC (30%→70% VDD). LOW로 당길 때는 빠르다고 보고 상승만 본다"]
    for pull_up, capacitance in zip(pull_ups, capacitances):
        lines.append(f"  R {ohms_text(pull_up)}, C {capacitance / PICO:g}pF → t_r {time_text(rise_time(pull_up, capacitance))}")
        for clock in (STANDARD_MODE_HERTZ, FAST_MODE_HERTZ):
            lines.append(f"    {check_text(clock_check(pull_up, capacitance, clock))}")
    return lines + ["속도를 올리면 HIGH 구간이 짧아진다. 풀업·배선 길이(정전용량)·클록을 함께 본다 (본문 18절). 규격 값은 원문으로 확인한다"]


# --- 본문 11, 18절: 풀업 범위 ---
def parallel_ohms(resistances: Sequence[float]) -> float:
    if not resistances:
        raise ValueError("저항이 하나 이상 필요하다")
    for value in resistances:
        require_positive(resistance=value)
    return 1 / sum(1 / value for value in resistances)


def minimum_pull_up(supply_volts: float = SUPPLY_VOLTS) -> float:
    """LOW로 당긴 장치가 0.4V 이하를 유지하며 흘릴 수 있는 전류 3mA로 정해지는 가장 작은 풀업."""
    return (supply_volts - LOW_LEVEL_VOLTS) / SINK_AMPERES


def maximum_pull_up(capacitance_farads: float, clock_hertz: float) -> float:
    """상승 시간 한계로 정해지는 가장 큰 풀업."""
    require_positive(capacitance_farads=capacitance_farads)
    if clock_hertz not in RISE_LIMIT_SECONDS:
        raise ValueError("상승 시간 한계는 100kHz·400kHz 값만 넣어 두었다")
    return RISE_LIMIT_SECONDS[clock_hertz] / (RISE_FACTOR * capacitance_farads)


def pull_up_report(capacitance: float, module_pull_ups: Sequence[float]) -> list[str]:
    combined = parallel_ohms(module_pull_ups)
    lines = [f"3.3V, 버스 정전용량 {capacitance / PICO:g}pF(가정)일 때 풀업 범위",
             f"  아래 한계 (3.3 − 0.4)V ÷ 3mA = {ohms_text(minimum_pull_up())}: 더 작으면 LOW로 당길 때 전류가 너무 크다"]
    for clock in (STANDARD_MODE_HERTZ, FAST_MODE_HERTZ):
        lines.append(f"  위 한계 at {clock / 1e3:g}kHz: {ohms_text(maximum_pull_up(capacitance, clock))}: 더 크면 상승이 느리다")
    lines.append(f"  모듈 풀업 {', '.join(ohms_text(value) for value in module_pull_ups)}가 모두 버스에 붙으면 병렬 {ohms_text(combined)}")
    return lines + ["Raspberry Pi 4의 SDA1·SCL1에는 보드 풀업이 이미 있다(본문 11절). 모듈 풀업까지 병렬로 붙으면 합성 저항이 작아진다. "
                    "보드·모듈 문서로 값을 확인한다"]


# --- 본문 23절: 오버헤드 ---
def i2c_read_bits(byte_count: int) -> int:
    """레지스터 읽기의 비트 시간: START + (주소+W, ACK) + (레지스터, ACK) + Sr + (주소+R, ACK) + 바이트마다 (8비트 + ACK/NACK) + STOP.
    START·Sr·STOP은 각각 1비트 시간으로 센다(모델). 클록 늘이기·바이트 사이 쉼은 넣지 않았다."""
    require_whole(1, byte_count=byte_count)
    return 3 * START_STOP_BIT_TIMES + 9 * (3 + byte_count)


def i2c_read_time(byte_count: int, clock_hertz: float) -> float:
    require_positive(clock_hertz=clock_hertz)
    return i2c_read_bits(byte_count) / clock_hertz


def uart_message_time(byte_count: int, baud: float) -> float:
    require_whole(1, byte_count=byte_count)
    require_positive(baud=baud)
    return byte_count * UART_BITS_PER_BYTE / baud


@dataclass(frozen=True)
class OverheadRow:
    label: str
    payload_bits: int
    framing_bits: int           # START/STOP/시작·정지 비트
    addressing_bits: int        # 주소·레지스터 바이트
    acknowledge_bits: int       # ACK/NACK

    def total(self) -> int:
        return self.payload_bits + self.framing_bits + self.addressing_bits + self.acknowledge_bits

    def payload_fraction(self) -> float:
        return self.payload_bits / self.total()


def overhead_rows() -> list[OverheadRow]:
    rows = []
    for label, count in ((f"I2C WHO_AM_I ({WHO_AM_I_BYTES} byte)", WHO_AM_I_BYTES), (f"I2C MPU burst ({MPU_BURST_BYTES} bytes)", MPU_BURST_BYTES)):
        rows.append(OverheadRow(label, 8 * count, 3 * START_STOP_BIT_TIMES, 8 * 3, 3 + count))
    count = len(COMMAND_MESSAGE)
    rows.append(OverheadRow(f"UART {COMMAND_MESSAGE!r} ({count} bytes)", 8 * count, 2 * count, 0, 0))
    return rows


def overhead_report() -> list[str]:
    lines = ["같은 데이터를 보내는 데 필요한 비트 (START·Sr·STOP은 1비트 시간으로 센 모델)"]
    for row in overhead_rows():
        lines.append(f"  {row.label:<30} 전체 {row.total():>3}비트 = 데이터 {row.payload_bits} + 시작/끝 {row.framing_bits} + "
                     f"주소·레지스터 {row.addressing_bits} + ACK/NACK {row.acknowledge_bits} → 데이터 비율 {row.payload_fraction() * 100:.1f}%")
    for count in (WHO_AM_I_BYTES, MPU_BURST_BYTES):
        lines.append(f"  I²C {count}바이트 읽기: 100kHz {time_text(i2c_read_time(count, STANDARD_MODE_HERTZ))}, "
                     f"400kHz {time_text(i2c_read_time(count, FAST_MODE_HERTZ))}")
    lines.append(f"  UART {COMMAND_MESSAGE!r}: 9600 baud {time_text(uart_message_time(len(COMMAND_MESSAGE), 9600))}, "
                 f"115200 baud {time_text(uart_message_time(len(COMMAND_MESSAGE), 115200))}")
    return lines + ["400kHz 버스가 초당 400,000비트의 센서 값을 주지는 않는다. 한 번에 여러 바이트를 읽으면 비율이 오른다 (본문 23절)"]


# --- 본문 23절: 읽는 속도와 센서 주기 ---
def bus_utilization(read_hertz: float, byte_count: int, clock_hertz: float) -> float:
    require_positive(read_hertz=read_hertz)
    return read_hertz * i2c_read_time(byte_count, clock_hertz)


def rate_report(read_rates: Sequence[float]) -> list[str]:
    lines = [f"MPU {MPU_BURST_BYTES}바이트 연속 읽기, 센서는 {SENSOR_RATE_HERTZ:g}Hz로 새 값을 만든다 (본문 23절: 10ms마다)"]
    for read_hertz in read_rates:
        parts = []
        for clock in (STANDARD_MODE_HERTZ, FAST_MODE_HERTZ):
            usage = bus_utilization(read_hertz, MPU_BURST_BYTES, clock)
            parts.append(f"{clock / 1e3:g}kHz 버스 사용률 {usage * 100:5.1f}%{' (따라가지 못함)' if usage > 1 else ''}")
        fresh = min(1.0, SENSOR_RATE_HERTZ / read_hertz)
        lines.append(f"  {read_hertz:>6g}Hz로 읽기: {', '.join(parts)}, 새 값 비율 {fresh * 100:.0f}%")
    produce = 1000.0
    capacity = 1 / i2c_read_time(MPU_BURST_BYTES, STANDARD_MODE_HERTZ)
    backlog = produce - capacity
    samples = ASSUMED_FIFO_BYTES / MPU_BURST_BYTES
    lines.append(f"  센서가 {produce:g}Hz로 만들고 100kHz 버스로 모두 가져와야 한다면: 초당 최대 {capacity:.0f}번 읽기 → 초당 {backlog:.0f}개씩 쌓임, "
                 f"FIFO {ASSUMED_FIFO_BYTES}바이트(가정, {samples:.0f}개분)는 {samples / backlog:.2f}초 만에 넘친다")
    return lines + ["센서 주기보다 자주 읽으면 같은 값을 다시 읽고, 생성량이 통신·처리량보다 많으면 쌓이거나 잃는다 (본문 23절)"]


# --- 본문 26절: 시스템 시간 예산 ---
@dataclass(frozen=True)
class Stage:
    name: str
    shortest: float
    longest: float


def system_stages(i2c_hertz: float, uart_baud: float) -> list[Stage]:
    read = i2c_read_time(MPU_BURST_BYTES, i2c_hertz)
    message = uart_message_time(len(COMMAND_MESSAGE), uart_baud)
    return [Stage("wait for next sensor sample", 0.0, 1 / SENSOR_RATE_HERTZ),
            Stage(f"I2C read {MPU_BURST_BYTES} B", read, read),
            Stage("Pi decides (assumed)", ASSUMED_COMPUTE_SECONDS, ASSUMED_COMPUTE_SECONDS),
            Stage(f"UART {COMMAND_MESSAGE!r}", message, message),
            Stage("ESP32 parses (assumed)", ASSUMED_PARSE_SECONDS, ASSUMED_PARSE_SECONDS),
            Stage("wait for next PWM period", 0.0, PWM_PERIOD_SECONDS)]


def system_report() -> list[str]:
    lines = ["MPU-6050 →(I²C)→ Raspberry Pi 판단 →(UART)→ ESP32 → PWM (본문 26절 구성, 시간 값은 가정 포함)"]
    for i2c_hertz, uart_baud in SYSTEM_CONFIGURATIONS:
        stages = system_stages(i2c_hertz, uart_baud)
        shortest = sum(stage.shortest for stage in stages)
        longest = sum(stage.longest for stage in stages)
        lines.append(f"  I²C {i2c_hertz / 1e3:g}kHz + UART {uart_baud:g} baud: 최소 {time_text(shortest)}, 최대 {time_text(longest)}")
        lines.append("    " + ", ".join(f"{stage.name} {time_text(stage.longest)}" for stage in stages))
    return lines + ["통신 시간보다 '다음 샘플까지 기다림'이 클 수 있다. 어디가 병목인지는 각 단계를 재서 확인한다 (본문 23, 26절)",
                    "실제 구성에서는 센서 주소, 전기적 연결, 핀 점유, 메시지 형식, 오류 대응을 추가로 설계한다 (본문 26절)"]


# --- 본문 20절: 핀 번호 ---
def physical_pin(bcm_gpio: int) -> int:
    """BCM GPIO 번호 → 40핀 헤더의 물리 핀 번호."""
    if isinstance(bcm_gpio, bool) or not isinstance(bcm_gpio, int):
        raise ValueError(f"GPIO 번호는 정수: {bcm_gpio!r}")
    for pin, name in HEADER_PINS.items():
        if name.split()[0] == f"GPIO{bcm_gpio}":
            return pin
    raise ValueError(f"40핀 헤더에 GPIO{bcm_gpio}가 없다")


def pins_report() -> list[str]:
    lines = ["Raspberry Pi 4 40핀 헤더 (본문 20절)"]
    for signal, gpio, pin in LECTURE_PINS:
        mapped = "" if gpio is None else f" (physical_pin({gpio}) = {physical_pin(gpio)})"
        lines.append(f"  {signal:<9} BCM {'—' if gpio is None else f'GPIO{gpio}':<7} 물리 핀 {pin}{mapped}")
    return lines + [f"GPIO2는 물리 핀 2가 아니다. 물리 핀 2는 {HEADER_PINS[2]}다. 라이브러리가 어느 번호 체계를 쓰는지 확인한다",
                    "UART 포트 이름과 사용 가능 여부는 모델·펌웨어·시리얼 콘솔 설정에 따라 다르다 (본문 20절)"]


# --- 본문 24절 6단계: 해석 ---
def combine_signed_16(high_byte: int, low_byte: int) -> int:
    for name, value in (("high_byte", high_byte), ("low_byte", low_byte)):
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFF:
            raise ValueError(f"{name}는 0~255: {value!r}")
    unsigned = (high_byte << 8) | low_byte
    return unsigned - 0x10000 if unsigned >= 0x8000 else unsigned


def interpret_report(high_byte: int, low_byte: int) -> list[str]:
    right = combine_signed_16(high_byte, low_byte)
    swapped = combine_signed_16(low_byte, high_byte)
    unsigned = (high_byte << 8) | low_byte
    return [f"받은 두 바이트: 0x{high_byte:02X} 0x{low_byte:02X} (높은 바이트가 먼저 온다고 가정한 레지스터 쌍)",
            f"  높은 바이트 먼저, 부호 있음: {right} → ±2g 설정이면 {right / ACCELERATION_LSB_PER_G:+.4f} g",
            f"  바이트 순서를 바꿔 읽음:      {swapped} → {swapped / ACCELERATION_LSB_PER_G:+.4f} g",
            f"  부호 없이 읽음:               {unsigned} → {unsigned / ACCELERATION_LSB_PER_G:+.4f} g",
            "통신은 성공했고 바이트도 맞다. 틀린 것은 해석이다. 자료형·바이트 순서·단위·설정을 데이터시트와 맞춘다 (본문 24절)"]


# --- 그림 ---
def scl_trace(pull_up_ohms: float, capacitance: float, clock_hertz: float, periods: int = 3,
              points: int = 1200) -> tuple[np.ndarray, np.ndarray]:
    """LOW 구간은 0V, HIGH 구간은 놓은 순간부터 RC로 충전 (단순화: 듀티 50%, 하강은 즉시)."""
    period = 1 / clock_hertz
    times = np.linspace(0, periods * period, points)
    phase = np.mod(times, period)
    released = phase >= period / 2
    volts = np.where(released, SUPPLY_VOLTS * (1 - np.exp(-(phase - period / 2) / (pull_up_ohms * capacitance))), 0.0)
    return times, volts


def draw_scl(axes: Axes, pull_up_ohms: float, capacitance: float, clock_hertz: float, color: str, label: str) -> None:
    times, volts = scl_trace(pull_up_ohms, capacitance, clock_hertz)
    ideal = np.where(np.mod(times, 1 / clock_hertz) >= 0.5 / clock_hertz, SUPPLY_VOLTS, 0.0)
    axes.plot(times / MICRO, ideal, color="gray", linewidth=0.8, linestyle=":")
    axes.plot(times / MICRO, volts, color=color, linewidth=1.6, label=label)


def draw_rise_time_comparison(figure: Figure) -> list[str]:
    grid = figure.subplots(2, 1)
    colors = ("tab:red", "tab:orange", "tab:green")
    for axes, clock in zip(grid, (STANDARD_MODE_HERTZ, FAST_MODE_HERTZ)):
        for (pull_up, capacitance), color in zip(RISE_CASES, colors):
            check = clock_check(pull_up, capacitance, clock)
            draw_scl(axes, pull_up, capacitance, clock, color,
                     f"{ohms_text(pull_up)}, {capacitance / PICO:g} pF: t_r {check.rise / NANO:.0f} ns"
                     f"{'' if check.reaches_high() else ' (never reaches 0.7 VDD)'}")
        axes.axhline(HIGH_FRACTION * SUPPLY_VOLTS, color="black", linestyle="--", linewidth=0.8)
        axes.text(0.2, HIGH_FRACTION * SUPPLY_VOLTS + 0.08, "0.7 VDD: read as HIGH above this", fontsize=8)
        axes.set_title(f"SCL at {clock / 1e3:g} kHz (rise-time limit {RISE_LIMIT_SECONDS[clock] / NANO:g} ns)", fontsize=10, loc="left")
        axes.set_ylabel("Volts")
        axes.set_ylim(-0.2, 3.9)
        axes.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.01, 1.0))
        axes.grid(alpha=0.3)
    grid[-1].set_xlabel("Time (us); dotted = ideal square clock")
    return rise_time_report([case[0] for case in RISE_CASES], [case[1] for case in RISE_CASES])[1:4]


def draw_pull_up_window(figure: Figure) -> list[str]:
    axes = figure.subplots()
    capacitances = np.linspace(20, 400, 200) * PICO
    lower = minimum_pull_up()
    for clock, color in ((STANDARD_MODE_HERTZ, "tab:blue"), (FAST_MODE_HERTZ, "tab:orange")):
        upper = np.array([maximum_pull_up(float(value), clock) for value in capacitances])
        axes.plot(capacitances / PICO, upper / 1e3, color=color, label=f"largest pull-up at {clock / 1e3:g} kHz (rise-time limit)")
        axes.fill_between(capacitances / PICO, lower / 1e3, np.maximum(upper, lower) / 1e3, color=color, alpha=0.12)
    axes.axhline(lower / 1e3, color="black", linestyle="--", label=f"smallest pull-up {ohms_text(lower)} (3 mA at 0.4 V, 3.3 V)")
    combined = parallel_ohms(ASSUMED_MODULE_PULL_UPS)
    axes.axhline(combined / 1e3, color="tab:purple", linestyle=":", label=f"two 10 kOhm module pull-ups in parallel: {ohms_text(combined)}")
    for pull_up, capacitance in RISE_CASES:
        axes.plot(capacitance / PICO, pull_up / 1e3, "o", color="black")
        axes.annotate(f"{ohms_text(pull_up)}, {capacitance / PICO:g} pF", (capacitance / PICO, pull_up / 1e3), xytext=(5, 5),
                      textcoords="offset points", fontsize=8)
    axes.set_xlabel("Bus capacitance (pF): longer wires and more devices add capacitance")
    axes.set_ylabel("Pull-up resistance (kOhm)")
    axes.set_ylim(0, 12)
    axes.set_title("Pull-up window: between the shaded floor and the curve (I2C limits from UM10204, check the original)",
                   fontsize=10)
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3)
    return pull_up_report(DEFAULT_CAPACITANCE, ASSUMED_MODULE_PULL_UPS)[1:5]


def draw_protocol_overhead(figure: Figure) -> list[str]:
    axes = figure.subplots()
    rows = overhead_rows()
    parts = (("payload", "payload_bits", "tab:green"), ("START/STOP, start/stop bits", "framing_bits", "tab:gray"),
             ("address + register", "addressing_bits", "tab:blue"), ("ACK/NACK", "acknowledge_bits", "tab:orange"))
    for row_index, row in enumerate(rows):
        left = 0
        for label, attribute, color in parts:
            width = getattr(row, attribute)
            axes.barh(row_index, width, left=left, color=color, label=label if row_index == 0 else None)
            left += width
        axes.text(left + 2, row_index, f"{row.total()} bits, payload {row.payload_fraction() * 100:.0f}%", va="center", fontsize=9)
    axes.set_yticks(range(len(rows)), [row.label for row in rows])
    axes.invert_yaxis()
    axes.set_xlim(0, 200)
    axes.set_xlabel("Bit times on the wire (model: START, Sr, STOP = 1 bit time each)")
    axes.set_title("How much of the traffic is the data you wanted?", fontsize=11)
    axes.legend(fontsize=8, loc="lower right")
    axes.grid(alpha=0.3, axis="x")
    return overhead_report()[1:4]


def draw_bus_utilization(figure: Figure) -> list[str]:
    axes = figure.subplots()
    rates = np.linspace(10, 3000, 300)
    for clock, color in ((STANDARD_MODE_HERTZ, "tab:blue"), (FAST_MODE_HERTZ, "tab:orange")):
        usage = [bus_utilization(float(rate), MPU_BURST_BYTES, clock) * 100 for rate in rates]
        limit = 1 / i2c_read_time(MPU_BURST_BYTES, clock)
        axes.plot(rates, usage, color=color, label=f"{clock / 1e3:g} kHz: at most {limit:.0f} reads/s")
    axes.axhline(100, color="black", linestyle="--", linewidth=0.8)
    axes.axvline(SENSOR_RATE_HERTZ, color="tab:green", linestyle=":", label=f"sensor makes new data at {SENSOR_RATE_HERTZ:g} Hz")
    axes.set_xlabel(f"Reads per second ({MPU_BURST_BYTES}-byte burst each)")
    axes.set_ylabel("Bus busy (%)")
    axes.set_ylim(0, 200)
    axes.set_title("Reading faster than the sensor measures only repeats old values; above 100 % the bus cannot keep up",
                   fontsize=10)
    axes.legend(fontsize=9)
    axes.grid(alpha=0.3)
    return rate_report(DEFAULT_READ_RATES)[1:5]


def draw_stage_bars(axes: Axes, stages: Sequence[Stage], row: float, until: float | None = None) -> float:
    start = 0.0
    colors = ("tab:gray", "tab:blue", "tab:purple", "tab:orange", "tab:red", "tab:green")
    for stage, color in zip(stages, colors):
        width = stage.longest
        shown = width if until is None else max(0.0, min(width, until - start))
        if shown > 0:
            axes.barh(row, shown / MILLI, left=start / MILLI, color=color, alpha=0.8, height=0.6)
        start += width
    return start


def draw_system_latency_budget(figure: Figure) -> list[str]:
    axes = figure.subplots()
    labels = []
    for row, (i2c_hertz, uart_baud) in enumerate(SYSTEM_CONFIGURATIONS):
        stages = system_stages(i2c_hertz, uart_baud)
        total = draw_stage_bars(axes, stages, row)
        axes.text(total / MILLI + 0.2, row, f"worst {time_text(total)}", va="center", fontsize=9)
        labels.append(f"I2C {i2c_hertz / 1e3:g} kHz\nUART {uart_baud:g} baud")
    for stage, color in zip(system_stages(*SYSTEM_CONFIGURATIONS[0]), ("tab:gray", "tab:blue", "tab:purple", "tab:orange", "tab:red",
                                                                     "tab:green")):
        axes.barh(-5, 0, color=color, label=stage.name.replace("b'FAN:75\\n'", "command"))
    axes.set_yticks(range(len(labels)), labels)
    axes.set_ylim(-0.6, len(labels) - 0.4)
    axes.invert_yaxis()
    axes.set_xlabel("Worst-case time from a temperature change to a new PWM duty (ms)")
    axes.set_title("Sensor (I2C) → Raspberry Pi → ESP32 (UART) → PWM: where does the time go? (some stage times assumed)",
                   fontsize=10)
    axes.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncols=3)
    axes.grid(alpha=0.3, axis="x")
    return system_report()[1:5]


def draw_pi_header_pins(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    highlight = {pin: color for (_, _, pin), color in zip(LECTURE_PINS, ("tab:red", "tab:blue", "tab:blue", "black", "tab:orange",
                                                                          "tab:orange"))}
    for pin, name in HEADER_PINS.items():
        column = (pin - 1) % 2
        row = (pin - 1) // 2
        x = 4.0 + column * 1.2
        y = 20 - row
        color = highlight.get(pin, "lightgray")
        axes.add_patch(Circle((x, y), 0.38, facecolor=color, alpha=0.9 if pin in highlight else 0.6, edgecolor="gray"))
        axes.text(x, y, str(pin), ha="center", va="center", fontsize=7, color="white" if pin in highlight else "black")
        axes.text(x - 0.6 if column == 0 else x + 0.6, y, name, ha="right" if column == 0 else "left", va="center", fontsize=7,
                  fontweight="bold" if pin in highlight else "normal")
    axes.text(4.6, 21.0, "pin 1 is the square-pad corner (check the board silkscreen)", ha="center", fontsize=8)
    axes.text(9.0, 18.0, "physical pin 3 = GPIO2 (SDA1)\nphysical pin 2 = 5V  ← not GPIO2!", fontsize=10, color="tab:red")
    axes.text(9.0, 15.5, "I2C: pins 3, 5 (+ 3V3 pin 1, GND pin 6)\nUART: pins 8 (TXD), 10 (RXD)", fontsize=10)
    axes.set_xlim(0, 15)
    axes.set_ylim(0, 21.6)
    axes.set_aspect("equal")
    axes.set_title("Raspberry Pi 4 40-pin header: BCM GPIO number vs physical pin (lecture section 20; check the official pinout)",
                   fontsize=10)
    return pins_report()[1:7]


FIGURES: dict[str, FigureEntry] = {
    "rise-time-comparison": FigureEntry("18", "풀업과 배선 정전용량에 따라 SCL은 얼마나 늦게 올라가는가?", draw_rise_time_comparison,
                                        (15, 6.5), "RC model, assumed R and C"),
    "pull-up-window": FigureEntry("11, 18", "풀업 저항은 어느 범위여야 하는가?", draw_pull_up_window, (11, 5.5),
                                  "I2C limits to check, assumed module pull-ups"),
    "protocol-overhead": FigureEntry("23", "버스 비트 중 데이터는 얼마인가?", draw_protocol_overhead, (12, 3.8), "bit-count model"),
    "bus-utilization": FigureEntry("23", "몇 Hz로 읽을 수 있고, 몇 Hz로 읽어야 하는가?", draw_bus_utilization, (11, 5), "bit-count model"),
    "system-latency-budget": FigureEntry("26", "온도 변화가 PWM까지 가는 데 어디서 시간이 드는가?", draw_system_latency_budget,
                                         (13, 5.2), "some stage times assumed"),
    "pi-header-pins": FigureEntry("20", "GPIO2는 몇 번 핀인가?", draw_pi_header_pins, (11, 8), "Raspberry Pi 4 header, check pinout"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    pull_up = values["pull-up-kilohms"] * 1e3
    capacitance = values["capacitance-pf"] * PICO
    clock = values["clock-kilohertz"] * 1e3
    check = clock_check(pull_up, capacitance, clock)
    axes = plot_axes[0]
    draw_scl(axes, pull_up, capacitance, clock, "tab:blue", "SCL")
    axes.axhline(HIGH_FRACTION * SUPPLY_VOLTS, color="black", linestyle="--", linewidth=0.8)
    axes.axhline(LOW_FRACTION * SUPPLY_VOLTS, color="gray", linestyle="--", linewidth=0.8)
    axes.set_ylim(-0.2, 3.8)
    axes.set_ylabel("Volts")
    axes.set_xlabel("Time (us); dashed: 0.3 / 0.7 VDD; dotted: ideal clock")
    axes.set_title("SCL with a pull-up charging the bus capacitance", fontsize=9, loc="left")
    axes.grid(alpha=0.3)
    sm_limit = maximum_pull_up(capacitance, STANDARD_MODE_HERTZ)
    fm_limit = maximum_pull_up(capacitance, FAST_MODE_HERTZ)
    return [f"R        {ohms_text(pull_up)}", f"C        {capacitance / PICO:g} pF", f"Clock    {clock / 1e3:g} kHz", "",
            f"t_r      {check.rise / NANO:.0f} ns", f"HIGH     {check.high_time / NANO:.0f} ns", f"to 0.7V  {check.time_to_high / NANO:.0f} ns",
            "Reaches HIGH" if check.reaches_high() else "NEVER reaches HIGH", "",
            f"Limit Sm 1000 ns: {'OK' if check.rise <= 1000 * NANO else 'over'}",
            f"Limit Fm  300 ns: {'OK' if check.rise <= 300 * NANO else 'over'}", "",
            f"R range at this C:", f"  min {ohms_text(minimum_pull_up())}", f"  max Sm {ohms_text(sm_limit)}", f"  max Fm {ohms_text(fm_limit)}"]


EXPLORE_TITLE = "I2C rise-time explorer: pull-up, bus capacitance and clock speed (RC model; check limits in UM10204)"


# --- animate ---
def build_system_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    i2c_hertz = values["i2c-kilohertz"] * 1e3
    uart_baud = values["uart-baud"]
    stages = system_stages(i2c_hertz, uart_baud)
    durations = [ANIMATION_SAMPLE_WAIT] + [stage.longest for stage in stages[1:-1]]
    after = sum(durations)
    durations.append(math.ceil(after / PWM_PERIOD_SECONDS - 1e-9) * PWM_PERIOD_SECONDS - after)    # 다음 PWM 주기 경계까지
    names = [stage.name for stage in stages]
    starts = np.concatenate([[0.0], np.cumsum(durations)[:-1]])
    total = float(sum(durations))
    axes = figure.add_axes((0.25, 0.25, 0.7, 0.6))
    colors = ("tab:gray", "tab:blue", "tab:purple", "tab:orange", "tab:red", "tab:green")
    bars = [axes.barh(row, 0.0, left=starts[row] / MILLI, color=color, height=0.6)[0] for row, color in enumerate(colors)]
    for row, name in enumerate(names):
        axes.text(-0.02, row, name.replace("b'FAN:75\\n'", "'FAN:75\\n'"), ha="right", va="center", fontsize=8,
                  transform=axes.get_yaxis_transform())
    axes.set_yticks([])
    axes.set_ylim(len(names) - 0.4, -0.6)
    axes.set_xlim(0, total / MILLI * 1.05)
    axes.set_xlabel(f"Time since the temperature changed (ms) — slowed down about {ANIMATION_FRAMES * FRAME_MILLISECONDS * MILLI / total:,.0f}x")
    axes.set_title(f"MPU-6050 →I2C {i2c_hertz / 1e3:g} kHz→ Raspberry Pi →UART {uart_baud:g} baud→ ESP32 → PWM (example case)",
                   fontsize=9, loc="left")
    axes.grid(alpha=0.3, axis="x")
    cursor = axes.axvline(0, color="black", linewidth=1)

    def update(frame: int) -> list[str]:
        now = total * frame / (ANIMATION_FRAMES - 1)
        cursor.set_xdata([now / MILLI] * 2)
        current = "PWM output updated"
        for row, (start, duration) in enumerate(zip(starts, durations)):
            bars[row].set_width(max(0.0, min(duration, now - start)) / MILLI)
            if start <= now < start + duration:
                current = names[row]
        return [f"t = {now / MILLI:6.2f} ms   now: {current}",
                f"I2C read {time_text(durations[1])}, UART message {time_text(durations[3])}, total {time_text(total)}. "
                "Compute and parse times are assumptions. Simulation only."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "From a temperature change to a PWM change: one example through I2C and UART (simulation)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="I²C 상승 시간·오버헤드·시스템 시간 예산·핀 번호 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    rise = commands.add_parser("rise-time", help="풀업·정전용량 → 상승 시간")
    rise.add_argument("--pull-up-ohms", type=float, nargs="+", default=[case[0] for case in RISE_CASES])
    rise.add_argument("--capacitance-pf", type=float, nargs="+", default=[case[1] / PICO for case in RISE_CASES])
    pull_up = commands.add_parser("pull-up", help="풀업 저항 범위와 병렬 풀업")
    pull_up.add_argument("--capacitance-pf", type=float, default=DEFAULT_CAPACITANCE / PICO)
    pull_up.add_argument("--module-pull-up-ohms", type=float, nargs="+", default=list(ASSUMED_MODULE_PULL_UPS))
    commands.add_parser("overhead", help="I²C·UART 오버헤드")
    rate = commands.add_parser("rate", help="읽기 속도와 버스 사용률")
    rate.add_argument("--read-hertz", type=float, nargs="+", default=list(DEFAULT_READ_RATES))
    commands.add_parser("system", help="센서 → Pi → ESP32 → PWM 시간 예산")
    commands.add_parser("pins", help="Raspberry Pi 4 핀 번호")
    interpret = commands.add_parser("interpret", help="두 바이트를 16비트 값으로")
    interpret.add_argument("--high", default="0x40")
    interpret.add_argument("--low", default="0x00")
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "온도 변화가 PWM까지 가는 시간을 느리게 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def parse_byte(text: str) -> int:
    try:
        return int(text, 0)
    except ValueError as error:
        raise ValueError(f"바이트는 0x40 또는 64처럼: {text!r}") from error


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "rise-time":
            if len(options.pull_up_ohms) != len(options.capacitance_pf):
                raise ValueError("--pull-up-ohms와 --capacitance-pf의 개수가 같아야 한다 (짝지어 계산)")
            print("\n".join(rise_time_report(options.pull_up_ohms, [value * PICO for value in options.capacitance_pf])))
        elif options.command_name == "pull-up":
            print("\n".join(pull_up_report(options.capacitance_pf * PICO, options.module_pull_up_ohms)))
        elif options.command_name == "overhead":
            print("\n".join(overhead_report()))
        elif options.command_name == "rate":
            print("\n".join(rate_report(options.read_hertz)))
        elif options.command_name == "system":
            print("\n".join(system_report()))
        elif options.command_name == "pins":
            print("\n".join(pins_report()))
        elif options.command_name == "interpret":
            print("\n".join(interpret_report(parse_byte(options.high), parse_byte(options.low))))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 1, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_system_scene))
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
