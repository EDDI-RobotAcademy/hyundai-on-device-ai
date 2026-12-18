"""Lab 1 연습 문제: 주기, 주파수, PLL 결과 관계 (본문 02, 04, 05절).

확인: python3 check_clock_exercises.py
규칙
- 주파수는 Hz, 시간은 초(s)다. 40MHz는 40e6, 25ns는 25e-9다.
- nan·inf는 ValueError (math.isfinite). bool은 숫자로 받지 않는다 (isinstance(값, bool)).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def period_seconds(frequency_hertz: float) -> float:
    """한 주기의 길이 T = 1 / f (본문 02절).

    예: 1000.0 → 0.001, 40e6 → 25e-9, 240e6 → 4.1666...e-9
    frequency_hertz는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def frequency_hertz(period: float) -> float:
    """1초 동안 반복하는 횟수 f = 1 / T (본문 02절).

    예: 0.001 → 1000.0, 25e-9 → 40e6
    period는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def pll_output_hertz(reference_hertz: float, multiplier: int, divider: int) -> float:
    """잠긴 PLL과 분주기를 거친 결과 주파수 = 기준 × multiplier ÷ divider (본문 04, 05절).

    예: (40e6, 12, 2) → 240e6, (40e6, 12, 6) → 80e6, (40e6, 6, 1) → 240e6
    reference_hertz는 0보다 커야 한다. multiplier와 divider는 1 이상의 정수(int)여야 한다.
    12.0 같은 실수, True 같은 bool도 ValueError.
    """
    raise NotImplementedError
