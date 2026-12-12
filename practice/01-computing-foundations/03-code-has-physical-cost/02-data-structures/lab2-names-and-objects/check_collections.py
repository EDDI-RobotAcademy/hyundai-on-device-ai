"""Lab 2 연습 문제 점검기.

사용: python3 check_collections.py [--file collection_exercises.py]
반환값과 자료형, 그리고 **호출 뒤 넘긴 리스트의 모습**("인자 다름")을 확인한다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import Case, FunctionSpecification, run_checker  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)

DEFAULT_FILE = Path(__file__).resolve().parent / "collection_exercises.py"

CAR = {"label": "car", "confidence": 0.92}
PERSON = {"label": "person", "confidence": 0.88}
SLOW_CAR = {"label": "car", "confidence": 0.76}
BIKE = {"label": "bike", "confidence": 0.81}
LECTURE_DETECTIONS = [CAR, PERSON, SLOW_CAR]   # 본문 20절


def unchanged_case(arguments: tuple, expected: object, note: str = "") -> Case:
    """반환값과 함께, 호출 뒤에도 넘긴 인자가 그대로인지 확인하는 사례."""
    return Case(arguments, expected, note, arguments_after=arguments)


SPECIFICATIONS = (
    FunctionSpecification("count_labels", (
        unchanged_case((LECTURE_DETECTIONS,), {"car": 2, "person": 1}, "본문 20절"),
        unchanged_case(([BIKE, CAR, BIKE, BIKE],), {"bike": 3, "car": 1}),
        unchanged_case(([],), {}, "빈 목록이면 빈 딕셔너리"),
    )),
    FunctionSpecification("unique_labels", (
        unchanged_case((LECTURE_DETECTIONS,), ["car", "person"], "본문 20절"),
        unchanged_case(([PERSON, CAR, BIKE, CAR],), ["bike", "car", "person"], "정렬된 리스트 (set이 아니다)"),
        unchanged_case(([],), []),
    )),
    FunctionSpecification("sensor_unit", (
        unchanged_case(({"name": "IMU", "unit": "m/s²", "value": 9.8},), "m/s²", "본문 11절 상황 C"),
        unchanged_case(({"name": "temperature", "value": 27},), "단위 미설정", "없는 키: KeyError가 나면 안 된다"),
        unchanged_case(({"unit": "°C"},), "°C"),
    )),
    FunctionSpecification("add_detection", (
        Case(([], "car", 0.9), 1, "빈 리스트에 추가",
             arguments_after=([{"label": "car", "confidence": 0.9}], "car", 0.9)),
        Case(([PERSON], "car", 0.92), 2, "본문 23절처럼: 추가한 뒤의 개수",
             arguments_after=([PERSON, CAR], "car", 0.92)),
        Case(([CAR, PERSON], "bike", 0.81), 3, "끝에 추가한다",
             arguments_after=([CAR, PERSON, BIKE], "bike", 0.81)),
    )),
    FunctionSpecification("without_label", (
        unchanged_case((LECTURE_DETECTIONS, "car"), [PERSON], "받은 리스트에서 지우면 안 된다"),
        unchanged_case(([CAR, SLOW_CAR, PERSON], "car"), [PERSON], "연속된 car: 반복 중 remove하면 하나가 남는다"),
        unchanged_case(([PERSON, BIKE], "car"), [PERSON, BIKE], "지울 것이 없을 때"),
        unchanged_case(([], "car"), []),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="컬렉션 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
