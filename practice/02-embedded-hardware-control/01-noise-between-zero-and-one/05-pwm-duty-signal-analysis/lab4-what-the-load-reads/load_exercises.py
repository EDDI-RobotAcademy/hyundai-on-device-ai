"""Lab 4 연습 문제: LED 전류, 서보 펄스의 듀티비, 온도 → 듀티비 규칙 (본문 09, 19, 23절).

확인: python3 check_load_exercises.py
규칙
- 전압은 V, 저항은 Ω, 전류는 A, 시간은 초(s)다. nan·inf는 ValueError (math.isfinite).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def led_current_amperes(supply_volts: float, forward_volts: float, resistance_ohms: float) -> float:
    """ON 동안 LED 전류 I = (공급 전압 - 순방향 전압) / 저항 (본문 09절의 예시 계산).

    예: (3.3, 2.0, 330) → 0.003939... (약 3.94 mA)
    resistance_ohms는 0보다 커야 하고, supply_volts가 forward_volts보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def servo_duty_percent(pulse_seconds: float, period_seconds: float) -> float:
    """서보 신호의 듀티비(%) = HIGH 펄스 폭 / 반복 주기 × 100 (본문 19절).

    예: (0.0015, 0.020) → 7.5
    period_seconds는 0보다 크고, pulse_seconds는 0 이상 period_seconds 이하여야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def duty_for_temperature(celsius: float) -> float:
    """본문 23절의 규칙으로 듀티비(0~1 비율)를 고른다.

    26°C 미만 → 0.0, 30°C 미만 → 0.25, 35°C 미만 → 0.50, 그 이상 → 0.80
    예: 24.0 → 0.0, 26.0 → 0.25 (경계는 위 단계)
    온도가 nan·inf이면 ValueError: 센서 오류를 '0%'나 '최대'로 바꿔 숨기지 않는다.
    (실제 장치의 고장 시 동작은 위험 분석으로 정할 일이고, 이 연습에서는 정하지 않는다.)
    """
    raise NotImplementedError
