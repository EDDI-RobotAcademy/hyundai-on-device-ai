"""Lab 3: 빠른 버스가 곧 빠른 시스템은 아니다 — UART·I²C·SPI 비교, 장치 수와 신호선, 같은 데이터의 선 위 시간,
지연 예산(변환 10ms 대 SPI 0.05ms), 처리량이 병목인 경우, Edge AI 장치별 인터페이스 (본문 01, 09, 10, 21, 23, 25절).

명령:
  compare
        본문 09절 비교표: 클록, 신호선, 장치 구분, ACK, 전이중, 연결 규모, 대표 활용
  wires [--devices N ...]
        장치 수에 따라 필요한 신호선 수 (GND·전원 제외): UART 점대점, I²C 두 선 공유, SPI 3 + 장치마다 CS
  same-data [--bytes N ...] [--spi-hertz F]
        같은 바이트 수를 UART 115200 baud, I²C 400kHz 레지스터 읽기, SPI 1MHz로 옮기는 선 위 시간 (이론 하한)
  latency [--spi-hertz F]
        센서 한 번 읽기의 지연 예산: 변환 10ms + SPI 0.05ms + 소프트웨어(가정). 클록을 두 배로 올리면 (본문 23절)
  throughput [--spi-hertz F ...]
        큰 데이터를 계속 옮기는 장치: 디스플레이 한 화면, 카메라 영상(가정 값)과 SPI 클록 (본문 21, 23절)
  choose
        본문 21절의 장치별 인터페이스와 이유. 먼저 부품이 지원하는 인터페이스를 본다
  explore [...] [--snapshot 파일.png]    SPI 클록·바이트 수·변환 시간·소프트웨어 시간을 바꾸며 지연 예산을 본다
  animate [--clock-kilohertz K] [--conversion-milliseconds M] [--save 파일.gif]
        클록 K와 2K의 경주: 센서 읽기(변환이 지배)와 화면 전송(처리량이 지배)
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. 실제 Raspberry Pi나 Jetson에서 잰 값이 아니다 (본문 10, 23절).
- 본문 값: 1MHz 3바이트 24µs, 변환 10ms 대 SPI 0.05ms(이 Lab은 본문 19절의 500kHz로 3바이트 = 0.048ms를 쓴다), 09·21절의 표.
- 설명용 가정: 운영체제 요청 0.1ms, 트랜잭션 시작·종료 0.02ms, 계산·기록 0.2ms, UART 8N1 115200 baud, I²C 400kHz 레지스터 읽기 모델(E2-04 Lab 4),
  240×240 RGB565 디스플레이, 640×480 RAW10 30fps 카메라, 느린 SPI 주변장치의 최대 클록 100kHz.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "04-uart-i2c-communication" / "lab4-bus-speed-and-system"))
import bus_timing_lab as earlier_bus_model  # noqa: E402  (E2-04 Lab 4: I²C 레지스터 읽기 비트 수, UART 8N1)
from animation_tool import (FRAME_MILLISECONDS, ControlSpecification, ExplorerUnavailable, SceneUpdate,  # noqa: E402
                            add_animate_command, run_animate_command)
from clock_model import require_positive, require_whole, time_text  # noqa: E402
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI = 1e-3
BITS_PER_BYTE = 8
UART_BAUD = 115200
I2C_HERTZ = 400e3
SPI_HERTZ = 1e6                                 # 본문 05, 10절
SECTION_19_SPI_HERTZ = 500e3                    # 본문 19절 예시 설정
ASSUMED_SLOW_PERIPHERAL_HERTZ = 100e3           # 최대 클록이 낮은 SPI 주변장치 (가정)
ADC_TRANSFER_BYTES = 3                          # MCP3008 한 번 읽기 (본문 18절)
CONVERSION_SECONDS = 10 * MILLI                 # 본문 23절: 센서 변환 10ms
ASSUMED_SYSTEM_CALL_SECONDS = 0.1 * MILLI       # 운영체제가 요청을 처리 (가정)
ASSUMED_TRANSACTION_SECONDS = 0.02 * MILLI      # SPI 트랜잭션 시작·종료, CS (가정)
ASSUMED_PROCESSING_SECONDS = 0.2 * MILLI        # 받은 값 계산·기록 (가정)
ASSUMED_SOFTWARE_SECONDS = ASSUMED_SYSTEM_CALL_SECONDS + ASSUMED_TRANSACTION_SECONDS + ASSUMED_PROCESSING_SECONDS
ASSUMED_DISPLAY_PIXELS = (240, 240)
ASSUMED_DISPLAY_BYTES_PER_PIXEL = 2             # RGB565
ASSUMED_CAMERA_PIXELS = (640, 480)
ASSUMED_CAMERA_BITS_PER_PIXEL = 10              # RAW10
ASSUMED_CAMERA_FRAMES_PER_SECOND = 30
DEFAULT_DEVICE_COUNTS = (1, 2, 4, 8)
DEFAULT_SAME_DATA_BYTES = (3, 14)
DEFAULT_THROUGHPUT_CLOCKS = (1e6, 8e6, 32e6)
ANIMATION_FRAMES = 120

COMPARISON_ROWS = (                             # 본문 09절
    ("클록 전달", "별도 클록선 없음", "SCL 공유", "SCLK 제공"),
    ("대표 신호선", "TX·RX", "SDA·SCL", "SCLK·MOSI·MISO·CS"),
    ("다중 장치 구분", "별도 상위 규칙 필요", "주소 사용", "장치별 CS 또는 별도 규칙"),
    ("공통 ACK", "없음", "있음", "없음"),
    ("전이중", "TX/RX로 가능", "기본적으로 단일 SDA", "MOSI/MISO 동시 전송 가능"),
    ("연결 규모", "단순 점대점에 유리", "여러 저속 센서에 편리", "선택선과 배선 비용 고려"),
    ("대표 활용", "로그·장치 간 메시지", "IMU·환경 센서", "ADC·플래시·디스플레이"),
)
COMPARISON_ROWS_ENGLISH = (
    ("Clock", "no clock line", "shared SCL", "SCLK from controller"),
    ("Signal lines", "TX, RX", "SDA, SCL", "SCLK, MOSI, MISO, CS"),
    ("Many devices", "needs a higher-level rule", "7-bit address", "one CS per device"),
    ("Common ACK", "no", "yes", "no"),
    ("Full duplex", "yes (TX and RX)", "no (single SDA)", "yes (MOSI and MISO)"),
    ("Scale", "simple point-to-point", "many slow sensors", "CS lines and wiring cost"),
    ("Typical use", "logs, messages", "IMU, environment sensors", "ADC, flash, display"),
)


@dataclass(frozen=True)
class InterfaceChoice:
    device: str
    device_english: str
    interface: str
    reason: str


EDGE_AI_CHOICES = (                             # 본문 21절
    InterfaceChoice("PC로 실행 로그 전송", "Logs to a PC", "UART / USB serial", "단순한 바이트 스트림에 적합"),
    InterfaceChoice("MPU-6050 가속도·자이로 읽기", "MPU-6050 IMU", "I2C", "지원 인터페이스와 레지스터 구조에 적합"),
    InterfaceChoice("추가 외부 ADC(MCP3008)", "MCP3008 ADC", "SPI", "부품이 SPI 통신을 지원"),
    InterfaceChoice("SPI 기반 소형 LCD", "Small SPI LCD", "SPI", "제품 데이터시트와 전송량을 확인"),
    InterfaceChoice("Raspberry Pi Camera Module V2", "Camera Module V2", "CSI", "카메라용 영상 인터페이스 사용"),
    InterfaceChoice("PC에 USB 웹캠 연결", "USB webcam", "USB", "USB 카메라 프로토콜과 드라이버 사용"),
)


# --- 본문 09절: 신호선 ---
def require_device_count(device_count: int) -> int:
    require_whole(1, device_count=device_count)
    return device_count


def uart_signal_wires(device_count: int) -> int:
    """UART는 점대점: 장치마다 TX·RX 한 쌍(그리고 컨트롤러에 UART 포트 하나씩)."""
    return 2 * require_device_count(device_count)


def i2c_signal_wires(device_count: int) -> int:
    """SDA·SCL 두 선을 모두가 공유한다. 대신 주소가 겹치지 않아야 하고 풀업이 필요하다."""
    require_device_count(device_count)
    return 2


def spi_signal_wires(device_count: int) -> int:
    """SCLK·MOSI·MISO를 공유하고 장치마다 CS 하나."""
    return 3 + require_device_count(device_count)


def wires_report(device_counts: Sequence[int]) -> list[str]:
    lines = ["장치 수   UART(점대점)   I²C   SPI   (신호선만. 공통 GND·전원은 따로)"]
    for count in device_counts:
        lines.append(f"  {count:>4}     {uart_signal_wires(count):>6}       {i2c_signal_wires(count):>4}  {spi_signal_wires(count):>4}")
    return lines + ["UART는 장치마다 포트가 하나씩 더 필요하다. I²C는 두 선이지만 주소 충돌·풀업·저속을 감수한다",
                    "SPI는 장치가 늘 때마다 CS 핀이 하나씩 는다: 컨트롤러에 남은 핀이 있는가? (본문 09절 '선택선과 배선 비용')"]


def compare_report() -> list[str]:
    lines = [f"{'비교 기준':<10} | {'UART':<18} | {'I²C':<18} | SPI(일반적인 4선식)"]
    for row in COMPARISON_ROWS:
        lines.append(f"{row[0]:<10} | {row[1]:<18} | {row[2]:<18} | {row[3]}")
    return lines + ["SPI가 언제나 UART나 I²C보다 빠르다는 뜻은 아니다. 선택 기준은 최대 클록 하나가 아니다 (본문 09절)",
                    "통신이 성립하려면: 전기적 조건(전압·접지·배선), 전송 규칙(언제 0과 1을 읽는가), 데이터의 의미(데이터시트) (본문 01절)"]


# --- 본문 09, 10절: 같은 데이터, 선 위의 시간 ---
def spi_wire_seconds(byte_count: int, clock_hertz: float) -> float:
    require_whole(1, byte_count=byte_count)
    require_positive(clock_hertz=clock_hertz)
    return byte_count * BITS_PER_BYTE / clock_hertz


@dataclass(frozen=True)
class WireTime:
    label: str
    seconds: float
    note: str


def same_data_times(byte_count: int, spi_hertz: float = SPI_HERTZ) -> list[WireTime]:
    return [WireTime(f"UART {UART_BAUD} baud", earlier_bus_model.uart_message_time(byte_count, UART_BAUD), "8N1: 바이트마다 10비트"),
            WireTime(f"I2C {I2C_HERTZ / 1e3:g} kHz", earlier_bus_model.i2c_read_time(byte_count, I2C_HERTZ),
                     f"레지스터 읽기: 주소·레지스터·ACK 포함 {earlier_bus_model.i2c_read_bits(byte_count)}비트"),
            WireTime(f"SPI {spi_hertz / 1e3:g} kHz", spi_wire_seconds(byte_count, spi_hertz), "바이트마다 8비트, 명령은 장치가 정한 바이트 안에"),
            WireTime(f"SPI {ASSUMED_SLOW_PERIPHERAL_HERTZ / 1e3:g} kHz", spi_wire_seconds(byte_count, ASSUMED_SLOW_PERIPHERAL_HERTZ),
                     "최대 클록이 낮은 주변장치(가정)")]


def same_data_report(byte_counts: Sequence[int], spi_hertz: float) -> list[str]:
    require_positive(spi_hertz=spi_hertz)
    lines = []
    for count in byte_counts:
        lines.append(f"{count}바이트를 옮기는 선 위 시간 (이론 하한)")
        for entry in same_data_times(count, spi_hertz):
            lines.append(f"  {entry.label:<17} {time_text(entry.seconds):>9}   {entry.note}")
    return lines + ["SPI가 빠른 이유는 '규격'이 아니라 이번 조건의 클록이다. 주변장치 최대 클록이 낮으면 SPI가 가장 느릴 수도 있다 (본문 09절)",
                    "운영체제·드라이버·장치 변환 시간은 빠져 있다. 실제 지연은 latency에서 본다 (본문 10절)"]


# --- 본문 10, 23절: 지연 예산 ---
@dataclass(frozen=True)
class LatencyStage:
    name: str
    seconds: float
    assumed: bool


def sensor_read_stages(spi_hertz: float, byte_count: int = ADC_TRANSFER_BYTES, conversion_seconds: float = CONVERSION_SECONDS,
                       software_seconds: float | None = None) -> list[LatencyStage]:
    wire = spi_wire_seconds(byte_count, spi_hertz)
    if software_seconds is None:
        software = [LatencyStage("OS handles the request", ASSUMED_SYSTEM_CALL_SECONDS, True),
                    LatencyStage("transaction start/stop", ASSUMED_TRANSACTION_SECONDS, True),
                    LatencyStage("compute and record", ASSUMED_PROCESSING_SECONDS, True)]
    else:
        if software_seconds < 0:
            raise ValueError(f"소프트웨어 시간은 0 이상: {software_seconds}")
        software = [LatencyStage("software (OS, driver, compute)", software_seconds, True)]
    if conversion_seconds < 0:
        raise ValueError(f"변환 시간은 0 이상: {conversion_seconds}")
    return [LatencyStage("sensor conversion", conversion_seconds, False), *software[:2],
            LatencyStage(f"SPI wire time ({byte_count} B)", wire, False), *software[2:]]


def total_seconds(stages: Sequence[LatencyStage]) -> float:
    return sum(stage.seconds for stage in stages)


def latency_report(spi_hertz: float) -> list[str]:
    require_positive(spi_hertz=spi_hertz)
    lines = ["센서 한 번 읽기 (본문 23절의 교육용 가상 예시: 변환 10ms, SPI 약 0.05ms)"]
    for hertz in (spi_hertz, 2 * spi_hertz):
        stages = sensor_read_stages(hertz)
        total = total_seconds(stages)
        lines.append(f"  SPI {hertz / 1e3:g} kHz: 전체 {time_text(total)}")
        for stage in stages:
            lines.append(f"    {stage.name:<28} {time_text(stage.seconds):>9}  {stage.seconds / total * 100:5.2f}%{'  (가정)' if stage.assumed else ''}")
    before = total_seconds(sensor_read_stages(spi_hertz))
    after = total_seconds(sensor_read_stages(2 * spi_hertz))
    return lines + [f"클록을 두 배로: 전체 {time_text(before)} → {time_text(after)}, {(1 - after / before) * 100:.2f}% 줄었다",
                    "SPI 클록을 올리면 전체 AI FPS도 비례해서 오른다? 전체 파이프라인에서 SPI가 병목일 때만 의미가 있다 (본문 25절)"]


def latency_speedup(fixed_seconds: float, wire_seconds: float, clock_factor: float) -> float:
    """고정 시간 + 선 위 시간 / 배율. 전체가 몇 배 빨라지는가."""
    return (fixed_seconds + wire_seconds) / (fixed_seconds + wire_seconds / clock_factor)


# --- 본문 21, 23절: 처리량 ---
def display_frame_bytes() -> int:
    return ASSUMED_DISPLAY_PIXELS[0] * ASSUMED_DISPLAY_PIXELS[1] * ASSUMED_DISPLAY_BYTES_PER_PIXEL


def frames_per_second_limit(frame_bytes: int, clock_hertz: float) -> float:
    """한 데이터선, 쉼 없이 보낼 때의 상한."""
    return 1 / spi_wire_seconds(frame_bytes, clock_hertz)


def camera_bits_per_second() -> float:
    width, height = ASSUMED_CAMERA_PIXELS
    return width * height * ASSUMED_CAMERA_BITS_PER_PIXEL * ASSUMED_CAMERA_FRAMES_PER_SECOND


def throughput_report(clocks: Sequence[float]) -> list[str]:
    frame = display_frame_bytes()
    width, height = ASSUMED_DISPLAY_PIXELS
    lines = [f"디스플레이 {width}×{height}, 픽셀당 {ASSUMED_DISPLAY_BYTES_PER_PIXEL}바이트(가정) → 한 화면 {frame:,}바이트"]
    for clock in clocks:
        lines.append(f"  SPI {clock / 1e6:g} MHz: 한 화면 {time_text(spi_wire_seconds(frame, clock))}, 최대 {frames_per_second_limit(frame, clock):.2f} 화면/초")
    camera = camera_bits_per_second()
    camera_width, camera_height = ASSUMED_CAMERA_PIXELS
    lines.append(f"카메라 {camera_width}×{camera_height} RAW{ASSUMED_CAMERA_BITS_PER_PIXEL} {ASSUMED_CAMERA_FRAMES_PER_SECOND}fps(가정) → "
                 f"{camera / 1e6:.2f} Mbit/s: 데이터선 하나의 SPI라면 클록 {camera / 1e6:.1f} MHz 이상이 쉬지 않고 필요하다")
    return lines + ["화면처럼 큰 데이터를 계속 옮기면 클록이 두 배일 때 시간이 절반이 된다: 여기서는 버스 처리량이 병목이다 (본문 23절)",
                    "그래서 카메라는 CSI·USB 같은 영상 전용 인터페이스를 쓴다 (본문 21절). 실제 데이터율은 센서·모드 문서로 확인한다"]


def choose_report() -> list[str]:
    lines = ["본문 21절: 소형 Edge AI 장치의 인터페이스"]
    for choice in EDGE_AI_CHOICES:
        lines.append(f"  {choice.device:<30} {choice.interface:<18} {choice.reason}")
    return lines + ["순서: 부품이 지원하는 인터페이스 → 데이터 크기·주기·허용 지연 → 버스 공유 → OS·드라이버 지원 → 전압·배선 (본문 23절)",
                    "'빠를 것 같아서 SPI'가 아니다. MPU-6050은 I²C, Camera Module V2는 CSI다 (본문 17, 21절)"]


# --- 그림 ---
def draw_bus_comparison_table(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    table = axes.table(cellText=[list(row[1:]) for row in COMPARISON_ROWS_ENGLISH], rowLabels=[row[0] for row in COMPARISON_ROWS_ENGLISH],
                       colLabels=["UART", "I2C", "SPI (4-wire)"], loc="center", cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 1.8)
    for (row, column), cell in table.get_celld().items():
        if row == 0:
            cell.set_facecolor("#dbe9f6")
        elif column == -1:
            cell.set_facecolor("#f0f0f0")
    axes.set_title("UART, I2C, SPI: different design choices, not faster and slower versions of one thing", fontsize=11)
    return compare_report()[1:4]


def draw_signal_wires_vs_devices(figure: Figure) -> list[str]:
    axes = figure.subplots()
    counts = np.arange(1, 9)
    for name, function, color, marker in (("UART (point-to-point)", uart_signal_wires, "tab:green", "s"),
                                          ("I2C (shared, needs unique addresses)", i2c_signal_wires, "tab:blue", "o"),
                                          ("SPI (shared + one CS each)", spi_signal_wires, "tab:orange", "^")):
        axes.plot(counts, [function(int(count)) for count in counts], marker=marker, color=color, label=name)
    axes.set_xlabel("Number of peripherals")
    axes.set_ylabel("Signal lines at the controller (GND and power not counted)")
    axes.set_xticks(counts)
    axes.grid(alpha=0.3)
    axes.legend(loc="upper left")
    axes.set_title("Wiring cost grows differently: SPI adds one CS per peripheral", fontsize=11)
    return wires_report((1, 4, 8))[:4]


def draw_same_data_wire_time(figure: Figure) -> list[str]:
    grid = figure.subplots(1, 2)
    colors = ("tab:green", "tab:blue", "tab:orange", "tab:red")
    for axes, count in zip(grid, DEFAULT_SAME_DATA_BYTES):
        times = same_data_times(count)
        values = [entry.seconds * 1e6 for entry in times]
        bars = axes.barh([entry.label for entry in times], values, color=colors)
        for bar, value in zip(bars, values):
            axes.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, f" {value:.0f} us", va="center", fontsize=9)
        axes.invert_yaxis()
        axes.set_xlim(0, max(values) * 1.3)
        axes.set_xlabel("Time on the wire (us), theoretical lower bound")
        axes.set_title(f"{count} bytes", fontsize=10)
        axes.grid(axis="x", alpha=0.3)
    figure.suptitle("Same bytes, different buses (I2C includes address/register/ACK; 100 kHz SPI peripheral is assumed)", fontsize=11)
    return same_data_report((3,), SPI_HERTZ)[:5]


def draw_stage_row(axes: Axes, stages: Sequence[LatencyStage], row: float, until: float | None = None) -> float:
    colors = {"sensor conversion": "#bbbbbb"}
    start = 0.0
    for stage in stages:
        width = stage.seconds * 1e3
        if until is not None:
            width = max(0.0, min(width, until - start))
        color = colors.get(stage.name, "tab:orange" if stage.name.startswith("SPI") else "tab:blue")
        axes.barh(row, width, left=start, color=color, edgecolor="white", height=0.5)
        start += stage.seconds * 1e3
    return start


def draw_latency_budget(figure: Figure) -> list[str]:
    grid = figure.subplots(2, 1)
    clocks = (SECTION_19_SPI_HERTZ, 2 * SECTION_19_SPI_HERTZ, 8e6)
    for row, clock in enumerate(clocks):
        end = draw_stage_row(grid[0], sensor_read_stages(clock), row)
        grid[0].text(end, row, f"  {end:.3f} ms", va="center", fontsize=9)
    grid[0].set_yticks(range(len(clocks)), [f"SPI {clock / 1e3:g} kHz" for clock in clocks])
    grid[0].invert_yaxis()
    grid[0].set_xlim(0, 12)
    grid[0].set_xlabel("ms")
    grid[0].set_title("Whole read: gray = sensor conversion 10 ms, blue = software (assumed), orange = SPI wire time", fontsize=10)
    for row, clock in enumerate(clocks):
        stages = [stage for stage in sensor_read_stages(clock) if stage.name != "sensor conversion"]
        end = draw_stage_row(grid[1], stages, row)
        grid[1].text(end, row, f"  wire {spi_wire_seconds(ADC_TRANSFER_BYTES, clock) * 1e3:.3f} ms", va="center", fontsize=9)
    grid[1].set_yticks(range(len(clocks)), [f"SPI {clock / 1e3:g} kHz" for clock in clocks])
    grid[1].invert_yaxis()
    grid[1].set_xlim(0, 0.5)
    grid[1].set_xlabel("ms (zoom: without the conversion)")
    grid[1].set_title("Zoom: doubling the clock halves only the orange part", fontsize=10)
    figure.suptitle("Lecture section 23: an educational example, not a measurement on a Raspberry Pi or Jetson", fontsize=11)
    report = latency_report(SECTION_19_SPI_HERTZ)
    return [report[1], report[7], report[-2]]


def draw_bandwidth_bound_transfer(figure: Figure) -> list[str]:
    grid = figure.subplots(1, 2)
    clocks = np.geomspace(100e3, 64e6, 120)
    sensor = [total_seconds(sensor_read_stages(float(clock))) * 1e3 for clock in clocks]
    frame = display_frame_bytes()
    display = [spi_wire_seconds(frame, float(clock)) * 1e3 for clock in clocks]
    grid[0].semilogx(clocks / 1e6, sensor, color="tab:gray")
    grid[0].set_ylim(0, 12)
    grid[0].set_title("Sensor read (conversion 10 ms dominates)", fontsize=10)
    grid[0].set_ylabel("Total time per read (ms)")
    grid[1].loglog(clocks / 1e6, display, color="tab:orange")
    grid[1].set_title(f"Display frame {frame:,} bytes (assumed): wire time dominates", fontsize=10)
    grid[1].set_ylabel("Time per frame (ms)")
    for axes in grid:
        axes.set_xlabel("SPI clock (MHz)")
        axes.grid(alpha=0.3, which="both")
    for clock in (1e6, 8e6, 32e6):
        grid[1].plot(clock / 1e6, spi_wire_seconds(frame, clock) * 1e3, "o", color="black")
        grid[1].annotate(f"{frames_per_second_limit(frame, clock):.1f} frames/s", (clock / 1e6, spi_wire_seconds(frame, clock) * 1e3),
                         textcoords="offset points", xytext=(6, 6), fontsize=8)
    figure.suptitle("Latency-bound vs throughput-bound: the clock matters only when the wire is the bottleneck", fontsize=11)
    return throughput_report(DEFAULT_THROUGHPUT_CLOCKS)[:5]


def draw_edge_ai_interface_map(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.set_axis_off()
    axes.add_patch(FancyBboxPatch((4.0, 2.4), 3.0, 1.8, boxstyle="round,pad=0.1", facecolor="#dbe9f6", edgecolor="tab:blue"))
    axes.text(5.5, 3.3, "Raspberry Pi 4 /\nJetson Orin Nano", ha="center", va="center", fontsize=10, fontweight="bold")
    colors = {"UART / USB serial": "tab:green", "I2C": "tab:blue", "SPI": "tab:orange", "CSI": "tab:purple", "USB": "tab:brown"}
    places = ((0.3, 5.4), (0.3, 3.3), (0.3, 1.2), (9.0, 5.4), (9.0, 3.3), (9.0, 1.2))
    for choice, (x, y) in zip(EDGE_AI_CHOICES, places):
        axes.add_patch(FancyBboxPatch((x, y - 0.35), 2.4, 0.7, boxstyle="round,pad=0.05", facecolor="#f7f7f7", edgecolor="gray"))
        axes.text(x + 1.2, y, choice.device_english, ha="center", va="center", fontsize=9)
        edge_x = x + 2.4 if x < 4 else x
        board_x = 4.0 if x < 4 else 7.0
        color = colors[choice.interface]
        axes.plot([edge_x, board_x], [y, 3.3], color=color, linewidth=2)
        axes.text(edge_x + (0.1 if x < 4 else -0.1), y + 0.5, choice.interface, ha="left" if x < 4 else "right", fontsize=9, color=color,
                  fontweight="bold")
    axes.text(5.5, 0.2, "Start from the interface the part supports, then size, rate, latency, sharing, drivers, voltage", ha="center",
              fontsize=9, color="tab:red")
    axes.set_xlim(0, 11.6)
    axes.set_ylim(0, 6.2)
    axes.set_title("A small Edge AI device: each part talks over the interface it was built for (lecture section 21)", fontsize=11)
    return choose_report()[1:7]


FIGURES: dict[str, FigureEntry] = {
    "bus-comparison-table": FigureEntry("09", "UART·I²C·SPI는 무엇이 다른가?", draw_bus_comparison_table, (12, 5), "lecture table"),
    "signal-wires-vs-devices": FigureEntry("09", "장치가 늘면 신호선은 몇 개가 되는가?", draw_signal_wires_vs_devices, (9, 5.5),
                                           "signal lines only"),
    "same-data-wire-time": FigureEntry("09, 10", "같은 바이트를 옮기는 데 버스마다 얼마나 걸리는가?", draw_same_data_wire_time, (13, 4.5),
                                       "theoretical, slow peripheral assumed"),
    "latency-budget": FigureEntry("10, 23", "SPI 클록을 두 배로 올리면 전체가 빨라지는가?", draw_latency_budget, (12, 7),
                                  "software times assumed"),
    "bandwidth-bound-transfer": FigureEntry("21, 23", "클록이 중요한 때와 중요하지 않은 때는?", draw_bandwidth_bound_transfer, (13, 5),
                                            "display size assumed"),
    "edge-ai-interface-map": FigureEntry("21", "Edge AI 장치의 부품들은 각각 어떤 인터페이스를 쓰는가?", draw_edge_ai_interface_map, (12, 6),
                                         "lecture table"),
}


# --- explore ---
EXPLORE_CONTROLS = (
    ControlSpecification("spi-clock-kilohertz", "SPI clock (kHz)", 100.0, 20000.0, SECTION_19_SPI_HERTZ / 1e3, 100.0),
    ControlSpecification("transfer-bytes", "Bytes per read", 1.0, 64.0, float(ADC_TRANSFER_BYTES), 1.0),
    ControlSpecification("conversion-milliseconds", "Sensor conversion (ms)", 0.0, 20.0, CONVERSION_SECONDS / MILLI, 0.5),
    ControlSpecification("software-milliseconds", "Software overhead (ms, assumed)", 0.0, 2.0, ASSUMED_SOFTWARE_SECONDS / MILLI, 0.02),
)
EXPLORE_TITLE = "SPI latency explorer: does a faster clock make the whole read faster? (lecture section 23, educational numbers)"


def explorer_stages(values: Mapping[str, float], clock_hertz: float) -> list[LatencyStage]:
    return sensor_read_stages(clock_hertz, int(values["transfer-bytes"]), values["conversion-milliseconds"] * MILLI,
                              values["software-milliseconds"] * MILLI)


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    clock = values["spi-clock-kilohertz"] * 1e3
    bar_axes, curve_axes = plot_axes
    totals = []
    for row, hertz in enumerate((clock, 2 * clock)):
        stages = explorer_stages(values, hertz)
        totals.append(draw_stage_row(bar_axes, stages, row))
        bar_axes.text(totals[-1], row, f"  {totals[-1]:.3f} ms", va="center", fontsize=9)
    bar_axes.set_yticks((0, 1), (f"{clock / 1e3:g} kHz", f"{2 * clock / 1e3:g} kHz"))
    bar_axes.invert_yaxis()
    bar_axes.set_xlim(0, max(totals) * 1.25 + 1e-6)
    bar_axes.set_xlabel("ms")
    bar_axes.set_title("gray = conversion, blue = software, orange = SPI wire", fontsize=9, loc="left")
    clocks = np.geomspace(100e3, 40e6, 100)
    curve = [total_seconds(explorer_stages(values, float(hertz))) * 1e3 for hertz in clocks]
    wire = [spi_wire_seconds(int(values["transfer-bytes"]), float(hertz)) * 1e3 for hertz in clocks]
    curve_axes.semilogx(clocks / 1e3, curve, color="black", label="whole read")
    curve_axes.semilogx(clocks / 1e3, wire, color="tab:orange", label="SPI wire only")
    curve_axes.plot(clock / 1e3, totals[0], "o", color="black")
    curve_axes.set_xlabel("SPI clock (kHz)")
    curve_axes.set_ylabel("ms")
    curve_axes.set_ylim(0, max(curve) * 1.1 + 1e-6)
    curve_axes.grid(alpha=0.3, which="both")
    curve_axes.legend(loc="upper right", fontsize=8)
    stages = explorer_stages(values, clock)
    wire_now = spi_wire_seconds(int(values["transfer-bytes"]), clock)
    total_now = total_seconds(stages)
    return [f"Wire time   {time_text(wire_now)}", f"Whole read  {time_text(total_now)}", f"Wire share  {wire_now / total_now * 100:.2f} %", "",
            "Clock x2:", f"  whole read {(1 - totals[1] / totals[0]) * 100:.2f} % shorter", "  wire time 50.00 % shorter", "",
            "Bottleneck:", f"  {max(stages, key=lambda stage: stage.seconds).name}"]


# --- animate ---
ANIMATION_CONTROLS = (
    ControlSpecification("clock-kilohertz", "Base SPI clock (kHz)", 100.0, 4000.0, SECTION_19_SPI_HERTZ / 1e3, 100.0),
    ControlSpecification("conversion-milliseconds", "Sensor conversion (ms)", 0.0, 20.0, CONVERSION_SECONDS / MILLI, 0.5),
)
ANIMATION_TITLE = "Race: clock K vs 2K. A sensor read (conversion-bound) and a display frame (wire-bound). Educational numbers"


def build_race_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    clock = values["clock-kilohertz"] * 1e3
    conversion = values["conversion-milliseconds"] * MILLI
    sensor_axes = figure.add_axes((0.15, 0.58, 0.8, 0.28))
    display_axes = figure.add_axes((0.15, 0.15, 0.8, 0.28))
    frame = display_frame_bytes()
    sensor_rows = [sensor_read_stages(hertz, conversion_seconds=conversion) for hertz in (clock, 2 * clock)]
    display_rows = [[LatencyStage("SPI frame", spi_wire_seconds(frame, hertz), False)] for hertz in (clock, 2 * clock)]
    sensor_end = max(total_seconds(row) for row in sensor_rows) * 1e3
    display_end = max(total_seconds(row) for row in display_rows) * 1e3
    playback_milliseconds = ANIMATION_FRAMES * FRAME_MILLISECONDS
    sensor_slowdown = playback_milliseconds / sensor_end
    display_slowdown = playback_milliseconds / display_end

    def update(frame_index: int) -> list[str]:
        fraction = frame_index / (ANIMATION_FRAMES - 1)
        texts = []
        for axes, rows, end, title in ((sensor_axes, sensor_rows, sensor_end, "Sensor read (3 bytes)"),
                                       (display_axes, display_rows, display_end, f"Display frame ({frame:,} bytes, assumed)")):
            axes.clear()
            now = end * fraction
            for row, stages in enumerate(rows):
                finish = draw_stage_row(axes, stages, row, until=now)
                axes.text(min(now, finish), row, "  done" if now >= finish else "", va="center", fontsize=9)
            axes.axvline(now, color="black", linewidth=1)
            axes.set_yticks((0, 1), (f"{clock / 1e3:g} kHz", f"{2 * clock / 1e3:g} kHz"))
            axes.invert_yaxis()
            axes.set_xlim(0, end * 1.15)
            axes.set_xlabel("ms")
            totals = [total_seconds(stages) * 1e3 for stages in rows]
            axes.set_title(f"{title}: {totals[0]:.3f} ms vs {totals[1]:.3f} ms ({(1 - totals[1] / totals[0]) * 100:.1f}% shorter)",
                           fontsize=9, loc="left")
            texts.append(f"{title.split(' (')[0]} {now:.3f} ms")
        return ["   ".join(texts), f"Each panel has its own time axis: sensor panel about {sensor_slowdown:.0f}x slower than real time, display panel about {display_slowdown:.1f}x."]

    return update, ANIMATION_FRAMES


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="UART·I²C·SPI 비교와 지연 예산 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("compare", help="본문 09절 비교표")
    wires = commands.add_parser("wires", help="장치 수 → 신호선 수")
    wires.add_argument("--devices", type=int, nargs="+", default=list(DEFAULT_DEVICE_COUNTS))
    same = commands.add_parser("same-data", help="같은 바이트, 버스마다 선 위 시간")
    same.add_argument("--bytes", type=int, nargs="+", default=list(DEFAULT_SAME_DATA_BYTES))
    same.add_argument("--spi-hertz", type=float, default=SPI_HERTZ)
    latency = commands.add_parser("latency", help="센서 한 번 읽기의 지연 예산")
    latency.add_argument("--spi-hertz", type=float, default=SECTION_19_SPI_HERTZ)
    throughput = commands.add_parser("throughput", help="화면·영상처럼 큰 데이터")
    throughput.add_argument("--spi-hertz", type=float, nargs="+", default=list(DEFAULT_THROUGHPUT_CLOCKS))
    commands.add_parser("choose", help="본문 21절 장치별 인터페이스")
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "클록 K와 2K의 경주 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "compare":
            print("\n".join(compare_report()))
        elif options.command_name == "wires":
            print("\n".join(wires_report(options.devices)))
        elif options.command_name == "same-data":
            print("\n".join(same_data_report(options.bytes, options.spi_hertz)))
        elif options.command_name == "latency":
            print("\n".join(latency_report(options.spi_hertz)))
        elif options.command_name == "throughput":
            for clock in options.spi_hertz:
                require_positive(spi_hertz=clock)
            print("\n".join(throughput_report(options.spi_hertz)))
        elif options.command_name == "choose":
            print("\n".join(choose_report()))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_race_scene))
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
