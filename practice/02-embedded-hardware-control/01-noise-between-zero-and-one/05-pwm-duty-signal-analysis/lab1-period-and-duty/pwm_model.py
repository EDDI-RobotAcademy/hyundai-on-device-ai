"""이상적인 PWM의 식 모음 (본문 03, 04, 07, 13절). 이번 차시 Lab 1~4의 도구가 함께 쓴다.

가정: HIGH·LOW 두 전압만 있고 전환은 순간에 일어나는 완벽한 직각 파형이다 (본문 18절의 '이상화된 그림').
배열(NumPy)과 실수를 모두 받는다. 계산만 하며 GPIO·타이머에 접근하지 않는다.
연습 문제(*_exercises.py)는 학습자가 같은 식을 직접 작성하는 곳이다. 이 파일은 도구가 그림을 그리는 데 쓴다.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parents[2] / "03-rc-time-constant-filtering" / "lab1-time-constant"))
from rc_model import pwm_wave as rc_pwm_wave  # noqa: E402  (3차시 RC 식의 PWM 파형)
from rc_model import require_positive  # noqa: E402

LECTURE_HIGH_VOLTS = 3.3      # 본문 01절: 3.3V 논리
LECTURE_LOW_VOLTS = 0.0
MILLI_PER_BASE = 1e3
MICRO_PER_BASE = 1e6
PERCENT_PER_RATIO = 100.0

__all__ = ["LECTURE_HIGH_VOLTS", "LECTURE_LOW_VOLTS", "MILLI_PER_BASE", "MICRO_PER_BASE", "PERCENT_PER_RATIO",
           "require_positive", "require_ratio", "period_seconds", "on_off_seconds", "average_volts", "pwm_wave"]


def require_ratio(**values: float) -> None:
    """듀티비 같은 비율은 0 이상 1 이하의 유한한 숫자여야 한다."""
    for name, value in values.items():
        if not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"{name}은(는) 0~1 사이여야 한다 (퍼센트가 아니라 비율): {value}")


def period_seconds(frequency_hertz: float) -> float:
    """T = 1 / f (본문 03절)."""
    require_positive(frequency_hertz=frequency_hertz)
    return 1 / frequency_hertz


def on_off_seconds(frequency_hertz: float, duty_ratio: float) -> tuple[float, float]:
    """주파수와 듀티비로 ON·OFF 시간을 구한다. 주기를 먼저 구하는 순서 (본문 13절)."""
    require_ratio(duty_ratio=duty_ratio)
    period = period_seconds(frequency_hertz)
    on = period * duty_ratio
    return on, period - on


def average_volts(duty_ratio: np.ndarray | float, high_volts: float = LECTURE_HIGH_VOLTS,
                  low_volts: float = LECTURE_LOW_VOLTS) -> np.ndarray | float:
    """V_avg = D × V_HIGH + (1 - D) × V_LOW (본문 07절). 시간 평균이지 순간 전압이 아니다."""
    duty = np.asarray(duty_ratio, dtype=float)
    if np.any(~np.isfinite(duty)) or np.any((duty < 0) | (duty > 1)):
        raise ValueError(f"듀티비는 0~1 사이여야 한다: {duty_ratio}")
    result = duty * high_volts + (1 - duty) * low_volts
    return float(result) if np.ndim(result) == 0 else result


def pwm_wave(elapsed_seconds: np.ndarray, frequency_hertz: float, duty_ratio: float,
             high_volts: float = LECTURE_HIGH_VOLTS, low_volts: float = LECTURE_LOW_VOLTS) -> np.ndarray:
    """각 시각의 순간 전압. 한 주기 안의 위치(0~1)가 듀티비보다 작으면 HIGH (본문 20절과 같은 방식)."""
    require_positive(frequency_hertz=frequency_hertz)
    require_ratio(duty_ratio=duty_ratio)
    return low_volts + rc_pwm_wave(np.asarray(elapsed_seconds, dtype=float), frequency_hertz, duty_ratio,
                                   high_volts - low_volts)
