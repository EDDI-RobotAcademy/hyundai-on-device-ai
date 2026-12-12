"""Lab 4 연습 문제 점검기.

사용: python3 check_load_exercises.py [--file load_exercises.py]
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

DEFAULT_FILE = HERE / "load_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("led_current_amperes", (
        Case((3.3, 2.0, 330.0), 1.3 / 330, "본문 09절: 약 3.94 mA"),
        Case((3.3, 2.0, 1000.0), 0.0013),
        Case((5.0, 2.0, 330.0), 3.0 / 330),
        Case((3.3, 3.0, 100.0), 0.003, "순방향 전압이 높은 LED"),
        Case((3.3, 3.3, 330.0), REJECT, "전압 차이 0"),
        Case((3.3, 3.5, 330.0), REJECT, "공급 전압이 더 낮다"),
        Case((3.3, 2.0, 0.0), REJECT, "저항 없음"),
        Case((3.3, 2.0, -330.0), REJECT),
        Case((NAN, 2.0, 330.0), REJECT),
    )),
    FunctionSpecification("servo_duty_percent", (
        Case((0.001, 0.020), 5.0, "본문 19절"),
        Case((0.0015, 0.020), 7.5),
        Case((0.002, 0.020), 10.0),
        Case((0.0015, 0.010), 15.0, "주기가 바뀌면 듀티비도 바뀐다 (펄스 폭은 같다)"),
        Case((0.0, 0.020), 0.0, "펄스 없음"),
        Case((0.020, 0.020), 100.0),
        Case((0.025, 0.020), REJECT, "펄스가 주기보다 길다"),
        Case((0.001, 0.0), REJECT),
        Case((-0.001, 0.020), REJECT),
        Case((NAN, 0.020), REJECT),
    )),
    FunctionSpecification("duty_for_temperature", (
        Case((24.0,), 0.0, "본문 23절"),
        Case((28.0,), 0.25),
        Case((32.0,), 0.50),
        Case((38.0,), 0.80),
        Case((26.0,), 0.25, "경계는 위 단계"),
        Case((25.99,), 0.0),
        Case((30.0,), 0.50),
        Case((35.0,), 0.80),
        Case((-10.0,), 0.0),
        Case((NAN,), REJECT, "센서 값 없음을 0%로 숨기지 않는다"),
        Case((INFINITY,), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
