"""Lab 4: 흔들리는 값으로 판단하기 — 채터링, 히스테리시스, 경로 분리, IMU 원시값 환산 (본문 14, 15, 17, 19, 21절).

명령:
  alarm --values v [v ...] [--threshold 30.0] [--on-celsius 30.4] [--off-celsius 29.6]
        단일 임계값과 히스테리시스의 상태와 전환 횟수 (본문 14, 15절)
  imu --bytes b b b b b b
        MPU-6050 가속도 레지스터 6바이트(0x3B부터) → 축별 정수 → g (±2g, 16384 LSB/g, 본문 19절)
  explore [--band-celsius w] [--noise-celsius s] [--alpha a] [--snapshot 파일.png]
        슬라이더로 히스테리시스 폭·잡음·판단 전 EMA를 바꾸며 전환 횟수와 지연을 본다
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

온도와 가속도는 모두 고정 seed의 합성 데이터다. 경보 기준(30°C, ±0.4°C, 3샘플 지속)은 본문의 예시 또는 설명용 가정이며
안전 기준으로 정한 값이 아니다. I²C·ESP32·MPU-6050에 접근하지 않는다.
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
sys.path.insert(0, str(LESSON / "lab3-three-filters"))
sys.path.insert(1, str(LESSON / "lab1-spread-and-bias"))
sys.path.insert(2, str(MODULE / "05-pwm-duty-signal-analysis" / "lab1-period-and-duty"))
sys.path.insert(3, str(MODULE / "01-voltage-current-resistance" / "lab1-ohms-law"))
from digital_filters import exponential_moving_average  # noqa: E402
from explorer_tool import ControlSpecification, ExplorerUnavailable, add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from sensor_model import finite_array, require_finite, require_non_negative  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
LECTURE_THRESHOLD_CELSIUS = 30.0
LECTURE_ON_CELSIUS = 30.4
LECTURE_OFF_CELSIUS = 29.6
LECTURE_CHATTER_VALUES = (29.9, 30.1, 29.8, 30.2)          # 본문 14절
SAMPLE_HERTZ = 20.0
CHATTER_SECONDS = 20.0
CHATTER_START_CELSIUS = 29.5         # 20초 동안 29.5 → 30.5°C로 천천히 오른다 (10초에 30.0°C)
CHATTER_RISE_CELSIUS = 1.0
CHATTER_NOISE_CELSIUS = 0.2
CHATTER_SEED = 14
ALARM_PERSISTENCE_SAMPLES = 3        # 예시 규칙: 3샘플(0.15초) 연속으로 넘으면 경보
LSB_PER_G = 16384.0                  # MPU-6050 ±2g 설정 (본문 19절)
REGISTER_BYTES = 6
EXPLORE_CONTROLS = (
    ControlSpecification("band-celsius", "Hysteresis band width (°C)", 0.1, 2.0, 0.8, 0.1),
    ControlSpecification("noise-celsius", "Noise σ (°C)", 0.0, 0.6, 0.2, 0.01),
    ControlSpecification("alpha", "EMA α before deciding (1 = none)", 0.05, 1.0, 1.0, 0.01),
)


# --- 판단 규칙 ---
def threshold_states(values: Sequence[float] | np.ndarray, threshold: float) -> np.ndarray:
    """값이 임계값보다 높으면 ON (본문 14절: '30°C보다 높으면 ON, 낮으면 OFF', 같으면 OFF로 둔다)."""
    require_finite(threshold=threshold)
    return finite_array(values) > threshold


def hysteresis_states(values: Sequence[float] | np.ndarray, on_celsius: float, off_celsius: float,
                      initially_on: bool = False) -> np.ndarray:
    """OFF일 때 on 이상이면 켜고, ON일 때 off 이하면 끈다. 그 사이는 이전 상태 유지 (본문 15절)."""
    require_finite(on_celsius=on_celsius, off_celsius=off_celsius)
    if not on_celsius > off_celsius:
        raise ValueError(f"켜는 기준({on_celsius})이 끄는 기준({off_celsius})보다 높아야 한다")
    array = finite_array(values)
    states = np.zeros(len(array), dtype=bool)
    state = initially_on
    for index, value in enumerate(array):
        if not state and value >= on_celsius:
            state = True
        elif state and value <= off_celsius:
            state = False
        states[index] = state
    return states


def count_transitions(states: Sequence[bool] | np.ndarray) -> int:
    """이웃한 두 상태가 다른 횟수 (ON→OFF와 OFF→ON 모두)."""
    array = np.asarray(states, dtype=bool)
    return int(np.count_nonzero(array[1:] != array[:-1]))


def first_on_seconds(elapsed: np.ndarray, states: np.ndarray) -> float | None:
    """처음 ON이 된 시각. 한 번도 켜지지 않으면 None."""
    indices = np.flatnonzero(states)
    return None if len(indices) == 0 else float(elapsed[indices[0]])


def persistent_alarm_states(values: Sequence[float] | np.ndarray, threshold: float, required_count: int) -> np.ndarray:
    """최근 required_count개가 모두 임계값보다 높을 때만 ON (지속 시간 조건, 본문 21절 표)."""
    if required_count < 1:
        raise ValueError(f"required_count는 1 이상: {required_count}")
    above = threshold_states(values, threshold).astype(int)
    totals = np.concatenate(([0], np.cumsum(above)))
    ends = np.arange(1, len(above) + 1)
    return (ends >= required_count) & (totals[ends] - totals[np.maximum(0, ends - required_count)] == required_count)


def alarm_report(values: Sequence[float], threshold: float, on_celsius: float, off_celsius: float) -> list[str]:
    array = finite_array(values)
    single = threshold_states(array, threshold)
    hysteresis = hysteresis_states(array, on_celsius, off_celsius)
    lines = [f"단일 임계값: {number_text(threshold)}°C보다 높으면 ON / 히스테리시스: OFF에서 {number_text(on_celsius)}°C 이상이면 ON, "
             f"ON에서 {number_text(off_celsius)}°C 이하면 OFF (처음은 OFF)"]
    for index, value in enumerate(array):
        lines.append(f"{index + 1}: {number_text(value)}°C → 단일 {'ON ' if single[index] else 'OFF'} | "
                     f"히스테리시스 {'ON' if hysteresis[index] else 'OFF'}")
    return lines + [f"전환 횟수: 단일 {count_transitions(single)}번, 히스테리시스 {count_transitions(hysteresis)}번",
                    "히스테리시스는 값을 바꾸지 않는다. 값으로 상태를 정하는 규칙을 안정화한다 (본문 15절)"]


# --- IMU ---
def signed_16bit(high_byte: int, low_byte: int) -> int:
    """두 바이트(상위, 하위)를 2의 보수 16비트 정수로 (본문 19절 signed16)."""
    for name, value in (("high_byte", high_byte), ("low_byte", low_byte)):
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
            raise ValueError(f"{name}는 0~255 정수: {value!r}")
    combined = (high_byte << 8) | low_byte
    return combined - 65536 if combined >= 32768 else combined


def decode_acceleration(register_bytes: Sequence[int]) -> tuple[float, float, float]:
    """0x3B부터 읽은 6바이트 → (x, y, z) g."""
    if len(register_bytes) != REGISTER_BYTES:
        raise ValueError(f"바이트는 {REGISTER_BYTES}개: {len(register_bytes)}개")
    return tuple(signed_16bit(register_bytes[axis * 2], register_bytes[axis * 2 + 1]) / LSB_PER_G for axis in range(3))


def imu_report(register_bytes: Sequence[int]) -> list[str]:
    accelerations = decode_acceleration(register_bytes)
    lines = ["MPU-6050 가속도 레지스터 0x3B~0x40 (±2g, 16384 LSB/g). 직접 넣은 바이트이며 장비에서 읽은 값이 아니다"]
    for axis, name in enumerate("xyz"):
        high, low = register_bytes[axis * 2], register_bytes[axis * 2 + 1]
        lines.append(f"{name}: 0x{high:02X} 0x{low:02X} → {signed_16bit(high, low)} → {accelerations[axis]:+.5f} g")
    magnitude = math.sqrt(sum(value ** 2 for value in accelerations))
    return lines + [f"크기 √(x²+y²+z²) = {magnitude:.4f} g. 정지해 있어도 중력 때문에 약 1g가 측정될 수 있다. "
                    "자세가 바뀌면 축별 값이 바뀐다 (본문 17절)"]


def counts_to_bytes(counts: np.ndarray) -> list[int]:
    """int16 → 상위·하위 바이트 순서 (센서가 보내는 순서)."""
    register_bytes: list[int] = []
    for count in counts:
        unsigned = int(count) & 0xFFFF
        register_bytes += [unsigned >> 8, unsigned & 0xFF]
    return register_bytes


# --- 합성 데이터 ---
def chatter_temperature(noise_celsius: float = CHATTER_NOISE_CELSIUS, seed: int = CHATTER_SEED) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(시각, 잡음 없는 추세, 측정값). 20초 동안 29.5 → 30.5°C로 천천히 오른다."""
    require_non_negative(noise_celsius=noise_celsius)
    elapsed = np.arange(0, CHATTER_SECONDS, 1 / SAMPLE_HERTZ)
    trend = CHATTER_START_CELSIUS + CHATTER_RISE_CELSIUS * elapsed / CHATTER_SECONDS
    return elapsed, trend, trend + np.random.default_rng(seed).normal(0, noise_celsius, len(elapsed))


