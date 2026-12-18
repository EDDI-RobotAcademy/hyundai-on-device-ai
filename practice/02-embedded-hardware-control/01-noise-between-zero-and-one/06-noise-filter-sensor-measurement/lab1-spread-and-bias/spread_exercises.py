"""Lab 1 연습 문제: 평균, 표본 표준편차, 편향 (본문 06절).

확인: python3 check_spread_exercises.py
규칙
- values는 숫자(int, float)의 list다. bool은 숫자로 받지 않는다. nan·inf가 있으면 ValueError (math.isfinite).
- 받은 list를 바꾸지 않는다 (정렬·삭제 금지). NumPy 없이 기본 Python으로 작성한다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def mean(values: list[float]) -> float:
    """평균 = 합 / 개수. 예: [24.9, 25.2, 25.0, 24.8, 25.1] → 25.0 (본문 06절)

    값이 하나도 없으면 ValueError.
    """
    raise NotImplementedError


def sample_standard_deviation(values: list[float]) -> float:
    """표본 표준편차 s = √( Σ(x - 평균)² / (N - 1) ). 예: [24.9, 25.2, 25.0, 24.8, 25.1] → 0.1581...

    N - 1로 나눈다 (N으로 나누지 않는다). 값이 2개보다 적으면 ValueError.
    """
    raise NotImplementedError


def bias(values: list[float], reference: float) -> float:
    """편향 = 평균 - 기준값. 예: ([25.7, 25.9, 25.8], 25.0) → +0.8 (센서가 높게 읽는다)

    값이 없거나 reference가 nan·inf·bool이면 ValueError.
    """
    raise NotImplementedError
