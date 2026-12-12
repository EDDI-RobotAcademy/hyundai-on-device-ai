"""Lab 1 연습 문제 점검기.

사용: python3 check_spread_exercises.py [--file spread_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402

DEFAULT_FILE = HERE / "spread_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)
LECTURE = [24.9, 25.2, 25.0, 24.8, 25.1]


def unchanged(arguments: tuple, expected: object, note: str = "") -> Case:
    """인자로 받은 list를 바꾸지 않았는지도 확인한다."""
    return Case(arguments, expected, note, arguments_after=arguments)


SPECIFICATIONS = (
    FunctionSpecification("mean", (
        unchanged((list(LECTURE),), 25.0, "본문 06절"),
        Case(([24.0, 25.0, 26.0],), 25.0, "본문 09절"),
        Case(([25.0, 25.2, 47.0],), 97.2 / 3, "본문 10절: 튐 하나가 평균을 32.4로 끈다"),
        Case(([30],), 30.0, "값 하나"),
        Case(([1, 2],), 1.5, "정수 둘의 평균은 1이 아니다"),
        Case(([-0.5, 0.5],), 0.0),
        Case(([],), REJECT, "값 없음"),
        Case(([25.0, NAN],), REJECT),
        Case(([25.0, INFINITY],), REJECT),
        Case(([True, False],), REJECT, "bool은 측정값이 아니다"),
    )),
    FunctionSpecification("sample_standard_deviation", (
        unchanged((list(LECTURE),), math.sqrt(0.1 / 4), "본문 06절: N-1 = 4로 나눈다"),
        Case(([25.0, 25.0, 25.0],), 0.0, "흔들림 없음"),
        Case(([24.0, 26.0],), math.sqrt(2.0), "N으로 나누면 1.0이 나온다"),
        Case(([1, 2, 3, 4],), math.sqrt(5 / 3)),
        Case(([25.7, 25.9, 25.8],), 0.1, "편향이 있어도 흔들림은 작을 수 있다"),
        Case(([10.0, 10.0, 10.0, 14.0],), 2.0),
        Case(([25.0],), REJECT, "하나로는 퍼짐을 알 수 없다"),
        Case(([],), REJECT),
        Case(([25.0, NAN, 25.2],), REJECT),
        Case(([25.0, True],), REJECT),
    )),
    FunctionSpecification("bias", (
        unchanged(([25.7, 25.9, 25.8], 25.0), 0.8, "센서가 0.8 높게 읽는다"),
        Case((list(LECTURE), 25.0), 0.0, "본문 01절 다섯 값"),
        Case(([24.6, 24.4], 25.0), -0.5, "낮게 읽으면 음수"),
        Case(([25.8], 25.0), 0.8, "값 하나로도 계산은 된다"),
        Case(([30, 31], 30), 0.5),
        Case(([], 25.0), REJECT),
        Case(([25.0], NAN), REJECT, "기준값이 nan"),
        Case(([25.0, NAN], 25.0), REJECT),
        Case(([25.0], True), REJECT, "기준값이 bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
