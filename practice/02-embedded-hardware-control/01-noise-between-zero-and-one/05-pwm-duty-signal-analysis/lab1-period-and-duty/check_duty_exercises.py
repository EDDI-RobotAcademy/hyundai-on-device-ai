"""Lab 1 연습 문제 점검기.

사용: python3 check_duty_exercises.py [--file duty_exercises.py]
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

DEFAULT_FILE = HERE / "duty_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("period_seconds", (
        Case((1000.0,), 0.001, "본문 03절: 1kHz → 1ms"),
        Case((100.0,), 0.01),
        Case((500.0,), 0.002),
        Case((2000.0,), 0.0005),
        Case((250.0,), 0.004, "본문 28절"),
        Case((0.0,), REJECT),
        Case((-1000.0,), REJECT),
        Case((NAN,), REJECT),
        Case((INFINITY,), REJECT),
    )),
    FunctionSpecification("duty_percent", (
        Case((0.00025, 0.001), 25.0, "본문 04절"),
        Case((0.0012, 0.002), 60.0, "본문 12절"),
        Case((0.001, 0.004), 25.0, "본문 28절"),
        Case((0.002, 0.004), 50.0),
        Case((0.0, 0.001), 0.0, "계속 LOW"),
        Case((0.001, 0.001), 100.0, "계속 HIGH"),
        Case((0.0015, 0.001), REJECT, "ON이 주기보다 길다"),
        Case((-0.0001, 0.001), REJECT),
        Case((0.0005, 0.0), REJECT, "주기 0"),
        Case((NAN, 0.001), REJECT),
    )),
    FunctionSpecification("on_off_seconds", (
        Case((2000.0, 80.0), (0.0004, 0.0001), "본문 13절"),
        Case((1000.0, 25.0), (0.00025, 0.00075), "본문 04절"),
        Case((250.0, 50.0), (0.002, 0.002), "본문 06절"),
        Case((1000.0, 50.0), (0.0005, 0.0005), "본문 06절"),
        Case((500.0, 60.0), (0.0012, 0.0008), "본문 12절"),
        Case((1000.0, 0.0), (0.0, 0.001)),
        Case((1000.0, 100.0), (0.001, 0.0)),
        Case((0.0, 50.0), REJECT),
        Case((1000.0, 101.0), REJECT),
        Case((1000.0, -1.0), REJECT),
        Case((1000.0, NAN), REJECT),
        Case((1000.0, 0.25), (0.0000025, 0.0009975), "0.25는 0.25%다 (25%가 아니다)"),
    )),
    FunctionSpecification("average_volts", (
        Case((50.0, 3.3, 0.0), 1.65, "본문 07절"),
        Case((25.0, 3.3, 0.0), 0.825),
        Case((75.0, 3.3, 0.0), 2.475),
        Case((0.0, 3.3, 0.0), 0.0),
        Case((100.0, 3.3, 0.0), 3.3),
        Case((60.0, 3.3, 0.0), 1.98, "본문 12절"),
        Case((35.0, 3.3, 0.0), 1.155, "본문 16절"),
        Case((50.0, 5.0, 1.0), 3.0, "LOW가 0V가 아니면"),
        Case((25.0, 3.3, 0.2), 0.975),
        Case((120.0, 3.3, 0.0), REJECT),
        Case((-5.0, 3.3, 0.0), REJECT),
        Case((50.0, 0.0, 3.3), REJECT, "HIGH가 LOW보다 낮다"),
        Case((NAN, 3.3, 0.0), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
