"""Lab 2 연습 문제 점검기.

사용: python3 check_signal_exercises.py [--file signal_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402

DEFAULT_FILE = HERE / "signal_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)
T, F = True, False


def pattern(high: int, low: int, repeats: int, leading_low: int = 0, trailing_high: int = 0) -> list[bool]:
    return [F] * leading_low + ([T] * high + [F] * low) * repeats + [T] * trailing_high


def unchanged(arguments: tuple, expected: object, note: str = "") -> Case:
    """받은 리스트를 바꾸지 않았는지도 확인한다."""
    return Case(arguments, expected, note, arguments_after=tuple(list(argument) if isinstance(argument, list) else argument
                                                                 for argument in arguments))


SPECIFICATIONS = (
    FunctionSpecification("logic_levels", (
        unchanged(([0.0, 3.3, 1.65, 1.64], 1.65), [F, T, T, F], "문턱과 같으면 HIGH"),
        Case(([3.3, -0.2, 2.0], 1.5), [T, F, T], "잡음으로 0V 아래도 나온다"),
        Case(([0.1, 0.2], 0.0), [T, T]),
        Case(([1.0, 1.0, 1.0], 1.0), [T, T, T]),
        Case(([], 1.65), [], "빈 캡처"),
        Case(([0.0, 3.3], NAN), REJECT),
        Case(([0.0, NAN], 1.65), REJECT, "망가진 샘플"),
        Case(([0.0, INFINITY], 1.65), REJECT),
    )),
    FunctionSpecification("rising_edges", (
        unchanged(([F, F, T, T, F, T],), [2, 5]),
        Case(([T, T, F, T],), [3], "처음부터 HIGH는 에지가 아니다"),
        Case(([F, T, F, T, F, T],), [1, 3, 5]),
        Case(([F, F, F],), [], "0%: 에지 없음"),
        Case(([T, T, T],), [], "100%: 에지 없음"),
        Case(([T, F],), [], "하강 에지만"),
        Case(([],), []),
        Case(([0, 1, 0, 1],), REJECT, "bool이 아니다"),
    )),
    FunctionSpecification("measure_pwm", (
        unchanged((pattern(3, 7, 4, leading_low=2), 10000.0), (1000.0, 30.0), "1kHz 30%"),
        Case((pattern(12, 8, 3, leading_low=1), 10000.0), (500.0, 60.0), "본문 12절: 500Hz 60%"),
        Case((pattern(12, 8, 3, leading_low=1, trailing_high=5), 10000.0), (500.0, 60.0), "끝의 덜 찍힌 주기는 쓰지 않는다"),
        Case(([F, T, T, F, F, T, F, F, F, F, T], 9000.0), (2000.0, 100 / 3), "주기가 고르지 않으면 평균"),
        Case((pattern(3, 7, 1, leading_low=2), 10000.0), REJECT, "상승 에지 하나뿐"),
        Case(([T] * 20, 10000.0), REJECT, "100%"),
        Case(([F] * 20, 10000.0), REJECT, "0%"),
        Case((pattern(3, 7, 4, leading_low=2), 0.0), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
