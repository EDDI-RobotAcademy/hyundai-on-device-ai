"""Lab 2 연습 문제: 센서 기록 표를 정제하고 센서별로 요약한다 (본문 13~17, 19, 21절).

각 함수의 `raise NotImplementedError` 줄을 지우고 작성한다. 함수 이름과 괄호 안의 이름은 바꾸지 않는다.
점검: python3 check_tables.py

log는 sensor_log.csv(본문 21절의 가상 기록)처럼 time, sensor, raw_temp 열을 가진 DataFrame이다.
raw_temp는 **글자**다: "24.1", "오류", 빈 칸(결측) 등이 섞여 있다.
    log = pd.read_csv("sensor_log.csv", dtype=str)

점검기는 반환한 표의 값, 자료형, **인덱스(원래 몇 번째 행이었는지)**, 열 이름까지 본다.
받은 표(log)는 바꾸지 않는다.
"""

import pandas as pd


def parse_temperatures(raw: pd.Series) -> pd.Series:
    """글자로 된 온도를 숫자(float64)로 바꾼다. 숫자로 바꿀 수 없는 값과 빈 칸은 NaN(결측)으로 둔다 (본문 15절).

    예: parse_temperatures(pd.Series(["24.1", "오류", "25.3"])) → [24.1, NaN, 25.3]
    0으로 채우지 않는다: 측정이 없었던 것과 0℃를 잰 것은 다르다.
    """
    raise NotImplementedError


def unparsed_records(log: pd.DataFrame) -> pd.DataFrame:
    """raw_temp에 **무언가 적혀 있지만** 숫자로 바꿀 수 없었던 행을, 원래 인덱스 그대로 돌려준다 (본문 15절).
    열은 time, sensor, raw_temp. 빈 칸(결측)은 '변환 실패'가 아니므로 넣지 않는다.

    예: 본문 21절 기록 → 인덱스 2, 09:02, A, "오류" 한 행
    원본 기록을 남겨야 언제, 어느 센서에서, 무슨 글자가 왔는지 나중에 추적할 수 있다.
    """
    raise NotImplementedError


def sensor_summary(log: pd.DataFrame) -> pd.DataFrame:
    """센서마다 rows(전체 행 수), count(숫자로 쓸 수 있는 값의 수), mean, median을 계산한 표 (본문 17, 21절).
    인덱스는 sensor, 열은 rows, count, mean, median 순서. mean과 median은 소수 둘째 자리로 반올림한다.

    예: 본문 21절 기록 →
                rows  count   mean  median
        sensor
        A          4      3  24.43   24.50
        B          4      4  38.67   27.25
    힌트: groupby("sensor")["temp_c"].agg([...]). 행 수는 size, 결측을 뺀 개수는 count다.
    """
    raise NotImplementedError


def rows_to_check(log: pd.DataFrame, limit: float) -> pd.DataFrame:
    """숫자로 바꾼 온도가 limit 이상인 행을 원래 인덱스 그대로 돌려준다. 열은 time, sensor, temp_c (본문 14, 21절).

    예: rows_to_check(본문 21절 기록, 50) → 인덱스 5, 09:05, B, 73.2 한 행
    이 행은 '위험'이 아니라 '확인 대상'이다. 실제 과열인지 센서 오류인지는 현장에서 확인한다.
    """
    raise NotImplementedError