def overheating_temperature(seed: int = 21) -> tuple[np.ndarray, np.ndarray]:
    """25°C에서 5.45초에 한 번 튀고(가짜), 10초부터 2초 동안 33°C까지 실제로 오른다."""
    elapsed = np.arange(0, 16, 1 / SAMPLE_HERTZ)
    truth = 25.0 + np.clip((elapsed - 10.0) / 2.0, 0, 1) * 8.0
    readings = truth + np.random.default_rng(seed).normal(0, 0.2, len(elapsed))
    readings[int(5.45 * SAMPLE_HERTZ)] += 5.5
    return elapsed, readings


# --- 그림 ---
def plot_states(axes: Axes, elapsed: np.ndarray, states: Sequence[tuple[str, np.ndarray, str]]) -> None:
    for offset, (label, values, color) in enumerate(states):
        axes.step(elapsed, values.astype(float) + 1.5 * offset, where="post", color=color, label=label)
    axes.set_yticks([1.5 * index + value for index in range(len(states)) for value in (0, 1)],
                    ["OFF", "ON"] * len(states))
    axes.set_xlabel("Time (s)")
    axes.legend(fontsize=8, loc="upper left")
    axes.grid(alpha=0.3)


def draw_chattering(figure: Figure) -> list[str]:
    temperature, states = figure.subplots(2, 1, sharex=True, height_ratios=(2, 1))
    elapsed, trend, readings = chatter_temperature()
    single = threshold_states(readings, LECTURE_THRESHOLD_CELSIUS)
    temperature.plot(elapsed, readings, color="tab:blue", linewidth=0.8, label="readings (synthetic)")
    temperature.plot(elapsed, trend, color="black", linestyle="--", linewidth=1, label="slow trend")
    temperature.axhline(LECTURE_THRESHOLD_CELSIUS, color="tab:red", label="single threshold 30.0 °C")
    temperature.set_ylabel("Temperature (°C)")
    temperature.legend(fontsize=8, loc="upper left")
    temperature.grid(alpha=0.3)
    plot_states(states, elapsed, [("warning, single threshold", single, "tab:red")])
    lecture = threshold_states(LECTURE_CHATTER_VALUES, LECTURE_THRESHOLD_CELSIUS)
    return [f"본문 14절 29.9 → 30.1 → 29.8 → 30.2: {' → '.join('ON' if state else 'OFF' for state in lecture)}, "
            f"전환 {count_transitions(lecture)}번",
            f"합성 데이터(20초, 29.5 → 30.5°C, 잡음 σ 0.2°C): 단일 30°C 기준 전환 {count_transitions(single)}번",
            "경계 근처의 작은 흔들림이 LED·릴레이를 짧은 시간에 계속 바꾼다 (채터링)"]


