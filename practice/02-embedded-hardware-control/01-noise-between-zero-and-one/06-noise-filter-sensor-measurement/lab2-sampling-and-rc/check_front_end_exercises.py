"""Lab 2 연습 문제 점검기.

사용: python3 check_front_end_exercises.py [--file front_end_exercises.py]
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

DEFAULT_FILE = HERE / "front_end_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)
LECTURE_CUTOFF = 1 / (2 * math.pi * 3300 * 10e-6)

SPECIFICATIONS = (
    FunctionSpecification("alias_frequency_hertz", (
        Case((8.0, 10.0), 2.0, "본문 07절: 8Hz를 10Hz로"),
        Case((2.0, 10.0), 2.0, "나이퀴스트 아래는 그대로"),
        Case((12.0, 10.0), 2.0, "fs보다 높아도 접힌다"),
        Case((60.0, 20.0), 0.0, "fs의 정수배 → 일정한 값처럼"),
        Case((50.0, 20.0), 10.0, "나이퀴스트 끝"),
        Case((47.0, 20.0), 7.0),
        Case((5.0, 10.0), 5.0),
        Case((0.0, 10.0), 0.0, "직류"),
        Case((8.0, 0.0), REJECT),
        Case((-8.0, 10.0), REJECT),
        Case((NAN, 10.0), REJECT),
        Case((8.0, INFINITY), REJECT),
    )),
    FunctionSpecification("rc_cutoff_hertz", (
        Case((3300.0, 10e-6), LECTURE_CUTOFF, "본문 08절: 약 4.82Hz"),
        Case((1000.0, 1e-6), 1 / (2 * math.pi * 1e-3), "τ 1ms → 159Hz"),
        Case((10000.0, 0.1e-6), 1 / (2 * math.pi * 1e-3), "R과 C를 바꿔도 RC가 같으면 같다"),
        Case((1.0, 1.0), 1 / (2 * math.pi)),
        Case((0.0, 10e-6), REJECT),
        Case((3300.0, 0.0), REJECT),
        Case((-3300.0, 10e-6), REJECT),
        Case((3300.0, NAN), REJECT),
    )),
    FunctionSpecification("rc_gain_ratio", (
        Case((LECTURE_CUTOFF, LECTURE_CUTOFF), 1 / math.sqrt(2), "fc에서 0.707배"),
        Case((0.0, LECTURE_CUTOFF), 1.0, "직류는 그대로"),
        Case((10.0, 10.0 / 3), 1 / math.sqrt(10), "f = 3fc"),
        Case((100.0, 10.0), 1 / math.sqrt(101), "10배 → 약 0.0995"),
        Case((1.0, LECTURE_CUTOFF), 1 / math.sqrt(1 + (1 / LECTURE_CUTOFF) ** 2)),
        Case((60.0, LECTURE_CUTOFF), 1 / math.sqrt(1 + (60 / LECTURE_CUTOFF) ** 2), "60Hz 간섭"),
        Case((10.0, 0.0), REJECT),
        Case((-1.0, 10.0), REJECT),
        Case((NAN, 10.0), REJECT),
        Case((10.0, True), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
