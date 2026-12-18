"""Lab 3 연습 문제: 인과적 이동평균, 이동 중앙값, 지수이동평균 (본문 09~11, 20절).

확인: python3 check_smoothing_exercises.py
규칙
- values는 숫자(int, float)의 list다. 결과는 같은 길이의 float list다. 받은 list를 바꾸지 않는다.
- 과거와 현재 값만 쓴다 (미래 값을 쓰지 않는다). 앞부분처럼 값이 window개보다 적으면 있는 만큼으로 계산한다.
- 빈 list는 빈 list를 돌려준다. nan·inf·bool 값, 잘못된 window·alpha는 ValueError.
- NumPy 없이 기본 Python으로 작성한다. 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def moving_average(values: list[float], window: int) -> list[float]:
    """y[n] = 최근 window개(있는 만큼)의 평균 (본문 09절).

    예: ([24, 25, 26, 30], 3) → [24.0, 24.5, 25.0, 27.0]
    window는 1 이상의 int (bool은 안 된다).
    """
    raise NotImplementedError


def moving_median(values: list[float], window: int) -> list[float]:
    """y[n] = 최근 window개(있는 만큼)의 중앙값. 개수가 짝수면 가운데 두 값의 평균 (본문 10절).

    예: ([25.0, 25.2, 47.0, 25.1], 3) → [25.0, 25.1, 25.2, 25.2]
    window는 1 이상의 int (bool은 안 된다). 정렬할 때는 복사본을 정렬한다 (sorted).
    """
    raise NotImplementedError


def exponential_moving_average(values: list[float], alpha: float) -> list[float]:
    """y[0] = x[0], y[n] = α × x[n] + (1 - α) × y[n-1] (본문 11절).

    예: ([25, 27, 27], 0.5) → [25.0, 26.0, 26.5]
    alpha는 0보다 크고 1 이하 (nan·bool은 안 된다).
    """
    raise NotImplementedError
