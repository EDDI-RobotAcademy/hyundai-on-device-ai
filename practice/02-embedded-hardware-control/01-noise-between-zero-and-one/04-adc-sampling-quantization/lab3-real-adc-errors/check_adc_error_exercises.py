"""Lab 3 연습 문제 점검기.

사용: python3 check_adc_error_exercises.py [--file adc_error_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                                                               # error_model
sys.path.insert(1, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402
from error_model import CodeRange  # noqa: E402

DEFAULT_FILE = HERE / "adc_error_exercises.py"
NAN = float("nan")
REJECT = ExpectedError(ValueError)
LECTURE_READINGS = [2046, 2051, 2048, 2045]   # 본문 17절


def statistics_of(codes: list[int]) -> tuple[float, float]:
    mean = sum(codes) / len(codes)
    return (mean, math.sqrt(sum((code - mean) ** 2 for code in codes) / len(codes)))


def line_through(low_code: int, low_volts: float, high_code: int, high_volts: float) -> tuple[float, float]:
    slope = (high_volts - low_volts) / (high_code - low_code)
    return (slope, low_volts - slope * low_code)


def list_case(codes: list, expected: object, note: str = "") -> Case:
    """인자 리스트가 그대로인지도 확인한다."""
    return Case((list(codes),), expected, note, arguments_after=(list(codes),))


SPECIFICATIONS = (
    FunctionSpecification("reading_statistics", (
        list_case(LECTURE_READINGS, statistics_of(LECTURE_READINGS), "본문 17절의 네 값"),
        list_case([2048, 2048, 2048], (2048.0, 0.0), "흔들림 없음"),
        list_case([100, 102], (101.0, 1.0), "N으로 나눈다 (N - 1이 아니다)"),
        list_case([7], (7.0, 0.0), "하나"),
        list_case([0, 4095, 0, 4095], statistics_of([0, 4095, 0, 4095])),
        list_case([], REJECT, "빈 리스트"),
        list_case([2048, 2048.5], REJECT, "실수 코드"),
        list_case([2048, True], REJECT, "bool 코드"),
    )),
    FunctionSpecification("classify_code", (
        Case((4095, 12), CodeRange.AT_FULL_SCALE, "본문 15절: 4095에 붙음"),
        Case((0, 12), CodeRange.AT_ZERO),
        Case((2048, 12), CodeRange.IN_RANGE),
        Case((4094, 12), CodeRange.IN_RANGE, "최대 바로 아래"),
        Case((1, 12), CodeRange.IN_RANGE),
        Case((255, 8), CodeRange.AT_FULL_SCALE, "8비트 최대"),
        Case((4096, 12), REJECT, "12비트에 4096은 없다"),
        Case((-1, 12), REJECT),
        Case((10, 0), REJECT, "0비트"),
        Case((10.0, 12), REJECT, "실수 코드"),
    )),
    FunctionSpecification("two_point_calibration", (
        Case((406, 0.3, 3657, 3.0), line_through(406, 0.3, 3657, 3.0), "Lab 3 예시 ADC를 0.3V·3.0V로 보정"),
        Case((0, 0.0, 4096, 3.3), (3.3 / 4096, 0.0), "이상적 ADC: 기울기 = LSB, 오프셋 0"),
        Case((100, 0.1, 200, 0.2), line_through(100, 0.1, 200, 0.2)),
        Case((410, 0.33, 2052, 1.65), line_through(410, 0.33, 2052, 1.65)),
        Case((200, 1.0, 200, 2.0), REJECT, "두 코드가 같으면 기울기를 정할 수 없다"),
        Case((300, 2.0, 200, 1.0), REJECT, "순서가 뒤집힘"),
        Case((100, 2.0, 200, 1.0), REJECT, "코드는 오르는데 전압은 내려감"),
        Case((-5, 0.0, 200, 1.0), REJECT, "음수 코드"),
        Case((100, NAN, 200, 1.0), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
