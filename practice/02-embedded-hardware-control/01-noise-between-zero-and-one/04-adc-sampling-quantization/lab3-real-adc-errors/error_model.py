"""이상적이지 않은 ADC의 합성 모델과 코드 범위 판정의 이름 (본문 15, 17~19절).

오차 값(오프셋 30mV, 이득 0.97, 휨 20mV, 잡음 2mV)은 그림을 읽기 쉽게 고른 **설명용 가정**이다.
특정 칩(ESP32 등)의 사양이나 측정값이 아니다. 실제 오차는 데이터시트와 보정 결과로 확인한다.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab1-sampling-and-aliasing"))
from adc_model import ideal_code  # noqa: E402


class CodeRange(Enum):
    AT_ZERO = "at_zero"              # 코드 0: 입력이 0V 근처이거나 범위 아래일 수 있다
    IN_RANGE = "in_range"
    AT_FULL_SCALE = "at_full_scale"  # 최대 코드: 입력이 범위 위로 넘쳤을 수 있다 (포화, 본문 15절)


@dataclass(frozen=True)
class AdcErrors:
    """ADC가 실제로 '보는' 전압 = offset + gain × 입력 + 휨 + 잡음."""
    offset_volts: float = 0.0
    gain: float = 1.0
    bow_volts: float = 0.0      # 범위 가운데에서 가장 크고 양 끝에서 0인 휨 (비선형성의 단순한 예)
    noise_volts: float = 0.0    # 정규분포 잡음의 표준편차


EXAMPLE_ERRORS = AdcErrors(offset_volts=0.030, gain=0.97, bow_volts=0.020, noise_volts=0.002)


def seen_volts(volts: np.ndarray, errors: AdcErrors, reference_volts: float,
               generator: np.random.Generator | None = None) -> np.ndarray:
    position = np.asarray(volts, dtype=float) / reference_volts
    seen = errors.offset_volts + errors.gain * np.asarray(volts, dtype=float) + errors.bow_volts * 4 * position * (1 - position)
    if errors.noise_volts > 0:
        if generator is None:
            raise ValueError("잡음이 있으면 난수 생성기(generator)를 넘겨야 한다 (재현 가능한 합성 데이터)")
        seen = seen + generator.normal(0.0, errors.noise_volts, size=seen.shape)
    return seen


def imperfect_codes(volts: np.ndarray, errors: AdcErrors, reference_volts: float, bits: int,
                    generator: np.random.Generator | None = None) -> np.ndarray:
    return np.asarray(ideal_code(seen_volts(volts, errors, reference_volts, generator), reference_volts, bits))
