"""Lab 2 연습 문제 점검기.

사용: python3 check_conditions.py [--file condition_exercises.py]
경계값(정확히 60, 80, 90, 30)과 순서가 중요한 사례(센서 고장 + 고온)를 넣어 본다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from exercise_checker import Case, FunctionSpecification, run_checker

DEFAULT_FILE = Path(__file__).resolve().parent / "condition_exercises.py"

SPECIFICATIONS = (
    FunctionSpecification("pass_or_retry", (
        Case((75,), "통과"),
        Case((60,), "통과", "경계값: 60 '이상'은 60을 포함한다"),
        Case((59,), "재도전"),
        Case((0,), "재도전"),
    )),
    FunctionSpecification("grade", (
        Case((95,), "A"),
        Case((90,), "A", "경계값 90"),
        Case((89,), "B"),
        Case((85,), "B"),
        Case((80,), "B", "경계값 80"),
        Case((79,), "C"),
    )),
    FunctionSpecification("temperature_status", (
        Case((32, True), "고온 경고"),
        Case((30, True), "고온 경고", "경계값: 30 이상"),
        Case((29.9, True), "정상"),
        Case((25, True), "정상"),
        Case((35, False), "센서 점검", "센서 고장을 먼저 확인해야 한다"),
        Case((20, False), "센서 점검"),
    )),
    FunctionSpecification("next_year_age", (
        Case(("20",), 21, "글자를 int()로 바꿔 더한다"),
        Case(("0",), 1),
        Case((" 7",), 8, "int()는 앞뒤 공백을 허용한다"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="조건문 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
