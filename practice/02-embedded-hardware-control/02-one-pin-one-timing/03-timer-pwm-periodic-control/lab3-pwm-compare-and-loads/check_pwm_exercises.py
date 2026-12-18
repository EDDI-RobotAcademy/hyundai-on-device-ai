"""Lab 3 연습 문제 점검기.

사용: python3 check_pwm_exercises.py [--file pwm_exercises.py]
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

DEFAULT_FILE = HERE / "pwm_exercises.py"
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("pwm_levels", (
        Case((8, 3), [1, 1, 1, 0, 0, 0, 0, 0], "본문 13절: 37.5%"),
        Case((8, 0), [0] * 8, "0%"),
        Case((8, 8), [1] * 8, "100%: 비교값이 주기와 같다"),
        Case((4, 2), [1, 1, 0, 0]),
        Case((1, 1), [1]),
        Case((8, 9), REJECT, "비교값이 주기보다 큼"),
        Case((8, -1), REJECT, "음수 비교값"),
        Case((0, 0), REJECT, "주기 0틱"),
        Case((8, True), REJECT, "bool"),
        Case((8.0, 3), REJECT, "실수 주기"),
    )),
    FunctionSpecification("pwm_frequency_hertz", (
        Case((1_000_000, 100), 10000.0, "본문 14절 표"),
        Case((1_000_000, 256), 3906.25, "본문 14절 표"),
        Case((1_000_000, 1000), 1000.0, "본문 14절 표"),
        Case((80_000_000, 256), 312500.0, "더 빠른 카운터"),
        Case((1_000_000, 1), 1000000.0),
        Case((0, 100), REJECT, "카운터 0Hz"),
        Case((-1_000_000, 100), REJECT, "음수"),
        Case((1_000_000, 0), REJECT, "0틱"),
        Case((1_000_000, 100.0), REJECT, "실수 틱"),
        Case((1_000_000, True), REJECT, "bool"),
    )),
    FunctionSpecification("servo_duty_percent", (
        Case((1.0, 20), 5.0, "본문 17절"),
        Case((1.5, 20), 7.5, "본문 17절"),
        Case((2.0, 20), 10.0, "본문 17절"),
        Case((0.25, 1), 25.0, "본문 12절의 PWM 예"),
        Case((0, 20), 0.0),
        Case((20, 20), 100.0),
        Case((21, 20), REJECT, "펄스가 주기보다 김"),
        Case((-1, 20), REJECT, "음수 펄스"),
        Case((1.0, 0), REJECT, "주기 0"),
        Case((True, 20), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
