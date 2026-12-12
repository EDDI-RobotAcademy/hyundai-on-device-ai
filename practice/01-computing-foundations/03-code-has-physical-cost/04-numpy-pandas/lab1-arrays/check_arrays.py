"""Lab 1 연습 문제 점검기.

사용: python3 check_arrays.py [--file array_exercises.py]
반환값의 값, 모양(shape), 자료형(dtype)과, 호출 뒤 넘긴 배열이 그대로인지("인자 다름")를 확인한다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

import numpy as np

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import Case, FunctionSpecification, run_checker  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)

DEFAULT_FILE = Path(__file__).resolve().parent / "array_exercises.py"

LECTURE_TABLE = np.array([[22, 24, 26], [30, 32, 34]])        # 본문 08절: 센서 2개 × 3번
SQUARE_TABLE = np.array([[10, 20, 30], [40, 50, 60], [70, 80, 90]])
LECTURE_READINGS = np.array([24, 31, 26, 38, 29])             # 본문 09절


def unchanged_case(arguments: tuple, expected: object, note: str = "") -> Case:
    """반환값과 함께, 호출 뒤에도 넘긴 배열이 그대로인지 확인하는 사례."""
    return Case(arguments, expected, note, arguments_after=arguments)


SPECIFICATIONS = (
    FunctionSpecification("frame_bytes", (
        Case((480, 640, 3, "uint8"), 921_600, "본문 22절: 640×480 컬러 uint8"),
        Case((480, 640, 3, "float32"), 3_686_400, "float32는 원소 하나가 4바이트"),
        Case((1080, 1920, 3, "float64"), 49_766_400, "Full HD float64"),
        Case((480, 640, 1, "uint8"), 307_200, "흑백 영상: 채널 1개"),
    )),
    FunctionSpecification("sensor_means", (
        unchanged_case((LECTURE_TABLE,), np.array([24.0, 32.0]), "본문 08절: 행(센서)마다"),
        unchanged_case((np.array([[1, 3], [5, 7], [9, 11]]),), np.array([2.0, 6.0, 10.0]), "센서 3개 × 2번: 결과 길이 3"),
        unchanged_case((np.array([[20.5, 21.5, 22.0, 24.0]]),), np.array([22.0]), "센서 1개"),
    )),
    FunctionSpecification("readings_at_or_above", (
        unchanged_case((LECTURE_READINGS, 30), np.array([31, 38]), "본문 09절"),
        unchanged_case((np.array([29, 30, 31]), 30), np.array([30, 31]), "경계값: 30 이상이면 포함"),
        unchanged_case((LECTURE_READINGS, 50), np.array([], dtype=np.int64), "없으면 빈 배열 (dtype은 그대로)"),
        unchanged_case((np.array([24.0, np.nan, 38.0]), 30), np.array([38.0]), "결측(nan)은 비교하면 False"),
    )),
    FunctionSpecification("count_at_or_above", (
        unchanged_case((np.array([[24, 31, 38], [29, 30, 22]]), 30), np.array([2, 1]), "센서마다 개수"),
        unchanged_case((LECTURE_TABLE, 30), np.array([0, 3]), "본문 08절 배열"),
        unchanged_case((np.array([[1, 2], [3, 4], [5, 6]]), 3), np.array([0, 2, 2]), "센서 3개 × 2번: 결과 길이 3"),
    )),
    FunctionSpecification("apply_offsets", (
        unchanged_case((np.array([[10, 20, 30], [40, 50, 60]]), np.array([1, 2])),
                       np.array([[11, 21, 31], [42, 52, 62]]), "센서 2개 × 3번"),
        unchanged_case((SQUARE_TABLE, np.array([1, 2, 3])),
                       np.array([[11, 21, 31], [42, 52, 62], [73, 83, 93]]), "정사각형: 방향이 틀려도 오류가 나지 않는다"),
        unchanged_case((np.array([[24.5, 25.0], [30.0, 31.5]]), np.array([-0.5, 1.0])),
                       np.array([[24.0, 24.5], [31.0, 32.5]]), "실수 보정값, 받은 배열은 그대로"),
    )),
    FunctionSpecification("normalize_pixels", (
        unchanged_case((np.array([[0, 255]], dtype=np.uint8),), np.array([[0.0, 1.0]], dtype=np.float32), "float32"),
        unchanged_case((np.array([[[0, 51, 102], [153, 204, 255]]], dtype=np.uint8),),
                       np.array([[[0.0, 0.2, 0.4], [0.6, 0.8, 1.0]]], dtype=np.float32), "컬러 영상: 모양 (1, 2, 3) 그대로"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NumPy 배열 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
