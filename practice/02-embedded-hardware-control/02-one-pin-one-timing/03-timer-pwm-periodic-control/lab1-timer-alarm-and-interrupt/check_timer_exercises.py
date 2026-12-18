"""Lab 1 연습 문제 점검기.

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
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("ticks_for_period", (
        Case((80_000_000, 80, 0.01), 10000, "본문 24절: 10ms"),
        Case((80_000_000, 80, 0.0001), 100, "본문 04절: 100µs"),
        Case((80_000_000, 80, 0.1), 100000, "본문 04절: 100ms"),
        Case((80_000_000, 8000, 0.1), 1000, "분주를 키우면 틱이 줄어든다"),
        Case((80_000_000, 1, 0.001), 80000, "분주 없음"),
        Case((80_000_000, 80, 1.5e-6), REJECT, "1.5틱: 반올림하지 않는다"),
        Case((80_000_000, 0, 0.01), REJECT, "분주 0"),
        Case((80_000_000, 80.0, 0.01), REJECT, "분주가 실수"),
        Case((80_000_000, True, 0.01), REJECT, "bool"),
        Case((80_000_000, 80, 0), REJECT, "시간 0"),
        Case((-80_000_000, 80, 0.01), REJECT, "음수 클록"),
    )),
    FunctionSpecification("counter_after", (
        Case((2500, 1000), 500, "2.5주기 뒤"),
        Case((1000, 1000), 0, "닿는 순간 0으로"),
        Case((999, 1000), 999),
        Case((0, 1000), 0),
        Case((7, 8), 7),
        Case((17, 8), 1),
        Case((5, 0), REJECT, "재시작 값 0"),
        Case((-1, 1000), REJECT, "음수 틱"),
        Case((2.5, 1000), REJECT, "실수"),
        Case((10, True), REJECT, "bool"),
    )),
    FunctionSpecification("isr_start_times", (
        Case(([0, 1000, 2000], 20), [0.0, 1000.0, 2000.0], "짧은 ISR", arguments_after=([0, 1000, 2000], 20)),
        Case(([0, 1000, 2000], 1200), [0.0, 1200.0, 2400.0], "긴 ISR: 시작이 밀린다"),
        Case(([0, 1000, 2000, 3000], 1000), [0.0, 1000.0, 2000.0, 3000.0], "딱 맞으면 밀리지 않는다"),
        Case(([0, 10, 500], 100), [0.0, 100.0, 500.0], "몰린 알람 뒤 여유가 생기면 다시 제때"),
        Case(([5, 5], 3), [5.0, 8.0], "같은 시각"),
        Case(([], 10), []),
        Case(([0, 1000], -1), REJECT, "음수 길이"),
        Case(([1000, 0], 10), REJECT, "오름차순이 아님"),
        Case(([0, True], 10), REJECT, "bool"),
        Case(([-5, 0], 10), REJECT, "음수 시각"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
