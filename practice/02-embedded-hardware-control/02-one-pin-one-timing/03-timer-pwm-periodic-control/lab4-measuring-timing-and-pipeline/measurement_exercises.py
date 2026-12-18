"""Lab 4 연습 문제: 시각 오차 요약, 이벤트 간격, 에지 시각으로 주파수 구하기 (본문 09, 23, 25절).

확인: python3 check_measurement_exercises.py
규칙
- 시각은 숫자(int, float)의 리스트다. bool은 숫자가 아니다 → ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def error_summary(target_ms: list[float], observed_ms: list[float]) -> tuple[float, float]:
    """(최대 절대 시각 오차, 평균 절대 시각 오차). 본문 25절 Python 예제를 함수로 만든 것이다.

    예: 본문 25절 목표 [0, 10, ..., 70]과 실제 [0.15, 10.30, 20.10, 30.70, 40.20, 50.40, 60.25, 70.90] → (0.9, 0.375)
    두 리스트의 길이가 다르거나 비어 있으면 ValueError.
    """
    raise NotImplementedError


def intervals(times_ms: list[float]) -> list[float]:
    """이웃한 두 시각의 간격 목록. 지터는 이 간격이 얼마나 흔들리는지로 본다.

    예: [0, 10.15, 19.95] → [10.15, 9.8]  (부동소수점 오차는 점검기가 허용한다)
    시각이 2개 미만이면 ValueError.
    """
    raise NotImplementedError


def frequency_from_edges(rising_edges_seconds: list[float]) -> float:
    """상승 에지 시각(초)으로 평균 주파수(Hz)를 구한다. 평균 주기 = (마지막 − 처음) ÷ (에지 수 − 1) (본문 23절).

    예: [0, 0.00102] → 980.392...   (1.02ms 주기 → 약 980.4Hz)
    에지가 2개 미만이거나, 시각이 증가하지 않으면(같거나 줄어듦) ValueError.
    """
    raise NotImplementedError
