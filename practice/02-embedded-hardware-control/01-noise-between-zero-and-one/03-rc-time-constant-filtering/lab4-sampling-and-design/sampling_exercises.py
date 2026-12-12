"""Lab 4 연습 문제: 에일리어싱 주파수와 필터 설계의 두 조건 (본문 15, 22절).

확인: python3 check_sampling_exercises.py
규칙
- 숫자는 기본 단위(Hz, s)다. 비율은 0~1이다 (95% → 0.95). nan·inf는 ValueError (math.isfinite).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""

from design_model import FilterVerdict


def alias_frequency_hertz(signal_hertz: float, sample_rate_hertz: float) -> float:
    """sample_rate_hertz로 샘플링한 signal_hertz 정현파가 샘플 점에서 보이는 주파수 (0 ~ 샘플링 주파수의 절반).

    = |f - fs × round(f / fs)|
    예: (9, 10) → 1.0 (본문 15절), (49, 50) → 1.0, (3, 10) → 3.0 (절반보다 낮으면 그대로)
    signal_hertz는 0 이상, sample_rate_hertz는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def time_constant_window_seconds(deadline_seconds: float, settle_fraction: float, noise_hertz: float,
                                 max_noise_ratio: float) -> tuple[float, float]:
    """1차 RC 저역통과의 τ가 두 조건을 만족하는 범위 (최소, 최대).

    - 잡음 조건: noise_hertz 잡음의 진폭 비율 ≤ max_noise_ratio
      → τ ≥ √(1/ratio² - 1) / (2π × noise_hertz)            (최소)
    - 마감 조건: 계단 입력 뒤 deadline_seconds 안에 settle_fraction에 도달
      → τ ≤ deadline / (-ln(1 - settle_fraction))           (최대)
    예: (1.0, 0.95, 50, 0.1) → (약 0.0317, 약 0.334)
    최소가 최대보다 크면 그런 τ가 없다는 뜻이다. 그대로 돌려준다 (예: 20ms 마감 + 50Hz를 10%로).
    deadline_seconds와 noise_hertz는 0보다 크고, settle_fraction과 max_noise_ratio는 0보다 크고 1보다 작아야 한다.
    아니면 ValueError.
    """
    raise NotImplementedError


def judge_filter_design(time_constant_seconds: float, deadline_seconds: float, settle_fraction: float,
                        noise_hertz: float, max_noise_ratio: float) -> FilterVerdict:
    """주어진 τ를 판정한다. 범위의 경계는 만족으로 본다.

    - 두 조건 모두 만족 → MEETS_BOTH
    - 잡음 조건만 만족 (τ가 최대보다 크다) → TOO_SLOW
    - 마감 조건만 만족 (τ가 최소보다 작다) → TOO_LITTLE_NOISE_REDUCTION
    - 둘 다 만족하지 못함 (범위가 비어 있고 τ가 그 사이에 있다) → NEITHER
    예: (0.033, 1.0, 0.95, 50, 0.1) → MEETS_BOTH (본문의 3.3kΩ·10µF로 온도 감시)
    time_constant_seconds는 0보다 커야 한다. 나머지 규칙은 time_constant_window_seconds와 같다.
    """
    raise NotImplementedError
