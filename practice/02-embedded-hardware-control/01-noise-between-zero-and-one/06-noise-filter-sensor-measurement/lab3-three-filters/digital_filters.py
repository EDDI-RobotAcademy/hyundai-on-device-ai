"""인과적(causal) 디지털 필터 세 가지와 평가 지표 (본문 09~13, 16, 20절). Lab 3·4가 함께 쓴다.

- 모두 과거와 현재 샘플만 쓴다. 실시간으로 하나씩 들어오는 순서대로 계산할 수 있다.
- 앞부분처럼 샘플이 window개보다 적으면 있는 만큼으로 계산한다 (본문 20절의 max(0, i - window + 1)).
- EMA의 첫 출력은 첫 측정값이다 (본문 20절의 values.copy()).
- 입력 배열은 바꾸지 않는다. 출력은 새 float64 배열이다.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Sequence

import numpy as np

from sensor_model import (LECTURE_STEP_SECONDS, REACTION_LEVEL_CELSIUS, finite_array, require_finite,
                          stable_mask)


def require_window(window: int) -> None:
    if isinstance(window, bool) or not isinstance(window, (int, np.integer)) or window < 1:
        raise ValueError(f"window는 1 이상의 정수: {window!r}")


def require_alpha(alpha: float) -> None:
    require_finite(alpha=alpha)
    if not 0 < alpha <= 1:
        raise ValueError(f"α는 0보다 크고 1 이하: {alpha}")


def moving_average(values: Sequence[float] | np.ndarray, window: int) -> np.ndarray:
    """y[n] = 최근 window개의 평균. 누적합으로 계산한다 (본문 09절)."""
    require_window(window)
    array = finite_array(values)
    totals = np.concatenate(([0.0], np.cumsum(array)))
    ends = np.arange(1, len(array) + 1)
    starts = np.maximum(0, ends - window)
    return (totals[ends] - totals[starts]) / (ends - starts)


def moving_median(values: Sequence[float] | np.ndarray, window: int) -> np.ndarray:
    """y[n] = 최근 window개의 중앙값. 개수가 짝수면 가운데 두 값의 평균 (np.median과 같다, 본문 10절)."""
    require_window(window)
    array = finite_array(values)
    return np.array([np.median(array[max(0, index - window + 1):index + 1]) for index in range(len(array))])


def exponential_moving_average(values: Sequence[float] | np.ndarray, alpha: float) -> np.ndarray:
    """y[n] = α x[n] + (1 - α) y[n-1], y[0] = x[0] (본문 11절)."""
    require_alpha(alpha)
    array = finite_array(values)
    result = array.copy()
    for index in range(1, len(array)):
        result[index] = alpha * array[index] + (1 - alpha) * result[index - 1]
    return result


def window_span_seconds(count: int, sample_hertz: float) -> float:
    """최근 count개가 걸친 시간 = 첫 샘플과 마지막 샘플의 시간 차이 (count - 1) / fs (본문 09절)."""
    require_window(count)
    require_finite(sample_hertz=sample_hertz)
    if sample_hertz <= 0:
        raise ValueError(f"sample_hertz는 0보다 커야 한다: {sample_hertz}")
    return (count - 1) / sample_hertz


def stable_spread(elapsed: np.ndarray, values: np.ndarray) -> float:
    """안정 구간(1~4초)의 표본 표준편차 (본문 16절)."""
    return float(np.std(values[stable_mask(elapsed)], ddof=1))


def reaction_seconds(elapsed: np.ndarray, values: np.ndarray, event_seconds: float = LECTURE_STEP_SECONDS,
                     level: float = REACTION_LEVEL_CELSIUS) -> float | None:
    """event 이후 처음 level 이상이 된 시각 - event. 끝까지 닿지 않으면 None (0초와 구별한다)."""
    reached = np.flatnonzero((elapsed >= event_seconds) & (values >= level))
    return None if len(reached) == 0 else float(elapsed[reached[0]] - event_seconds)


def largest_deviation(values: np.ndarray, truth: np.ndarray, around_index: int, half_width: int) -> float:
    """튐 근처(앞뒤 half_width 샘플)에서 기준 신호와의 최대 차이."""
    section = slice(max(0, around_index - half_width), around_index + half_width + 1)
    return float(np.max(np.abs(values[section] - truth[section])))


class FilterKind(Enum):
    RAW = "raw"
    MOVING_AVERAGE = "moving average"
    MEDIAN = "median"
    EMA = "ema"


@dataclass(frozen=True)
class FilterChoice:
    label: str          # 화면 출력용 (본문 20절의 이름)
    kind: FilterKind
    setting: float      # window 개수 또는 α

    def apply(self, values: np.ndarray) -> np.ndarray:
        if self.kind is FilterKind.RAW:
            return finite_array(values)
        if self.kind is FilterKind.MOVING_AVERAGE:
            return moving_average(values, int(self.setting))
        if self.kind is FilterKind.MEDIAN:
            return moving_median(values, int(self.setting))
        if self.kind is FilterKind.EMA:
            return exponential_moving_average(values, self.setting)
        raise ValueError(f"모르는 필터: {self.kind}")

    @property
    def stored_samples(self) -> int:
        """계산에 보관해야 하는 값의 수 (EMA는 이전 출력 하나, 본문 11절)."""
        return 1 if self.kind in (FilterKind.RAW, FilterKind.EMA) else int(self.setting)


def lecture_choices(window: int = 7, median_window: int = 5, alpha: float = 0.2) -> tuple[FilterChoice, ...]:
    return (FilterChoice("원본", FilterKind.RAW, 0), FilterChoice(f"이동평균 {window}개", FilterKind.MOVING_AVERAGE, window),
            FilterChoice(f"중앙값 {median_window}개", FilterKind.MEDIAN, median_window),
            FilterChoice(f"EMA {alpha:g}", FilterKind.EMA, alpha))
