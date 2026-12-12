"""Lab 2 연습 문제 점검기.

사용: python3 check_filters.py [--file filter_exercises.py]
반환한 배열의 shape·dtype·값과, 호출 뒤 넘긴 배열이 그대로인지("인자 다름")를 확인한다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

import numpy as np

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)

HERE = Path(__file__).resolve().parent
DEFAULT_FILE = HERE / "filter_exercises.py"


def pixels(rows: list, dtype: type = np.uint8) -> np.ndarray:
    return np.array(rows, dtype=dtype)


def unchanged_case(arguments: tuple, expected: object, note: str = "") -> Case:
    return Case(arguments, expected, note, arguments_after=arguments)


def refused(arguments: tuple, note: str) -> Case:
    return Case(arguments, ExpectedError(ValueError), note)


def shape_refusals() -> tuple[Case, ...]:
    """모든 함수에 공통: 흑백 2차원, 3×3 이상."""
    return (refused((np.zeros((4, 4, 3), dtype=np.uint8),), "컬러(3차원) 배열"),
            refused((np.zeros((2, 5), dtype=np.uint8),), "높이 2: 3×3 창이 들어가지 않는다"))


def specifications() -> tuple[FunctionSpecification, ...]:
    lecture = pixels([[30, 35, 45], [40, 240, 50], [50, 45, 40]])              # 본문 11절
    ramp = pixels([[10, 20, 30, 40], [50, 60, 70, 80], [90, 100, 110, 120], [130, 140, 150, 160]])
    salt = pixels([[0, 0, 0], [0, 255, 0], [0, 0, 0]])
    square = np.zeros((5, 5), dtype=np.uint8)
    square[1:4, 1:4] = 255
    return (
        FunctionSpecification("mean_filter_3x3", (
            unchanged_case((lecture,), pixels([[575 / 9]], np.float64), "본문 11절: 575 / 9"),
            unchanged_case((ramp,), pixels([[60.0, 70.0], [100.0, 110.0]], np.float64), "결과는 (h-2, w-2)"),
            unchanged_case((salt,), pixels([[255 / 9]], np.float64), "흰 점 하나는 28.3으로 퍼진다 (uint8로 더하면 순환)"),
            *shape_refusals(),
        )),
        FunctionSpecification("median_filter_3x3", (
            unchanged_case((lecture,), pixels([[45]]), "본문 11절의 9개: 정렬하면 다섯 번째가 45"),
            unchanged_case((ramp,), pixels([[60, 70], [100, 110]]), "고르게 변하면 평균과 같다"),
            unchanged_case((salt,), pixels([[0]]), "흰 점 하나는 사라진다 (본문 13절)"),
            *shape_refusals(),
        )),
        FunctionSpecification("horizontal_gradient", (
            unchanged_case((pixels([[10, 200, 30, 5]] * 3),), pixels([[20, -195]] * 3, np.int16),
                           "어두워지는 곳은 음수 (uint8로 빼면 61이 된다)"),
            unchanged_case((ramp,), pixels([[20, 20]] * 4, np.int16), "가로로 10씩 밝아지면 모두 20"),
            *shape_refusals(),
        )),
        FunctionSpecification("erode_3x3", (
            unchanged_case((square,), pixels([[0, 0, 0], [0, 255, 0], [0, 0, 0]]), "3×3 흰 사각형은 가운데 한 점만 남는다"),
            unchanged_case((np.full((4, 4), 255, dtype=np.uint8),), pixels([[255, 255], [255, 255]]), "모두 흰색"),
            unchanged_case((salt,), pixels([[0]]), "흰 점 하나는 사라진다"),
            refused((pixels([[0, 128, 255], [0, 0, 0], [255, 255, 255]]),), "0과 255가 아닌 값"),
            *shape_refusals(),
        )),
    )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="필터 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, specifications())


if __name__ == "__main__":
    sys.exit(main())
