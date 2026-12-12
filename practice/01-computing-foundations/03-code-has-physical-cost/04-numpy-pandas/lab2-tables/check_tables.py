"""Lab 2 연습 문제 점검기.

사용: python3 check_tables.py [--file table_exercises.py]
반환한 Series/DataFrame의 값, 자료형, 인덱스, 열 이름과, 호출 뒤 넘긴 표가 그대로인지("인자 다름")를 확인한다.
"""

from __future__ import annotations

import argparse
import sys
from io import StringIO
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import Case, FunctionSpecification, run_checker  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)

HERE = Path(__file__).resolve().parent
DEFAULT_FILE = HERE / "table_exercises.py"
LECTURE_LOG_FILE = HERE / "sensor_log.csv"   # 본문 21절

# 빈 칸(결측), 여러 종류의 변환 실패, 숫자가 하나도 없는 센서 C, 경계값 50.0
MIXED_LOG_TEXT = """time,sensor,raw_temp
10:00,A,22.0
10:01,A,
10:02,B,err
10:03,B,30.5
10:04,C,오류
10:05,C,-
10:06,A,50.0
"""

TEXT = pd.StringDtype(na_value=np.nan)   # pandas 3의 기본 글자 자료형 (read_csv(dtype=str)도 같다)


def records(rows: list[tuple], columns: tuple[str, ...], dtypes: tuple, index: list[int]) -> pd.DataFrame:
    """기대하는 표: 열마다 자료형을 정해 만든다."""
    return pd.DataFrame({column: pd.Series([row[position] for row in rows], dtype=dtype, index=index)
                         for position, (column, dtype) in enumerate(zip(columns, dtypes))}, index=pd.Index(index, dtype="int64"))


def summary(rows: dict[str, tuple[int, int, float, float]]) -> pd.DataFrame:
    return pd.DataFrame({
        "rows": pd.Series([value[0] for value in rows.values()], dtype="int64"),
        "count": pd.Series([value[1] for value in rows.values()], dtype="int64"),
        "mean": pd.Series([value[2] for value in rows.values()], dtype="float64"),
        "median": pd.Series([value[3] for value in rows.values()], dtype="float64"),
    }).set_axis(pd.Index(list(rows), dtype=TEXT, name="sensor"))


RAW_COLUMNS = ("time", "sensor", "raw_temp")
CHECK_COLUMNS = ("time", "sensor", "temp_c")
NAN = float("nan")


def unchanged_case(arguments: tuple, expected: object, note: str = "") -> Case:
    """반환값과 함께, 호출 뒤에도 넘긴 표가 그대로인지 확인하는 사례."""
    return Case(arguments, expected, note, arguments_after=arguments)


def specifications() -> tuple[FunctionSpecification, ...]:
    """사례 목록. 기록 파일은 점검할 때 읽는다 (import만으로는 파일을 읽지 않는다)."""
    lecture_log = pd.read_csv(LECTURE_LOG_FILE, dtype=str)   # 본문 21절
    mixed_log = pd.read_csv(StringIO(MIXED_LOG_TEXT), dtype=str)
    return (
        FunctionSpecification("parse_temperatures", (
            unchanged_case((pd.Series(["24.1", "오류", "25.3"]),), pd.Series([24.1, NAN, 25.3]), "본문 15절: 0으로 채우지 않는다"),
            unchanged_case((lecture_log["raw_temp"],), pd.Series([24.1, 24.5, NAN, 24.7, 27.0, 73.2, 27.4, 27.1]), "본문 21절"),
            unchanged_case((mixed_log["raw_temp"],), pd.Series([22.0, NAN, NAN, 30.5, NAN, NAN, 50.0]), "빈 칸과 여러 글자"),
        )),
        FunctionSpecification("unparsed_records", (
            unchanged_case((lecture_log,), records([("09:02", "A", "오류")], RAW_COLUMNS, (TEXT,) * 3, [2]), "본문 21절"),
            unchanged_case((mixed_log,), records([("10:02", "B", "err"), ("10:04", "C", "오류"), ("10:05", "C", "-")],
                                                 RAW_COLUMNS, (TEXT,) * 3, [2, 4, 5]), "빈 칸(1번 행)은 변환 실패가 아니다"),
        )),
        FunctionSpecification("sensor_summary", (
            unchanged_case((lecture_log,), summary({"A": (4, 3, 24.43, 24.5), "B": (4, 4, 38.67, 27.25)}), "본문 21절"),
            unchanged_case((mixed_log,), summary({"A": (3, 2, 36.0, 36.0), "B": (2, 1, 30.5, 30.5), "C": (2, 0, NAN, NAN)}),
                           "숫자가 없는 센서 C: 평균은 NaN (0이 아니다)"),
        )),
        FunctionSpecification("rows_to_check", (
            unchanged_case((lecture_log, 50), records([("09:05", "B", 73.2)], CHECK_COLUMNS, (TEXT, TEXT, "float64"), [5]),
                           "본문 21절: 확인 대상 1행"),
            unchanged_case((mixed_log, 50), records([("10:06", "A", 50.0)], CHECK_COLUMNS, (TEXT, TEXT, "float64"), [6]),
                           "경계값: 50.0 이상이면 포함"),
            unchanged_case((lecture_log, 100), records([], CHECK_COLUMNS, (TEXT, TEXT, "float64"), []), "없으면 빈 표 (열은 그대로)"),
        )),
    )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="pandas 표 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, specifications())


if __name__ == "__main__":
    sys.exit(main())
