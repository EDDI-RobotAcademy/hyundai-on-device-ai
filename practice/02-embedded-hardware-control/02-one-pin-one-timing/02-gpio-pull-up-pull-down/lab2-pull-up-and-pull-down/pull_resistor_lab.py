"""Lab 2: 풀업·풀다운은 기본값을 정한다 — 버튼 회로, 전류, 저항값 고르기, 내부·외부 저항, Active-Low (본문 05~09, 14, 26절).

명령:
  button [--pull up|down|none] [--resistance-ohms R] [--leakage-microamps I]
        버튼을 떼었을 때·눌렀을 때 핀 전압, 읽은 값, 저항 전류, 'pressed'의 의미
  choose [--resistances R [R ...]] [--capacitance-picofarads C] [--leakage-microamps I]
        저항값마다 누를 때 전류·전력, 뗀 뒤 HIGH까지 걸리는 시간, 누설 전류에 의한 전압 강하, 60Hz 결합 잡음
  explore [...] [--snapshot 파일.png]
        슬라이더로 풀 방향·저항·배선 정전용량·누설 전류를 바꾸며 누르고 떼는 동안의 전압과 해석을 본다
  animate [--pull 1|2] [--save 파일.gif]
        버튼 회로에서 스위치가 닫히고 열릴 때 전압·전류·읽은 값·is_pressed·화면 속 LED가 바뀌는 모습
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

Raspberry Pi를 가정한 시뮬레이션이다. GPIO에 접근하지 않는다. 10kΩ과 3.3V는 본문 08절의 예다.
내부 풀 저항 50kΩ, 배선+핀 정전용량 50pF, 입력 누설 전류 1µA, 배선 저항 0.1Ω은 설명용 가정이다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
sys.path.insert(0, str(LESSON / "lab1-input-levels-and-floating"))
sys.path.insert(1, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(2, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402
from gpio_model import (ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, ASSUMED_INPUT_LOW_MAXIMUM_VOLTS,  # noqa: E402
                        ASSUMED_INTERNAL_PULL_OHMS, SUPPLY_VOLTS, PullMode, amps_text, coupled_ripple_volts, level_text,
                        logic_level, ohms_text, pin_volts, pressed_current_amps, require_non_negative, require_positive,
                        rise_time_seconds, time_text, volts_text, watts_text)

DEFAULT_OUTPUT = HERE / "figures"
PICO = 1e-12
MICRO = 1e-6
MILLI = 1e-3
LECTURE_PULL_OHMS = 10e3                  # 본문 08절
ASSUMED_WIRING_CAPACITANCE_FARADS = 50e-12  # 버튼까지의 배선 + 핀 (가정)
ASSUMED_LEAKAGE_AMPS = 1e-6               # 입력 누설 전류 (가정, 규격의 최댓값 쪽)
ASSUMED_WIRING_OHMS = 0.1                 # 저항 없이 스위치만 둘 때 남는 배선·접점 저항 (가정)
BOARD_I2C_PULL_UP_OHMS = 1.8e3            # Raspberry Pi 보드의 GPIO2·3 풀업 (보드 문서로 확인)
DEFAULT_RESISTANCES = (1e3, 4.7e3, 10e3, ASSUMED_INTERNAL_PULL_OHMS, 100e3, 1e6, 10e6)
ANIMATION_FRAMES = 90
PRESS_FRACTION = 0.3
RELEASE_FRACTION = 0.65
EXPLORE_CONTROLS = (
    ControlSpecification("pull", "Pull (1 up, 2 down)", 1.0, 2.0, 1.0, 1.0),
    ControlSpecification("resistance-exponent", "Pull resistor log10(ohm)", 3.0, 7.0, 4.0, 0.1),
    ControlSpecification("capacitance-picofarads", "Wire + pin (pF)", 5.0, 500.0, 50.0, 5.0),
    ControlSpecification("leakage-microamps", "Input leakage (µA)", 0.0, 5.0, 0.0, 0.1),
)
ANIMATION_CONTROLS = (
    ControlSpecification("pull", "Pull (1 up, 2 down)", 1.0, 2.0, 1.0, 1.0),
    ControlSpecification("resistance-kilohms", "Pull resistor (kΩ)", 1.0, 100.0, 10.0, 1.0),
)


# --- 계산 ---
def is_pressed(pull: PullMode, level: int | None) -> bool | None:
    """읽은 값 → '눌림'의 의미. 버튼이 GND 쪽(풀업, 풀 없음)이면 0이 눌림(Active-Low), 풀다운이면 1이 눌림 (본문 07, 14절).
    정해지지 않으면 None."""
    if level is None:
        return None
    return level == 1 if pull is PullMode.DOWN else level == 0


def driven_pin_volts(pull: PullMode, pressed: bool, resistance_ohms: float, leakage_amps: float = 0.0) -> float:
    """풀 저항이 있는 회로의 핀 전압. 풀이 없으면(값이 정해지지 않으면) 거절한다."""
    volts = pin_volts(pull, pressed, resistance_ohms, leakage_amps)
    if volts is None:
        raise ValueError("풀 저항이 없으면 버튼을 떼었을 때 핀 전압이 정해지지 않는다 (Lab 1)")
    return volts


def pressed_text(pressed: bool | None) -> str:
    return {True: "pressed", False: "not pressed", None: "알 수 없음"}[pressed]


def button_report(pull: PullMode, resistance_ohms: float, leakage_amps: float) -> list[str]:
    wiring = {PullMode.UP: "저항 → 3.3V, 버튼 → GND (Active-Low)", PullMode.DOWN: "저항 → GND, 버튼 → 3.3V (Active-High)",
              PullMode.NONE: "풀 저항 없음, 버튼 → GND"}[pull]
    lines = [f"{pull.value}: {wiring}" + ("" if pull is PullMode.NONE else f", R = {ohms_text(resistance_ohms)}")]
    for pressed in (False, True):
        volts = pin_volts(pull, pressed, resistance_ohms, leakage_amps)
        state = "누름  " if pressed else "안 누름"
        if volts is None:
            lines.append(f"  {state}: 핀 전압 정해지지 않음 (플로팅) → 읽은 값도 정해지지 않는다 (본문 04절)")
            continue
        level = logic_level(volts)
        current = pressed_current_amps(pull, resistance_ohms) if pressed else 0.0
        lines.append(f"  {state}: 핀 {volts_text(volts)} → {level_text(level)} → {pressed_text(is_pressed(pull, level))}, "
                     f"저항 전류 {amps_text(current)}")
    if pull is not PullMode.NONE:
        lines.append(f"누를 때 전류 {volts_text(SUPPLY_VOLTS)} / {ohms_text(resistance_ohms)} = "
                     f"{amps_text(pressed_current_amps(pull, resistance_ohms))}, 전력 "
                     f"{watts_text(SUPPLY_VOLTS * pressed_current_amps(pull, resistance_ohms))} (본문 08절)")
    lines.append(f"저항 없이 스위치만 3.3V와 GND 사이에 두면: 배선 {ohms_text(ASSUMED_WIRING_OHMS)}(가정)로 이론상 "
                 f"{SUPPLY_VOLTS / ASSUMED_WIRING_OHMS:.0f} A — 전원 단락이다. 저항이 전류를 제한한다 (본문 05절)")
    return lines


def recovery_seconds(pull: PullMode, resistance_ohms: float, capacitance_farads: float, leakage_amps: float) -> float | None:
    """버튼을 뗀 뒤 '안 누름' 레벨(풀업이면 VIH, 풀다운이면 VIL)에 닿는 시간.
    누설이 있으면 핀은 레일이 아니라 뗀 상태 전압(레일 ∓ 누설 × R)을 향해 같은 RC로 다가간다. 그 전압이 문턱을 넘지 못하면 None."""
    released = driven_pin_volts(pull, False, resistance_ohms, leakage_amps)
    if pull is PullMode.UP:
        if released <= ASSUMED_INPUT_HIGH_MINIMUM_VOLTS:
            return None
        return rise_time_seconds(resistance_ohms, capacitance_farads, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, supply_volts=released)
    if released >= ASSUMED_INPUT_LOW_MAXIMUM_VOLTS:
        return None
    return rise_time_seconds(resistance_ohms, capacitance_farads, SUPPLY_VOLTS - ASSUMED_INPUT_LOW_MAXIMUM_VOLTS,
                             supply_volts=SUPPLY_VOLTS - released)


def choose_report(resistances: Sequence[float], capacitance_farads: float, leakage_amps: float) -> list[str]:
    require_positive(capacitance_farads=capacitance_farads)
    require_non_negative(leakage_amps=leakage_amps)
    lines = [f"풀업, 배선+핀 {capacitance_farads / PICO:g} pF, 누설 {amps_text(leakage_amps)} (가정), VIH {ASSUMED_INPUT_HIGH_MINIMUM_VOLTS} V"]
    for resistance in resistances:
        current = pressed_current_amps(PullMode.UP, resistance)
        released = driven_pin_volts(PullMode.UP, False, resistance, leakage_amps)
        rise = recovery_seconds(PullMode.UP, resistance, capacitance_farads, leakage_amps)
        ripple = coupled_ripple_volts(resistance, node_farads=capacitance_farads)
        lines.append(f"{ohms_text(resistance):>8}: 누를 때 {amps_text(current):>9} ({watts_text(SUPPLY_VOLTS * current):>9}), "
                     f"뗀 뒤 HIGH까지 {'도달 못함' if rise is None else time_text(rise):>9}, 뗀 상태 {volts_text(released):>7}, 60Hz 잡음 {volts_text(ripple)}")
    return lines + ["작으면: 누를 때 전류·전력이 크다. 크면: 느리게 올라오고, 누설·잡음에 전압이 흔들린다 (본문 08절)",
                    "10kΩ은 교육용 외부 풀 저항에서 자주 쓰는 예시일 뿐 절대 규격이 아니다"]


# --- 회로 그림 (그림과 애니메이션이 함께 쓴다) ---
def draw_resistor(axes: Axes, x_position: float, top: float, bottom: float, color: str = "black") -> None:
    zigzag_y = np.linspace(top - 0.6, bottom + 0.6, 9)
    zigzag_x = x_position + np.array([0, 0.35, -0.35, 0.35, -0.35, 0.35, -0.35, 0.35, 0])
    axes.plot([x_position, x_position], [top, top - 0.6], color=color)
    axes.plot(zigzag_x, zigzag_y, color=color)
    axes.plot([x_position, x_position], [bottom + 0.6, bottom], color=color)


def draw_switch(axes: Axes, x_position: float, top: float, bottom: float, closed: bool) -> None:
    axes.plot([x_position, x_position], [top, top - 0.5], color="black")
    axes.plot([x_position, x_position], [bottom, bottom + 0.5], color="black")
    axes.plot(x_position, top - 0.5, "o", color="black", markersize=4)
    axes.plot(x_position, bottom + 0.5, "o", color="black", markersize=4)
    end_x = x_position if closed else x_position + 1.0
    end_y = bottom + 0.5 if closed else bottom + 1.1
    axes.plot([x_position, end_x], [top - 0.5, end_y], color="tab:red" if closed else "black", linewidth=2)
    axes.text(x_position - 0.5, (top + bottom) / 2, "button", ha="right", va="center", fontsize=8)


def draw_ground(axes: Axes, x_position: float, y_position: float) -> None:
    for offset, half_width in ((0.0, 0.5), (0.2, 0.32), (0.4, 0.14)):
        axes.plot([x_position - half_width, x_position + half_width], [y_position - offset] * 2, color="black")
    axes.text(x_position + 0.7, y_position - 0.2, "GND", fontsize=8, va="center")


def draw_pull_circuit(axes: Axes, pull: PullMode, pressed: bool, resistance_ohms: float) -> None:
    """3.3V ─ (위 부품) ─ GPIO17 ─ (아래 부품) ─ GND. 풀업이면 위가 저항, 풀다운이면 위가 버튼."""
    axes.set_xlim(0, 10)
    axes.set_ylim(0, 10)
    axes.set_axis_off()
    column = 3.0
    axes.plot([column - 1, column + 1], [9.4, 9.4], color="tab:red", linewidth=2)
    axes.text(column + 1.2, 9.4, "3.3 V", va="center", fontsize=9, color="tab:red")
    resistor_label = f"{ohms_text(resistance_ohms)}"
    if pull is PullMode.UP:
        draw_resistor(axes, column, 9.4, 5.5)
        axes.text(column + 0.6, 7.5, resistor_label, fontsize=8)
        draw_switch(axes, column, 5.5, 1.6, pressed)
    else:
        draw_switch(axes, column, 9.4, 5.5, pressed)
        draw_resistor(axes, column, 5.5, 1.6)
        axes.text(column + 0.6, 3.5, resistor_label, fontsize=8)
    draw_ground(axes, column, 1.6)
    volts = driven_pin_volts(pull, pressed, resistance_ohms)
    axes.plot([column, 7.0], [5.5, 5.5], color="tab:purple", linewidth=2)
    axes.plot(column, 5.5, "o", color="tab:purple")
    axes.text(7.1, 5.5, f"GPIO17\n{volts:.1f} V → {logic_level(volts)}", va="center", fontsize=9, color="tab:purple")
    if pressed:
        axes.annotate("", xy=(column - 0.9, 3.0), xytext=(column - 0.9, 8.0),
                      arrowprops={"arrowstyle": "->", "color": "tab:orange", "linewidth": 1.5})
        axes.text(column - 1.1, 8.3, f"I = {amps_text(pressed_current_amps(pull, resistance_ohms))}", fontsize=8,
                  color="tab:orange", ha="right")


def draw_pull_up_pull_down(figure: Figure) -> list[str]:
    panels = figure.subplots(1, 4)
    for axes, (pull, pressed) in zip(panels, ((PullMode.UP, False), (PullMode.UP, True), (PullMode.DOWN, False), (PullMode.DOWN, True))):
        draw_pull_circuit(axes, pull, pressed, LECTURE_PULL_OHMS)
        volts = driven_pin_volts(pull, pressed, LECTURE_PULL_OHMS)
        axes.set_title(f"pull-{pull.value}, {'pressed' if pressed else 'released'}: "
                       f"{pressed_text(is_pressed(pull, logic_level(volts)))}", fontsize=9)
    return [*button_report(PullMode.UP, LECTURE_PULL_OHMS, 0.0)[:3], *button_report(PullMode.DOWN, LECTURE_PULL_OHMS, 0.0)[:3]]


def draw_pressed_current(figure: Figure) -> list[str]:
    axes = figure.subplots()
    resistances = (1e3, 4.7e3, 10e3, ASSUMED_INTERNAL_PULL_OHMS, 100e3)
    currents = [pressed_current_amps(PullMode.UP, value) / MILLI for value in resistances]
    colors = ["tab:blue" if value != LECTURE_PULL_OHMS else "tab:orange" for value in resistances]
    bars = axes.bar([ohms_text(value) for value in resistances], currents, color=colors)
    for bar, current in zip(bars, currents):
        axes.text(bar.get_x() + bar.get_width() / 2, current + 0.05, f"{current:.3g} mA", ha="center", fontsize=9)
    axes.set_ylabel("Current while pressed (mA)")
    axes.set_xlabel("Pull resistor (50 kΩ: assumed internal pull)")
    axes.set_title(f"I = 3.3 V / R. Without any resistor (only {ASSUMED_WIRING_OHMS} Ω of wiring, assumed): "
                   f"{SUPPLY_VOLTS / ASSUMED_WIRING_OHMS:.0f} A in theory — a short circuit", fontsize=10)
    axes.grid(alpha=0.3, axis="y")
    return [f"{ohms_text(value)}: {amps_text(pressed_current_amps(PullMode.UP, value))}" for value in resistances] + [
        "본문 08절: 3.3V / 10kΩ = 0.00033 A = 0.33 mA. 버튼이 열려 있으면 누설 전류 외에 큰 직류 전류는 흐르지 않는다"]


def draw_resistor_tradeoff(figure: Figure) -> list[str]:
    current_axes, rise_axes, droop_axes = figure.subplots(1, 3)
    resistances = np.logspace(2.5, 7, 200)
    current_axes.loglog(resistances, SUPPLY_VOLTS / resistances / MILLI, color="tab:orange")
    current_axes.set_title("Current while pressed", fontsize=10)
    current_axes.set_ylabel("mA")
    rise = [rise_time_seconds(float(value), ASSUMED_WIRING_CAPACITANCE_FARADS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS) / MICRO
            for value in resistances]
    rise_axes.loglog(resistances, rise, color="tab:blue")
    rise_axes.set_title("After release: time to reach VIH (50 pF)", fontsize=10)
    rise_axes.set_ylabel("µs")
    released = [pin_volts(PullMode.UP, False, float(value), ASSUMED_LEAKAGE_AMPS) for value in resistances]
    droop_axes.semilogx(resistances, released, color="tab:purple", label="released, 1 µA leakage (assumed)")
    droop_axes.axhline(ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="tab:gray", linestyle=":", label="VIH (assumed)")
    droop_axes.set_title("Released pin voltage", fontsize=10)
    droop_axes.set_ylabel("V")
    droop_axes.legend(fontsize=8, loc="lower left")
    for axes in (current_axes, rise_axes, droop_axes):
        axes.set_xlabel("Pull-up resistor (Ω)")
        axes.grid(alpha=0.3, which="both")
        axes.axvline(LECTURE_PULL_OHMS, color="tab:green", linestyle="--", linewidth=1)
    return choose_report((1e3, 10e3, 100e3, 1e6), ASSUMED_WIRING_CAPACITANCE_FARADS, ASSUMED_LEAKAGE_AMPS)[1:5] + [
        "초록 점선이 10kΩ. 어느 한쪽 기준만으로 고르지 않고, 전류·속도·누설·잡음을 함께 본다 (본문 08절)"]


def draw_internal_vs_external(figure: Figure) -> list[str]:
    axes = figure.subplots()
    elapsed = np.linspace(0, 6e-6, 600)
    facts = []
    for resistance, color, label in ((BOARD_I2C_PULL_UP_OHMS, "tab:gray", "1.8 kΩ (board pull-up on GPIO2/3, check the board docs)"),
                                     (4.7e3, "tab:green", "external 4.7 kΩ"), (LECTURE_PULL_OHMS, "tab:blue", "external 10 kΩ"),
                                     (ASSUMED_INTERNAL_PULL_OHMS, "tab:orange", "internal pull-up, 50 kΩ assumed")):
        time_constant = resistance * ASSUMED_WIRING_CAPACITANCE_FARADS
        axes.plot(elapsed / MICRO, SUPPLY_VOLTS * (1 - np.exp(-elapsed / time_constant)), color=color, label=label)
        rise = rise_time_seconds(resistance, ASSUMED_WIRING_CAPACITANCE_FARADS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS)
        facts.append(f"{ohms_text(resistance)}: τ = {time_text(time_constant)}, VIH까지 {time_text(rise)}")
    axes.axhline(ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="black", linestyle=":", label="VIH (assumed 2.0 V)")
    axes.set_xlabel("Time after the button is released (µs)")
    axes.set_ylabel("Pin voltage (V)")
    axes.set_title("Weaker pull = slower rise (50 pF wire + pin, assumed). Fine for a button, not for fast signals")
    axes.legend(fontsize=8, loc="lower right")
    axes.grid(alpha=0.3)
    return facts + ["내부 풀: 부품·배선이 줄어든다. 외부 풀: 값을 고를 수 있고, 프로그램이 설정하기 전(부팅·전원 차단)에도 기본 상태를 정한다 (본문 09절)",
                    "모든 핀에 내부 풀이 있는 것은 아니다. Raspberry Pi의 GPIO2·3에는 보드에 1.8kΩ 풀업이 달려 있다고 문서에 나온다 (보드 문서로 확인)"]


def press_schedule(span: float, elapsed: np.ndarray) -> np.ndarray:
    return (elapsed >= PRESS_FRACTION * span) & (elapsed < RELEASE_FRACTION * span)


def draw_active_low_meaning(figure: Figure) -> list[str]:
    rows = figure.subplots(4, 1, sharex=True)
    span = 1.0
    elapsed = np.linspace(0, span, 1000)
    pressed = press_schedule(span, elapsed)
    rows[0].step(elapsed, pressed.astype(int), where="post", color="black")
    rows[0].set_ylabel("finger")
    rows[0].set_yticks([0, 1], ["off", "on"])
    for row, pull, color in ((1, PullMode.UP, "tab:blue"), (2, PullMode.DOWN, "tab:green")):
        volts = np.where(pressed, driven_pin_volts(pull, True, LECTURE_PULL_OHMS), driven_pin_volts(pull, False, LECTURE_PULL_OHMS))
        rows[row].plot(elapsed, volts, color=color)
        rows[row].set_ylabel(f"pull-{pull.value}\nGPIO17 (V)", fontsize=8)
        rows[row].set_ylim(-0.3, 3.6)
    rows[3].step(elapsed, pressed.astype(int), where="post", color="tab:red")
    rows[3].set_yticks([0, 1], ["False", "True"])
    rows[3].set_ylabel("is_pressed", fontsize=8)
    rows[3].set_xlabel("Time (s)")
    rows[0].set_title("Same finger, opposite voltages; the API turns both into the same 'is_pressed'", fontsize=10)
    for axes in rows:
        axes.grid(alpha=0.3)
    return ["풀업(버튼 → GND): 안 누르면 1, 누르면 0. 0이 '눌림'이다 (Active-Low, 본문 05, 14절)",
            "풀다운(버튼 → 3.3V): 안 누르면 0, 누르면 1 (Active-High, 본문 06절)",
            "gpiozero.Button 같은 API는 회로 설정(pull_up)에 맞춰 전압을 is_pressed라는 행동의 의미로 바꿔 준다. "
            "0이 보인다고 고장·OFF로 해석하지 않는다 (본문 14절)"]


FIGURES: dict[str, FigureEntry] = {
    "pull-up-pull-down": FigureEntry("05, 06, 07", "풀업과 풀다운은 버튼을 누를 때 무엇이 다른가?", draw_pull_up_pull_down, (13, 4.2),
                                     "ideal switch, 10 kΩ (lecture section 08)"),
    "pressed-current": FigureEntry("05, 08", "버튼을 누르면 얼마나 흐르는가?", draw_pressed_current, (11, 4.2), "ideal circuit"),
    "resistor-tradeoff": FigureEntry("08", "풀 저항은 작을수록 좋은가, 클수록 좋은가?", draw_resistor_tradeoff, (13, 4),
                                     "assumed 50 pF, 1 µA leakage"),
    "internal-vs-external": FigureEntry("09", "내부 풀과 외부 풀은 무엇이 다른가?", draw_internal_vs_external, (11, 4.4),
                                        "assumed 50 pF; internal pull value assumed"),
    "active-low-meaning": FigureEntry("07, 14", "0이 읽혔는데 왜 '눌림'인가?", draw_active_low_meaning, (11, 6), "ideal circuit"),
}


# --- explore ---
def time_axis(span_seconds: float) -> tuple[float, str]:
    for limit, scale, unit in ((1.0, 1.0, "s"), (1e-3, 1e3, "ms"), (1e-6, 1e6, "µs")):
        if span_seconds >= limit:
            return scale, unit
    return 1e9, "ns"


def press_release_trace(pull: PullMode, resistance_ohms: float, capacitance_farads: float, leakage_amps: float,
                        elapsed: np.ndarray, press_time: float, release_time: float) -> np.ndarray:
    """누르는 순간은 스위치가 바로 레일에 붙이고(이상적), 떼는 순간부터는 풀 저항이 RC로 천천히 되돌린다."""
    pressed_volts = driven_pin_volts(pull, True, resistance_ohms, leakage_amps)
    released_volts = driven_pin_volts(pull, False, resistance_ohms, leakage_amps)
    time_constant = resistance_ohms * capacitance_farads
    after = np.clip(elapsed - release_time, 0, None)
    recovering = released_volts + (pressed_volts - released_volts) * np.exp(-after / time_constant)
    return np.where(elapsed < press_time, released_volts, np.where(elapsed < release_time, pressed_volts, recovering))


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    pull = PullMode.from_slider(values["pull"])
    resistance = 10 ** values["resistance-exponent"]
    capacitance = values["capacitance-picofarads"] * PICO
    leakage = values["leakage-microamps"] * MICRO
    time_constant = resistance * capacitance
    press_time, release_time = 5 * time_constant, 10 * time_constant
    span = 18 * time_constant
    scale, unit = time_axis(span)
    elapsed = np.linspace(0, span, 1500)
    volts = press_release_trace(pull, resistance, capacitance, leakage, elapsed, press_time, release_time)
    voltage_axes, meaning_axes = plot_axes
    voltage_axes.axhspan(ASSUMED_INPUT_LOW_MAXIMUM_VOLTS, ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="tab:gray", alpha=0.25)
    voltage_axes.plot(elapsed * scale, volts, color="tab:purple")
    voltage_axes.axvspan(press_time * scale, release_time * scale, color="tab:orange", alpha=0.1)
    voltage_axes.set_ylim(-0.2, 3.5)
    voltage_axes.set_ylabel("GPIO17 (V)")
    voltage_axes.set_title("orange band: button held", fontsize=9, loc="left")
    voltage_axes.grid(alpha=0.3)
    levels = [logic_level(float(value)) for value in volts]
    meaning = [is_pressed(pull, level) for level in levels]
    known = np.array([value is not None for value in meaning])
    meaning_values = np.array([1.0 if value else 0.0 for value in meaning])
    meaning_axes.plot(elapsed[known] * scale, meaning_values[known], ".", color="tab:red", markersize=2, label="is_pressed")
    meaning_axes.plot(elapsed[~known] * scale, np.full(int(np.count_nonzero(~known)), 0.5), ".", color="tab:gray",
                      markersize=2, label="not guaranteed")
    meaning_axes.set_ylim(-0.3, 1.3)
    meaning_axes.set_yticks([0, 0.5, 1], ["False", "?", "True"])
    meaning_axes.set_xlabel(f"Time ({unit})")
    meaning_axes.legend(fontsize=8, loc="upper right")
    meaning_axes.grid(alpha=0.3)
    released = driven_pin_volts(pull, False, resistance, leakage)
    released_level = logic_level(released)
    recovery = recovery_seconds(pull, resistance, capacitance, leakage)
    current = pressed_current_amps(pull, resistance)
    return [f"Pull       {pull.value} ({'Active-Low' if pull is PullMode.UP else 'Active-High'})",
            f"Resistor   {ohms_text(resistance)}", f"τ = RC     {time_text(time_constant)}", "",
            f"Released   {volts_text(released)}", f"  reads    {'?' if released_level is None else released_level}",
            f"  meaning  {pressed_text(is_pressed(pull, released_level))}",
            f"Pressed    {volts_text(driven_pin_volts(pull, True, resistance, leakage))}",
            f"  current  {amps_text(current)}", f"  power    {watts_text(SUPPLY_VOLTS * current)}", "",
            "Back to 'not pressed'", f"  after    {'never (leakage)' if recovery is None else time_text(recovery)}",
            f"60 Hz noise {volts_text(coupled_ripple_volts(resistance, node_farads=capacitance))}"]


EXPLORE_TITLE = "Pull-up / pull-down explorer: press, release, current, recovery time, meaning (Raspberry Pi assumed)"


# --- animate ---
def build_button_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    pull = PullMode.from_slider(values["pull"])
    resistance = values["resistance-kilohms"] * 1e3
    span = 3.0
    elapsed = np.linspace(0, span, 900)
    pressed = press_schedule(span, elapsed)
    volts = np.where(pressed, driven_pin_volts(pull, True, resistance), driven_pin_volts(pull, False, resistance))
    levels = np.array([logic_level(float(value)) for value in volts])
    grid = figure.add_gridspec(3, 3, width_ratios=[2.2, 3, 1], bottom=0.17, top=0.9, hspace=0.5, wspace=0.3)
    circuit_axes = figure.add_subplot(grid[:, 0])
    voltage_axes = figure.add_subplot(grid[0, 1])
    level_axes = figure.add_subplot(grid[1, 1], sharex=voltage_axes)
    meaning_axes = figure.add_subplot(grid[2, 1], sharex=voltage_axes)
    lamp_axes = figure.add_subplot(grid[:, 2])
    for axes, data, label, color in ((voltage_axes, volts, "GPIO17 (V)", "tab:purple"),
                                     (level_axes, levels, "value read", "black"),
                                     (meaning_axes, pressed.astype(int), "is_pressed", "tab:red")):
        axes.plot(elapsed, data, color=color, alpha=0.15)
        axes.set_ylabel(label, fontsize=8)
        axes.grid(alpha=0.3)
    voltage_axes.set_ylim(-0.3, 3.6)
    level_axes.set_yticks([0, 1])
    meaning_axes.set_yticks([0, 1], ["False", "True"])
    meaning_axes.set_xlabel("Time (s)")
    lines = [voltage_axes.plot([], [], color="tab:purple", linewidth=2)[0],
             level_axes.plot([], [], color="black", linewidth=2)[0],
             meaning_axes.plot([], [], color="tab:red", linewidth=2)[0]]
    series = (volts, levels, pressed.astype(int))
    lamp_axes.set_xlim(-1, 1)
    lamp_axes.set_ylim(-1.6, 1.6)
    lamp_axes.set_aspect("equal")
    lamp_axes.set_axis_off()
    lamp = Circle((0, 0), 0.7, facecolor="white", edgecolor="black", linewidth=2)
    lamp_axes.add_patch(lamp)
    lamp_axes.text(0, -1.3, "virtual LED\n= is_pressed\n(not a GPIO)", ha="center", fontsize=8)

    def update(frame: int) -> list[str]:
        now = span * frame / (ANIMATION_FRAMES - 1)
        shown = elapsed <= now
        for line, data in zip(lines, series):
            line.set_data(elapsed[shown], data[shown])
        is_down = bool(PRESS_FRACTION * span <= now < RELEASE_FRACTION * span)
        circuit_axes.clear()
        draw_pull_circuit(circuit_axes, pull, is_down, resistance)
        circuit_axes.set_title(f"pull-{pull.value} ({'Active-Low' if pull is PullMode.UP else 'Active-High'})", fontsize=9)
        lamp.set_facecolor("gold" if is_down else "white")
        pin = driven_pin_volts(pull, is_down, resistance)
        level = logic_level(pin)
        current = pressed_current_amps(pull, resistance) if is_down else 0.0
        return [f"t = {now:4.2f} s   button {'PRESSED ' if is_down else 'released'}   GPIO17 {pin:.1f} V → reads {level}   "
                f"is_pressed {is_pressed(pull, level)}   resistor current {amps_text(current)}",
                f"pull-{pull.value}, {ohms_text(resistance)}: pressed = {0 if pull is PullMode.UP else 1}. "
                "The value read is a voltage; 'pressed' is the meaning the program gives it."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "One button press through a pull resistor: voltage, value read, meaning (Raspberry Pi assumed, simulation)"


def pull_argument(text: str) -> PullMode:
    try:
        return PullMode(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"up, down, none 중 하나: {text}") from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="풀업·풀다운 버튼 회로 (Raspberry Pi 가정 시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    button = commands.add_parser("button", help="버튼을 떼었을 때·눌렀을 때 핀 전압·읽은 값·전류")
    button.add_argument("--pull", type=pull_argument, default=PullMode.UP)
    button.add_argument("--resistance-ohms", type=float, default=LECTURE_PULL_OHMS)
    button.add_argument("--leakage-microamps", type=float, default=0.0)
    choose = commands.add_parser("choose", help="풀업 저항값마다 전류·전력·회복 시간·누설·잡음")
    choose.add_argument("--resistances", type=float, nargs="+", default=list(DEFAULT_RESISTANCES))
    choose.add_argument("--capacitance-picofarads", type=float, default=ASSUMED_WIRING_CAPACITANCE_FARADS / PICO)
    choose.add_argument("--leakage-microamps", type=float, default=ASSUMED_LEAKAGE_AMPS / MICRO)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "버튼을 누르고 떼는 회로를 느리게 본다 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "button":
            print("\n".join(button_report(options.pull, options.resistance_ohms, options.leakage_microamps * MICRO)))
        elif options.command_name == "choose":
            print("\n".join(choose_report(options.resistances, options.capacitance_picofarads * PICO,
                                          options.leakage_microamps * MICRO)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_button_scene))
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