def draw_hysteresis_band(figure: Figure) -> list[str]:
    temperature, states = figure.subplots(2, 1, sharex=True, height_ratios=(2, 1))
    elapsed, _, readings = chatter_temperature()
    single = threshold_states(readings, LECTURE_THRESHOLD_CELSIUS)
    hysteresis = hysteresis_states(readings, LECTURE_ON_CELSIUS, LECTURE_OFF_CELSIUS)
    temperature.plot(elapsed, readings, color="tab:blue", linewidth=0.8, label="readings (synthetic)")
    temperature.axhspan(LECTURE_OFF_CELSIUS, LECTURE_ON_CELSIUS, color="tab:green", alpha=0.12, label="keep previous state")
    temperature.axhline(LECTURE_ON_CELSIUS, color="tab:red", linestyle="--", label="turn ON at ≥ 30.4")
    temperature.axhline(LECTURE_OFF_CELSIUS, color="tab:green", linestyle="--", label="turn OFF at ≤ 29.6")
    temperature.set_ylabel("Temperature (°C)")
    temperature.legend(fontsize=8, loc="upper left", ncol=2)
    temperature.grid(alpha=0.3)
    plot_states(states, elapsed, [("single 30.0", single, "tab:red"), ("hysteresis 30.4 / 29.6", hysteresis, "tab:green")])
    return [f"같은 합성 데이터: 단일 임계값 전환 {count_transitions(single)}번, 히스테리시스 전환 {count_transitions(hysteresis)}번",
            f"처음 ON: 단일 {first_on_seconds(elapsed, single):.2f}초, 히스테리시스 {first_on_seconds(elapsed, hysteresis):.2f}초. "
            "잡음 없는 추세가 30.0°C를 넘는 시각은 10.00초다. 둘 다 잡음 때문에 추세보다 먼저 켜졌다",
            "본문의 27번 → 12번은 다른 시뮬레이션의 숫자다. 전환 횟수는 데이터·잡음·띠 폭에 따라 달라지는 관찰값이다 (본문 15절)"]


