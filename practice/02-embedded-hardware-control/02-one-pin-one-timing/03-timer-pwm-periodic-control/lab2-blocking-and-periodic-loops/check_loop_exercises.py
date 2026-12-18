"""Lab 2 연습 문제 점검기.

사용: python3 check_loop_exercises.py [--file loop_exercises.py]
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

DEFAULT_FILE = HERE / "loop_exercises.py"
REJECT = ExpectedError(ValueError)
LAST = 2 ** 32 - 1
EVERY_3 = [0, 3, 6, 9, 12, 15, 18, 21, 24]
STALLED = [0, 5, 35, 36, 37, 45]

SPECIFICATIONS = (
    FunctionSpecification("elapsed_ms", (
        Case((1500, 1000), 500),
        Case((100, LAST - 99), 200, "순환을 건넜다"),
        Case((0, LAST), 1, "최댓값 다음은 0"),
        Case((5, 5), 0),
        Case((1000, 1500), LAST + 1 - 500, "previous가 앞서면 거의 한 바퀴"),
        Case((LAST, 0), LAST),
        Case((-1, 0), REJECT, "음수"),
        Case((LAST + 1, 0), REJECT, "32비트를 넘음"),
        Case((10, True), REJECT, "bool"),
        Case((10.0, 5), REJECT, "실수"),
    )),
    FunctionSpecification("run_times_reset_to_now", (
        Case((EVERY_3, 10), [12, 24], "문서의 예", arguments_after=(EVERY_3, 10)),
        Case((STALLED, 10), [35, 45], "멈춘 뒤 한 번만"),
        Case(([0, 10, 20, 30], 10), [10, 20, 30], "딱 맞게 확인"),
        Case(([0, 4, 8], 10), [], "주기에 못 미침"),
        Case(([], 10), []),
        Case(([10, 10, 10], 10), [10], "같은 시각에 여러 번 확인"),
        Case(([0, 10], 0), REJECT, "주기 0"),
        Case(([5, 3], 10), REJECT, "오름차순이 아님"),
        Case(([0, -10], 10), REJECT, "음수"),
        Case(([0, 10], 10.0), REJECT, "실수 주기"),
    )),
    FunctionSpecification("run_times_add_period", (
        Case((EVERY_3, 10), [12, 21], "문서의 예", arguments_after=(EVERY_3, 10)),
        Case((STALLED, 10), [35, 36, 37, 45], "놓친 주기를 연달아"),
        Case(([0, 10, 20, 30], 10), [10, 20, 30]),
        Case(([0, 4, 8], 10), []),
        Case(([], 10), []),
        Case(([10, 10, 10], 10), [10], "같은 시각: previous가 10이 되어 다시 실행하지 않는다"),
        Case(([25, 25, 25], 10), [25, 25], "같은 시각에도 놓친 주기는 따라잡는다"),
        Case(([0, 10], 0), REJECT, "주기 0"),
        Case(([5, 3], 10), REJECT, "오름차순이 아님"),
        Case(([0, True], 10), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
