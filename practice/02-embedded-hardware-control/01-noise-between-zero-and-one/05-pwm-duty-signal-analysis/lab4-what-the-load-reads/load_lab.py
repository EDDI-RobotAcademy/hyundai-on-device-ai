"""Lab 4: 부하는 PWM을 어떻게 받아들이는가 — LED 전류, 밝기 인지, 카메라, 모터, 서보, 센서값 → 듀티비 (본문 08~10, 19, 23, 25절).

명령:
  led [--supply-volts 3.3] [--forward-volts 2.0] [--ohms 330] [--duty 0 25 50 75 100]
        ON 동안의 LED 전류와 듀티비별 평균 전류 (본문 09절의 예시 계산)
  fan --celsius t [t ...]
        본문 23절 가상 온도 → 듀티비 예제와 같은 출력
  servo --pulse-ms p [p ...] [--period-ms 20]
        펄스 폭 → 듀티비·평균 전압, 그리고 서보가 읽는 것 (본문 19절)
  explore [--pulse-milliseconds p] [--period-milliseconds T] [--snapshot 파일.png]
        같은 펄스를 '평균'으로 읽는 부하와 '펄스 폭'으로 읽는 서보를 나란히 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

LED 순방향 전압 2.0V, 서보 1.0~2.0ms → 0~180°, 모터 기동 전압, 카메라 행 시간은 모두 설명용 가정이다.
GPIO·LED·모터·서보·카메라에 접근하지 않는다.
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

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
MODULE = LESSON.parent
sys.path.insert(0, str(LESSON / "lab1-period-and-duty"))
sys.path.insert(2, str(MODULE / "01-voltage-current-resistance" / "lab1-ohms-law"))
from explorer_tool import (ControlSpecification, ExplorerUnavailable, add_explore_command,  # noqa: E402
                           run_explore_command)
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from pwm_model import (LECTURE_HIGH_VOLTS, MILLI_PER_BASE, PERCENT_PER_RATIO,  # noqa: E402
                       average_volts, pwm_wave, require_positive, require_ratio)

DEFAULT_OUTPUT = HERE / "figures"
EXAMPLE_FORWARD_VOLTS = 2.0           # 본문 09절: 빨간 LED 예시 (실제 값은 데이터시트)
EXAMPLE_RESISTANCE_OHMS = 330.0
SERVO_PERIOD_SECONDS = 0.020          # 본문 19절: 일부 서보의 예
SERVO_MINIMUM_PULSE_SECONDS = 0.0010  # 설명용 가정: 1.0ms → 0°
SERVO_MAXIMUM_PULSE_SECONDS = 0.0020  # 설명용 가정: 2.0ms → 180° (서보 모델마다 다르다)
SERVO_FULL_ANGLE_DEGREES = 180.0
MOTOR_START_RATIO = 0.20              # 설명용 가정: 듀티 20% 아래에서는 마찰을 못 이겨 멈춰 있다
CAMERA_ROW_SECONDS = 20e-6            # 설명용 가정: 롤링 셔터가 한 행을 읽는 시간
CAMERA_ROWS = 480
FAN_STEPS = ((26.0, 0.0), (30.0, 0.25), (35.0, 0.50))    # 본문 23절: 이 온도 미만이면 이 듀티비
FAN_HOT_DUTY = 0.80
LIGHTNESS_LINEAR_LIMIT = 0.008856     # CIE 1976 L*의 구간 경계
EXPLORE_CONTROLS = (
    ControlSpecification("pulse-milliseconds", "HIGH pulse width (ms)", 0.5, 2.5, 1.5, 0.05),
    ControlSpecification("period-milliseconds", "Repeat period (ms)", 10.0, 30.0, 20.0, 1.0),
)


def led_current_amperes(supply_volts: float, forward_volts: float, resistance_ohms: float) -> float:
    """ON 동안 직렬 저항이 정하는 전류 (supply - forward) / R. LED를 이상적 정전압 소자로 본 예시 계산."""
    require_positive(resistance_ohms=resistance_ohms)
    if not supply_volts > forward_volts:
        raise ValueError(f"공급 전압 {supply_volts}V가 순방향 전압 {forward_volts}V보다 커야 이 모델로 전류가 흐른다")
    return (supply_volts - forward_volts) / resistance_ohms


def perceived_lightness(duty_ratio: np.ndarray | float) -> np.ndarray | float:
    """빛의 양이 듀티비에 비례한다고 보고, CIE 1976 L*(0~100)로 '눈에 보이는 밝기'를 흉내 낸 값. 사람마다 다르다."""
    light = np.asarray(duty_ratio, dtype=float)
    lightness = np.where(light > LIGHTNESS_LINEAR_LIMIT, 116 * np.cbrt(light) - 16, 903.3 * light)
    return float(lightness) if np.ndim(lightness) == 0 else lightness


def motor_speed_ratio(duty_ratio: np.ndarray | float) -> np.ndarray | float:
    """설명용 모터 모델: 기동 듀티 아래는 0, 그 위로는 직선. 실제는 부하·마찰·전압·드라이버에 따라 다르다."""
    duty = np.asarray(duty_ratio, dtype=float)
    speed = np.clip((duty - MOTOR_START_RATIO) / (1 - MOTOR_START_RATIO), 0, 1)
    return float(speed) if np.ndim(speed) == 0 else speed


def servo_angle_degrees(pulse_seconds: float) -> float:
    """가정한 서보: 1.0~2.0ms를 0~180°로 읽고, 범위 밖은 끝에 붙는다."""
    position = (pulse_seconds - SERVO_MINIMUM_PULSE_SECONDS) / (SERVO_MAXIMUM_PULSE_SECONDS - SERVO_MINIMUM_PULSE_SECONDS)
    return float(np.clip(position, 0, 1) * SERVO_FULL_ANGLE_DEGREES)


def duty_for_temperature(celsius: float) -> float:
    """본문 23절의 규칙. 센서 값이 없으면(nan) 판단하지 않는다 (고장 시 동작은 이 예제에서 정하지 않았다)."""
    if not math.isfinite(celsius):
        raise ValueError(f"온도 값이 유효하지 않다: {celsius}. 고장 시 동작 기준이 정해지지 않아 듀티비를 고르지 않는다")
    for limit, duty in FAN_STEPS:
        if celsius < limit:
            return duty
    return FAN_HOT_DUTY


def rolling_shutter_rows(pwm_hertz: float, duty_ratio: float, exposure_seconds: float, frame_start_seconds: float = 0.0) -> np.ndarray:
    """롤링 셔터의 각 행이 노출 동안 받은 빛의 비율 (0~1). 행 r은 r × 행 시간에 노출을 시작한다."""
    require_positive(pwm_hertz=pwm_hertz, exposure_seconds=exposure_seconds)
    require_ratio(duty_ratio=duty_ratio)
    starts = frame_start_seconds + np.arange(CAMERA_ROWS) * CAMERA_ROW_SECONDS
    return (on_seconds_until(starts + exposure_seconds, pwm_hertz, duty_ratio)
            - on_seconds_until(starts, pwm_hertz, duty_ratio)) / exposure_seconds


def on_seconds_until(moments: np.ndarray, pwm_hertz: float, duty_ratio: float) -> np.ndarray:
    """0초부터 각 시각까지 HIGH였던 시간의 합 (정확한 적분): 지난 주기 수 × T_ON + 이번 주기의 HIGH 부분."""
    cycles = np.asarray(moments, dtype=float) * pwm_hertz
    whole = np.floor(cycles)
    return (whole * duty_ratio + np.minimum(cycles - whole, duty_ratio)) / pwm_hertz


def led_report(supply_volts: float, forward_volts: float, resistance_ohms: float, duties_percent: Sequence[float]) -> list[str]:
    current = led_current_amperes(supply_volts, forward_volts, resistance_ohms)
    lines = [f"ON 동안 I = ({number_text(supply_volts)} - {number_text(forward_volts)}) / {number_text(resistance_ohms)} = "
             f"{current * MILLI_PER_BASE:.3g} mA, 저항 전력 {current ** 2 * resistance_ohms * MILLI_PER_BASE:.3g} mW"]
    for duty in duties_percent:
        if not 0 <= duty <= PERCENT_PER_RATIO:
            raise ValueError(f"듀티비는 0~100%: {duty}")
        lines.append(f"듀티 {number_text(duty)}%: ON일 때 {current * MILLI_PER_BASE:.3g} mA, 평균 {current * duty / PERCENT_PER_RATIO * MILLI_PER_BASE:.3g} mA")
    return lines + ["→ PWM은 전류의 크기가 아니라 흐르는 시간 비율을 바꾼다. 실제 값은 LED·GPIO·보드 사양을 확인한다 (본문 09절)"]


def fan_report(temperatures_celsius: Sequence[float]) -> list[str]:
    lines = []
    for celsius in temperatures_celsius:
        try:
            lines.append(f"{celsius:.1f} °C → PWM {duty_for_temperature(celsius) * PERCENT_PER_RATIO:.0f}%")
        except ValueError as error:
            lines.append(f"{celsius} °C → 판단하지 않음: {error}")
    return lines


def servo_report(pulses_milliseconds: Sequence[float], period_milliseconds: float = SERVO_PERIOD_SECONDS * MILLI_PER_BASE) -> list[str]:
    require_positive(period_milliseconds=period_milliseconds)
    lines = []
    for pulse in pulses_milliseconds:
        if not 0 < pulse <= period_milliseconds:
            raise ValueError(f"펄스 폭은 0보다 크고 주기 이하: {pulse}")
        ratio = pulse / period_milliseconds
        lines.append(f"{number_text(pulse)} ms / {number_text(period_milliseconds)} ms → 듀티비 {number_text(ratio * PERCENT_PER_RATIO)}%, "
                     f"평균 {average_volts(ratio):.4g} V, 서보(가정) {servo_angle_degrees(pulse / MILLI_PER_BASE):.0f}°")
    return lines + ["→ 서보는 평균 전압이 아니라 HIGH 펄스의 폭을 명령으로 읽는다. 펄스 범위·각도는 서보 데이터시트를 따른다 (본문 19절)"]


# --- 그림 ---
def draw_led_current(figure: Figure) -> list[str]:
    axes = figure.subplots()
    current = led_current_amperes(LECTURE_HIGH_VOLTS, EXAMPLE_FORWARD_VOLTS, EXAMPLE_RESISTANCE_OHMS) * MILLI_PER_BASE
    duties = np.array([0, 25, 50, 75, 100], dtype=float)
    positions = np.arange(len(duties))
    axes.bar(positions - 0.2, np.where(duties > 0, current, 0), width=0.4, color="tab:red", alpha=0.5, label="current while ON")
    axes.bar(positions + 0.2, current * duties / PERCENT_PER_RATIO, width=0.4, color="tab:red", label="average current")
    for position, duty in zip(positions, duties):
        axes.text(position + 0.2, current * duty / PERCENT_PER_RATIO + 0.08, f"{current * duty / PERCENT_PER_RATIO:.2f}", ha="center", fontsize=8)
    axes.set_xticks(positions, [f"{duty:.0f}%" for duty in duties])
    axes.set_xlabel("Duty")
    axes.set_ylabel("LED current (mA)")
    axes.set_ylim(0, 5)
    axes.set_title("GPIO18 → 330 Ω → red LED (Vf 2.0 V assumed) → GND: ON current stays 3.94 mA")
    axes.legend(fontsize=8, loc="upper left")
    axes.grid(alpha=0.3, axis="y")
    return [f"ON 동안 I ≈ (3.3 - 2.0) / 330 = {current:.2f} mA (본문 09절의 예시 계산)",
            f"평균 전류: 25% {current * 0.25:.2f}, 50% {current * 0.5:.2f}, 75% {current * 0.75:.2f} mA. ON일 때 전류는 같다",
            "실제 순방향 전압·GPIO 출력 특성·허용 전류는 부품과 보드 문서로 확인한다. 이 그림은 회로를 구동하지 않는다"]


def draw_duty_versus_perceived(figure: Figure) -> list[str]:
    axes = figure.subplots()
    duties = np.linspace(0, 1, 501)
    axes.plot(duties * PERCENT_PER_RATIO, duties * PERCENT_PER_RATIO, color="gray", linestyle="--", label="light amount (∝ duty)")
    axes.plot(duties * PERCENT_PER_RATIO, perceived_lightness(duties), color="tab:orange", linewidth=2,
              label="perceived lightness model (CIE L*)")
    half_looking = ((50 + 16) / 116) ** 3
    for duty in (0.25, 0.5):
        axes.plot(duty * PERCENT_PER_RATIO, perceived_lightness(duty), "o", color="tab:orange")
        axes.annotate(f"{duty:.0%} duty → looks {perceived_lightness(duty):.0f}", (duty * PERCENT_PER_RATIO, perceived_lightness(duty)),
                      textcoords="offset points", xytext=(-30, 10), fontsize=8)
    axes.plot(half_looking * PERCENT_PER_RATIO, 50, "s", color="tab:blue")
    axes.annotate(f"looks half: duty {half_looking:.1%}", (half_looking * PERCENT_PER_RATIO, 50), textcoords="offset points",
                  xytext=(8, -4), fontsize=8)
    axes.set_xlabel("Duty (%)")
    axes.set_ylabel("Relative scale (0–100)")
    axes.set_title("Duty 50% is not 'half as bright' to the eye (one common model; people and LEDs differ)")
    axes.legend(fontsize=8, loc="lower right")
    axes.grid(alpha=0.3)
    return [f"빛의 양을 듀티비에 비례한다고 보면, 50%는 L* 모델로 {perceived_lightness(0.5):.0f}, 25%는 {perceived_lightness(0.25):.0f} 정도로 보인다",
            f"'절반 밝기'(L* 50)로 보이려면 듀티비 약 {half_looking:.1%}",
            "눈의 밝기 인지는 비선형이다. 이 곡선은 흔히 쓰는 모델 하나이며 측정값이 아니다 (본문 08절)"]


def draw_camera_banding(figure: Figure) -> list[str]:
    panels = figure.subplots(1, 3)
    facts = []
    for axes, exposure in zip(panels, (0.0005, 0.010, 0.012)):
        rows = rolling_shutter_rows(250.0, 0.5, exposure)
        axes.imshow(np.repeat(rows[:, None], 80, axis=1), cmap="gray", vmin=0, vmax=1, aspect="auto")
        axes.set_title(f"exposure {exposure * MILLI_PER_BASE:g} ms: rows {rows.min():.2f} – {rows.max():.2f}", fontsize=10)
        axes.set_xticks([])
        axes.set_ylabel("Image row (read out top to bottom)")
        facts.append(f"노출 {exposure * MILLI_PER_BASE:g} ms: 행 밝기 {rows.min():.2f} ~ {rows.max():.2f}")
    return facts + ["250Hz 50% LED를 롤링 셔터(행마다 20µs 늦게 노출, 가정)로 찍은 계산 결과",
                    "노출이 PWM 주기(4ms)보다 짧으면 행마다 켜짐·꺼짐이 달리 찍혀 줄무늬가 진하다. 10ms(2.5주기)도 반 주기가 남아 옅은 줄무늬가 있다",
                    "노출이 주기의 정수배(12ms = 3주기)이면 모든 행이 같은 양의 빛을 받는다",
                    "눈에는 고르게 보여도 카메라에는 줄무늬가 보일 수 있다 (본문 08, 25절)"]


def draw_motor_not_proportional(figure: Figure) -> list[str]:
    axes = figure.subplots()
    duties = np.linspace(0, 1, 201)
    axes.plot(duties * PERCENT_PER_RATIO, duties * PERCENT_PER_RATIO, color="gray", linestyle="--", label="'speed ∝ duty' (wrong guess)")
    axes.plot(duties * PERCENT_PER_RATIO, motor_speed_ratio(duties) * PERCENT_PER_RATIO, color="tab:purple", linewidth=2,
              label=f"assumed motor: stuck below {MOTOR_START_RATIO:.0%}")
    for duty in (0.4, 0.8):
        axes.plot(duty * PERCENT_PER_RATIO, motor_speed_ratio(duty) * PERCENT_PER_RATIO, "o", color="tab:purple")
        axes.annotate(f"{duty:.0%} → {motor_speed_ratio(duty):.0%}", (duty * PERCENT_PER_RATIO, motor_speed_ratio(duty) * PERCENT_PER_RATIO),
                      textcoords="offset points", xytext=(6, -14), fontsize=9)
    axes.set_xlabel("Duty at the motor driver input (%)")
    axes.set_ylabel("Speed (% of full)")
    axes.set_title("GPIO PWM → motor driver (own supply, protection) → motor: doubling duty ≠ doubling speed")
    axes.legend(fontsize=8, loc="upper left")
    axes.grid(alpha=0.3)
    ratio = motor_speed_ratio(0.8) / motor_speed_ratio(0.4)
    return [f"가정한 모델에서 듀티 40% → 속도 {motor_speed_ratio(0.4):.0%}, 80% → {motor_speed_ratio(0.8):.0%} (두 배가 아니라 {ratio:.1f}배)",
            "실제 속도는 부하·마찰·공급 전압·모터 특성·제어 방식에 따라 다르다 (본문 10절). 이 모델은 설명용 가정이다",
            "모터는 GPIO에 직접 연결하지 않는다: GPIO PWM → 모터 드라이버(별도 전원, 보호 회로) → 모터"]


def draw_servo_pulses(figure: Figure) -> list[str]:
    panels = figure.subplots(3, 1, sharex=True)
    elapsed = np.linspace(0, 0.060, 60000, endpoint=False)
    facts = []
    for axes, pulse in zip(panels, (0.0010, 0.0015, 0.0020)):
        ratio = pulse / SERVO_PERIOD_SECONDS
        axes.plot(elapsed * MILLI_PER_BASE, pwm_wave(elapsed, 1 / SERVO_PERIOD_SECONDS, ratio), color="tab:blue")
        axes.set_ylim(-0.3, 3.8)
        axes.set_yticks([0, 3.3])
        angle = servo_angle_degrees(pulse)
        axes.text(1.01, 0.5, f"{pulse * MILLI_PER_BASE:.1f} ms\nduty {ratio:.1%}\navg {average_volts(ratio):.3f} V\nangle {angle:.0f}° (assumed)",
                  transform=axes.transAxes, va="center", fontsize=8)
        axes.grid(alpha=0.3)
        facts.append(f"{pulse * MILLI_PER_BASE:.1f} ms 펄스: 듀티비 {ratio:.1%}, 평균 {average_volts(ratio):.3f} V, 가정한 서보 각도 {angle:.0f}°")
    panels[0].set_title("Servo: the HIGH pulse width is the command (20 ms period)", fontsize=10)
    panels[-1].set_xlabel("Time (ms)")
    return facts + ["평균 전압 차이는 0.165 V뿐이지만 서보는 펄스 폭을 읽어 위치를 정한다 (본문 19절). 펄스–각도 관계는 모델마다 다르다"]


def draw_temperature_to_duty(figure: Figure) -> list[str]:
    axes = figure.subplots()
    temperatures = np.linspace(20, 42, 2201)
    axes.plot(temperatures, [duty_for_temperature(value) * PERCENT_PER_RATIO for value in temperatures], color="tab:green", linewidth=2,
              label="duty_for_temperature rule")
    samples = (24.0, 28.0, 32.0, 38.0)
    axes.plot(samples, [duty_for_temperature(value) * PERCENT_PER_RATIO for value in samples], "o", color="black", label="virtual samples")
    for value in samples:
        axes.annotate(f"{value:.0f} °C → {duty_for_temperature(value):.0%}", (value, duty_for_temperature(value) * PERCENT_PER_RATIO),
                      textcoords="offset points", xytext=(-10, 8), fontsize=8)
    axes.set_xlabel("Temperature (°C, virtual data)")
    axes.set_ylabel("PWM duty setting (%)")
    axes.set_ylim(-5, 100)
    axes.set_title("Sensor value → program decides → duty setting (the sensor value itself is not PWM)")
    axes.legend(fontsize=8, loc="upper left")
    axes.grid(alpha=0.3)
    return fan_report(samples) + ["경계(26, 30, 35°C)에서 한 단계씩 뛴다. 실제 팬은 드라이버·전원·고장 시 동작·센서 오류 처리가 더 필요하다 (본문 23절)"]


FIGURES: dict[str, FigureEntry] = {
    "led-current-by-duty": FigureEntry("09", "듀티비를 바꾸면 LED 전류의 무엇이 바뀌는가?", draw_led_current, (10, 4.5),
                                       "example calculation, assumed Vf"),
    "duty-vs-perceived": FigureEntry("08", "듀티비 50%는 눈에 절반 밝기로 보이는가?", draw_duty_versus_perceived, (10, 4.5),
                                     "perception model, not measured"),
    "camera-banding": FigureEntry("08, 25", "카메라로 PWM LED를 찍으면 왜 줄무늬가 보일 수 있는가?", draw_camera_banding, (9, 4.5),
                                  "rolling-shutter model, assumed row time"),
    "motor-not-proportional": FigureEntry("10", "듀티비를 두 배로 하면 모터 속도도 두 배인가?", draw_motor_not_proportional, (10, 4.5),
                                          "assumed motor model, not measured"),
    "servo-pulses": FigureEntry("19", "서보 펄스 1.0·1.5·2.0ms는 평균 전압과 각도에서 어떻게 다른가?", draw_servo_pulses, (10, 6),
                                "ideal pulses, assumed servo mapping"),
    "temperature-to-duty": FigureEntry("23", "가상 온도가 듀티비 설정으로 바뀌는 규칙은?", draw_temperature_to_duty, (10, 4.5),
                                       "virtual temperatures from the lecture"),
}


# --- explore ---
def draw_dial(axes: Axes, angle_degrees: float) -> None:
    sweep = np.radians(np.linspace(0, 180, 181))
    axes.plot(np.cos(sweep), np.sin(sweep), color="gray")
    for tick in (0, 90, 180):
        radians = math.radians(tick)
        axes.text(1.12 * math.cos(math.pi - radians), 1.12 * math.sin(math.pi - radians), f"{tick}°", ha="center", va="center", fontsize=8)
    needle = math.pi - math.radians(angle_degrees)
    axes.annotate("", xy=(0.9 * math.cos(needle), 0.9 * math.sin(needle)), xytext=(0, 0),
                  arrowprops={"arrowstyle": "-|>", "color": "tab:purple", "linewidth": 2})


def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    pulse = values["pulse-milliseconds"] / MILLI_PER_BASE
    period = values["period-milliseconds"] / MILLI_PER_BASE
    ratio = pulse / period
    average = average_volts(ratio)
    angle = servo_angle_degrees(pulse)
    wave_axes, meaning = plot_axes
    elapsed = np.linspace(0, 0.060, 30000, endpoint=False)
    wave_axes.plot(elapsed * MILLI_PER_BASE, pwm_wave(elapsed, 1 / period, ratio), color="tab:blue")
    wave_axes.axhline(average, color="tab:red", linestyle="--", label=f"average {average:.3f} V (what an LED/RC 'feels')")
    wave_axes.set_ylim(-0.3, 4.3)
    wave_axes.set_xlabel("Time (ms)")
    wave_axes.set_ylabel("Voltage (V)")
    wave_axes.legend(fontsize=8, loc="upper right")
    wave_axes.grid(alpha=0.3)
    meaning.set_aspect("equal")
    meaning.set_xlim(-3.6, 1.4)
    meaning.set_ylim(-0.25, 1.3)
    meaning.set_axis_off()
    meaning.bar([-2.6], [average / LECTURE_HIGH_VOLTS], width=0.5, bottom=0, color="tab:red")
    meaning.plot([-2.9, -2.3], [1.0, 1.0], color="gray", linewidth=0.8)
    meaning.plot([-2.9, -2.3], [0.0, 0.0], color="gray", linewidth=0.8)
    meaning.text(-2.25, 1.0, "3.3 V", va="center", fontsize=7)
    meaning.text(-2.25, 0.0, "0 V", va="center", fontsize=7)
    meaning.text(-2.6, -0.17, f"average\n{average:.3f} V", ha="center", va="top", fontsize=8)
    meaning.text(-1.6, 0.5, "vs", fontsize=11, ha="center")
    draw_dial(meaning, angle)
    meaning.text(0, -0.17, f"servo reads width\n{pulse * MILLI_PER_BASE:.2f} ms → {angle:.0f}° (assumed)", ha="center", va="top", fontsize=8)
    outside = not SERVO_MINIMUM_PULSE_SECONDS <= pulse <= SERVO_MAXIMUM_PULSE_SECONDS
    lines = [f"Pulse      {pulse * MILLI_PER_BASE:.2f} ms", f"Period     {period * MILLI_PER_BASE:.0f} ms",
             f"Duty       {ratio * PERCENT_PER_RATIO:.2f} %", f"Average    {average:.3f} V", f"Servo      {angle:.0f}° (assumed",
             "           1.0-2.0 ms = 0-180°)", ""]
    if outside:
        lines += ["Pulse is outside the assumed", "range: the angle is clipped.", ""]
    return lines + ["Change the period:", "duty and average change,", "the servo angle does not."]


EXPLORE_TITLE = "Same pulses, two readers: average (LED, RC) versus pulse width (servo) — assumed servo mapping"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="부하가 PWM을 읽는 방식: 계산, 그림, 슬라이더 창")
    commands = parser.add_subparsers(dest="command_name", required=True)
    led = commands.add_parser("led", help="LED 전류 (본문 09절)")
    led.add_argument("--supply-volts", type=float, default=LECTURE_HIGH_VOLTS)
    led.add_argument("--forward-volts", type=float, default=EXAMPLE_FORWARD_VOLTS)
    led.add_argument("--ohms", type=float, default=EXAMPLE_RESISTANCE_OHMS)
    led.add_argument("--duty", type=float, nargs="+", default=[0.0, 25.0, 50.0, 75.0, 100.0])
    fan = commands.add_parser("fan", help="가상 온도 → 듀티비 (본문 23절)")
    fan.add_argument("--celsius", type=float, nargs="+", required=True)
    servo = commands.add_parser("servo", help="서보 펄스 폭 → 듀티비·평균·각도 (본문 19절)")
    servo.add_argument("--pulse-ms", type=float, nargs="+", required=True)
    servo.add_argument("--period-ms", type=float, default=SERVO_PERIOD_SECONDS * MILLI_PER_BASE)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "led":
            print("\n".join(led_report(options.supply_volts, options.forward_volts, options.ohms, options.duty)))
        elif options.command_name == "fan":
            print("\n".join(fan_report(options.celsius)))
        elif options.command_name == "servo":
            print("\n".join(servo_report(options.pulse_ms, options.period_ms)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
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