def draw_separate_paths(figure: Figure) -> list[str]:
    temperature, states = figure.subplots(2, 1, sharex=True, height_ratios=(2, 1.3))
    elapsed, readings = overheating_temperature()
    display = exponential_moving_average(readings, 0.1)
    raw_alarm = threshold_states(readings, LECTURE_THRESHOLD_CELSIUS)
    persistent = persistent_alarm_states(readings, LECTURE_THRESHOLD_CELSIUS, ALARM_PERSISTENCE_SAMPLES)
    display_alarm = threshold_states(display, LECTURE_THRESHOLD_CELSIUS)
    temperature.plot(elapsed, readings, color="lightgray", linewidth=1, label="raw readings (synthetic)")
    temperature.plot(elapsed, display, color="tab:orange", linewidth=2, label="display path: EMA α = 0.1")
    temperature.axhline(LECTURE_THRESHOLD_CELSIUS, color="tab:red", linestyle="--", label="alarm level 30 °C (example)")
    temperature.set_ylabel("Temperature (°C)")
    temperature.legend(fontsize=8, loc="upper left")
    temperature.grid(alpha=0.3)
    plot_states(states, elapsed, [("raw, 1 sample", raw_alarm, "tab:gray"), ("raw, 3 samples in a row", persistent, "tab:red"),
                                  ("EMA 0.1 display value", display_alarm, "tab:orange")])
    real_crossing = 10.0 + (LECTURE_THRESHOLD_CELSIUS - 25.0) / 8.0 * 2.0
    facts = [f"실제 온도가 30°C를 넘는 시각 {real_crossing:.2f}초 (10초부터 2초 동안 25 → 33°C, 가정)"]
    for name, alarm in (("원본 1샘플", raw_alarm), ("원본 3샘플 연속", persistent), ("표시용 EMA 0.1", display_alarm)):
        facts.append(f"{name}: 처음 경보 {first_on_seconds(elapsed, alarm):.2f}초")
    return facts + ["원본 1샘플은 5.45초 튐(+5.5°C)에 가짜 경보, EMA는 진짜 과열에 늦다. 3샘플 연속 조건은 둘 사이의 예시다",
                    "표시 경로와 판단 경로를 나눌 수 있다. 실제 경보 기준과 지속 시간은 위험 분석으로 정한다 (본문 13, 21절)"]


