"""센서 분압 회로의 이름과 설명용 센서 모델 (본문 19절). 연습 문제, 점검기, 도구가 함께 쓴다.

회로: Vin ─ (위쪽) ─ Vout ─ (아래쪽) ─ GND. 센서와 고정 저항 중 하나가 위, 하나가 아래에 있다.

센서 모델의 숫자는 설명을 위한 **가정값**이다. 특정 부품의 사양이 아니다.
- NTC 서미스터: 25°C에서 10kΩ, B = 3950K인 B 상수 모델 (흔히 쓰는 표기 방식)
- 광센서(LDR): 10 lux에서 10kΩ, 밝기에 대해 거듭제곱(-0.7)으로 줄어드는 단순 모델
실제 부품은 사양서의 표나 식을 쓰고, 측정으로 보정한다.
"""

from __future__ import annotations

import math
from enum import Enum

import numpy as np


class SensorPosition(Enum):
    TOP = "top"         # 센서가 Vin과 Vout 사이
    BOTTOM = "bottom"   # 센서가 Vout과 GND 사이


KELVIN_OFFSET = 273.15
THERMISTOR_REFERENCE_OHMS = 10000.0
THERMISTOR_REFERENCE_CELSIUS = 25.0
THERMISTOR_BETA_KELVIN = 3950.0
LIGHT_SENSOR_REFERENCE_OHMS = 10000.0
LIGHT_SENSOR_REFERENCE_LUX = 10.0
LIGHT_SENSOR_EXPONENT = -0.7


def thermistor_ohms(celsius: np.ndarray | float) -> np.ndarray | float:
    """B 상수 모델: 온도가 오르면 저항이 내려간다 (NTC)."""
    kelvin = np.asarray(celsius, dtype=float) + KELVIN_OFFSET
    reference_kelvin = THERMISTOR_REFERENCE_CELSIUS + KELVIN_OFFSET
    return THERMISTOR_REFERENCE_OHMS * np.exp(THERMISTOR_BETA_KELVIN * (1 / kelvin - 1 / reference_kelvin))


def thermistor_celsius(resistance_ohms: float) -> float:
    """thermistor_ohms의 역함수 (저항 → 온도)."""
    if not math.isfinite(resistance_ohms) or resistance_ohms <= 0:
        raise ValueError(f"저항은 0보다 큰 유한한 숫자여야 한다: {resistance_ohms}")
    reference_kelvin = THERMISTOR_REFERENCE_CELSIUS + KELVIN_OFFSET
    inverse_kelvin = 1 / reference_kelvin + math.log(resistance_ohms / THERMISTOR_REFERENCE_OHMS) / THERMISTOR_BETA_KELVIN
    return 1 / inverse_kelvin - KELVIN_OFFSET


def light_sensor_ohms(lux: np.ndarray | float) -> np.ndarray | float:
    """밝을수록 저항이 내려간다."""
    return LIGHT_SENSOR_REFERENCE_OHMS * (np.asarray(lux, dtype=float) / LIGHT_SENSOR_REFERENCE_LUX) ** LIGHT_SENSOR_EXPONENT


def sensor_output_volts(input_volts: float, sensor_ohms: np.ndarray | float, fixed_ohms: float,
                        position: SensorPosition) -> np.ndarray | float:
    """센서 위치에 따른 분압 출력 (부하 없음)."""
    bottom = sensor_ohms if position is SensorPosition.BOTTOM else fixed_ohms
    top = fixed_ohms if position is SensorPosition.BOTTOM else sensor_ohms
    return input_volts * bottom / (top + bottom)
