"""Lab 3 연습 문제: 비교값으로 만든 PWM 한 주기, 카운터 클록과 PWM 주파수, 서보 펄스의 듀티비 (본문 13, 14, 17절).

확인: python3 check_pwm_exercises.py
규칙
- 틱 수·비교값은 정수다. bool·실수(8.0)는 ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def pwm_levels(period_ticks: int, compare: int) -> list[int]:
    """카운터가 0, 1, ..., period_ticks-1을 세는 동안 핀 값 목록. 카운터 < compare이면 1(HIGH), 아니면 0 (본문 13절).

    예: (8, 3) → [1, 1, 1, 0, 0, 0, 0, 0]   (HIGH 3틱 = 37.5%)
        (8, 0) → 0이 8개, (8, 8) → 1이 8개
    period_ticks는 1 이상, compare는 0 ~ period_ticks인 정수 (bool 아님). 아니면 ValueError.
    """
    raise NotImplementedError


def pwm_frequency_hertz(counter_hertz: float, period_ticks: int) -> float:
    """PWM 주파수 = 카운터 클록 ÷ 한 주기 카운트 수 (본문 14절).

    예: (1_000_000, 100) → 10000.0, (1_000_000, 256) → 3906.25
    counter_hertz는 0보다 큰 숫자, period_ticks는 1 이상의 정수 (bool 아님). 아니면 ValueError.
    """
    raise NotImplementedError


def servo_duty_percent(pulse_ms: float, period_ms: float) -> float:
    """서보 펄스의 HIGH 시간이 한 주기에서 차지하는 비율(%) (본문 17절).

    예: (1.5, 20) → 7.5, (1.0, 20) → 5.0
    period_ms는 0보다 큰 숫자, pulse_ms는 0 ~ period_ms인 숫자. bool은 숫자가 아니다. 아니면 ValueError.
    """
    raise NotImplementedError
