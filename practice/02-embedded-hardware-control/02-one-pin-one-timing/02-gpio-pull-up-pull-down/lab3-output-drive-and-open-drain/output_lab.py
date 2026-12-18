"""Lab 3: 출력은 구동 회로다 — Push-Pull과 Open-Drain, LED 전류, 공유선(I²C), 5V 신호, 큰 부하 (본문 10~12, 19, 20절).

명령:
  led [--resistances R [R ...]] [--forward-volts V] [--driver-ohms R] [--pin-limit-milliamps I]
        3.3V 출력 → 저항 → LED 전류 (본문 11절: 330Ω, 2.0V → 3.94mA)
  divider [--input-volts V] [--top-ohms R] [--bottom-ohms R] [--pin-picofarads C]
        5V 신호를 분압해 3.3V 입력에 넣을 때의 전압과 느려지는 정도 (본문 19절)
  bus [--pull-up-ohms R [R ...]] [--capacitance-picofarads C]
        Open-Drain 공유선: 누구든 LOW로 당기면 LOW, 아무도 안 당기면 풀업으로 HIGH. 풀업 값에 따른 상승 시간
  contention [--driver-ohms R]
        Push-Pull 출력 둘이 반대로 구동할 때 흐르는 전류 (출력 충돌)
  explore [...] [--snapshot 파일.png]
        슬라이더로 LED 저항·순방향 전압·구동 저항, 공유선 풀업·정전용량을 바꾸며 본다
  animate [--pull-up-kilohms R] [--save 파일.gif]
        Open-Drain 장치 두 개가 한 선을 나눠 쓰는 모습을 느리게 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

Raspberry Pi를 가정한 시뮬레이션이다. GPIO·I²C·LED에 접근하지 않는다. 다음은 설명용 가정값이다:
핀 전류 한계 16mA, 출력 구동 저항 30Ω, 공유선 정전용량 100pF, 핀 정전용량 10pF, 릴레이 코일 70mA, 소형 모터 기동 500mA.
I²C 상승 시간 한계(Standard 1000ns, Fast 300ns)는 I²C 규격에서 온 값이다 (규격 문서로 확인한다).
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
sys.path.insert(0, str(LESSON / "lab1-input-levels-and-floating"))
sys.path.insert(1, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(2, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402
from gpio_model import (ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, SUPPLY_VOLTS,  # noqa: E402
                        amps_text, ohms_text, require_non_negative, require_positive, time_text, volts_text)

DEFAULT_OUTPUT = HERE / "figures"
PICO = 1e-12
NANO = 1e-9
MICRO = 1e-6
MILLI = 1e-3
LECTURE_LED_FORWARD_VOLTS = 2.0     # 본문 11절
LECTURE_LED_RESISTOR_OHMS = 330.0   # 본문 11절
ASSUMED_BLUE_LED_FORWARD_VOLTS = 3.0
ASSUMED_PIN_LIMIT_AMPS = 16e-3      # 설명용 가정. 핀·보드 전체 한계는 하드웨어 문서로 확인한다 (본문 11절)
ASSUMED_DRIVER_OHMS = 30.0          # 출력 구동 소자의 내부 저항 가정
ASSUMED_BUS_CAPACITANCE_FARADS = 100e-12
ASSUMED_PIN_CAPACITANCE_FARADS = 10e-12
BOARD_I2C_PULL_UP_OHMS = 1.8e3      # Raspberry Pi 보드의 GPIO2·3 풀업 (보드 문서로 확인)
I2C_STANDARD_RISE_LIMIT_SECONDS = 1000e-9
I2C_FAST_RISE_LIMIT_SECONDS = 300e-9
RISE_LOW_FRACTION = 0.3             # I²C 상승 시간은 0.3 VDD → 0.7 VDD로 잰다
RISE_HIGH_FRACTION = 0.7
ASSUMED_RELAY_COIL_AMPS = 70e-3
ASSUMED_MOTOR_START_AMPS = 500e-3
SENSOR_VOLTS = 5.0
LECTURE_DIVIDER = (10e3, 15e3)      # 위 10kΩ, 아래 15kΩ → 5V × 15/25 = 3.0V
ANIMATION_FRAMES = 100
EXPLORE_BITS = (1, 0, 1, 1, 0, 0, 1, 0, 1, 1)
EXPLORE_BIT_SECONDS = 2.5e-6        # 400 kbit/s 쯤의 한 비트 (Fast 모드 예)
EXPLORE_CONTROLS = (
    ControlSpecification("led-ohms", "LED resistor (Ω)", 47.0, 2000.0, LECTURE_LED_RESISTOR_OHMS, 1.0),
    ControlSpecification("forward-volts", "LED forward (V)", 1.6, 3.3, LECTURE_LED_FORWARD_VOLTS, 0.05),
    ControlSpecification("driver-ohms", "Driver resistance (Ω)", 0.0, 100.0, 0.0, 1.0),
    ControlSpecification("pull-up-kilohms", "Bus pull-up (kΩ)", 0.5, 20.0, BOARD_I2C_PULL_UP_OHMS / 1e3, 0.1),
    ControlSpecification("bus-picofarads", "Bus capacitance (pF)", 10.0, 400.0, ASSUMED_BUS_CAPACITANCE_FARADS / PICO, 5.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("pull-up-kilohms", "Bus pull-up (kΩ)", 0.5, 20.0, 4.7, 0.1),
)



# --- 계산 ---
def led_current_amps(supply_volts: float, forward_volts: float, resistance_ohms: float, driver_ohms: float = 0.0) -> float:
    """(V - Vf) / (R + 구동 저항). Vf가 전원 이상이면 LED가 켜지지 않는다고 보고 0 (이상적 LED 모델)."""
    require_positive(supply_volts=supply_volts, resistance_ohms=resistance_ohms, forward_volts=forward_volts)
    require_non_negative(driver_ohms=driver_ohms)
    return max(0.0, (supply_volts - forward_volts) / (resistance_ohms + driver_ohms))


def divider_output_volts(input_volts: float, top_ohms: float, bottom_ohms: float) -> float:
    """V_out = V_in × R_bottom / (R_top + R_bottom) (모듈 1 · 2차시 분압)."""
    require_non_negative(input_volts=input_volts)
    require_positive(top_ohms=top_ohms, bottom_ohms=bottom_ohms)
    return input_volts * bottom_ohms / (top_ohms + bottom_ohms)


def divider_source_ohms(top_ohms: float, bottom_ohms: float) -> float:
    """분압점에서 본 저항 (두 저항의 병렬). 이 저항이 핀 정전용량을 충전하므로 신호 가장자리가 느려진다."""
    require_positive(top_ohms=top_ohms, bottom_ohms=bottom_ohms)
    return top_ohms * bottom_ohms / (top_ohms + bottom_ohms)


def open_drain_level(pulls_low: Sequence[bool]) -> int:
    """공유선의 논리 값: 하나라도 LOW로 당기면 0, 아무도 안 당기면 풀업으로 1 (wired-AND, 본문 12절)."""
    for pulling in pulls_low:
        if not isinstance(pulling, bool):
            raise ValueError(f"각 장치의 상태는 True(당김)/False(놓음): {pulling!r}")
    return 0 if any(pulls_low) else 1


def bus_rise_seconds(pull_up_ohms: float, capacitance_farads: float) -> float:
    """0.3 VDD → 0.7 VDD까지 = RC × ln(0.7 / 0.3) ≈ 0.847 RC."""
    require_positive(pull_up_ohms=pull_up_ohms, capacitance_farads=capacitance_farads)
    return pull_up_ohms * capacitance_farads * math.log((1 - RISE_LOW_FRACTION) / (1 - RISE_HIGH_FRACTION))


def contention_amps(driver_ohms: float, supply_volts: float = SUPPLY_VOLTS) -> float:
    """Push-Pull 출력 하나는 HIGH(3.3V로 연결), 다른 하나는 LOW(GND로 연결)일 때 두 구동 저항을 지나는 전류."""
    require_positive(driver_ohms=driver_ohms)
    return supply_volts / (2 * driver_ohms)


def shared_line_volts(elapsed: np.ndarray, pulls_low: np.ndarray, pull_up_ohms: float | None, capacitance_farads: float,
                      supply_volts: float = SUPPLY_VOLTS) -> np.ndarray:
    """Open-Drain 공유선 전압. 당기면 곧바로 0V(강한 구동), 놓으면 풀업이 RC로 끌어올린다.
    표본 사이에서는 직전 표본의 상태가 이어진다고 본다 (놓는 순간 = 마지막으로 당긴 표본 시각). 시작 전 선은 HIGH.
    풀업이 없으면(None) 놓인 동안 전압이 정해지지 않으므로 nan."""
    times = np.asarray(elapsed, dtype=float)
    pulling = np.asarray(pulls_low, dtype=bool)
    volts = np.empty_like(times)
    if pull_up_ohms is None:
        return np.where(pulling, 0.0, np.nan)
    time_constant = pull_up_ohms * capacitance_farads
    level = supply_volts
    for index, now in enumerate(times):
        if pulling[index]:
            level = 0.0
        elif index > 0:
            level = supply_volts + (level - supply_volts) * math.exp(-(now - times[index - 1]) / time_constant)
        volts[index] = level
    return volts


def led_report(resistances: Sequence[float], forward_volts: float, driver_ohms: float, pin_limit_amps: float) -> list[str]:
    require_positive(pin_limit_amps=pin_limit_amps)
    lines = [f"3.3V 출력, LED 순방향 {volts_text(forward_volts)}, 구동 저항 {ohms_text(driver_ohms) if driver_ohms else '0 Ω (이상적)'}, "
             f"핀 한계 {amps_text(pin_limit_amps)} (가정)"]
    for resistance in resistances:
        current = led_current_amps(SUPPLY_VOLTS, forward_volts, resistance, driver_ohms)
        verdict = "켜지지 않음" if current == 0 else ("한계 안" if current <= pin_limit_amps else "핀 한계 초과")
        lines.append(f"{ohms_text(resistance):>7}: {amps_text(current):>9} ({verdict})")
    return lines + ["실제 전류는 LED 특성, 출력 전압 강하, 저항 오차에 따라 달라진다. 핀·보드 전체 한계는 데이터시트로 확인한다 (본문 11절)"]


def divider_report(input_volts: float, top_ohms: float, bottom_ohms: float, pin_farads: float) -> list[str]:
    output = divider_output_volts(input_volts, top_ohms, bottom_ohms)
    source = divider_source_ohms(top_ohms, bottom_ohms)
    time_constant = source * pin_farads
    direct = "직접 연결하면 3.3V 논리 입력의 허용 범위를 넘는다" if input_volts > SUPPLY_VOLTS else "3.3V 이하"
    verdict = "3.3V 이하이고 VIH 이상: 단방향 저속 신호라면 쓸 수 있다" if ASSUMED_INPUT_HIGH_MINIMUM_VOLTS <= output <= SUPPLY_VOLTS else \
        ("3.3V를 넘는다" if output > SUPPLY_VOLTS else "VIH(가정 2.0V)보다 낮아 HIGH가 보장되지 않는다")
    return [f"센서 출력 {volts_text(input_volts)}: {direct} (본문 15, 19절)",
            f"분압 {ohms_text(top_ohms)} / {ohms_text(bottom_ohms)} → {volts_text(output)}: {verdict}",
            f"분압점 저항 {ohms_text(source)} × 핀 {pin_farads / PICO:g} pF = τ {time_text(time_constant)}: 가장자리가 그만큼 느려진다",
            "고속·양방향 버스(I²C 등)에는 분압 대신 레벨 시프터를 검토한다. 신호 방향, 공통 GND도 함께 확인한다 (본문 19절)"]


def bus_report(pull_ups: Sequence[float], capacitance_farads: float) -> list[str]:
    lines = ["A 놓음 + B 놓음 → 1, A 당김 → 0, B 당김 → 0, 둘 다 당김 → 0 (누구든 당기면 LOW, 본문 12절)",
             f"공유선 정전용량 {capacitance_farads / PICO:g} pF (가정), 상승 시간 = 0.3V_DD → 0.7V_DD"]
    for pull_up in pull_ups:
        rise = bus_rise_seconds(pull_up, capacitance_farads)
        lines.append(f"풀업 {ohms_text(pull_up):>7}: {time_text(rise):>9} → Standard(1000ns) "
                     f"{'만족' if rise <= I2C_STANDARD_RISE_LIMIT_SECONDS else '초과'}, Fast(300ns) "
                     f"{'만족' if rise <= I2C_FAST_RISE_LIMIT_SECONDS else '초과'}")
    return lines + ["풀업이 작을수록 빨리 올라오지만, LOW로 당길 때 흐르는 전류(3.3V/R)는 커진다. Open-Drain의 '1'은 선을 놓는 것이다 (본문 10절)"]


def contention_report(driver_ohms: float) -> list[str]:
    current = contention_amps(driver_ohms)
    return [f"Push-Pull A = HIGH, B = LOW: 3.3V → A 구동 {ohms_text(driver_ohms)} → 선 → B 구동 {ohms_text(driver_ohms)} → GND",
            f"전류 {amps_text(current)} (구동 저항은 가정값). 핀 한계 {amps_text(ASSUMED_PIN_LIMIT_AMPS)}(가정)의 "
            f"{current / ASSUMED_PIN_LIMIT_AMPS:.3g}배 → 출력 충돌. 선 전압은 중간쯤이라 읽는 쪽도 값을 보장받지 못한다",
            f"Open-Drain이면 둘 다 LOW만 당기므로 이 경로가 생기지 않는다. 당길 때 전류는 3.3V / 풀업 = "
            f"{amps_text(SUPPLY_VOLTS / BOARD_I2C_PULL_UP_OHMS)} (1.8kΩ) (본문 12절)"]


# --- 그림 ---
def bit_schedule(elapsed: np.ndarray, bits: Sequence[int], bit_seconds: float) -> np.ndarray:
    index = np.minimum((np.asarray(elapsed) / bit_seconds).astype(int), len(bits) - 1)
    return np.asarray(bits)[index]


def draw_push_pull_vs_open_drain(figure: Figure) -> list[str]:
    rows = figure.subplots(4, 1, sharex=True)
    bit_seconds = 2e-6
    bits = (1, 0, 1, 1, 0, 1)
    elapsed = np.linspace(0, bit_seconds * len(bits), 1200)
    commanded = bit_schedule(elapsed, bits, bit_seconds)
    rows[0].step(elapsed / MICRO, commanded, where="post", color="black")
    rows[0].set_ylabel("software\nwrites", fontsize=8)
    rows[1].plot(elapsed / MICRO, commanded * SUPPLY_VOLTS, color="tab:blue")
    rows[1].set_ylabel("push-pull\n(V)", fontsize=8)
    with_pull_up = shared_line_volts(elapsed, commanded == 0, 4.7e3, ASSUMED_BUS_CAPACITANCE_FARADS)
    rows[2].plot(elapsed / MICRO, with_pull_up, color="tab:green")
    rows[2].set_ylabel("open-drain\n+ 4.7 kΩ (V)", fontsize=8)
    floating = shared_line_volts(elapsed, commanded == 0, None, ASSUMED_BUS_CAPACITANCE_FARADS)
    rows[3].plot(elapsed / MICRO, floating, color="tab:red")
    released = commanded == 1
    rows[3].fill_between(elapsed / MICRO, 0, SUPPLY_VOLTS, where=released, color="tab:gray", alpha=0.3, step="post",
                         label="released, no pull-up: voltage not defined (Hi-Z)")
    rows[3].set_ylabel("open-drain\nno pull-up (V)", fontsize=8)
    rows[3].legend(fontsize=8, loc="upper right")
    rows[3].set_xlabel("Time (µs)")
    for axes in rows[1:]:
        axes.set_ylim(-0.3, 3.6)
        axes.axhline(ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="tab:gray", linestyle=":", linewidth=0.8)
    for axes in rows:
        axes.grid(alpha=0.3)
    rise = bus_rise_seconds(4.7e3, ASSUMED_BUS_CAPACITANCE_FARADS)
    return ["Push-Pull: 1을 쓰면 위 구동 소자가 3.3V로, 0을 쓰면 아래 구동 소자가 GND로 선을 '민다' (본문 10절)",
            f"Open-Drain + 풀업 4.7kΩ, 100pF(가정): 0은 곧바로, 1은 풀업이 RC로 끌어올린다 (0.3→0.7 V_DD {time_text(rise)})",
            "Open-Drain에 풀업이 없으면 '1'을 써도 선은 놓일 뿐(Hi-Z) HIGH가 되지 않는다. 회색 구간의 전압은 정해지지 않는다"]


def draw_led_current(figure: Figure) -> list[str]:
    axes = figure.subplots()
    resistances = np.linspace(100, 2000, 400)
    for forward, color, label in ((LECTURE_LED_FORWARD_VOLTS, "tab:red", "red LED, Vf 2.0 V (lecture)"),
                                  (ASSUMED_BLUE_LED_FORWARD_VOLTS, "tab:blue", "blue/white LED, Vf 3.0 V (assumed)")):
        axes.plot(resistances, [led_current_amps(SUPPLY_VOLTS, forward, float(value)) / MILLI for value in resistances],
                  color=color, label=label)
    lecture = led_current_amps(SUPPLY_VOLTS, LECTURE_LED_FORWARD_VOLTS, LECTURE_LED_RESISTOR_OHMS)
    axes.plot(LECTURE_LED_RESISTOR_OHMS, lecture / MILLI, "o", color="black")
    axes.annotate(f"330 Ω → {lecture / MILLI:.2f} mA", (LECTURE_LED_RESISTOR_OHMS, lecture / MILLI), textcoords="offset points",
                  xytext=(8, 6), fontsize=9)
    axes.axhline(ASSUMED_PIN_LIMIT_AMPS / MILLI, color="tab:gray", linestyle="--", label="pin limit 16 mA (assumed, check the docs)")
    axes.set_xlabel("Series resistor (Ω)")
    axes.set_ylabel("LED current (mA)")
    axes.set_title("GPIO 3.3 V → resistor → LED → GND: I = (3.3 - Vf) / R (ideal LED, ideal output)")
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3)
    with_driver = led_current_amps(SUPPLY_VOLTS, LECTURE_LED_FORWARD_VOLTS, LECTURE_LED_RESISTOR_OHMS, ASSUMED_DRIVER_OHMS)
    return [f"본문 11절: (3.3 - 2.0) / 330 = {amps_text(lecture)}",
            f"출력 구동 저항 30Ω(가정)을 더하면 {amps_text(with_driver)}: HIGH라고 LED 쪽에 3.3V가 손실 없이 걸리는 것은 아니다",
            f"Vf 3.0V LED(가정)는 330Ω에서 {amps_text(led_current_amps(SUPPLY_VOLTS, ASSUMED_BLUE_LED_FORWARD_VOLTS, 330.0))}: "
            "3.3V 여유가 거의 없어 어둡다",
            f"100Ω이면 {amps_text(led_current_amps(SUPPLY_VOLTS, LECTURE_LED_FORWARD_VOLTS, 100.0))}: 저항을 줄이면 핀 한계에 가까워진다"]


def draw_shared_bus(figure: Figure) -> list[str]:
    timing_axes, rise_axes = figure.subplots(1, 2, width_ratios=[3, 2])
    span = 40e-6
    elapsed = np.linspace(0, span, 2000)
    a_low = ((elapsed > 4e-6) & (elapsed < 12e-6)) | ((elapsed > 26e-6) & (elapsed < 34e-6))
    b_low = ((elapsed > 16e-6) & (elapsed < 22e-6)) | ((elapsed > 30e-6) & (elapsed < 37e-6))
    line = shared_line_volts(elapsed, a_low | b_low, 4.7e3, ASSUMED_BUS_CAPACITANCE_FARADS)
    timing_axes.step(elapsed / MICRO, np.where(a_low, 1, 0) + 5, where="post", color="tab:blue")
    timing_axes.step(elapsed / MICRO, np.where(b_low, 1, 0) + 3.5, where="post", color="tab:green")
    timing_axes.plot(elapsed / MICRO, line / SUPPLY_VOLTS * 1.6, color="tab:purple", linewidth=2)
    timing_axes.set_yticks([0.8, 4.0, 5.5], ["line", "B pulls low", "A pulls low"])
    timing_axes.set_xlabel("Time (µs)")
    timing_axes.set_title("Anyone pulls → LOW; nobody pulls → pull-up makes HIGH (4.7 kΩ, 100 pF assumed)", fontsize=10)
    timing_axes.grid(alpha=0.3, axis="x")
    elapsed_rise = np.linspace(0, 2.5e-6, 500)
    for pull_up, color in ((BOARD_I2C_PULL_UP_OHMS, "tab:purple"), (4.7e3, "tab:green"), (10e3, "tab:orange")):
        time_constant = pull_up * ASSUMED_BUS_CAPACITANCE_FARADS
        rise_axes.plot(elapsed_rise / NANO, SUPPLY_VOLTS * (1 - np.exp(-elapsed_rise / time_constant)), color=color,
                       label=f"{ohms_text(pull_up)}: {time_text(bus_rise_seconds(pull_up, ASSUMED_BUS_CAPACITANCE_FARADS))}")
    rise_axes.axvline(I2C_FAST_RISE_LIMIT_SECONDS / NANO, color="tab:red", linestyle=":", label="Fast mode limit 300 ns")
    rise_axes.axvline(I2C_STANDARD_RISE_LIMIT_SECONDS / NANO, color="black", linestyle=":", label="Standard limit 1000 ns")
    rise_axes.set_xlabel("Time after release (ns)")
    rise_axes.set_ylabel("Line (V)")
    rise_axes.set_title("Pull-up value sets the rise time (0.3→0.7 VDD)", fontsize=10)
    rise_axes.legend(fontsize=7, loc="lower right")
    rise_axes.grid(alpha=0.3)
    return bus_report((BOARD_I2C_PULL_UP_OHMS, 4.7e3, 10e3), ASSUMED_BUS_CAPACITANCE_FARADS)[:5] + contention_report(ASSUMED_DRIVER_OHMS)[1:2]


def draw_five_volt_input(figure: Figure) -> list[str]:
    level_axes, edge_axes = figure.subplots(1, 2)
    top, bottom = LECTURE_DIVIDER
    divided = divider_output_volts(SENSOR_VOLTS, top, bottom)
    bars = level_axes.bar(["5 V sensor\ndirect", f"divider\n{ohms_text(top)}/{ohms_text(bottom)}"], [SENSOR_VOLTS, divided],
                          color=["tab:red", "tab:green"])
    level_axes.axhline(SUPPLY_VOLTS, color="black", linestyle="--", label="3.3 V logic (Raspberry Pi GPIO)")
    level_axes.axhline(ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="tab:gray", linestyle=":", label="VIH (assumed 2.0 V)")
    for bar, volts in zip(bars, (SENSOR_VOLTS, divided)):
        level_axes.text(bar.get_x() + bar.get_width() / 2, volts + 0.08, f"{volts:.2f} V", ha="center", fontsize=9)
    level_axes.set_ylabel("Voltage at the GPIO pin (V)")
    level_axes.set_title("5 V into a 3.3 V input: not allowed. Divide it down.", fontsize=10)
    level_axes.legend(fontsize=8, loc="upper right")
    level_axes.set_ylim(0, 6)
    elapsed = np.linspace(0, 2e-6, 800)
    edge_axes.plot(elapsed / NANO, np.where(elapsed > 0.2e-6, divided, 0.0), color="black", label="ideal level shifter (assumed)")
    for top_ohms, bottom_ohms, color in ((top, bottom, "tab:green"), (100e3, 150e3, "tab:orange")):
        time_constant = divider_source_ohms(top_ohms, bottom_ohms) * ASSUMED_PIN_CAPACITANCE_FARADS
        response = np.where(elapsed > 0.2e-6, divided * (1 - np.exp(-np.clip(elapsed - 0.2e-6, 0, None) / time_constant)), 0.0)
        edge_axes.plot(elapsed / NANO, response, color=color,
                       label=f"divider {ohms_text(top_ohms)}/{ohms_text(bottom_ohms)}: τ {time_text(time_constant)}")
    edge_axes.set_xlabel("Time (ns)")
    edge_axes.set_ylabel("Pin (V)")
    edge_axes.set_title("A divider also slows the edge (10 pF pin, assumed)", fontsize=10)
    edge_axes.legend(fontsize=8, loc="lower right")
    edge_axes.grid(alpha=0.3)
    return divider_report(SENSOR_VOLTS, top, bottom, ASSUMED_PIN_CAPACITANCE_FARADS) + [
        f"같은 비율을 10배 큰 저항(100k/150k)으로 만들면 τ도 10배: "
        f"{time_text(divider_source_ohms(100e3, 150e3) * ASSUMED_PIN_CAPACITANCE_FARADS)}"]


def draw_load_needs_driver(figure: Figure) -> list[str]:
    current_axes, chain_axes = figure.subplots(1, 2, width_ratios=[3, 2])
    loads = (("red LED 330 Ω", led_current_amps(SUPPLY_VOLTS, LECTURE_LED_FORWARD_VOLTS, LECTURE_LED_RESISTOR_OHMS), "tab:green"),
             ("pin limit (assumed)", ASSUMED_PIN_LIMIT_AMPS, "tab:gray"),
             ("relay coil (assumed)", ASSUMED_RELAY_COIL_AMPS, "tab:orange"),
             ("small DC motor start (assumed)", ASSUMED_MOTOR_START_AMPS, "tab:red"))
    current_axes.barh([name for name, _, _ in loads], [amps / MILLI for _, amps, _ in loads], color=[color for _, _, color in loads])
    current_axes.set_xscale("log")
    for row, (_, amps, _) in enumerate(loads):
        current_axes.text(amps / MILLI * 1.1, row, amps_text(amps), va="center", fontsize=9)
    current_axes.set_xlabel("Current (mA, log scale)")
    current_axes.set_title("What a GPIO pin can give vs what loads need", fontsize=10)
    current_axes.set_xlim(1, 3000)
    chain_axes.set_xlim(0, 10)
    chain_axes.set_ylim(0, 10)
    chain_axes.set_axis_off()
    blocks = (("GPIO\n(signal only)", 8.0, "tab:blue"), ("transistor /\nmotor driver", 5.0, "tab:purple"),
              ("motor / relay\n(external supply)", 2.0, "tab:red"))
    for label, y_position, color in blocks:
        chain_axes.add_patch(Rectangle((2.5, y_position - 0.9), 5, 1.8, facecolor="white", edgecolor=color, linewidth=2))
        chain_axes.text(5, y_position, label, ha="center", va="center", fontsize=9)
    for start, end in ((7.1, 5.9), (4.1, 2.9)):
        chain_axes.annotate("", xy=(5, end), xytext=(5, start), arrowprops={"arrowstyle": "->"})
    chain_axes.text(5, 0.3, "+ flyback diode (inductive load), common GND,\ncurrent limit, safe state at power-up",
                    ha="center", fontsize=8)
    return [f"LED 330Ω: {amps_text(loads[0][1])} — 직렬 저항으로 제한하면 GPIO로 구동하는 사례가 많다",
            "릴레이 코일 70mA, 소형 모터 기동 500mA는 설명용 가정값이다. 핀 한계(가정 16mA)를 크게 넘는다",
            "GPIO 제어 신호 → 트랜지스터·모터 드라이버 → 외부 전원으로 구동되는 부하. 유도성 부하는 역기전력에 대비한다 (본문 20절)"]


FIGURES: dict[str, FigureEntry] = {
    "push-pull-vs-open-drain": FigureEntry("10", "'1을 출력한다'는 언제나 3.3V를 낸다는 뜻인가?", draw_push_pull_vs_open_drain,
                                           (11, 6), "ideal drivers; 100 pF assumed"),
    "led-current": FigureEntry("11", "330Ω이면 LED에 얼마가 흐르는가?", draw_led_current, (11, 4.4), "ideal LED model"),
    "shared-bus": FigureEntry("12", "여러 장치가 한 선을 나눠 쓰려면?", draw_shared_bus, (13, 4.4), "assumed bus capacitance"),
    "five-volt-input": FigureEntry("15, 19", "5V 센서 출력을 3.3V 입력에 넣어도 되는가?", draw_five_volt_input, (12, 4.4),
                                   "ideal divider; 10 pF pin assumed"),
    "load-needs-driver": FigureEntry("11, 20", "모터를 GPIO에 바로 연결하면 안 되는 이유는?", draw_load_needs_driver, (12, 4.4),
                                     "load currents and pin limit are assumed"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    led_axes, bus_axes = plot_axes
    forward = values["forward-volts"]
    driver = values["driver-ohms"]
    resistance = values["led-ohms"]
    resistances = np.linspace(47, 2000, 300)
    led_axes.plot(resistances, [led_current_amps(SUPPLY_VOLTS, forward, float(value), driver) / MILLI for value in resistances],
                  color="tab:red")
    current = led_current_amps(SUPPLY_VOLTS, forward, resistance, driver)
    led_axes.plot(resistance, current / MILLI, "o", color="black")
    led_axes.axhline(ASSUMED_PIN_LIMIT_AMPS / MILLI, color="tab:gray", linestyle="--")
    led_axes.set_xlabel("LED series resistor (Ω)")
    led_axes.set_ylabel("LED (mA)")
    led_axes.set_ylim(0, 30)
    led_axes.grid(alpha=0.3)
    pull_up = values["pull-up-kilohms"] * 1e3
    capacitance = values["bus-picofarads"] * PICO
    elapsed = np.linspace(0, EXPLORE_BIT_SECONDS * len(EXPLORE_BITS), 1500)
    bits = bit_schedule(elapsed, EXPLORE_BITS, EXPLORE_BIT_SECONDS)
    line = shared_line_volts(elapsed, bits == 0, pull_up, capacitance)
    bus_axes.step(elapsed / MICRO, bits * SUPPLY_VOLTS, where="post", color="tab:gray", alpha=0.6, label="bits written")
    bus_axes.plot(elapsed / MICRO, line, color="tab:purple", label="open-drain line")
    bus_axes.axhspan(ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="tab:gray", alpha=0.2)
    bus_axes.set_ylim(-0.2, 3.6)
    bus_axes.set_xlabel("Time (µs), one bit = 2.5 µs (400 kbit/s)")
    bus_axes.set_ylabel("Line (V)")
    bus_axes.legend(fontsize=8, loc="upper right")
    bus_axes.grid(alpha=0.3)
    rise = bus_rise_seconds(pull_up, capacitance)
    return [f"LED Vf     {forward:.2f} V", f"Resistor   {ohms_text(resistance)}", f"Driver     {ohms_text(driver) if driver else '0 Ω'}",
            f"Current    {amps_text(current)}", f"  vs 16 mA {'OK' if current <= ASSUMED_PIN_LIMIT_AMPS else 'TOO MUCH'} (assumed)", "",
            f"Pull-up    {ohms_text(pull_up)}", f"Bus C      {capacitance / PICO:g} pF", f"Rise 30-70 {time_text(rise)}",
            f"  Fast     {'OK' if rise <= I2C_FAST_RISE_LIMIT_SECONDS else 'too slow'} (300 ns)",
            f"  Standard {'OK' if rise <= I2C_STANDARD_RISE_LIMIT_SECONDS else 'too slow'} (1000 ns)",
            f"Low current {amps_text(SUPPLY_VOLTS / pull_up)}"]


EXPLORE_TITLE = "Output explorer: LED current through a resistor, open-drain line with a pull-up (ideal models, assumed values)"


# --- animate ---
def device_schedule(span: float) -> tuple[tuple[tuple[float, float], ...], tuple[tuple[float, float], ...]]:
    return (((0.12 * span, 0.32 * span), (0.66 * span, 0.84 * span)), ((0.42 * span, 0.56 * span), (0.76 * span, 0.92 * span)))


def is_pulling(now: float, intervals: Sequence[tuple[float, float]]) -> bool:
    return any(start <= now < end for start, end in intervals)


def build_bus_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    pull_up = values["pull-up-kilohms"] * 1e3
    span = 12e-6
    elapsed = np.linspace(0, span, 1600)
    a_intervals, b_intervals = device_schedule(span)
    a_low = np.array([is_pulling(float(now), a_intervals) for now in elapsed])
    b_low = np.array([is_pulling(float(now), b_intervals) for now in elapsed])
    line = shared_line_volts(elapsed, a_low | b_low, pull_up, ASSUMED_BUS_CAPACITANCE_FARADS)
    grid = figure.add_gridspec(2, 2, width_ratios=[2, 3], bottom=0.17, top=0.9, hspace=0.4)
    circuit_axes = figure.add_subplot(grid[:, 0])
    line_axes = figure.add_subplot(grid[0, 1])
    pull_axes = figure.add_subplot(grid[1, 1], sharex=line_axes)
    line_axes.plot(elapsed / MICRO, line, color="tab:purple", alpha=0.15)
    line_trace = line_axes.plot([], [], color="tab:purple", linewidth=2)[0]
    line_axes.axhspan(ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="tab:gray", alpha=0.2)
    line_axes.set_ylim(-0.2, 3.6)
    line_axes.set_ylabel("Shared line (V)")
    line_axes.grid(alpha=0.3)
    pull_axes.step(elapsed / MICRO, a_low.astype(int) + 1.5, where="post", color="tab:blue", alpha=0.15)
    pull_axes.step(elapsed / MICRO, b_low.astype(int), where="post", color="tab:green", alpha=0.15)
    a_trace = pull_axes.step([], [], where="post", color="tab:blue", linewidth=2)[0]
    b_trace = pull_axes.step([], [], where="post", color="tab:green", linewidth=2)[0]
    pull_axes.set_yticks([0.5, 2.0], ["B pulls", "A pulls"])
    pull_axes.set_xlabel("Time (µs) — slowed down for the eye")
    pull_axes.grid(alpha=0.3, axis="x")

    def draw_circuit(a_pulling: bool, b_pulling: bool, line_volts: float) -> None:
        circuit_axes.clear()
        circuit_axes.set_xlim(0, 10)
        circuit_axes.set_ylim(0, 10)
        circuit_axes.set_axis_off()
        circuit_axes.plot([4, 6], [9.5, 9.5], color="tab:red", linewidth=2)
        circuit_axes.text(6.2, 9.5, "3.3 V", va="center", fontsize=9, color="tab:red")
        circuit_axes.plot([5, 5], [9.5, 6.5], color="black")
        circuit_axes.text(5.3, 8.0, f"pull-up\n{ohms_text(pull_up)}", fontsize=8)
        color = "tab:purple"
        circuit_axes.plot([1, 9], [6.5, 6.5], color=color, linewidth=3)
        circuit_axes.text(9.1, 6.5, f"{line_volts:.1f} V", va="center", fontsize=9, color=color)
        for x_position, name, pulling, device_color in ((2.5, "A", a_pulling, "tab:blue"), (7.5, "B", b_pulling, "tab:green")):
            circuit_axes.plot([x_position, x_position], [6.5, 5.2], color="black")
            circuit_axes.add_patch(Rectangle((x_position - 1.0, 2.6), 2.0, 2.6, facecolor="white", edgecolor=device_color, linewidth=2))
            circuit_axes.text(x_position, 4.6, f"device {name}", ha="center", fontsize=8)
            end_x = x_position if pulling else x_position + 0.6
            circuit_axes.plot([x_position, end_x], [4.1, 3.1], color="tab:red" if pulling else "black", linewidth=2)
            circuit_axes.text(x_position, 2.0, "pulls LOW" if pulling else "lets go (Hi-Z)", ha="center", fontsize=8,
                              color="tab:red" if pulling else "black")
            circuit_axes.plot([x_position - 0.4, x_position + 0.4], [1.3, 1.3], color="black")
            circuit_axes.text(x_position + 0.5, 1.2, "GND", fontsize=7)

    def update(frame: int) -> list[str]:
        now = span * frame / (ANIMATION_FRAMES - 1)
        shown = elapsed <= now
        line_trace.set_data(elapsed[shown] / MICRO, line[shown])
        a_trace.set_data(elapsed[shown] / MICRO, a_low[shown].astype(int) + 1.5)
        b_trace.set_data(elapsed[shown] / MICRO, b_low[shown].astype(int))
        index = int(np.searchsorted(elapsed, now, side="right")) - 1
        a_pulling, b_pulling = bool(a_low[index]), bool(b_low[index])
        draw_circuit(a_pulling, b_pulling, float(line[index]))
        level = open_drain_level([a_pulling, b_pulling])
        return [f"t = {now / MICRO:5.1f} µs   A {'pulls LOW' if a_pulling else 'lets go '}   B {'pulls LOW' if b_pulling else 'lets go '}"
                f"   → logic {level}   line {line[index]:.2f} V",
                f"Open-drain: anyone pulls → 0, nobody pulls → pull-up {ohms_text(pull_up)} lifts the line "
                f"(0.3→0.7 VDD in {time_text(bus_rise_seconds(pull_up, ASSUMED_BUS_CAPACITANCE_FARADS))}, 100 pF assumed)."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "Two open-drain devices share one line (I²C-style): pull low or let go (simulation)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="GPIO 출력: Push-Pull, Open-Drain, LED, 5V, 부하 (Raspberry Pi 가정 시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    led = commands.add_parser("led", help="3.3V → 저항 → LED 전류")
    led.add_argument("--resistances", type=float, nargs="+", default=[100.0, 220.0, LECTURE_LED_RESISTOR_OHMS, 470.0, 1000.0])
    led.add_argument("--forward-volts", type=float, default=LECTURE_LED_FORWARD_VOLTS)
    led.add_argument("--driver-ohms", type=float, default=0.0)
    led.add_argument("--pin-limit-milliamps", type=float, default=ASSUMED_PIN_LIMIT_AMPS / MILLI)
    divider = commands.add_parser("divider", help="5V 신호를 분압해 3.3V 입력에 넣기")
    divider.add_argument("--input-volts", type=float, default=SENSOR_VOLTS)
    divider.add_argument("--top-ohms", type=float, default=LECTURE_DIVIDER[0])
    divider.add_argument("--bottom-ohms", type=float, default=LECTURE_DIVIDER[1])
    divider.add_argument("--pin-picofarads", type=float, default=ASSUMED_PIN_CAPACITANCE_FARADS / PICO)
    bus = commands.add_parser("bus", help="Open-Drain 공유선과 풀업 값에 따른 상승 시간")
    bus.add_argument("--pull-up-ohms", type=float, nargs="+", default=[BOARD_I2C_PULL_UP_OHMS, 4.7e3, 10e3])
    bus.add_argument("--capacitance-picofarads", type=float, default=ASSUMED_BUS_CAPACITANCE_FARADS / PICO)
    contention = commands.add_parser("contention", help="Push-Pull 출력 둘이 반대로 구동할 때의 전류")
    contention.add_argument("--driver-ohms", type=float, default=ASSUMED_DRIVER_OHMS)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "Open-Drain 공유선을 느리게 본다 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "led":
            print("\n".join(led_report(options.resistances, options.forward_volts, options.driver_ohms,
                                       options.pin_limit_milliamps * MILLI)))
        elif options.command_name == "divider":
            require_positive(pin_picofarads=options.pin_picofarads)
            print("\n".join(divider_report(options.input_volts, options.top_ohms, options.bottom_ohms, options.pin_picofarads * PICO)))
        elif options.command_name == "bus":
            print("\n".join(bus_report(options.pull_up_ohms, options.capacitance_picofarads * PICO)))
        elif options.command_name == "contention":
            print("\n".join(contention_report(options.driver_ohms)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_bus_scene))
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
