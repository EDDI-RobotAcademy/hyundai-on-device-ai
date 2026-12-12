"""Lab 1 연습 문제 점검기.

사용: python3 check_preprocessing.py [--file preprocess_exercises.py]
반환한 값과 자료형, Series/DataFrame의 인덱스·열 이름과, 호출 뒤 넘긴 값이 그대로인지("인자 다름")를 확인한다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)

HERE = Path(__file__).resolve().parent
DEFAULT_FILE = HERE / "preprocess_exercises.py"

NAN = float("nan")
TEXT = pd.StringDtype(na_value=np.nan)   # pandas 3의 기본 글자 자료형
LECTURE_RAW_TEMP = ["23.4", "23.6", "오류", "23.8", "24.1", "24.0", "24.2", "38.7", "24.3", "24.1", "24.0", "23.9"]   # 본문 20절
LECTURE_TEMP_C = [23.4, 23.6, NAN, 23.8, 24.1, 24.0, 24.2, 38.7, 24.3, 24.1, 24.0, 23.9]


def unchanged_case(arguments: tuple, expected: object, note: str = "") -> Case:
    """반환값과 함께, 호출 뒤에도 넘긴 값이 그대로인지 확인하는 사례."""
    return Case(arguments, expected, note, arguments_after=arguments)


def numbers(values: list[float], index: list[int] | None = None) -> pd.Series:
    return pd.Series(values, dtype="float64", index=None if index is None else pd.Index(index, dtype="int64"))


def times(texts: list[str], index: list[int] | None = None) -> pd.Series:
    stamps = pd.to_datetime([f"2026-12-01 {text}" for text in texts], format="%Y-%m-%d %H:%M")
    return pd.Series(stamps, index=None if index is None else pd.Index(index, dtype="int64"))


def raw_record(minutes: list[str], raw_texts: list[str | None]) -> pd.DataFrame:
    return pd.DataFrame({"timestamp": times(minutes), "temp_raw": pd.Series(raw_texts, dtype=TEXT)})


def processed(raw: pd.DataFrame, temp_c: list[float], temp_plot: list[float],
              is_interpolated: list[bool], needs_review: list[bool]) -> pd.DataFrame:
    """기대하는 처리 기록: 원본 두 열 뒤에 네 열."""
    return raw.assign(temp_C=numbers(temp_c), temp_plot=numbers(temp_plot),
                      is_interpolated=pd.Series(is_interpolated, dtype="bool"),
                      needs_review=pd.Series(needs_review, dtype="bool"))


def summary(rows: int, count: int, mean: float, median: float, minimum: float, maximum: float) -> dict:
    return {"rows": rows, "count": count, "mean": mean, "median": median, "min": minimum, "max": maximum}


def specifications() -> tuple[FunctionSpecification, ...]:
    lecture_minutes = [f"10:{minute:02d}" for minute in range(12)]
    lecture_raw = raw_record(lecture_minutes, LECTURE_RAW_TEMP)
    lecture_plot = LECTURE_TEMP_C[:2] + [23.7] + LECTURE_TEMP_C[3:]
    gap_minutes = ["11:00", "11:01", "11:02", "11:03", "11:04"]
    gap_raw = raw_record(gap_minutes, ["err", "25.0", None, None, "25.5"])
    gap_temp_c = [NAN, 25.0, NAN, NAN, 25.5]
    third = 0.5 / 3
    return (
        FunctionSpecification("fill_short_gaps", (
            unchanged_case((numbers([23.0, NAN, 24.0, NAN, NAN, 25.0]), 1), numbers([23.0, 23.5, 24.0, NAN, NAN, 25.0]),
                           "긴 구간(2칸)은 한 칸도 채우지 않는다"),
            unchanged_case((numbers([23.0, NAN, 24.0, NAN, NAN, 25.0]), 2),
                           numbers([23.0, 23.5, 24.0, 24.0 + 1 / 3, 24.0 + 2 / 3, 25.0]), "max_gap=2면 두 칸 구간도 채운다"),
            unchanged_case((numbers([NAN, 23.0, NAN, 24.0, NAN]), 3), numbers([NAN, 23.0, 23.5, 24.0, NAN]),
                           "맨 앞과 맨 끝은 채우지 않는다"),
            unchanged_case((numbers([23.4, 23.6, NAN, 23.8], index=[100, 101, 102, 103]), 1),
                           numbers([23.4, 23.6, 23.7, 23.8], index=[100, 101, 102, 103]), "본문 09절, 인덱스는 그대로"),
            unchanged_case((numbers([24.0, 24.5]), 1), numbers([24.0, 24.5]), "결측이 없으면 그대로"),
            Case((numbers([23.0, NAN, 24.0]), 0), ExpectedError(ValueError), "max_gap < 1은 거절"),
        )),
        FunctionSpecification("preprocessing_record", (
            unchanged_case((lecture_raw, 30, 1),
                           processed(lecture_raw, LECTURE_TEMP_C, lecture_plot, [index == 2 for index in range(12)],
                                     [index == 7 for index in range(12)]), "본문 19, 20절"),
            unchanged_case((gap_raw, 25.0, 1),
                           processed(gap_raw, gap_temp_c, gap_temp_c, [False] * 5, [False, False, False, False, True]),
                           "빈 칸 두 개는 채우지 않는다. 25.0은 25.0보다 크지 않다"),
            unchanged_case((gap_raw, 25.0, 2),
                           processed(gap_raw, gap_temp_c, [NAN, 25.0, 25.0 + third, 25.0 + 2 * third, 25.5],
                                     [False, False, True, True, False], [False, False, False, False, True]),
                           "보간한 값은 점검 대상으로 보지 않는다"),
        )),
        FunctionSpecification("summary_numbers", (
            unchanged_case((numbers(LECTURE_TEMP_C),), summary(12, 11, 25.28, 24.0, 23.4, 38.7), "본문 14절"),
            unchanged_case((numbers([1.0, 2.0, 3.0, 100.0]),), summary(4, 4, 26.5, 2.5, 1.0, 100.0), "짝수 개의 중앙값"),
            unchanged_case((numbers([NAN, NAN, NAN]),), summary(3, 0, NAN, NAN, NAN, NAN), "숫자가 없으면 nan (0이 아니다)"),
        )),
        FunctionSpecification("timing_problems", (
            unchanged_case((times(["10:00", "10:01", "10:01", "10:04", "10:03"]), 1),
                           {"duplicate": [2], "backwards": [4], "gap": [3]}, "본문 06절. 정확히 1분은 gap이 아니다"),
            unchanged_case((times(["09:38", "09:39", "09:39", "09:39", "09:50"], index=[10, 11, 12, 13, 14]), 1),
                           {"duplicate": [12, 13], "backwards": [], "gap": [14]}, "위치가 아니라 레이블"),
            unchanged_case((times(["09:00", "09:02", "09:05"]), 2.5), {"duplicate": [], "backwards": [], "gap": [2]},
                           "2분 간격은 2.5분보다 길지 않다"),
            Case((times(["09:00", "09:01"]), 0), ExpectedError(ValueError), "간격이 0 이하면 거절"),
        )),
    )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="전처리 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, specifications())


if __name__ == "__main__":
    sys.exit(main())
