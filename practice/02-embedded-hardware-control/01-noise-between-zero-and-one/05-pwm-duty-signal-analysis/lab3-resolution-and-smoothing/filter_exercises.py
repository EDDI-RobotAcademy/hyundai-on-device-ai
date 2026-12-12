"""Lab 3 연습 문제: 카운터 값과 듀티비, 주파수–해상도 맞바꿈, RC 응답 시간 (본문 14, 17, 22절).

확인: python3 check_filter_exercises.py
규칙
- 시간은 초(s), 주파수는 Hz, 비율은 퍼센트(0~100)다. nan·inf는 ValueError (math.isfinite).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def duty_from_count(count: int, bits: int) -> float:
    """카운터 값을 듀티비(%)로: count / 2^bits × 100 (본문 22절: 8비트에서 64 → 25%).

    이 실습의 약속: count = 2^bits 이면 100%다. (실제 API가 100%를 어떤 값으로 쓰는지는 공식 문서로 확인한다.)
    예: (64, 8) → 25.0, (255, 8) → 99.609375, (256, 8) → 100.0
    bits는 1~24의 int, count는 0~2^bits의 int여야 한다 (bool·실수는 안 된다). 아니면 ValueError.
    """
    raise NotImplementedError


def largest_resolution_bits(timer_hertz: float, pwm_hertz: float) -> int:
    """한 PWM 주기 동안 타이머가 세는 횟수(timer_hertz / pwm_hertz) 안에 들어가는 가장 큰 2^B의 B를 int로 (본문 14절).

    예: (80_000_000, 1000) → 16 (80000번 셈, 2^16 = 65536 ≤ 80000 < 2^17)
        (1_024_000, 1000) → 10 (딱 1024번)
    두 값은 0보다 커야 하고, 1비트(2단계)도 만들 수 없으면 ValueError.
    """
    raise NotImplementedError


def settling_seconds(time_constant_seconds: float, remaining_percent: float) -> float:
    """RC 출력이 새 목표로 다가갈 때, 남은 차이가 처음의 remaining_percent%가 되기까지의 시간 (본문 17절).

    남은 비율 = e^(-t/τ) 이므로 t = τ × ln(100 / remaining_percent)
    예: (0.005, 1.0) → 0.02302... (약 4.6τ), (0.005, 36.79...) → 0.005 (1τ)
    time_constant_seconds는 0보다 크고, remaining_percent는 0보다 크고 100보다 작아야 한다. 아니면 ValueError.
    """
    raise NotImplementedError
