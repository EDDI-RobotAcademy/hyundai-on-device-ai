"""Lab 3 연습 문제: 반복 측정의 통계, 포화 판정, 2점 보정 (본문 15, 17, 19절).

확인: python3 check_adc_error_exercises.py
규칙
- 전압은 V, 코드는 int다 (bool은 안 된다). nan·inf는 ValueError (math.isfinite).
- 받은 리스트를 바꾸지 않는다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""

from error_model import CodeRange


def reading_statistics(codes: list[int]) -> tuple[float, float]:
    """같은 전압을 반복해서 읽은 코드들의 (평균, 표준편차). 표준편차는 N으로 나누는 모집단 표준편차다 (본문 17절).

    예: [2046, 2051, 2048, 2045] → (2047.5, 약 2.29)
    빈 리스트, int가 아닌 원소(bool 포함)는 ValueError.
    """
    raise NotImplementedError


def classify_code(code: int, bits: int) -> CodeRange:
    """코드 0이면 AT_ZERO, 최대 코드(2^bits - 1)이면 AT_FULL_SCALE, 그 사이면 IN_RANGE (본문 15절).

    끝에 붙은 코드는 '입력이 정확히 그 값'이 아니라 '범위 밖일 수도 있다'는 뜻이다.
    예: (4095, 12) → AT_FULL_SCALE, (2048, 12) → IN_RANGE
    bits는 1~24의 int, code는 0 ~ 2^bits - 1의 int여야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def two_point_calibration(low_code: int, low_volts: float, high_code: int, high_volts: float) -> tuple[float, float]:
    """알려진 두 입력 전압과 그때 읽은 코드로 직선 '전압 = 기울기 × 코드 + 오프셋'을 구한다 (본문 19절).

    돌려주는 값: (volts_per_code, offset_volts)
    예: (406, 0.3, 3657, 3.0) → (2.7 / 3251, 0.3 - 406 × 2.7 / 3251)
    high_code > low_code, high_volts > low_volts 여야 한다. 코드는 0 이상의 int. 아니면 ValueError.
    """
    raise NotImplementedError
