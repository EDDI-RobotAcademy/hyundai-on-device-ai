"""Lab 1 연습 문제: 주기, 듀티비, ON·OFF 시간, 평균 전압 (본문 03, 04, 07, 13절).

확인: python3 check_duty_exercises.py
규칙
- 시간은 초(s), 주파수는 Hz, 전압은 V, 듀티비는 퍼센트(0~100)다. nan·inf는 ValueError (math.isfinite).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def period_seconds(frequency_hertz: float) -> float:
    """한 주기의 시간 T = 1 / f (본문 03절).

    예: 1000 → 0.001, 250 → 0.004
    frequency_hertz는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def duty_percent(on_seconds: float, period_seconds: float) -> float:
    """듀티비(%) = T_ON / T × 100 (본문 04절).

    예: (0.00025, 0.001) → 25.0, (0.0012, 0.002) → 60.0
    period_seconds는 0보다 크고, on_seconds는 0 이상 period_seconds 이하여야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def on_off_seconds(frequency_hertz: float, duty_percent: float) -> tuple[float, float]:
    """주파수와 듀티비(%)로 (ON 시간, OFF 시간)을 튜플로 돌려준다. 주기를 먼저 구한다 (본문 13절).

    예: (2000, 80) → (0.0004, 0.0001)
    frequency_hertz는 0보다 크고, duty_percent는 0~100이어야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def average_volts(duty_percent: float, high_volts: float, low_volts: float) -> float:
    """이상적 평균 V_avg = D × V_HIGH + (1 - D) × V_LOW, D는 0~1 비율 (본문 07절).

    예: (50, 3.3, 0.0) → 1.65, (50, 5.0, 1.0) → 3.0
    duty_percent는 0~100, high_volts는 low_volts보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError
