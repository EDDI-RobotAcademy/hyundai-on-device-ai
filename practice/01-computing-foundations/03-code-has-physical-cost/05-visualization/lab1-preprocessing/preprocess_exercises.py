"""Lab 1 연습 문제: 그래프를 그리기 전의 전처리 (본문 06~09, 14, 19, 20절).

각 함수의 `raise NotImplementedError` 줄을 지우고 작성한다. 확인: python3 check_preprocessing.py
규칙: 받은 Series/DataFrame은 바꾸지 않는다. 새 값이나 새 표를 만들어 돌려준다.
"""

import pandas as pd


def fill_short_gaps(values: pd.Series, max_gap: int) -> pd.Series:
    """연속된 결측이 max_gap개 이하인 '안쪽' 구간만 앞뒤 값으로 직선 보간한 새 Series를 돌려준다 (본문 09절).

    - 결측이 max_gap개보다 길게 이어진 구간은 **한 칸도** 채우지 않는다.
      `interpolate(limit=max_gap)`은 긴 구간의 앞부분을 채우므로 그대로는 답이 아니다 (Lab 1 3-2).
    - 맨 앞이나 맨 끝의 결측은 채우지 않는다 (앞이나 뒤에 기준 값이 없다).
    - 값은 1분 간격으로 기록되었다고 보고 위치 기준으로 보간한다.
    - 인덱스와 자료형(float64)은 그대로 둔다.
    - max_gap이 1보다 작으면 ValueError.

    예: [23.0, nan, 24.0, nan, nan, 25.0], max_gap=1 → [23.0, 23.5, 24.0, nan, nan, 25.0]
    """
    raise NotImplementedError


def preprocessing_record(raw: pd.DataFrame, review_above: float, max_gap: int) -> pd.DataFrame:
    """원본 열을 남기고 처리 기록을 붙인 새 표를 돌려준다 (본문 19, 20절).

    raw의 열: timestamp, temp_raw (글자). 돌려줄 표의 열 (이 순서):
      timestamp, temp_raw   : 받은 그대로
      temp_C                : temp_raw를 숫자로 바꾼 값. 바꿀 수 없으면 NaN (0이 아니다)
      temp_plot             : temp_C에 fill_short_gaps(temp_C, max_gap)를 적용한 값 (그래프용)
      is_interpolated       : temp_C는 비었는데 temp_plot은 채워졌으면 True (bool)
      needs_review          : temp_C가 review_above보다 크면 True (bool). 보간한 값은 측정값이 아니므로 보지 않는다
    인덱스는 raw와 같다.
    """
    raise NotImplementedError


def summary_numbers(values: pd.Series) -> dict:
    """대표값을 한 번에 돌려준다 (본문 14절: 평균 하나만 보지 않는다).

    키: rows(전체 개수), count(숫자 개수), mean, median, min, max.
    rows와 count는 int, 나머지는 소수 둘째 자리로 반올림한 float. 숫자가 하나도 없으면 나머지는 nan.
    NumPy 자료형(np.float64, np.int64)이 아니라 Python의 int, float로 돌려준다.
    """
    raise NotImplementedError


def timing_problems(timestamps: pd.Series, interval_minutes: float) -> dict:
    """기록 시각의 문제를 찾아 행 레이블(인덱스) 목록으로 돌려준다 (본문 06, 11절).

    파일에 적힌 순서대로 바로 앞 행과 비교한다. 키:
      duplicate : 앞의 어느 행과 시각이 같은 행
      backwards : 바로 앞 행보다 시각이 이른 행
      gap       : 바로 앞 행과의 간격이 interval_minutes분보다 긴 행
    interval_minutes가 0 이하이면 ValueError.

    예: 10:00, 10:01, 10:01, 10:04, 10:03 (레이블 0~4), interval_minutes=1
        → {"duplicate": [2], "backwards": [4], "gap": [3]}
    """
    raise NotImplementedError
