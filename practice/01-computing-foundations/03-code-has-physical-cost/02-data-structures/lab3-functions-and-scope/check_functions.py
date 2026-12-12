"""Lab 3 연습 문제 점검기.

사용: python3 check_functions.py [--file function_exercises.py]
- 사례는 위에서부터 **차례로 같은 파일에** 실행한다. 그래서 기본값 리스트를 여러 호출이 함께 쓰면 드러난다.
- print만 하고 return하지 않으면 None이 나온다는 것을 알려 준다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import Case, FunctionSpecification, run_checker  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)

DEFAULT_FILE = Path(__file__).resolve().parent / "function_exercises.py"

CAR = {"label": "car", "confidence": 0.92}
PERSON = {"label": "person", "confidence": 0.88}
SLOW_CAR = {"label": "car", "confidence": 0.76}


def unchanged_case(arguments: tuple, expected: object, note: str = "") -> Case:
    """반환값과 함께, 호출 뒤에도 넘긴 인자가 그대로인지 확인하는 사례."""
    return Case(arguments, expected, note, arguments_after=arguments)


SPECIFICATIONS = (
    FunctionSpecification("count_label", (
        unchanged_case(([CAR, PERSON, SLOW_CAR], "car"), 2, "본문 20절"),
        unchanged_case(([CAR, PERSON, SLOW_CAR], "person"), 1, "같은 함수, 다른 인자"),
        unchanged_case(([], "car"), 0, "빈 목록"),
    )),
    FunctionSpecification("make_detection", (
        Case(("car", 0.9), {"label": "car", "confidence": 0.9}),
        Case(("person",), {"label": "person", "confidence": 1.0}, "기본값 1.0 (float)"),
    )),
    FunctionSpecification("add_item", (
        Case(("car",), ["car"], "items를 주지 않은 첫 호출"),
        Case(("person",), ["person"], "두 번째 호출도 새 리스트: 기본값 리스트를 함께 쓰면 ['car', 'person']"),
        Case(("car", ["bike"]), ["bike", "car"], "준 리스트에 추가한다",
             arguments_after=("car", ["bike", "car"])),
    )),
    FunctionSpecification("half_resolution", (
        unchanged_case(((1920, 1080),), (960, 540)),
        unchanged_case(((1280, 720),), (640, 360)),
        unchanged_case(((641, 481),), (320, 240), "// 는 버림, / 를 쓰면 float"),
    )),
    FunctionSpecification("reading_range", (
        unchanged_case(([27, 31, 25, 29],), (25, 31), "받은 리스트를 정렬하면 안 된다"),
        unchanged_case(([30.5],), (30.5, 30.5), "하나뿐이면 최소와 최대가 같다"),
        unchanged_case(([],), None, "빈 리스트"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="함수 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
