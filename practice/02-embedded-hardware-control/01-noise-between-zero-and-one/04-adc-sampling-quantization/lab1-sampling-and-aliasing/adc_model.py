"""이상적인 ADC의 식 모음 (본문 04, 06, 07, 09~14절). 이번 차시 Lab 1~4의 도구가 함께 쓴다.

가정: 입력 범위 0 ~ 기준 전압, 균등한 코드 구간, 잡음·오프셋·이득·비선형 오차 없음 (Lab 3에서 따로 더한다).
코드 = 내림(전압 ÷ LSB), 0 ~ (2^비트 - 1)로 제한 (본문 12절). 실제 칩의 변환식은 데이터시트와 보정 방식에 따른다.
배열(NumPy)과 실수를 모두 받는다. 계산만 하며 장치에 접근하지 않는다.
연습 문제(*_exercises.py)는 학습자가 같은 식을 직접 작성하는 곳이다. 이 파일은 도구가 그림을 그리는 데 쓴다.
"""

from __future__ import annotations

import math

import numpy as np

LECTURE_REFERENCE_VOLTS = 3.3     # 본문 11, 12절의 0~3.3V 모델
LECTURE_BITS = 12
MAXIMUM_BITS = 24                 # 이 실습에서 받는 비트 수의 상한 (그림·표가 읽히는 범위)
MILLI_PER_BASE = 1e3


def require_positive(**values: float) -> None:
    for name, value in values.items():
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name}은(는) 0보다 큰 유한한 숫자여야 한다: {value}")


def require_bits(bits: int) -> None:
    if type(bits) is not int or not 1 <= bits <= MAXIMUM_BITS:
        raise ValueError(f"비트 수는 1~{MAXIMUM_BITS}의 정수여야 한다: {bits!r}")


def code_count(bits: int) -> int:
    """서로 다른 코드의 개수 2^비트. 가장 큰 코드는 이보다 1 작다 (본문 10절)."""
    require_bits(bits)
    return 2 ** bits


def lsb_volts(reference_volts: float, bits: int) -> float:
    """한 코드 구간의 이상적 전압 폭 (본문 11절)."""
    require_positive(reference_volts=reference_volts)
    return reference_volts / code_count(bits)


def ideal_code(volts: np.ndarray | float, reference_volts: float, bits: int) -> np.ndarray | int:
    """이상적 코드. 범위 밖 입력은 0 또는 최대 코드에 붙는다 (포화, 본문 15절)."""
    levels = code_count(bits)
    require_positive(reference_volts=reference_volts)
    codes = np.clip(np.floor(np.asarray(volts, dtype=float) / reference_volts * levels), 0, levels - 1).astype(int)
    return int(codes) if codes.ndim == 0 else codes


def midpoint_volts(code: np.ndarray | int, reference_volts: float, bits: int) -> np.ndarray | float:
    """코드 구간의 가운데 전압. 이 값으로 되돌리면 양자화 오차가 ±0.5 LSB 안에 든다 (본문 13절)."""
    return (np.asarray(code, dtype=float) + 0.5) * lsb_volts(reference_volts, bits)


def successive_approximation(volts: float, reference_volts: float, bits: int) -> list[tuple[int, bool]]:
    """SAR 방식: 가장 큰 비트부터 '이 비트를 1로 두면 입력보다 큰가'를 묻는다 (본문 14절).

    (시험한 코드, 그 비트를 남겼는가) 목록. 마지막에 남은 코드가 ideal_code와 같다.
    """
    levels = code_count(bits)
    require_positive(reference_volts=reference_volts)
    position = volts / reference_volts * levels           # 입력이 코드 몇 칸 높이인가
    code = 0
    trials = []
    for bit in reversed(range(bits)):
        trial = code | (1 << bit)
        kept = position >= trial
        if kept:
            code = trial
        trials.append((trial, kept))
    return trials


def apparent_frequency(signal_hertz: np.ndarray | float, sample_rate_hertz: float) -> np.ndarray | float:
    """샘플 점에서 보이는 주파수 (0 ~ 샘플링 주파수의 절반). 본문 06절의 접힘."""
    require_positive(sample_rate_hertz=sample_rate_hertz)
    signal = np.asarray(signal_hertz, dtype=float)
    folded = np.abs(signal - sample_rate_hertz * np.round(signal / sample_rate_hertz))
    return float(folded) if folded.ndim == 0 else folded
