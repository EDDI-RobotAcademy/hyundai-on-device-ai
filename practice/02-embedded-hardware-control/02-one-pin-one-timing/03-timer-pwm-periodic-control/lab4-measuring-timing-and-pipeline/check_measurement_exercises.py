"""Lab 4 연습 문제 점검기.

사용: python3 check_measurement_exercises.py [--file measurement_exercises.py]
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

DEFAULT_FILE = HERE / "measurement_exercises.py"
REJECT = ExpectedError(ValueError)
SECTION_25_TARGET = [0, 10, 20, 30, 40, 50, 60, 70]
SECTION_25_OBSERVED = [0.15, 10.30, 20.10, 30.70, 40.20, 50.40, 60.25, 70.90]

SPECIFICATIONS = (
    FunctionSpecification("error_summary", (
        Case((SECTION_25_TARGET, SECTION_25_OBSERVED), (0.9, 0.375), "본문 25절"),
        Case(([10, 20, 30, 40], [10.1, 20.4, 30.1, 40.7]), (0.7, 0.325), "본문 09절 표"),
        Case(([10, 20], [9.5, 20.5]), (0.5, 0.5), "이르게 실행된 것도 오차다(절댓값)"),
        Case(([5], [5]), (0.0, 0.0), "오차 없음"),
        Case(([0, 10], [1, 10]), (1.0, 0.5)),
        Case(([0, 10], [0.1]), REJECT, "길이가 다름"),
        Case(([], []), REJECT, "비어 있음"),
        Case(([0, 10], [0, True]), REJECT, "bool"),
        Case(([0, "10"], [0, 10]), REJECT, "문자열"),
        Case(([0, 10, 20], [0, 10]), REJECT, "길이가 다름"),
    )),
    FunctionSpecification("intervals", (
        Case(([0, 10.15, 19.95],), [10.15, 9.8]),
        Case(([0, 10, 20, 30],), [10, 10, 10]),
        Case(([0, 1.02],), [1.02], "본문 23절 한 주기"),
        Case(([5, 3],), [-2], "순서가 바뀐 기록은 음수 간격으로 드러난다"),
        Case(([0, 0],), [0]),
        Case(([1.5, 2.5, 4.0],), [1.0, 1.5]),
        Case(([0],), REJECT, "시각 1개"),
        Case(([],), REJECT, "비어 있음"),
        Case(([0, False],), REJECT, "bool"),
        Case(([0, None],), REJECT, "None"),
    )),
    FunctionSpecification("frequency_from_edges", (
        Case(([0, 0.00102],), 980.392156862745, "본문 23절: 1.02ms → 약 980.4Hz"),
        Case(([0, 0.001, 0.002, 0.003],), 1000.0),
        Case(([0.5, 0.52, 0.54],), 50.0),
        Case(([0, 0.02, 0.04, 0.06],), 50.0, "서보 20ms 주기"),
        Case(([1, 3],), 0.5),
        Case(([0],), REJECT, "에지 1개"),
        Case(([],), REJECT, "비어 있음"),
        Case(([0, 0],), REJECT, "같은 시각"),
        Case(([0, 0.002, 0.001],), REJECT, "시각이 줄어듦"),
        Case(([0, True],), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
