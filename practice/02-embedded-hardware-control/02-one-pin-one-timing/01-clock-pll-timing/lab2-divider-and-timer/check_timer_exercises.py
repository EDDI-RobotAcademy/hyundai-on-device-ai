"""Lab 2 연습 문제 점검기.

사용: python3 check_timer_exercises.py [--file timer_exercises.py]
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

DEFAULT_FILE = HERE / "timer_exercises.py"
NAN = float("nan")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("divided_hertz", (
        Case((8e6, 2), 4e6, "본문 06절 표"),
        Case((8e6, 4), 2e6),
        Case((80e6, 80), 1e6, "타이머 1MHz"),
        Case((1e6, 1000), 1000.0),
        Case((32768.0, 1), 32768.0, "분주 1은 그대로"),
        Case((8e6, 0), REJECT),
        Case((8e6, 2.0), REJECT, "실수 분주비"),
        Case((8e6, True), REJECT, "bool"),
        Case((0.0, 2), REJECT),
        Case((NAN, 2), REJECT),
    )),
    FunctionSpecification("alarm_period_seconds", (
        Case((80e6, 80, 1000), 0.001, "본문 20절: 1ms"),
        Case((80e6, 80, 3000), 0.003, "CPU 240MHz로 계산한 카운트"),
        Case((80e6, 1, 80000), 0.001, "분주 없이 80000번"),
        Case((32768.0, 1, 32768), 1.0, "32.768kHz로 1초"),
        Case((32768.0, 1, 33), 33 / 32768, "1ms에 가장 가까운 값"),
        Case((80e6, 80, 1), 1e-6, "1카운트"),
        Case((80e6, 80, 0), REJECT, "카운트 0"),
        Case((80e6, 0, 1000), REJECT),
        Case((80e6, 80, 1000.0), REJECT, "실수 카운트"),
        Case((-80e6, 80, 1000), REJECT),
        Case((80e6, 80, False), REJECT, "bool"),
    )),
    FunctionSpecification("alarm_counts_for", (
        Case((80e6, 80, 0.001), 1000, "본문 20절"),
        Case((240e6, 80, 0.001), 3000, "CPU 클록으로 잘못 계산"),
        Case((32768.0, 1, 0.001), 33, "32.768 → 33"),
        Case((32768.0, 1, 1.0), 32768),
        Case((80e6, 80, 0.0104), 10400),
        Case((1e6, 1, 2.4e-6), 2, "2.4 → 2"),
        Case((80e6, 80, 4e-7), REJECT, "1카운트(1µs)보다 짧다 → 0.4 → 0"),
        Case((80e6, 80, 0.0), REJECT),
        Case((80e6, 80, -0.001), REJECT),
        Case((80e6, 80, NAN), REJECT),
        Case((80e6, 0, 0.001), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
