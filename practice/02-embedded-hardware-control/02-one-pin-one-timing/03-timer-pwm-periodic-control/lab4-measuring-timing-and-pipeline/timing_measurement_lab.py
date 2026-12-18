"""Lab 4: 타이밍은 설정값이 아니라 측정으로 확인한다 — 시각 오차의 세 성분(오프셋·드리프트·지터), 가상 로직 애널라이저,
센서 갱신과 읽기, 센서 → 판단 → PWM 지연, 센서 장애 처리 (본문 08~10, 23, 25, 26, 29, 30절).

명령:
  errors
        본문 25절 Python 예제와 같은 계산(최대 0.90ms, 평균 0.375ms)과, 같은 숫자를 오프셋·드리프트·지터로 나눈 결과. 본문 09·10절 예
  analyzer [--actual-period-us P] [--duty-percent D] [--sample-hertz F [F ...]]
        1000Hz로 설정했지만 실제 주기가 1.02ms인 파형(본문 23절)을 가상 로직 애널라이저로 잰다. 샘플링 속도가 느리면?
  staleness [--sensor-period-ms S [S ...]]
        코드는 10ms마다 읽지만 센서가 새 값을 내는 간격이 다르면 (본문 08절)
  pipeline [--trials N]
        온도가 바뀐 순간부터 PWM 출력이 바뀔 때까지: 센서 갱신 대기 + 읽기 대기 + 통신·계산 + PWM 주기 경계 대기 (본문 26절)
  fault [--timeout-ms T]
        센서 값이 끊겼을 때 마지막 값을 계속 쓰는가, 정해진 시간 뒤 안전 출력으로 가는가 (본문 26절)
  explore [...] [--snapshot 파일.png]    오프셋·드리프트·지터를 섞어 '평균 오차'가 무엇을 숨기는지 본다
  animate [--actual-period-us P] [--sample-kilohertz F] [--save 파일.gif]
        가상 로직 애널라이저가 Raspberry Pi GPIO18(하드웨어 PWM을 낼 수 있는 핀)의 파형을 잡아 주기·듀티를 재는 모습
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. GPIO·로직 애널라이저·센서에 접근하지 않는다. 본문 09·25절 숫자는 본문의 가상 사례 그대로다.
센서 갱신 간격, 통신 0.5ms·계산 1ms, PWM 갱신이 다음 주기 경계에 반영된다는 것, 온도 변화, 듀티 규칙, 장애 시 안전 출력(냉각팬 100%)은
설명용 가정이다. 실제 시스템의 안전 출력은 그 시스템의 위험 분석으로 정한다.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from clock_model import frequency_text, require_finite, require_positive, require_whole, time_text  # noqa: E402
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI = 1e-3
MICRO = 1e-6
SECTION_09_TARGET_MS = (10.0, 20.0, 30.0, 40.0)                 # 본문 09절 가상 사례
SECTION_09_OBSERVED_MS = (10.1, 20.4, 30.1, 40.7)
SECTION_10_PERIOD_MS = 10.0                                      # 본문 10절: 10ms 목표, 실제 10.4ms
SECTION_10_ACTUAL_MS = 10.4
SECTION_25_TARGET_MS = tuple(float(index * 10) for index in range(8))       # 본문 25절
SECTION_25_OBSERVED_MS = (0.15, 10.30, 20.10, 30.70, 40.20, 50.40, 60.25, 70.90)
CONFIGURED_HERTZ = 1000.0                                        # 본문 23절: 코드에 1000Hz
SECTION_23_PERIOD_SECONDS = 1.02e-3                              # 본문 23절: 측정 주기 1.02ms
DEFAULT_DUTY = 0.25
ANALYZER_SAMPLE_HERTZ = (1e6, 20e3)                             # 가상 로직 애널라이저 샘플링 속도 (예)
ANALYZER_PHASE_SECONDS = 123.4e-6                               # 측정 시작과 파형의 위상 차이 (임의)
ANALYZER_PERIODS = 40
NANOSECOND_DECIMALS = 9
READ_PERIOD_SECONDS = 10e-3                                     # 본문 08절: 10ms마다 읽기
ASSUMED_SENSOR_PERIODS = (12e-3, 5e-3)                          # 센서가 새 값을 내는 간격 (가정)
SENSOR_PHASE_SECONDS = 3.3e-3
ASSUMED_COMMUNICATION_SECONDS = 0.5e-3                          # 센서 값 읽어 오기 (가정)
ASSUMED_COMPUTE_SECONDS = 1e-3                                  # 상태 판단 (가정)
PIPELINE_SENSOR_PERIOD_SECONDS = 10e-3                          # 이 예의 센서 갱신 간격 (가정)
PWM_PERIOD_SECONDS = 1e-3                                       # 1kHz PWM. 새 듀티는 다음 주기 경계부터 (가정)
PIPELINE_TRIALS = 2000
PIPELINE_SEED = 11
FAULT_SECONDS = 0.3                                             # 센서 값이 끊기는 시각 (예)
FAULT_SPAN_SECONDS = 0.6
DEFAULT_TIMEOUT_SECONDS = 30e-3                                 # 읽기 3번 동안 새 값이 없으면 (가정)
SAFE_DUTY = 1.0                                                 # 냉각팬 예: 모르면 최대로 식힌다 (가정한 정책)
ASSUMED_START_CELSIUS = 35.0
ASSUMED_WARMING_CELSIUS_PER_SECOND = 20.0
DUTY_ZERO_CELSIUS = 30.0                                        # 30°C에서 0%, 50°C에서 100% (가정한 규칙)
DUTY_FULL_CELSIUS = 50.0
EXPLORE_EVENTS = 50
ANIMATION_PERIODS = 6
ANIMATION_FRAMES = 120

EXPLORE_CONTROLS = (
    ControlSpecification("offset-ms", "Fixed offset (ms)", -1.0, 1.0, 0.2, 0.05),
    ControlSpecification("drift-us", "Extra time per period (us)", 0.0, 500.0, 0.0, 10.0),
    ControlSpecification("jitter-ms", "Random jitter sigma (ms)", 0.0, 0.5, 0.2, 0.01),
    ControlSpecification("seed", "Random seed", 1.0, 20.0, 1.0, 1.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("actual-period-us", "Actual period (us)", 900.0, 1100.0, SECTION_23_PERIOD_SECONDS / MICRO, 5.0),
    ControlSpecification("sample-kilohertz", "Analyzer sample rate (kHz)", 10.0, 2000.0, ANALYZER_SAMPLE_HERTZ[0] / 1e3, 10.0),
)


# --- 본문 09, 10, 25절: 시각 오차 ---
def require_times(name: str, times: Sequence[float]) -> np.ndarray:
    for value in times:
        require_finite(**{name: value})
    return np.asarray(times, dtype=float)


def error_summary(target: Sequence[float], observed: Sequence[float]) -> tuple[float, float]:
    """(최대 절대 시각 오차, 평균 절대 시각 오차). 본문 25절 Python 예제와 같은 계산."""
    if len(target) != len(observed) or not target:
        raise ValueError("목표 시각과 실제 시각은 같은 개수여야 하고 비어 있지 않아야 한다")
    errors = np.abs(require_times("observed", observed) - require_times("target", target))
    return float(errors.max()), float(errors.mean())


def section_25_lines() -> list[str]:
    largest, mean = error_summary(SECTION_25_TARGET_MS, SECTION_25_OBSERVED_MS)
    return [f"최대 절대 시각 오차: {largest:.2f} ms", f"평균 절대 시각 오차: {mean:.3f} ms"]


@dataclass(frozen=True)
class TimingDecomposition:
    """실제 시각 ≈ 오프셋 + 목표 시각 + 사건 번호 × 주기당 추가 시간 + 지터 (최소제곱 직선)."""
    offset: float
    extra_per_period: float
    residuals: np.ndarray
    intervals: np.ndarray

    def interval_spread(self) -> float:
        return float(self.intervals.max() - self.intervals.min())


def decompose(target: Sequence[float], observed: Sequence[float]) -> TimingDecomposition:
    target_array = require_times("target", target)
    errors = require_times("observed", observed) - target_array
    if len(errors) < 3 or len(errors) != len(target_array):
        raise ValueError("나누려면 같은 개수의 시각이 3개 이상 필요하다")
    index = np.arange(len(errors), dtype=float)
    slope, intercept = np.polyfit(index, errors, 1)
    residuals = errors - (intercept + slope * index)
    return TimingDecomposition(float(intercept), float(slope), residuals, np.diff(np.asarray(observed, dtype=float)))


def errors_report() -> list[str]:
    lines = ["본문 25절 계산:", *(f"  {line}" for line in section_25_lines())]
    parts = decompose(SECTION_25_TARGET_MS, SECTION_25_OBSERVED_MS)
    lines += [f"같은 8개 시각을 나누면 (직선 맞춤):",
              f"  고정 오프셋 {parts.offset:+.3f} ms, 한 주기마다 {parts.extra_per_period * 1000:+.0f} µs씩 늦어짐(드리프트), "
              f"남는 흔들림 ±{np.abs(parts.residuals).max():.3f} ms (표준편차 {parts.residuals.std():.3f} ms)",
              f"  간격 {', '.join(f'{value:.2f}' for value in parts.intervals)} ms → 간격 흔들림 폭 {parts.interval_spread():.2f} ms"]
    nine_max, nine_mean = error_summary(SECTION_09_TARGET_MS, SECTION_09_OBSERVED_MS)
    drift_10 = (SECTION_10_ACTUAL_MS - SECTION_10_PERIOD_MS)
    lines += [f"본문 09절 표: 지연 {', '.join(f'{observed - target:.1f}' for target, observed in zip(SECTION_09_TARGET_MS, SECTION_09_OBSERVED_MS))} ms "
              f"→ 최대 {nine_max:.1f} ms, 평균 {nine_mean:.3f} ms",
              f"본문 10절: 주기 {SECTION_10_ACTUAL_MS:g} ms(목표 {SECTION_10_PERIOD_MS:g})면 10회 뒤 {drift_10 * 10:.0f} ms, 100회 뒤 {drift_10 * 100:.0f} ms 차이"]
    return lines + ["평균 오차만으로는 오프셋·드리프트·지터를 구분할 수 없다. 오래 돌리면 드리프트는 계속 커진다 (본문 25절)"]


# --- 본문 23절: 가상 로직 애널라이저 ---
@dataclass(frozen=True)
class Capture:
    sample_times: np.ndarray
    levels: np.ndarray

    def changed_to(self, level: int) -> np.ndarray:
        """값이 level로 바뀐 것을 처음 본 샘플 시각. 실제 에지는 그 앞 샘플과 이 샘플 사이 어딘가에 있다."""
        changed = np.flatnonzero((self.levels[1:] != self.levels[:-1]) & (self.levels[1:] == level)) + 1
        return self.sample_times[changed]

    def rising_edges(self) -> np.ndarray:
        return self.changed_to(1)

    def falling_edges(self) -> np.ndarray:
        return self.changed_to(0)


def capture_pwm(actual_period: float, duty: float, sample_hertz: float, periods: int,
                phase: float = ANALYZER_PHASE_SECONDS) -> Capture:
    """주기 actual_period, 듀티 duty인 파형을 sample_hertz로 샘플링한다 (가상의 로직 애널라이저)."""
    require_positive(actual_period=actual_period, sample_hertz=sample_hertz)
    require_whole(2, periods=periods)
    if not 0 < duty < 1:
        raise ValueError(f"duty는 0과 1 사이 (에지가 있어야 잴 수 있다): {duty}")
    times = np.arange(0, periods * actual_period, 1 / sample_hertz)
    levels = (np.mod(times + phase, actual_period) < duty * actual_period).astype(int)
    return Capture(times, levels)


@dataclass(frozen=True)
class WaveMeasurement:
    periods: np.ndarray
    high_times: np.ndarray

    def mean_period(self) -> float:
        return float(self.periods.mean())

    def frequency(self) -> float:
        return 1 / self.mean_period()

    def mean_duty(self) -> float:
        return float(self.high_times.mean() / self.mean_period())


def measure_capture(capture: Capture) -> WaveMeasurement | None:
    """완전한 주기가 하나 이상 잡혔으면 주기·HIGH 시간, 아니면 None (아직 잴 수 없음)."""
    rises = capture.rising_edges()
    falls = capture.falling_edges()
    if len(rises) < 2:
        return None
    highs = np.array([falls[falls > rise][0] - rise for rise in rises[:-1] if np.any(falls > rise)])
    # 샘플 시각의 실수 오차(예: 0.999999999ms)가 다른 값처럼 보이지 않게 1ns 단위로 반올림한다
    return WaveMeasurement(np.round(np.diff(rises), NANOSECOND_DECIMALS), np.round(highs, NANOSECOND_DECIMALS))


def analyzer_lines(actual_period: float, duty: float, sample_hertz: float) -> list[str]:
    measurement = measure_capture(capture_pwm(actual_period, duty, sample_hertz, ANALYZER_PERIODS))
    if measurement is None:
        return [f"  샘플 {frequency_text(sample_hertz)}: 주기를 잴 만큼 에지가 잡히지 않았다"]
    return [f"  샘플 {frequency_text(sample_hertz)} (한 샘플 {time_text(1 / sample_hertz)}): 평균 주기 {time_text(measurement.mean_period())} "
            f"→ {measurement.frequency():.1f} Hz, 주기 하나하나 {time_text(float(measurement.periods.min()))} ~ "
            f"{time_text(float(measurement.periods.max()))}, 듀티 {measurement.mean_duty() * 100:.1f}%"]


def analyzer_report(actual_period: float, duty: float, sample_rates: Sequence[float]) -> list[str]:
    lines = [f"코드에는 {CONFIGURED_HERTZ:g}Hz, 핀에서는 주기 {time_text(actual_period)} → 실제 {1 / actual_period:.1f}Hz "
             f"(본문 23절: 1.02ms → 약 980.4Hz). 듀티 {duty * 100:g}%"]
    for sample_hertz in sample_rates:
        lines += analyzer_lines(actual_period, duty, sample_hertz)
    return lines + ["샘플 간격보다 짧은 차이는 볼 수 없다. 잴 것보다 충분히 빠르게 샘플링한다. 설정값과 측정값은 따로 적는다 (본문 23절)"]


# --- 본문 08절: 읽는 간격과 센서가 새 값을 내는 간격 ---
@dataclass(frozen=True)
class ReadPattern:
    read_times: np.ndarray
    sample_numbers: np.ndarray       # 읽을 때 얻은 센서 값의 번호 (-1이면 아직 값 없음)
    produced: int                    # 그동안 센서가 만든 값의 수

    def repeated_reads(self) -> int:
        return int(np.count_nonzero(np.diff(self.sample_numbers) == 0))

    def missed_samples(self) -> int:
        return self.produced - len(np.unique(self.sample_numbers[self.sample_numbers >= 0]))


def read_pattern(read_period: float, sensor_period: float, reads: int, phase: float = SENSOR_PHASE_SECONDS) -> ReadPattern:
    require_positive(read_period=read_period, sensor_period=sensor_period)
    require_whole(1, reads=reads)
    read_times = read_period * np.arange(1, reads + 1)
    numbers = np.floor((read_times - phase) / sensor_period + 1e-12).astype(int)
    produced = int(np.floor((read_times[-1] - phase) / sensor_period + 1e-12)) + 1
    return ReadPattern(read_times, numbers, produced)


def staleness_report(sensor_periods: Sequence[float], reads: int = 100) -> list[str]:
    lines = [f"코드는 {time_text(READ_PERIOD_SECONDS)}마다 읽는다 ({reads}번 = {reads * READ_PERIOD_SECONDS:g}초)"]
    for sensor_period in sensor_periods:
        pattern = read_pattern(READ_PERIOD_SECONDS, sensor_period, reads)
        lines.append(f"  센서가 {time_text(sensor_period)}마다 새 값(가정): 같은 값을 다시 읽음 {pattern.repeated_reads()}번, "
                     f"한 번도 읽지 못한 값 {pattern.missed_samples()}번 (센서가 만든 값 {pattern.produced}개)")
    return lines + ["'10ms마다 읽는다'와 '10ms마다 새 값을 얻는다'는 다르다. 센서 내부 측정 속도와 통신 시간을 확인한다 (본문 08절)"]


# --- 본문 26절: 센서 → 판단 → PWM ---
@dataclass(frozen=True)
class PipelineDelay:
    sample_wait: float
    read_wait: float
    work: float
    pwm_wait: float

    def total(self) -> float:
        return self.sample_wait + self.read_wait + self.work + self.pwm_wait


def next_tick(moment: float, period: float, phase: float = 0.0) -> float:
    """phase + k × period 가운데 moment 이후(같은 시각 포함) 첫 시각."""
    return phase + math.ceil((moment - phase) / period - 1e-12) * period


def pipeline_delay(change_time: float, sensor_phase: float, read_phase: float) -> PipelineDelay:
    """온도가 change_time에 바뀌었다. 센서가 그 뒤 첫 갱신에서 새 값을 만들고, 그 뒤 첫 읽기가 가져오고(통신), 판단하고,
    새 듀티는 다음 PWM 주기 경계부터 핀에 나온다 (모두 가정한 단순 모델)."""
    sample = next_tick(change_time, PIPELINE_SENSOR_PERIOD_SECONDS, sensor_phase)
    read = next_tick(sample, READ_PERIOD_SECONDS, read_phase)
    decided = read + ASSUMED_COMMUNICATION_SECONDS + ASSUMED_COMPUTE_SECONDS
    output = next_tick(decided, PWM_PERIOD_SECONDS)
    return PipelineDelay(sample - change_time, read - sample, decided - read, output - decided)


def pipeline_delays(trials: int, seed: int = PIPELINE_SEED) -> list[PipelineDelay]:
    require_whole(1, trials=trials)
    random = np.random.default_rng(seed)
    return [pipeline_delay(float(random.uniform(0, 1)), float(random.uniform(0, PIPELINE_SENSOR_PERIOD_SECONDS)),
                           float(random.uniform(0, READ_PERIOD_SECONDS))) for _ in range(trials)]


def pipeline_report(trials: int) -> list[str]:
    delays = pipeline_delays(trials)
    totals = np.array([delay.total() for delay in delays])
    parts = {"센서 갱신 대기": [delay.sample_wait for delay in delays], "읽기 대기": [delay.read_wait for delay in delays],
             "통신+판단": [delay.work for delay in delays], "PWM 주기 경계 대기": [delay.pwm_wait for delay in delays]}
    lines = [f"온도가 바뀐 순간 → PWM 출력이 바뀔 때까지 ({trials}번, 바뀌는 순간과 센서·읽기 위상은 무작위)",
             f"  최소 {time_text(float(totals.min()))}, 평균 {time_text(float(totals.mean()))}, 최대 {time_text(float(totals.max()))}"]
    lines += [f"  {name}: 평균 {time_text(float(np.mean(values)))}, 최대 {time_text(float(np.max(values)))}" for name, values in parts.items()]
    return lines + [f"가정: 센서 {time_text(PIPELINE_SENSOR_PERIOD_SECONDS)}마다 갱신, 읽기 {time_text(READ_PERIOD_SECONDS)}마다, 통신 "
                    f"{time_text(ASSUMED_COMMUNICATION_SECONDS)}, 판단 {time_text(ASSUMED_COMPUTE_SECONDS)}, PWM {1 / PWM_PERIOD_SECONDS:g}Hz",
                    "팬·모터의 기계적 반응은 여기에 더해진다. 최악의 경우를 함께 본다 (본문 20, 26절)"]


# --- 본문 26절: 센서 장애 ---
def temperature_celsius(moment: float) -> float:
    return ASSUMED_START_CELSIUS + ASSUMED_WARMING_CELSIUS_PER_SECOND * moment


def duty_for_temperature(celsius: float) -> float:
    return min(1.0, max(0.0, (celsius - DUTY_ZERO_CELSIUS) / (DUTY_FULL_CELSIUS - DUTY_ZERO_CELSIUS)))


@dataclass(frozen=True)
class FaultRun:
    read_times: np.ndarray
    duties: np.ndarray
    safe_from: float | None          # 안전 출력으로 바꾼 시각. 바꾸지 않았으면 None


def fault_run(timeout: float | None) -> FaultRun:
    """10ms마다 읽는다. FAULT_SECONDS부터 새 값이 오지 않는다. timeout이 None이면 마지막 값을 계속 쓴다."""
    if timeout is not None:
        require_positive(timeout=timeout)
    read_times = READ_PERIOD_SECONDS * np.arange(0, int(round(FAULT_SPAN_SECONDS / READ_PERIOD_SECONDS)) + 1)
    duties = np.empty(read_times.shape)
    last_value_time = 0.0
    last_duty = duty_for_temperature(temperature_celsius(0.0))
    safe_from = None
    for index, moment in enumerate(read_times):
        if moment < FAULT_SECONDS:
            last_value_time = float(moment)
            last_duty = duty_for_temperature(temperature_celsius(float(moment)))
        elif timeout is not None and moment - last_value_time > timeout + 1e-12:
            if safe_from is None:
                safe_from = float(moment)
            last_duty = SAFE_DUTY
        duties[index] = last_duty
    return FaultRun(read_times, duties, safe_from)


def fault_report(timeout: float | None) -> list[str]:
    hold = fault_run(None)
    guarded = fault_run(timeout)
    needed = duty_for_temperature(temperature_celsius(FAULT_SPAN_SECONDS))
    lines = [f"{FAULT_SECONDS:g}초부터 센서 값이 오지 않는다. 실제 온도는 계속 오른다 ({ASSUMED_WARMING_CELSIUS_PER_SECOND:g}°C/s, 가정)",
             f"  마지막 값 유지: {FAULT_SPAN_SECONDS:g}초에도 듀티 {hold.duties[-1] * 100:.0f}% (온도대로라면 {needed * 100:.0f}% 필요)"]
    if timeout is None:
        return lines
    lines.append(f"  {time_text(timeout)} 동안 새 값이 없으면 안전 출력(냉각팬 {SAFE_DUTY * 100:.0f}%, 가정): "
                 f"{'-' if guarded.safe_from is None else f'{guarded.safe_from:g}초'}부터 적용 "
                 f"(장애 뒤 {'-' if guarded.safe_from is None else time_text(guarded.safe_from - FAULT_SECONDS)})")
    return lines + ["값이 오래되었는지(age)를 확인하지 않으면 장애가 '변화 없음'처럼 보인다. 안전 출력은 시스템의 위험 분석으로 정한다 (본문 26절)"]


# --- 그림 ---
def draw_jitter_and_drift_examples(figure: Figure) -> list[str]:
    table_axes, drift_axes = figure.subplots(1, 2)
    delays = [observed - target for target, observed in zip(SECTION_09_TARGET_MS, SECTION_09_OBSERVED_MS)]
    table_axes.bar([f"{target:g}" for target in SECTION_09_TARGET_MS], delays, color="tab:orange")
    for index, delay in enumerate(delays):
        table_axes.text(index, delay + 0.02, f"{delay:.1f} ms", ha="center", fontsize=9)
    table_axes.set_ylim(0, max(delays) * 1.15)
    table_axes.set_xlabel("Target time (ms)")
    table_axes.set_ylabel("Delay (ms)")
    table_axes.set_title("Section 09 table: the delay changes every time (jitter)", fontsize=10)
    table_axes.grid(alpha=0.3, axis="y")
    events = np.arange(0, 101)
    drift_axes.plot(events, events * SECTION_10_ACTUAL_MS, color="tab:red", label=f"actual: {SECTION_10_ACTUAL_MS:g} ms per loop")
    drift_axes.plot(events, events * SECTION_10_PERIOD_MS, color="tab:blue", linestyle="--", label=f"target: {SECTION_10_PERIOD_MS:g} ms")
    for count, label_position in ((10, (25, 150)), (100, (45, 850))):
        drift_axes.annotate(f"after {count}: {(SECTION_10_ACTUAL_MS - SECTION_10_PERIOD_MS) * count:.0f} ms behind",
                            (count, count * SECTION_10_ACTUAL_MS), xytext=label_position,
                            fontsize=8, arrowprops={"arrowstyle": "->"})
    drift_axes.set_xlabel("Repetition")
    drift_axes.set_ylabel("Elapsed time (ms)")
    drift_axes.set_title("Section 10: a small extra delay keeps adding up (drift)", fontsize=10)
    drift_axes.legend(fontsize=8)
    drift_axes.grid(alpha=0.3)
    return errors_report()[6:8]


def draw_offset_drift_jitter(figure: Figure) -> list[str]:
    lecture_axes, cases_axes = figure.subplots(1, 2)
    parts = decompose(SECTION_25_TARGET_MS, SECTION_25_OBSERVED_MS)
    index = np.arange(len(SECTION_25_TARGET_MS))
    errors = np.array(SECTION_25_OBSERVED_MS) - np.array(SECTION_25_TARGET_MS)
    lecture_axes.plot(index, errors, "o", color="tab:purple", label="actual − target")
    lecture_axes.plot(index, parts.offset + parts.extra_per_period * index, color="tab:red",
                      label=f"line: offset {parts.offset:+.2f} ms, {parts.extra_per_period * 1000:+.0f} us per event")
    lecture_axes.set_xlabel("Event number")
    lecture_axes.set_ylabel("Timing error (ms)")
    lecture_axes.set_title("Section 25 data split into offset, drift, jitter", fontsize=10)
    lecture_axes.legend(fontsize=8)
    lecture_axes.grid(alpha=0.3)
    count = 50
    events = np.arange(count)
    random = np.random.default_rng(4)
    cases = (("pure offset 0.4 ms", np.full(count, 0.4)), ("drift 16 us per event", 0.016 * events),
             ("jitter only", np.abs(random.normal(0, 0.5, count))))
    facts = section_25_lines() + errors_report()[4:6]
    for (label, case_errors), color in zip(cases, ("tab:blue", "tab:red", "tab:green")):
        cases_axes.plot(events, case_errors, ".-", color=color, markersize=4,
                        label=f"{label}: mean |error| {np.abs(case_errors).mean():.2f} ms")
        targets = events * 10.0
        largest, mean = error_summary(targets.tolist(), (targets + case_errors).tolist())
        facts.append(f"{label}: 평균 절대 오차 {mean:.2f} ms, 최대 {largest:.2f} ms, 간격 흔들림 폭 "
                     f"{np.ptp(np.diff(targets + case_errors)):.2f} ms")
    cases_axes.set_xlabel("Event number")
    cases_axes.set_ylabel("Timing error (ms)")
    cases_axes.set_title("Similar mean error, very different problems", fontsize=10)
    cases_axes.legend(fontsize=8)
    cases_axes.grid(alpha=0.3)
    return facts


def draw_logic_analyzer(figure: Figure) -> list[str]:
    rows = figure.subplots(len(ANALYZER_SAMPLE_HERTZ) + 1, 1, sharex=True)
    shown = 3 * SECTION_23_PERIOD_SECONDS
    fine = np.linspace(0, shown, 6000)
    configured = (np.mod(fine + ANALYZER_PHASE_SECONDS, 1 / CONFIGURED_HERTZ) < DEFAULT_DUTY / CONFIGURED_HERTZ).astype(int)
    actual = (np.mod(fine + ANALYZER_PHASE_SECONDS, SECTION_23_PERIOD_SECONDS) < DEFAULT_DUTY * SECTION_23_PERIOD_SECONDS).astype(int)
    rows[0].step(fine / MILLI, configured + 1.3, where="post", color="gray", label="as configured: 1000 Hz")
    rows[0].step(fine / MILLI, actual, where="post", color="tab:purple", label="on the pin: 1.02 ms period")
    rows[0].set_yticks([])
    rows[0].legend(fontsize=8, loc="upper right", ncols=2)
    rows[0].set_ylim(-0.2, 2.6)
    for axes, sample_hertz in zip(rows[1:], ANALYZER_SAMPLE_HERTZ):
        capture = capture_pwm(SECTION_23_PERIOD_SECONDS, DEFAULT_DUTY, sample_hertz, 4)
        visible = capture.sample_times <= shown
        axes.step(fine / MILLI, actual, where="post", color="tab:purple", alpha=0.25)
        axes.plot(capture.sample_times[visible] / MILLI, capture.levels[visible], ".", color="tab:blue",
                  markersize=2 if sample_hertz > 1e5 else 5)
        measurement = measure_capture(capture_pwm(SECTION_23_PERIOD_SECONDS, DEFAULT_DUTY, sample_hertz, ANALYZER_PERIODS))
        summary = "" if measurement is None else (f": period {measurement.mean_period() / MICRO:.1f} us, "
                                                  f"{measurement.frequency():.1f} Hz, duty {measurement.mean_duty() * 100:.1f}%")
        axes.set_title(f"analyzer at {frequency_text(sample_hertz)}{summary}", fontsize=9, loc="left")
        axes.set_yticks([0, 1])
        axes.set_ylim(-0.2, 1.3)
    rows[-1].set_xlabel("Time (ms)")
    for axes in rows:
        axes.grid(alpha=0.3)
    return analyzer_report(SECTION_23_PERIOD_SECONDS, DEFAULT_DUTY, ANALYZER_SAMPLE_HERTZ)[:3]


def draw_sensor_staleness(figure: Figure) -> list[str]:
    rows = figure.subplots(len(ASSUMED_SENSOR_PERIODS), 1, sharex=True)
    reads = 12
    for axes, sensor_period in zip(rows, ASSUMED_SENSOR_PERIODS):
        pattern = read_pattern(READ_PERIOD_SECONDS, sensor_period, reads)
        samples = SENSOR_PHASE_SECONDS + sensor_period * np.arange(0, pattern.produced)
        axes.plot(samples / MILLI, [1.0] * len(samples), "s", color="tab:green", markersize=6, label="sensor makes a new value")
        for number in range(pattern.produced):
            axes.text(samples[number] / MILLI, 1.15, str(number), ha="center", fontsize=7, color="tab:green")
        repeated = np.concatenate([[False], np.diff(pattern.sample_numbers) == 0])
        axes.plot(pattern.read_times[~repeated] / MILLI, [0.4] * int(np.count_nonzero(~repeated)), "v", color="tab:blue",
                  markersize=8, label="read: new value")
        axes.plot(pattern.read_times[repeated] / MILLI, [0.4] * int(np.count_nonzero(repeated)), "v", color="tab:red",
                  markersize=8, label="read: same value again")
        for moment, number in zip(pattern.read_times, pattern.sample_numbers):
            axes.text(moment / MILLI, 0.18, str(number), ha="center", fontsize=7)
        axes.set_ylim(0, 1.4)
        axes.set_yticks([])
        axes.set_title(f"sensor updates every {time_text(sensor_period)} (assumed), code reads every 10 ms", fontsize=9, loc="left")
        axes.legend(fontsize=7, loc="upper right", ncols=3)
        axes.grid(alpha=0.3, axis="x")
    rows[-1].set_xlabel("Time (ms); numbers = which sensor value")
    return staleness_report(ASSUMED_SENSOR_PERIODS)[1:3]


def draw_sensor_to_pwm_latency(figure: Figure) -> list[str]:
    timeline_axes, histogram_axes = figure.subplots(2, 1, height_ratios=[1, 1.2])
    example = pipeline_delay(0.0123, 0.004, 0.0071)
    moments = np.cumsum([0.0123, example.sample_wait, example.read_wait, example.work, example.pwm_wait])
    labels = ("temperature changes", "sensor makes a new value", "code reads it", "duty decided", "pin output changes")
    colors = ("tab:gray", "tab:green", "tab:blue", "tab:orange", "tab:purple")
    for moment, label, color in zip(moments, labels, colors):
        timeline_axes.axvline(moment / MILLI, color=color, linewidth=2)
        timeline_axes.text(moment / MILLI + 0.1, 0.5 + 0.08 * labels.index(label), label, fontsize=8, color=color)
    timeline_axes.set_yticks([])
    timeline_axes.set_xlim(10, moments[-1] / MILLI + 6)
    timeline_axes.set_xlabel("Time (ms): one example")
    timeline_axes.set_title(f"One example: total {time_text(example.total())}", fontsize=10, loc="left")
    delays = pipeline_delays(PIPELINE_TRIALS)
    totals = np.array([delay.total() for delay in delays])
    histogram_axes.hist(totals / MILLI, bins=40, color="tab:purple")
    histogram_axes.axvline(float(totals.max()) / MILLI, color="tab:red", linestyle="--", label=f"worst {time_text(float(totals.max()))}")
    histogram_axes.axvline(float(totals.mean()) / MILLI, color="black", linestyle=":", label=f"mean {time_text(float(totals.mean()))}")
    histogram_axes.set_xlabel(f"Change → output latency (ms), {PIPELINE_TRIALS} random cases")
    histogram_axes.set_ylabel("Cases")
    histogram_axes.legend(fontsize=8)
    histogram_axes.grid(alpha=0.3)
    return pipeline_report(PIPELINE_TRIALS)[1:6]


def draw_sensor_fault_timeout(figure: Figure) -> list[str]:
    temperature_axes, duty_axes = figure.subplots(2, 1, sharex=True)
    fine = np.linspace(0, FAULT_SPAN_SECONDS, 600)
    temperature_axes.plot(fine, [temperature_celsius(float(moment)) for moment in fine], color="tab:red", label="real temperature")
    held = [temperature_celsius(min(float(moment), FAULT_SECONDS - READ_PERIOD_SECONDS)) for moment in fine]
    temperature_axes.plot(fine, held, color="tab:blue", linestyle="--", label="what the code still believes (last value)")
    temperature_axes.set_ylabel("deg C (assumed)")
    temperature_axes.legend(fontsize=8)
    for timeout, color, label in ((None, "tab:blue", "keep the last value"),
                                  (DEFAULT_TIMEOUT_SECONDS, "tab:green", f"no new value for {DEFAULT_TIMEOUT_SECONDS / MILLI:g} ms → safe output")):
        run = fault_run(timeout)
        duty_axes.step(run.read_times, run.duties * 100, where="post", color=color, label=label)
    needed = [duty_for_temperature(temperature_celsius(float(moment))) * 100 for moment in fine]
    duty_axes.plot(fine, needed, color="tab:red", linestyle=":", label="duty the real temperature needs")
    duty_axes.set_ylabel("Fan duty (%)")
    duty_axes.set_xlabel("Time (s)")
    duty_axes.legend(fontsize=8, loc="upper left")
    for axes in (temperature_axes, duty_axes):
        axes.axvspan(FAULT_SECONDS, FAULT_SPAN_SECONDS, color="gray", alpha=0.12)
        axes.grid(alpha=0.3)
    return fault_report(DEFAULT_TIMEOUT_SECONDS)[1:3]


FIGURES: dict[str, FigureEntry] = {
    "jitter-and-drift-examples": FigureEntry("09, 10", "지연이 매번 다른 것과 지연이 쌓이는 것은 어떻게 다른가?",
                                             draw_jitter_and_drift_examples, (13, 4.6), "lecture example numbers"),
    "offset-drift-jitter": FigureEntry("25", "평균 오차 0.375ms는 무엇을 숨기는가?", draw_offset_drift_jitter, (13, 4.8),
                                       "lecture section 25 data + synthetic cases"),
    "logic-analyzer": FigureEntry("23", "1000Hz로 설정한 파형을 재면 얼마인가?", draw_logic_analyzer, (12, 6),
                                  "virtual logic analyzer, simulated waveform"),
    "sensor-staleness": FigureEntry("08", "10ms마다 읽으면 10ms마다 새 값인가?", draw_sensor_staleness, (12, 5),
                                    "assumed sensor update periods"),
    "sensor-to-pwm-latency": FigureEntry("26", "온도가 바뀌고 출력이 바뀔 때까지 얼마나 걸리는가?", draw_sensor_to_pwm_latency, (12, 6),
                                         "assumed pipeline model"),
    "sensor-fault-timeout": FigureEntry("26", "센서 값이 끊기면 출력은 어떻게 되는가?", draw_sensor_fault_timeout, (12, 6),
                                        "assumed temperature, duty rule and safe output"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    offset = values["offset-ms"]
    extra = values["drift-us"] / 1000
    sigma = values["jitter-ms"]
    random = np.random.default_rng(int(values["seed"]))
    events = np.arange(EXPLORE_EVENTS)
    targets = events * 10.0
    errors = offset + extra * events + (random.normal(0, sigma, EXPLORE_EVENTS) if sigma > 0 else 0.0)
    observed = targets + errors
    largest, mean = error_summary(targets.tolist(), observed.tolist())
    parts = decompose(targets.tolist(), observed.tolist())
    error_axes, interval_axes = plot_axes
    error_axes.plot(events, errors, "o", color="tab:purple", markersize=3)
    error_axes.plot(events, parts.offset + parts.extra_per_period * events, color="tab:red")
    error_axes.axhline(0, color="black", linewidth=0.6)
    error_axes.set_ylabel("actual − target (ms)")
    error_axes.set_title("Timing error per event (red: fitted offset + drift)", fontsize=9, loc="left")
    interval_axes.plot(events[1:], parts.intervals, ".-", color="tab:blue", markersize=3)
    interval_axes.axhline(10.0, color="black", linewidth=0.6)
    interval_axes.set_xlabel("Event number (target every 10 ms)")
    interval_axes.set_ylabel("Interval (ms)")
    for axes in plot_axes:
        axes.grid(alpha=0.3)
    drift_microseconds = round(parts.extra_per_period * 1000) or 0      # -0 대신 0으로 보이게 정수로 반올림
    return ["Section 25 style:", f"  max |error|  {largest:.3f} ms", f"  mean |error| {mean:.3f} ms", "",
            "Split:", f"  offset  {parts.offset + 0.0:+.3f} ms", f"  drift   {drift_microseconds:+d} us/event",
            f"  jitter  {parts.residuals.std():.3f} ms (sd)", "", f"Interval spread {parts.interval_spread():.3f} ms",
            "After 1000 events the", f"drift alone is {drift_microseconds:d} ms"]


EXPLORE_TITLE = "Timing error explorer: offset, drift and jitter hide behind one 'mean error' (synthetic events)"


# --- animate ---
def build_analyzer_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    actual_period = values["actual-period-us"] * MICRO
    sample_hertz = values["sample-kilohertz"] * 1e3
    capture = capture_pwm(actual_period, DEFAULT_DUTY, sample_hertz, ANIMATION_PERIODS)
    span = ANIMATION_PERIODS * actual_period
    grid = figure.add_gridspec(2, 1, height_ratios=[1, 1.4], bottom=0.17, top=0.9, hspace=0.45)
    configured_axes = figure.add_subplot(grid[0])
    capture_axes = figure.add_subplot(grid[1], sharex=configured_axes)
    fine = np.linspace(0, span, 6000)
    configured = (np.mod(fine + ANALYZER_PHASE_SECONDS, 1 / CONFIGURED_HERTZ) < DEFAULT_DUTY / CONFIGURED_HERTZ).astype(int)
    configured_axes.step(fine / MILLI, configured, where="post", color="gray")
    configured_axes.set_title("What the code asked for: 1000 Hz, 25 % (GPIO18, hardware PWM pin on a Raspberry Pi 4)",
                              fontsize=9, loc="left")
    actual = (np.mod(fine + ANALYZER_PHASE_SECONDS, actual_period) < DEFAULT_DUTY * actual_period).astype(int)
    capture_axes.step(fine / MILLI, actual, where="post", color="tab:purple", alpha=0.12)
    samples_line = capture_axes.plot([], [], ".", color="tab:blue", markersize=3)[0]
    cursor = capture_axes.axvline(0, color="black", linewidth=1)
    capture_axes.set_title(f"What the virtual analyzer records at {frequency_text(sample_hertz)}", fontsize=9, loc="left")
    capture_axes.set_xlabel("Time (ms) — slowed down about 500x")
    for axes in (configured_axes, capture_axes):
        axes.set_ylim(-0.2, 1.3)
        axes.set_yticks([0, 1])
        axes.grid(alpha=0.3)

    def update(frame: int) -> list[str]:
        now = span * frame / (ANIMATION_FRAMES - 1)
        shown = capture.sample_times <= now
        samples_line.set_data(capture.sample_times[shown] / MILLI, capture.levels[shown])
        cursor.set_xdata([now / MILLI] * 2)
        measurement = measure_capture(Capture(capture.sample_times[shown], capture.levels[shown]))
        if measurement is None:
            result = "measured: waiting for two rising edges"
        else:
            result = (f"measured over {len(measurement.periods)} period(s): {measurement.mean_period() / MICRO:7.1f} us → "
                      f"{measurement.frequency():6.1f} Hz, duty {measurement.mean_duty() * 100:5.1f} %")
        return [f"t = {now / MILLI:5.2f} ms   configured 1000.0 Hz   {result}",
                f"Actual period {actual_period / MICRO:g} us (lecture section 23 example: 1020 us). Simulated pin; no GPIO or instrument used."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "Virtual logic analyzer: the setting says 1000 Hz, the pin says otherwise (simulation)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="시각 오차·가상 로직 애널라이저·센서에서 PWM까지 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("errors", help="본문 09·10·25절 계산과 성분 나누기")
    analyzer = commands.add_parser("analyzer", help="본문 23절 1.02ms 파형을 가상 로직 애널라이저로 잰다")
    analyzer.add_argument("--actual-period-us", type=float, default=SECTION_23_PERIOD_SECONDS / MICRO)
    analyzer.add_argument("--duty-percent", type=float, default=DEFAULT_DUTY * 100)
    analyzer.add_argument("--sample-hertz", type=float, nargs="+", default=list(ANALYZER_SAMPLE_HERTZ))
    staleness = commands.add_parser("staleness", help="읽는 간격 vs 센서 갱신 간격")
    staleness.add_argument("--sensor-period-ms", type=float, nargs="+", default=[period / MILLI for period in ASSUMED_SENSOR_PERIODS])
    pipeline = commands.add_parser("pipeline", help="온도 변화 → PWM 출력 지연")
    pipeline.add_argument("--trials", type=int, default=PIPELINE_TRIALS)
    fault = commands.add_parser("fault", help="센서 값이 끊겼을 때")
    fault.add_argument("--timeout-ms", type=float, default=DEFAULT_TIMEOUT_SECONDS / MILLI, help="0이면 시간 제한 없음")
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "가상 로직 애널라이저로 파형을 재는 모습 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "errors":
            print("\n".join(errors_report()))
        elif options.command_name == "analyzer":
            print("\n".join(analyzer_report(options.actual_period_us * MICRO, options.duty_percent / 100, options.sample_hertz)))
        elif options.command_name == "staleness":
            print("\n".join(staleness_report([period * MILLI for period in options.sensor_period_ms])))
        elif options.command_name == "pipeline":
            print("\n".join(pipeline_report(options.trials)))
        elif options.command_name == "fault":
            if options.timeout_ms < 0:
                raise ValueError(f"--timeout-ms는 0 이상: {options.timeout_ms}")
            print("\n".join(fault_report(options.timeout_ms * MILLI if options.timeout_ms > 0 else None)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_analyzer_scene))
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
