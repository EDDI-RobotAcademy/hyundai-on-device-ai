"""합성 '파형 캡처'와 그 캡처에서 주파수·듀티비를 읽어 내는 계산 (본문 11, 12, 18, 21, 25절).

- synthetic_capture는 오실로스코프가 찍은 것처럼 보이는 전압 배열을 **계산으로** 만든다. 측정값이 아니다.
  불완전함(유한한 상승 시간, 잡음, 에지 시각의 흔들림=지터)의 크기는 실습에서 고르는 **설명용 가정**이다.
- logic_levels → rising_edge_indices → measure_pwm 은 로직 분석기가 하는 일(문턱으로 0/1 판정 → 에지 찾기 → 시간 재기)을
  단순하게 흉내 낸다. 실제 장비의 알고리즘과 같다고 주장하지 않는다.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
sys.path.insert(0, str(LESSON / "lab1-period-and-duty"))
sys.path.insert(1, str(LESSON.parent / "03-rc-time-constant-filtering" / "lab1-time-constant"))
from pwm_model import LECTURE_HIGH_VOLTS, LECTURE_LOW_VOLTS, require_positive, require_ratio  # noqa: E402
from rc_model import simulate_lowpass  # noqa: E402

RISE_TIME_CONSTANTS = 2.2       # 1차 RC의 10%→90% 상승 시간 = 2.2τ
EDGE_TOLERANCE_SAMPLES = 1e-6


class NotEnoughEdges(ValueError):
    """상승 에지가 둘보다 적어 주기를 잴 수 없다 (0%·100%이거나 캡처가 짧다). '측정값 0'과 구별한다."""


@dataclass(frozen=True)
class Imperfections:
    rise_seconds: float = 0.0     # 10%→90% 상승·하강 시간
    noise_volts: float = 0.0      # 가우스 잡음의 표준편차
    jitter_seconds: float = 0.0   # 각 에지 시각이 흔들리는 정도(표준편차)

    def __post_init__(self) -> None:
        for name, value in (("rise_seconds", self.rise_seconds), ("noise_volts", self.noise_volts),
                            ("jitter_seconds", self.jitter_seconds)):
            if not np.isfinite(value) or value < 0:
                raise ValueError(f"{name}은(는) 0 이상의 유한한 숫자여야 한다: {value}")


@dataclass(frozen=True)
class PwmMeasurement:
    frequency_hertz: float
    duty_ratio: float
    rising_edge_count: int
    periods_seconds: np.ndarray


def edge_times(frequency_hertz: float, duty_ratio: float, seconds: float, jitter_seconds: float,
               generator: np.random.Generator | None) -> tuple[np.ndarray, np.ndarray]:
    """각 주기의 상승·하강 시각. 지터가 있으면 두 에지가 각자 흔들린다 (소프트웨어 PWM을 흉내 낸 가정)."""
    period = 1 / frequency_hertz
    starts = np.arange(int(np.ceil(seconds * frequency_hertz)) + 1) * period
    rises, falls = starts.copy(), starts + duty_ratio * period
    if jitter_seconds > 0:
        if generator is None:
            raise ValueError("지터를 만들려면 난수 생성기(generator)가 필요하다")
        rises = rises + generator.normal(0, jitter_seconds, len(rises))
        falls = falls + generator.normal(0, jitter_seconds, len(falls))
        falls = np.clip(falls, rises, rises + period)      # 하강이 상승보다 앞서지 않게
    return rises, falls


def synthetic_capture(frequency_hertz: float, duty_ratio: float, seconds: float, sample_hertz: float,
                      imperfections: Imperfections = Imperfections(), generator: np.random.Generator | None = None,
                      high_volts: float = LECTURE_HIGH_VOLTS, low_volts: float = LECTURE_LOW_VOLTS) -> tuple[np.ndarray, np.ndarray]:
    """(시각 배열, 전압 배열). 시각은 0부터 1/sample_hertz 간격."""
    require_positive(frequency_hertz=frequency_hertz, seconds=seconds, sample_hertz=sample_hertz)
    require_ratio(duty_ratio=duty_ratio)
    positions = np.arange(int(round(seconds * sample_hertz)))
    elapsed = positions / sample_hertz
    rises, falls = edge_times(frequency_hertz, duty_ratio, seconds, imperfections.jitter_seconds, generator)
    # 샘플 번호로 비교한다. 0.002 × 1e6 같은 계산의 마지막 자리 오차로 에지가 한 샘플 밀리지 않게 작은 여유를 둔다
    tolerance = EDGE_TOLERANCE_SAMPLES
    inside = (np.searchsorted(rises * sample_hertz - tolerance, positions, side="right")
              - np.searchsorted(falls * sample_hertz - tolerance, positions, side="right"))
    volts = np.where(inside > 0, high_volts, low_volts).astype(float)
    if imperfections.rise_seconds > 0:
        volts = simulate_lowpass(volts, 1 / sample_hertz, imperfections.rise_seconds / RISE_TIME_CONSTANTS)
    if imperfections.noise_volts > 0:
        if generator is None:
            raise ValueError("잡음을 만들려면 난수 생성기(generator)가 필요하다")
        volts = volts + generator.normal(0, imperfections.noise_volts, len(volts))
    return elapsed, volts


def logic_levels(volts: np.ndarray, threshold_volts: float) -> np.ndarray:
    """문턱 이상이면 HIGH(True). 문턱 하나로 판정한다."""
    return np.asarray(volts) >= threshold_volts


def hysteresis_levels(volts: np.ndarray, falling_threshold_volts: float, rising_threshold_volts: float) -> np.ndarray:
    """문턱 두 개: LOW에서는 rising 문턱을 넘어야 HIGH, HIGH에서는 falling 문턱 아래로 내려가야 LOW."""
    if not falling_threshold_volts < rising_threshold_volts:
        raise ValueError("falling 문턱이 rising 문턱보다 낮아야 한다")
    levels = np.empty(len(volts), dtype=bool)
    state = bool(volts[0] >= rising_threshold_volts) if len(volts) else False
    for index, value in enumerate(volts):
        if state and value < falling_threshold_volts:
            state = False
        elif not state and value >= rising_threshold_volts:
            state = True
        levels[index] = state
    return levels


def rising_edge_indices(levels: np.ndarray) -> np.ndarray:
    """LOW 다음 HIGH가 된 첫 샘플의 위치."""
    levels = np.asarray(levels, dtype=bool)
    return np.flatnonzero(~levels[:-1] & levels[1:]) + 1


def measure_pwm(levels: np.ndarray, sample_hertz: float) -> PwmMeasurement:
    """첫 상승 에지부터 마지막 상승 에지까지의 완전한 주기들로 주파수와 듀티비를 잰다."""
    require_positive(sample_hertz=sample_hertz)
    levels = np.asarray(levels, dtype=bool)
    edges = rising_edge_indices(levels)
    if len(edges) < 2:
        raise NotEnoughEdges(f"상승 에지가 {len(edges)}개뿐이라 주기를 잴 수 없다 (0%·100%이거나 캡처가 짧다)")
    span = edges[-1] - edges[0]
    periods = np.diff(edges) / sample_hertz
    return PwmMeasurement(frequency_hertz=(len(edges) - 1) * sample_hertz / span,
                          duty_ratio=float(np.mean(levels[edges[0]:edges[-1]])),
                          rising_edge_count=len(edges), periods_seconds=periods)
