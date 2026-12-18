"""Lab 3 연습 문제 점검기.

사용: python3 check_peripheral_exercises.py [--file peripheral_exercises.py]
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

DEFAULT_FILE = HERE / "peripheral_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("pwm_resolution_bits", (
        Case((80e6, 1000.0), 16, "1kHz: 80000카운트"),
        Case((80e6, 20e3), 11, "20kHz: 4000카운트"),
        Case((80e6, 1e6), 6, "1MHz: 80카운트"),
        Case((1024.0, 1.0), 10, "정확히 2^10"),
        Case((2 ** 20 * 1.0, 1.0), 20, "정확히 2^20"),
        Case((1023.0, 1.0), 9, "2^10에 하나 모자람"),
        Case((80e6, 40e6), 1, "2카운트 → 1비트"),
        Case((80e6, 60e6), REJECT, "1.33카운트: 1비트도 못 만든다"),
        Case((80e6, 0.0), REJECT),
        Case((0.0, 1000.0), REJECT),
        Case((NAN, 1000.0), REJECT),
        Case((80e6, True), REJECT, "bool"),
    )),
    FunctionSpecification("uart_frame_seconds", (
        Case((115200.0, 8, 0, 1), 10 / 115200, "본문 12절: 8N1 약 86.8µs"),
        Case((9600.0, 8, 1, 1), 11 / 9600, "8E1"),
        Case((115200.0, 7, 1, 2), 11 / 115200),
        Case((921600.0, 8, 0, 1), 10 / 921600),
        Case((115200.0, 5, 0, 1), 7 / 115200, "5비트 데이터"),
        Case((0.0, 8, 0, 1), REJECT),
        Case((115200.0, 4, 0, 1), REJECT, "데이터 4비트"),
        Case((115200.0, 10, 0, 1), REJECT, "데이터 10비트"),
        Case((115200.0, 8, 2, 1), REJECT, "패리티 2비트"),
        Case((115200.0, 8, 0, 0), REJECT, "정지 비트 0"),
        Case((115200.0, 8.0, 0, 1), REJECT, "실수 비트 수"),
        Case((INFINITY, 8, 0, 1), REJECT),
    )),
    FunctionSpecification("last_sample_offset_bits", (
        Case((0.03, 10), 0.285, "3% 빠름"),
        Case((0.06, 10), 0.57, "반 비트를 넘는다"),
        Case((-0.05, 10), -0.475, "5% 느림"),
        Case((0.0, 10), 0.0),
        Case((0.02, 11), 0.21, "8E1: 11비트"),
        Case((0.5, 10), REJECT, "50%"),
        Case((-0.5, 10), REJECT),
        Case((0.03, 1), REJECT, "프레임 1비트"),
        Case((0.03, 10.0), REJECT, "실수 비트 수"),
        Case((NAN, 10), REJECT),
        Case((True, 10), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
