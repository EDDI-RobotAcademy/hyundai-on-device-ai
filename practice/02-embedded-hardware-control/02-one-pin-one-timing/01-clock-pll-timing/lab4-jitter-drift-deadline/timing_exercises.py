"""Lab 4 연습 문제: 드리프트, 마감까지 남는 시간, 측정 시각의 간격 통계 (본문 13~15절).

확인: python3 check_timing_exercises.py
규칙
- 시간은 초(s)다. ppm은 백만분율이다 (20ppm = 20 / 1,000,000).
- nan·inf, bool은 ValueError. 인자로 받은 리스트를 바꾸지 않는다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def drift_seconds(error_ppm: float, elapsed_seconds: float) -> float:
    """클록이 error_ppm만큼 일정하게 틀릴 때 elapsed_seconds 동안 쌓이는 시간 차이 = elapsed × ppm / 1,000,000 (본문 14절).

    예: (20, 86400) → 1.728, (-50, 3600) → -0.18, (20, 0) → 0.0
    error_ppm은 부호를 가질 수 있다. elapsed_seconds는 0 이상. 아니면 ValueError.
    """
    raise NotImplementedError


def deadline_slack_seconds(budget_seconds: float, step_seconds: list[float]) -> float:
    """마감까지 남는 시간 = budget - (단계별 시간의 합). 음수면 마감 초과 (본문 15절).

    예: (0.010, [0.002, 0.001, 0.001, 0.001]) → 0.005, (0.010, [0.009, 0.001, 0.001, 0.001]) → -0.002
    budget_seconds는 0보다 커야 한다. step_seconds는 비어 있지 않고, 각 값은 0 이상. 아니면 ValueError.
    """
    raise NotImplementedError


def interval_spread_seconds(timestamps_seconds: list[float]) -> tuple[float, float]:
    """측정 시각 목록에서 (평균 간격, 간격의 최대 - 최소)를 튜플로 돌려준다 (본문 13, 14절: 간격과 지터).

    예: [0.0, 0.010, 0.020, 0.030] → (0.010, 0.0), [0.0, 0.0098, 0.0200, 0.0299] → (0.0299 / 3, 0.0004)
    시각은 3개 이상이고 반드시 커져야 한다(같거나 줄면 시계가 뒤로 갔거나 기록이 잘못됐다). 아니면 ValueError.
    """
    raise NotImplementedError
