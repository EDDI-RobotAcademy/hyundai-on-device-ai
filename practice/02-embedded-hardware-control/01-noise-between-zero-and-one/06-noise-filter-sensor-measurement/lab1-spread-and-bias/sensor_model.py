"""이번 차시의 합성 온도 데이터와 기초 통계 (Lab 1~4가 함께 쓴다).

- lecture_temperature(): 본문 16·20절과 같은 설정으로 만든 교육용 합성 데이터다. 실측값이 아니다.
  20Hz(0.05초 간격) 20초, 약 25°C에서 10초에 +2°C, 잡음 표준편차 0.33°C, 순간 튐 두 번 (5.45초 +3.8°C, 15.25초 -3.2°C).
  난수 생성기와 seed(20261201)도 본문과 같다. 같은 NumPy에서는 본문 20절의 숫자가 그대로 나온다.
- summarize(): 평균, 표본 표준편차(N-1로 나눔), 기준값이 있을 때만 편향. 기준이 없으면 편향은 None이다 (0과 구별).
- 장비에 접근하지 않는다. 시간은 초(s), 온도는 °C다.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np

LECTURE_SAMPLE_HERTZ = 20.0
LECTURE_SECONDS = 20.0
LECTURE_SEED = 20261201
LECTURE_BASE_CELSIUS = 25.0
LECTURE_WOBBLE_CELSIUS = 0.1          # 기준 신호의 느린 흔들림 크기
LECTURE_WOBBLE_HERTZ = 0.13
LECTURE_STEP_SECONDS = 10.0           # 이 시각부터 실제 온도가 오른다
LECTURE_STEP_CELSIUS = 2.0
LECTURE_NOISE_CELSIUS = 0.33
LECTURE_SPIKES: tuple[tuple[float, float], ...] = ((5.45, 3.8), (15.25, -3.2))   # (시각 s, 더한 값 °C)
STABLE_START_SECONDS = 1.0            # 안정 구간 1~4초 (본문 16절)
STABLE_END_SECONDS = 4.0
REACTION_LEVEL_CELSIUS = 26.0         # 10초 이후 처음 26.0°C 이상이 되는 시각 (본문 16절)


@dataclass(frozen=True)
class TemperatureRecord:
    """같은 시각축의 기준 신호와 측정값. 배열은 1차원 float64, 길이가 같다."""
    elapsed_seconds: np.ndarray
    truth_celsius: np.ndarray
    raw_celsius: np.ndarray
    spike_indices: tuple[int, ...]


@dataclass(frozen=True)
class SpreadSummary:
    count: int
    mean: float
    sample_standard_deviation: float
    bias: float | None                 # 평균 - 기준값. 기준값이 없으면 None

    @property
    def standard_error(self) -> float:
        """평균 자체가 흔들리는 정도 s / √N. 편향은 이 값으로 줄어들지 않는다."""
        return self.sample_standard_deviation / math.sqrt(self.count)


def require_finite(**values: float) -> None:
    for name, value in values.items():
        if isinstance(value, bool) or not math.isfinite(value):
            raise ValueError(f"{name}는 유한한 수여야 한다: {value}")


def require_non_negative(**values: float) -> None:
    require_finite(**values)
    for name, value in values.items():
        if value < 0:
            raise ValueError(f"{name}는 0 이상이어야 한다: {value}")


def finite_array(values: Sequence[float] | np.ndarray, minimum_count: int = 1) -> np.ndarray:
    """1차원 유한 실수 배열로 바꾼다. 원본은 바꾸지 않는다 (복사본)."""
    array = np.array(values, dtype=float)
    if array.ndim != 1:
        raise ValueError(f"값은 1차원 목록이어야 한다: shape {array.shape}")
    if len(array) < minimum_count:
        raise ValueError(f"값이 {minimum_count}개 이상 필요하다: {len(array)}개")
    if not np.all(np.isfinite(array)):
        raise ValueError("nan 또는 inf가 들어 있다. 빠진 측정은 계산 전에 따로 처리한다")
    return array


def summarize(values: Sequence[float] | np.ndarray, reference: float | None = None) -> SpreadSummary:
    """평균, 표본 표준편차(N-1), 편향(기준값이 있을 때). 표준편차를 구하려면 값이 2개 이상이어야 한다."""
    array = finite_array(values, minimum_count=2)
    mean = float(np.mean(array))
    if reference is not None:
        require_finite(reference=reference)
    return SpreadSummary(len(array), mean, float(np.std(array, ddof=1)),
                         None if reference is None else mean - reference)


def lecture_time_axis() -> np.ndarray:
    return np.arange(0, LECTURE_SECONDS, 1 / LECTURE_SAMPLE_HERTZ)


def lecture_truth(elapsed: np.ndarray) -> np.ndarray:
    truth = LECTURE_BASE_CELSIUS + LECTURE_WOBBLE_CELSIUS * np.sin(2 * np.pi * LECTURE_WOBBLE_HERTZ * elapsed)
    return truth + LECTURE_STEP_CELSIUS * (elapsed >= LECTURE_STEP_SECONDS)


def spike_index(spike_seconds: float) -> int:
    """본문 20절과 같은 방식 int(시각 × 20). 5.45초 → 109번째 샘플(5.45초)."""
    return int(spike_seconds * LECTURE_SAMPLE_HERTZ)


def lecture_temperature(noise_celsius: float = LECTURE_NOISE_CELSIUS, seed: int = LECTURE_SEED,
                        spikes: Sequence[tuple[float, float]] = LECTURE_SPIKES) -> TemperatureRecord:
    """본문 16·20절의 합성 온도. noise_celsius를 바꿔도 같은 seed면 잡음의 모양은 같고 크기만 바뀐다."""
    require_non_negative(noise_celsius=noise_celsius)
    elapsed = lecture_time_axis()
    truth = lecture_truth(elapsed)
    generator = np.random.default_rng(seed)
    raw = truth + generator.normal(0, noise_celsius, len(elapsed))
    indices = []
    for spike_seconds, spike_celsius in spikes:
        index = spike_index(spike_seconds)
        if not 0 <= index < len(raw):
            raise ValueError(f"튐 시각이 데이터 밖이다: {spike_seconds} s")
        raw[index] += spike_celsius
        indices.append(index)
    return TemperatureRecord(elapsed, truth, raw, tuple(indices))


def stable_mask(elapsed: np.ndarray) -> np.ndarray:
    return (elapsed >= STABLE_START_SECONDS) & (elapsed < STABLE_END_SECONDS)
