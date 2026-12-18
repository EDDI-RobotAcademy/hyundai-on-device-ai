"""Lab 4 연습 문제 점검기.

사용: python3 check_timing_exercises.py [--file timing_exercises.py]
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

DEFAULT_FILE = HERE / "timing_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("drift_seconds", (
        Case((20.0, 86400.0), 1.728, "본문 14절: 20ppm, 하루"),
        Case((20.0, 3600.0), 0.072, "1시간"),
        Case((-50.0, 3600.0), -0.18, "느린 클록은 음수"),
        Case((20.0, 0.0), 0.0),
        Case((10000.0, 86400.0), 864.0, "1% 오차"),
        Case((20.0, 0.01), 2e-7, "10ms 주기 하나: 0.2µs"),
        Case((20.0, -1.0), REJECT, "음의 경과 시간"),
        Case((NAN, 86400.0), REJECT),
        Case((20.0, INFINITY), REJECT),
        Case((True, 86400.0), REJECT, "bool"),
    )),
    FunctionSpecification("deadline_slack_seconds", (
        Case((0.010, [0.002, 0.001, 0.001, 0.001]), 0.005, "본문 15절: 5ms 남음", arguments_after=(0.010, [0.002, 0.001, 0.001, 0.001])),
        Case((0.010, [0.009, 0.001, 0.001, 0.001]), -0.002, "통신 대기 → 2ms 초과"),
        Case((0.010, [0.010]), 0.0, "딱 맞음"),
        Case((0.010, [0.0]), 0.010),
        Case((0.001, [0.0002] * 5), 0.0),
        Case((0.010, []), REJECT, "단계 없음"),
        Case((0.0, [0.001]), REJECT, "기한 0"),
        Case((0.010, [0.002, -0.001]), REJECT, "음의 처리 시간"),
        Case((0.010, [NAN]), REJECT),
        Case((NAN, [0.001]), REJECT),
    )),
    FunctionSpecification("interval_spread_seconds", (
        Case(([0.0, 0.010, 0.020, 0.030],), (0.010, 0.0), "흔들림 없음", arguments_after=([0.0, 0.010, 0.020, 0.030],)),
        Case(([0.0, 0.0098, 0.0200, 0.0299],), (0.0299 / 3, 0.0004), "9.8, 10.2, 9.9ms (본문 14절)"),
        Case(([1.0, 1.1, 1.3],), (0.15, 0.1)),
        Case(([5.0, 5.010, 5.020, 5.031, 5.040],), (0.01, 0.002)),
        Case(([0.0, 0.010],), REJECT, "시각 2개"),
        Case(([0.0, 0.010, 0.010],), REJECT, "같은 시각"),
        Case(([0.0, 0.020, 0.010],), REJECT, "시각이 줄어든다"),
        Case(([0.0, NAN, 0.020],), REJECT),
        Case(([0.0, 0.010, True],), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
