"""Lab 1 연습 문제 점검기.

사용: python3 check_pixels.py [--file pixel_exercises.py]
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
DEFAULT_FILE = HERE / "pixel_exercises.py"


def pixels(rows: list, dtype: type = np.uint8) -> np.ndarray:
    return np.array(rows, dtype=dtype)


def unchanged_case(arguments: tuple, expected: object, note: str = "") -> Case:
    """반환값과 함께, 호출 뒤에도 넘긴 배열이 그대로인지 확인하는 사례."""
    return Case(arguments, expected, note, arguments_after=arguments)


def refused(arguments: tuple, note: str) -> Case:
    return Case(arguments, ExpectedError(ValueError), note)


def specifications() -> tuple[FunctionSpecification, ...]:
    gray = np.arange(24, dtype=np.uint8).reshape(4, 6)          # 높이 4, 너비 6
    color = np.arange(72, dtype=np.uint8).reshape(4, 6, 3)
    return (
        FunctionSpecification("crop_region", (
            unchanged_case((gray, 1, 2, 3, 2), pixels([[13, 14, 15], [19, 20, 21]]), "x=1, y=2에서 너비 3, 높이 2"),
            unchanged_case((color, 4, 0, 2, 1), pixels([[[12, 13, 14], [15, 16, 17]]]), "컬러: (높이, 너비, 채널)"),
            unchanged_case((gray, 0, 0, 6, 4), gray.copy(), "이미지 전체"),
            refused((gray, 4, 0, 3, 2), "오른쪽 밖 (x+width=7 > 6): 슬라이스는 조용히 잘라 버린다"),
            refused((gray, 0, 3, 2, 2), "아래쪽 밖 (y+height=5 > 4)"),
            refused((gray, -1, 0, 2, 2), "음수 좌표: 슬라이스에서는 뒤에서부터 센다"),
            refused((gray, 0, 0, 0, 2), "너비 0"),
        )),
        FunctionSpecification("swap_red_blue", (
            unchanged_case((pixels([[[40, 40, 200], [1, 2, 3]]]),), pixels([[[200, 40, 40], [3, 2, 1]]]),
                           "빨간 차체의 BGR → RGB"),
            unchanged_case((pixels([[[200, 40, 40]]]),), pixels([[[40, 40, 200]]]), "RGB → BGR도 같은 연산"),
            refused((gray,), "흑백(2차원)은 채널이 없다"),
            refused((pixels([[[1, 2, 3, 4]]]),), "채널 4개"),
        )),
        FunctionSpecification("brighten", (
            unchanged_case((pixels([[250, 5, 128]]), 10), pixels([[255, 15, 138]]), "250+10은 4가 아니라 255"),
            unchanged_case((pixels([[250, 5, 128]]), -10), pixels([[240, 0, 118]]), "5-10은 251이 아니라 0"),
            unchanged_case((pixels([[[250, 0, 100]]]), 10), pixels([[[255, 10, 110]]]), "컬러도 같다"),
            unchanged_case((pixels([[0, 128, 255]]), 300), pixels([[255, 255, 255]]), "amount가 255보다 크다"),
            unchanged_case((pixels([[0, 128, 255]]), -300), pixels([[0, 0, 0]]), "amount가 -255보다 작다"),
            refused((pixels([[250]], np.int16), 10), "uint8이 아니다"),
        )),
        FunctionSpecification("bright_mask", (
            unchanged_case((pixels([[124, 125, 126]]), 125), pixels([[0, 0, 255]]), "본문 10절: 125는 125보다 크지 않다"),
            unchanged_case((pixels([[0, 1], [2, 0]]), 0), pixels([[0, 255], [255, 0]]), "결과는 0과 255 (True/False가 아니다)"),
            unchanged_case((pixels([[255, 254]]), 255), pixels([[0, 0]]), "255보다 큰 값은 없다"),
            refused((color, 125), "컬러 배열"),
            refused((gray, 256), "threshold > 255"),
            refused((gray, -1), "threshold < 0"),
        )),
    )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="이미지 배열 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, specifications())


if __name__ == "__main__":
    sys.exit(main())
