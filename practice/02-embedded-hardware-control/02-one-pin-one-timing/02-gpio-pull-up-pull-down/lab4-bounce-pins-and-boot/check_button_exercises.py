"""Lab 4 연습 문제 점검기.

사용: python3 check_button_exercises.py [--file button_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (모듈 1 · 1차시 공통 점검기)

DEFAULT_FILE = HERE / "button_exercises.py"
REJECT = ExpectedError(ValueError)
BOUNCED_PRESS = [1, 1, 0, 1, 0, 1, 0, 0, 0, 0, 0, 1, 0, 1, 1, 1, 1]

SPECIFICATIONS = (
    FunctionSpecification("count_changes", (
        Case(([1, 1, 0, 0],), 1, "깨끗한 누름", arguments_after=([1, 1, 0, 0],)),
        Case(([1, 0, 1, 0, 0],), 3),
        Case((BOUNCED_PRESS,), 8, "바운스 있는 누름과 뗌"),
        Case(([],), 0),
        Case(([1],), 0),
        Case(([0, 0, 0],), 0),
        Case(([1, True],), REJECT, "bool"),
        Case(([1, 2],), REJECT),
        Case(([None],), REJECT),
    )),
    FunctionSpecification("debounce_levels", (
        Case(([1, 0, 1, 0, 0, 0, 1, 1], 3), [1, 1, 1, 1, 1, 0, 0, 0], "문서의 예", arguments_after=([1, 0, 1, 0, 0, 0, 1, 1], 3)),
        Case((BOUNCED_PRESS, 3), [1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1, 1], "누름 1번, 뗌 1번"),
        Case((BOUNCED_PRESS, 1), BOUNCED_PRESS, "1이면 그대로"),
        Case((BOUNCED_PRESS, 6), [1] * 17, "너무 길면 누름을 놓친다"),
        Case(([], 3), []),
        Case(([0, 0, 1, 1], 2), [0, 0, 0, 1]),
        Case(([1, 0], 0), REJECT),
        Case(([1, 0], 2.0), REJECT, "정수가 아님"),
        Case(([1, 0], True), REJECT, "bool"),
        Case(([1, 3], 2), REJECT),
    )),
    FunctionSpecification("physical_pin_for", (
        Case((17,), 11, "Button(17)"),
        Case((27,), 13, "LED(27)"),
        Case((2,), 3),
        Case((21,), 40),
        Case((0,), 27),
        Case((28,), REJECT, "헤더에 없음"),
        Case((-1,), REJECT),
        Case((True,), REJECT, "bool"),
        Case(("17",), REJECT, "문자열"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
