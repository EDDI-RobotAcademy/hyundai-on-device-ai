"""Lab 3 연습 문제: 센서 분압 → ADC 숫자 → 다시 센서 저항으로 (본문 19절).

확인: python3 check_sensor_exercises.py
ADC는 특정 칩이 아닌 이상적인 N비트 변환기로 가정한다: 0V ~ reference_volts를 2^N 칸으로 나눈다.
규칙
- 숫자는 기본 단위(V, Ω)다. nan·inf는 ValueError (math.isfinite).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""

from sensor_model import SensorPosition


def adc_code(voltage_volts: float, reference_volts: float, resolution_bits: int) -> int:
    """전압을 ADC 숫자로: floor(voltage ÷ reference × 2^bits).

    - 0V 아래는 0, reference 이상은 가장 큰 숫자 2^bits - 1로 자른다 (변환기는 범위 밖을 표현하지 못한다)
    - reference_volts는 0보다 커야 한다. resolution_bits는 1 ~ 24의 int (bool은 안 된다). 아니면 ValueError
    예: (1.65, 3.3, 10) → 512, (3.3, 3.3, 10) → 1023, (-0.1, 3.3, 10) → 0
    """
    raise NotImplementedError


def code_to_volts(code: int, reference_volts: float, resolution_bits: int) -> float:
    """ADC 숫자를 그 칸의 아래쪽 전압으로: code × reference ÷ 2^bits.

    - code는 0 ~ 2^bits - 1의 int (bool은 안 된다). 아니면 ValueError
    - reference_volts, resolution_bits 규칙은 adc_code와 같다
    예: (512, 3.3, 10) → 1.65, (1, 3.3, 10) → 0.00322265625
    """
    raise NotImplementedError


def sensor_resistance_ohms(output_volts: float, input_volts: float, fixed_ohms: float,
                           position: SensorPosition) -> float:
    """측정한 Vout으로 센서 저항을 거꾸로 구한다 (프로그램이 숫자를 해석하는 단계).

    - 센서가 BOTTOM: R_sensor = R_fixed × Vout / (Vin - Vout)
    - 센서가 TOP:    R_sensor = R_fixed × (Vin - Vout) / Vout
    - Vout은 0보다 크고 Vin보다 작아야 한다. 0V나 Vin이면 센서가 끊겼는지 붙었는지 구분할 수 없으므로 ValueError
    - fixed_ohms는 0보다 커야 한다. position은 SensorPosition이어야 한다. 아니면 ValueError
    예: (1.65, 3.3, 10000, BOTTOM) → 10000.0, (1.1, 3.3, 10000, TOP) → 20000.0
    """
    raise NotImplementedError
