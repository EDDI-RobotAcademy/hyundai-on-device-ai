"""Lab 2 연습 문제 점검기.

사용: python3 check_pull_exercises.py [--file pull_exercises.py]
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
sys.path.insert(0, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (모듈 1 · 1차시 공통 점검기)

DEFAULT_FILE = HERE / "pull_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)
LOG_RATIO = math.log(3.3 / 1.3)

SPECIFICATIONS = (
    FunctionSpecification("pull_current_amps", (
        Case((3.3, 10000.0), 0.00033, "본문 08절: 0.33mA"),
        Case((3.3, 1000.0), 0.0033),
        Case((3.3, 50000.0), 6.6e-5, "내부 풀 50kΩ (가정)"),
        Case((5.0, 10000.0), 0.0005),
        Case((0.0, 10000.0), 0.0),
        Case((3.3, 0.0), REJECT, "저항 0은 단락"),
        Case((3.3, -10000.0), REJECT),
        Case((-3.3, 10000.0), REJECT),
        Case((NAN, 10000.0), REJECT),
        Case((3.3, INFINITY), REJECT),
        Case((True, 10000.0), REJECT, "bool"),
    )),
    FunctionSpecification("rise_time_seconds", (
        Case((10000.0, 50e-12, 3.3, 2.0), 10000.0 * 50e-12 * LOG_RATIO, "10kΩ, 50pF → 약 0.47µs"),
        Case((50000.0, 50e-12, 3.3, 2.0), 50000.0 * 50e-12 * LOG_RATIO, "내부 풀은 5배 느리다"),
        Case((1000.0, 1e-9, 3.3, 3.3 * (1 - math.exp(-1))), 1e-6, "τ 한 번이면 63.2%"),
        Case((10000.0, 50e-12, 3.3, 1.65), 10000.0 * 50e-12 * math.log(2), "절반까지는 RC·ln2"),
        Case((10000.0, 50e-12, 3.3, 3.3), REJECT, "전원과 같은 문턱에는 닿지 않는다"),
        Case((10000.0, 50e-12, 3.3, 0.0), REJECT),
        Case((10000.0, 50e-12, 3.3, 4.0), REJECT),
        Case((0.0, 50e-12, 3.3, 2.0), REJECT),
        Case((10000.0, 0.0, 3.3, 2.0), REJECT),
        Case((10000.0, NAN, 3.3, 2.0), REJECT),
    )),
    FunctionSpecification("button_pressed", (
        Case((0, True), True, "풀업: 0이 눌림"),
        Case((1, True), False),
        Case((1, False), True, "풀다운: 1이 눌림"),
        Case((0, False), False),
        Case((2, True), REJECT, "0/1이 아닌 값"),
        Case((-1, False), REJECT),
        Case((True, True), REJECT, "level 자리에 bool"),
        Case((0.0, True), REJECT, "실수 0.0"),
        Case((0, 1), REJECT, "active_low 자리에 정수"),
        Case((None, True), REJECT, "정해지지 않은 값을 눌림 여부로 바꾸지 않는다"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
