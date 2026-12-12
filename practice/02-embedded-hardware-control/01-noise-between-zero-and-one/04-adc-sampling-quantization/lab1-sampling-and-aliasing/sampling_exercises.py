"""Lab 1 연습 문제: 샘플 간격, 샘플 값, 나이퀴스트 기준 (본문 04, 06, 07, 23절).

확인: python3 check_sampling_exercises.py
규칙
- 숫자는 기본 단위(Hz, s)다. nan·inf는 ValueError (math.isfinite).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def sample_period_seconds(sample_rate_hertz: float) -> float:
    """샘플 사이 시간 Tₛ = 1 / fₛ (본문 04절).

    예: 10 → 0.1, 1000 → 0.001
    sample_rate_hertz는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def cosine_samples(frequency_hertz: float, sample_rate_hertz: float, count: int) -> list[float]:
    """진폭 1인 코사인 cos(2π × f × t)를 t = n / fₛ (n = 0, 1, ..., count - 1)에서 읽은 값 목록 (본문 23절).

    예: (2, 10, 3) → [1.0, 0.309..., -0.809...]
    frequency_hertz는 0 이상, sample_rate_hertz는 0보다 크고, count는 0 이상의 int여야 한다 (bool은 안 된다).
    아니면 ValueError. count가 0이면 빈 리스트.
    """
    raise NotImplementedError


def satisfies_nyquist(sample_rate_hertz: float, max_signal_hertz: float) -> bool:
    """fₛ > 2 × f_max 이면 True (본문 07절). 정확히 두 배는 False다.

    예: (100, 40) → True, (80, 40) → False
    sample_rate_hertz는 0보다 크고, max_signal_hertz는 0 이상이어야 한다. 아니면 ValueError.
    """
    raise NotImplementedError
