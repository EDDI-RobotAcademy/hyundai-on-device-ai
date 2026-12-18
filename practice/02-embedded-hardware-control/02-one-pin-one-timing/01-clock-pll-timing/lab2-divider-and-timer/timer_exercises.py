"""Lab 2 연습 문제: 분주, 알람 간격, 원하는 간격의 카운트 수 (본문 06, 09, 20절).

확인: python3 check_timer_exercises.py
규칙
- 주파수는 Hz, 시간은 초(s)다. 분주비(divisor, prescaler)와 카운트(alarm_counts)는 1 이상의 정수(int)다.
- nan·inf, 0 이하, bool, 정수 자리의 실수(80.0)는 ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def divided_hertz(input_hertz: float, divisor: int) -> float:
    """분주기 출력 f_out = f_in / N (본문 06절).

    예: (8e6, 2) → 4e6, (80e6, 80) → 1e6, (1e6, 1000) → 1000.0
    """
    raise NotImplementedError


def alarm_period_seconds(source_hertz: float, prescaler: int, alarm_counts: int) -> float:
    """타이머 입력을 prescaler로 나눈 카운터가 alarm_counts번 세는 데 걸리는 시간 (본문 09절).

    t = alarm_counts / (source_hertz / prescaler)
    예: (80e6, 80, 1000) → 0.001, (80e6, 80, 3000) → 0.003, (32768.0, 1, 32768) → 1.0
    """
    raise NotImplementedError


def alarm_counts_for(source_hertz: float, prescaler: int, period_seconds: float) -> int:
    """period_seconds에 가장 가까운 카운트 수 (반올림, round). 결과는 int.

    예: (80e6, 80, 0.001) → 1000, (32768.0, 1, 0.001) → 33 (32.768을 반올림), (240e6, 80, 0.001) → 3000
    period_seconds는 0보다 커야 한다. 결과가 1보다 작으면(1카운트보다 짧은 간격) ValueError.
    """
    raise NotImplementedError