def resting_counts(gravity_axis: int, seed: int) -> np.ndarray:
    """정지한 IMU의 합성 원시값 (200샘플 × 3축, int16). 중력 1g가 한 축에, 잡음 σ 0.004g (가정)."""
    generator = np.random.default_rng(seed)
    acceleration = generator.normal(0, 0.004, (200, 3))
    acceleration[:, gravity_axis] += 1.0
    return np.round(acceleration * LSB_PER_G).astype(np.int16)


def draw_imu_at_rest(figure: Figure) -> list[str]:
    panels = figure.subplots(1, 2, sharey=True)
    facts = []
    for axes, (title, gravity_axis, seed) in zip(panels, (("Lying flat: gravity on z", 2, 1), ("On its side: gravity on x", 0, 2))):
        counts = resting_counts(gravity_axis, seed)
        decoded = np.array([decode_acceleration(counts_to_bytes(row)) for row in counts])
        elapsed = np.arange(len(counts)) / SAMPLE_HERTZ
        for axis, color in zip(range(3), ("tab:red", "tab:green", "tab:blue")):
            axes.plot(elapsed, decoded[:, axis], color=color, linewidth=0.8, label=f"{'xyz'[axis]} axis")
        axes.set_title(title, fontsize=10)
        axes.set_xlabel("Time (s)")
        axes.grid(alpha=0.3)
        means = decoded.mean(axis=0)
        spreads = decoded.std(axis=0, ddof=1)
        facts.append(f"{title}: 평균 x {means[0]:+.3f}, y {means[1]:+.3f}, z {means[2]:+.3f} g / 표준편차 "
                     f"{spreads[0]:.4f}, {spreads[1]:.4f}, {spreads[2]:.4f} g")
    panels[0].set_ylabel("Acceleration (g)")
    panels[0].legend(fontsize=8, loc="center right")
    return facts + ["정지해도 평균이 0이 아니다. 중력의 방향 성분과 작은 잡음이 함께 측정된다. 자세가 바뀌면 축별 값이 바뀐다 (본문 17절)",
                    "원시값 → 바이트 → signed 16비트 → ÷16384 경로를 거쳐 그렸다 (본문 19절과 같은 환산, 장비 없음)"]


