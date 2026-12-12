"""Lab 3 연습 문제 점검기.

사용: python3 check_loops.py [--file loop_exercises.py]
빈 목록, 경계값, 처음·마지막 위치, 끝내 없는 경우를 넣어 본다. 끝나지 않는 반복은 "무한 반복 의심"으로 알려 준다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab2-conditions-and-trace"))
from exercise_checker import Case, FunctionSpecification, run_checker  # noqa: E402  (Lab 2의 공통 점검기)

DEFAULT_FILE = Path(__file__).resolve().parent / "loop_exercises.py"

SPECIFICATIONS = (
    FunctionSpecification("count_label", (
        Case((["car", "person", "car", "bicycle"], "car"), 2, "본문 18절"),
        Case((["person", "person"], "car"), 0),
        Case(([], "car"), 0, "빈 목록"),
        Case((["Car", "car"], "car"), 1, "대문자는 다른 글자다"),
    )),
    FunctionSpecification("count_at_or_above", (
        Case(([27, 31, 35, 29], 30), 2, "본문 19절"),
        Case(([27, 31, 35], 30), 2, "본문 21절"),
        Case(([30, 30.0, 29.9], 30), 2, "경계값: 30 이상"),
        Case(([], 30), 0, "빈 목록"),
    )),
    FunctionSpecification("first_at_or_above", (
        Case(([27, 31, 35], 30), 1),
        Case(([30, 31], 30), 0, "첫 위치는 0"),
        Case(([20, 21, 40], 30), 2, "마지막 위치"),
        Case(([27, 28], 30), None, "없으면 None (0이 아니다: 0은 '첫 위치'라는 뜻이다)"),
        Case(([], 30), None, "빈 목록"),
    )),
    FunctionSpecification("sum_valid_readings", (
        Case(([1.5, None, 2.0],), 3.5),
        Case(([None, None],), 0.0, "값이 하나도 없으면 0.0 (float)"),
        Case(([],), 0.0, "빈 목록"),
        Case(([0.5, 0.25, None, 0.25],), 1.0),
    )),
    FunctionSpecification("checks_until_ready", (
        Case((["booting", "booting", "ready"],), 3),
        Case((["ready"],), 1, "첫 확인에서 준비됨"),
        Case((["booting", "ready", "ready"],), 2, "처음 만난 ready에서 멈춘다"),
        Case((["booting", "error"],), None, "끝내 없으면 None: 목록 끝에서 멈춰야 한다"),
        Case(([],), None, "빈 목록"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="반복문 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
