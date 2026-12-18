"""Lab 1 연습 문제 점검기.

사용: python3 check_clock_exercises.py [--file clock_exercises.py]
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

DEFAULT_FILE = HERE / "clock_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("period_seconds", (
        Case((1.0,), 1.0, "1Hz → 1초"),
        Case((1000.0,), 0.001, "1kHz → 1ms"),
        Case((1e6,), 1e-6, "1MHz → 1µs"),
        Case((40e6,), 25e-9, "본문 02절: 40MHz → 25ns"),
        Case((240e6,), 1 / 240e6, "약 4.17ns"),
        Case((32768.0,), 1 / 32768, "32.768kHz"),
        Case((0.0,), REJECT),
        Case((-40e6,), REJECT),
        Case((NAN,), REJECT),
        Case((True,), REJECT, "bool"),
    )),
    FunctionSpecification("frequency_hertz", (
        Case((0.001,), 1000.0),
        Case((25e-9,), 40e6, "25ns → 40MHz"),
        Case((1.0,), 1.0),
        Case((8.68e-6,), 1 / 8.68e-6, "UART 한 비트 시간 (Lab 3)"),
        Case((0.0,), REJECT),
        Case((-0.001,), REJECT),
        Case((INFINITY,), REJECT),
        Case((False,), REJECT, "bool"),
    )),
    FunctionSpecification("pll_output_hertz", (
        Case((40e6, 12, 2), 240e6, "40MHz × 12 ÷ 2"),
        Case((40e6, 12, 3), 160e6),
        Case((40e6, 12, 6), 80e6, "주변장치 쪽 80MHz"),
        Case((40e6, 6, 1), 240e6, "'× 6'으로 같은 결과 — 내부 경로는 다를 수 있다"),
        Case((8e6, 1, 4), 2e6, "PLL 없이 분주만"),
        Case((40e6, 0, 2), REJECT, "배수 0"),
        Case((40e6, 12, 0), REJECT, "분주 0"),
        Case((40e6, 12.0, 2), REJECT, "실수 배수"),
        Case((40e6, 12, True), REJECT, "bool 분주"),
        Case((0.0, 12, 2), REJECT),
        Case((NAN, 12, 2), REJECT),
        Case((-40e6, 12, 2), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
