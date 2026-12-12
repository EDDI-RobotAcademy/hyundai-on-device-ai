"""이상적인 1차 RC 회로의 식 모음 (본문 05~13, 16, 20절). 이번 차시 Lab 1~4의 도구가 함께 쓴다.

가정: 이상적인 저항·커패시터·전원, 출력에 부하 없음(별도 표시한 함수 제외), 배선의 기생 성분 무시.
배열(NumPy)과 실수를 모두 받는다. 계산만 하며 장치에 접근하지 않는다.
연습 문제(*_exercises.py)는 학습자가 같은 식을 직접 작성하는 곳이다. 이 파일은 도구가 그림을 그리는 데 쓴다.
"""

from __future__ import annotations

import math

import numpy as np

LECTURE_RESISTANCE_OHMS = 3300.0       # 본문 06절
LECTURE_CAPACITANCE_FARADS = 10e-6     # 본문 06절
LECTURE_SUPPLY_VOLTS = 3.3
MICRO_PER_BASE = 1e6
MILLI_PER_BASE = 1e3


def require_positive(**values: float) -> None:
    for name, value in values.items():
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name}은(는) 0보다 큰 유한한 숫자여야 한다: {value}")


def time_constant_seconds(resistance_ohms: float, capacitance_farads: float) -> float:
    require_positive(resistance_ohms=resistance_ohms, capacitance_farads=capacitance_farads)
    return resistance_ohms * capacitance_farads


def cutoff_hertz(resistance_ohms: float, capacitance_farads: float) -> float:
    return 1 / (2 * math.pi * time_constant_seconds(resistance_ohms, capacitance_farads))


def step_toward(final_volts: float, initial_volts: float, time_constant: float,
                elapsed_seconds: np.ndarray | float) -> np.ndarray | float:
    """커패시터 전압이 initial에서 final로 지수적으로 다가간다. 충전(0 → 3.3V)과 방전(3.3V → 0) 모두."""
    return final_volts + (initial_volts - final_volts) * np.exp(-np.asarray(elapsed_seconds, dtype=float) / time_constant)


def highpass_step(step_volts: float, time_constant: float, elapsed_seconds: np.ndarray | float) -> np.ndarray | float:
    """입력이 step_volts만큼 갑자기 바뀐 뒤 고역통과 출력(저항 양단): 순간 같은 만큼 뛰고 0으로 돌아간다."""
    return step_volts * np.exp(-np.asarray(elapsed_seconds, dtype=float) / time_constant)


def lowpass_ratio(frequency_hertz: np.ndarray | float, cutoff: float) -> np.ndarray | float:
    return 1 / np.sqrt(1 + (np.asarray(frequency_hertz, dtype=float) / cutoff) ** 2)


def highpass_ratio(frequency_hertz: np.ndarray | float, cutoff: float) -> np.ndarray | float:
    ratio = np.asarray(frequency_hertz, dtype=float) / cutoff
    return ratio / np.sqrt(1 + ratio ** 2)


def lowpass_lag_seconds(frequency_hertz: float, cutoff: float) -> float:
    """정현파 출력이 입력보다 늦는 시간 = 위상 지연 ÷ 각주파수."""
    return math.atan(frequency_hertz / cutoff) / (2 * math.pi * frequency_hertz)


def simulate_lowpass(samples: np.ndarray, sample_period_seconds: float, time_constant: float) -> np.ndarray:
    """본문 20절의 계산: filtered[i] = α × filtered[i-1] + (1 - α) × raw[i], α = e^(-Δt/τ). 첫 값은 입력 그대로."""
    require_positive(sample_period_seconds=sample_period_seconds, time_constant=time_constant)
    alpha = math.exp(-sample_period_seconds / time_constant)
    filtered = np.empty(len(samples))
    if len(samples) == 0:
        return filtered
    filtered[0] = samples[0]
    for index in range(1, len(samples)):
        filtered[index] = alpha * filtered[index - 1] + (1 - alpha) * samples[index]
    return filtered


def moving_average(samples: np.ndarray, window: int) -> np.ndarray:
    """최근 window개의 평균 (앞부분은 있는 만큼만)."""
    if window < 1:
        raise ValueError("window는 1 이상")
    cumulative = np.concatenate(([0.0], np.cumsum(samples, dtype=float)))
    indexes = np.arange(1, len(samples) + 1)
    starts = np.maximum(indexes - window, 0)
    return (cumulative[indexes] - cumulative[starts]) / (indexes - starts)


def pwm_wave(elapsed_seconds: np.ndarray, pwm_hertz: float, duty_ratio: float, high_volts: float) -> np.ndarray:
    return np.where((elapsed_seconds * pwm_hertz) % 1.0 < duty_ratio, high_volts, 0.0)


def pwm_ripple_volts(high_volts: float, duty_ratio: float, pwm_hertz: float, time_constant: float) -> float:
    """정상 상태에서 RC 출력의 리플(최고 - 최저). 한 주기의 충전·방전 지수식을 이어 붙여 구한다."""
    period = 1 / pwm_hertz
    on_decay = math.exp(-duty_ratio * period / time_constant)
    off_decay = math.exp(-(1 - duty_ratio) * period / time_constant)
    return high_volts * (1 - on_decay) * (1 - off_decay) / (1 - on_decay * off_decay)