FIGURES: dict[str, FigureEntry] = {
    "chattering-single-threshold": FigureEntry("14", "임계값 하나로 판단하면 경고가 왜 깜박이는가?", draw_chattering, (11, 5.5),
                                               "synthetic data, not measured"),
    "hysteresis-band": FigureEntry("15", "켜는 기준과 끄는 기준을 나누면 무엇이 달라지는가?", draw_hysteresis_band, (11, 6),
                                   "synthetic data, not measured"),
    "separate-paths": FigureEntry("13, 21", "표시용 값과 경보 판단을 같은 값으로 해야 하는가?", draw_separate_paths, (11, 6.5),
                                  "synthetic data, example alarm rules"),
    "imu-at-rest": FigureEntry("17, 19", "정지한 가속도 센서의 평균은 0인가?", draw_imu_at_rest, (12, 4.5),
                               "synthetic MPU-6050-style raw counts, not measured"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    elapsed, trend, readings = chatter_temperature(values["noise-celsius"])
    alpha = round(values["alpha"], 2)
    decided = exponential_moving_average(readings, alpha)
    half_band = values["band-celsius"] / 2
    on_celsius = LECTURE_THRESHOLD_CELSIUS + half_band
    off_celsius = LECTURE_THRESHOLD_CELSIUS - half_band
    single = threshold_states(decided, LECTURE_THRESHOLD_CELSIUS)
    hysteresis = hysteresis_states(decided, on_celsius, off_celsius)
    temperature, states = plot_axes
    temperature.plot(elapsed, readings, color="lightgray", linewidth=0.8, label="raw")
    temperature.plot(elapsed, decided, color="tab:blue", linewidth=1.4, label="value used for deciding")
    temperature.plot(elapsed, trend, color="black", linestyle="--", linewidth=1, label="slow trend")
    temperature.axhline(LECTURE_THRESHOLD_CELSIUS, color="tab:red", linewidth=1, label="single 30.0")
    temperature.axhspan(off_celsius, on_celsius, color="tab:green", alpha=0.12, label="hysteresis band")
    temperature.set_ylim(28.4, 31.6)
    temperature.set_ylabel("°C")
    temperature.legend(fontsize=7, loc="upper left", ncol=5)
    temperature.grid(alpha=0.3)
    plot_states(states, elapsed, [("single", single, "tab:red"), ("hysteresis", hysteresis, "tab:green")])
    trend_crossing = float(elapsed[np.flatnonzero(trend >= LECTURE_THRESHOLD_CELSIUS)[0]])

    def on_text(states_array: np.ndarray) -> str:
        first = first_on_seconds(elapsed, states_array)
        return "never" if first is None else f"{first:.2f} s"

    return [f"ON  at >= {on_celsius:.2f} °C", f"OFF at <= {off_celsius:.2f} °C", f"EMA α {alpha:.2f}", "",
            "Transitions", f"  single      {count_transitions(single)}", f"  hysteresis  {count_transitions(hysteresis)}", "",
            "First ON", f"  single      {on_text(single)}", f"  hysteresis  {on_text(hysteresis)}",
            f"Trend reaches 30.0 at {trend_crossing:.2f} s", "", "Wider band or more EMA:", "fewer flips, later ON."]


EXPLORE_TITLE = "Deciding with noisy readings: single threshold vs hysteresis (synthetic slow rise 29.5 → 30.5 °C)"


def byte_value(text: str) -> int:
    """'0x40', '64', '0b1000000' 모두 받는다."""
    try:
        return int(text, 0)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"바이트 값이 아니다: {text}") from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="흔들리는 값으로 판단하기: 계산, 그림, 슬라이더 창")
    commands = parser.add_subparsers(dest="command_name", required=True)
    alarm = commands.add_parser("alarm", help="단일 임계값과 히스테리시스 (본문 14, 15절)")
    alarm.add_argument("--values", type=float, nargs="+", required=True)
    alarm.add_argument("--threshold", type=float, default=LECTURE_THRESHOLD_CELSIUS)
    alarm.add_argument("--on-celsius", type=float, default=LECTURE_ON_CELSIUS)
    alarm.add_argument("--off-celsius", type=float, default=LECTURE_OFF_CELSIUS)
    imu = commands.add_parser("imu", help="MPU-6050 가속도 6바이트 → g (본문 19절)")
    imu.add_argument("--bytes", dest="register_bytes", type=byte_value, nargs=REGISTER_BYTES, required=True)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "alarm":
            print("\n".join(alarm_report(options.values, options.threshold, options.on_celsius, options.off_celsius)))
        elif options.command_name == "imu":
            print("\n".join(imu_report(options.register_bytes)))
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
