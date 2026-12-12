"""Lab 2 연습 문제 점검기.

사용: python3 check_timing.py [--file timing_exercises.py]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)

HERE = Path(__file__).resolve().parent
DEFAULT_FILE = HERE / "timing_exercises.py"


def unchanged_case(arguments: tuple, expected: object, note: str = "") -> Case:
    return Case(arguments, expected, note, arguments_after=arguments)


def refused(arguments: tuple, note: str) -> Case:
    return Case(arguments, ExpectedError(ValueError), note)


def specifications() -> tuple[FunctionSpecification, ...]:
    return (
        FunctionSpecification("serial_fps_limit", (
            Case((50,), 20.0, "본문 22절: 1000 ÷ 50"),
            Case((33.3,), 30.0, "30.03 → 30.0"),
            Case((12.5,), 80.0, ""),
            Case((300,), 3.3, "3.33 → 3.3"),
            refused((0,), "0 ms"),
            refused((-5,), "음수"),
        )),
        FunctionSpecification("measured_fps", (
            unchanged_case(([0, 50, 100, 150],), 20.0, "4장이 150 ms에 끝남: 간격은 3개"),
            unchanged_case(([1000, 1033, 1067, 1100],), 30.0, "시작이 0이 아니어도 된다"),
            unchanged_case(([0, 30, 70, 100, 400],), 10.0, "마지막에 한 번 300 ms 멈춤: 평균은 숨긴다"),
            refused(([5],), "시각 하나로는 간격이 없다"),
            refused(([0, 50, 50, 100],), "같은 시각 두 번"),
            refused(([0, 60, 40],), "시각이 거꾸로"),
        )),
        FunctionSpecification("latencies_ms", (
            unchanged_case(([0, 33, 67], [50, 100, 150]), [50, 67, 83], "줄을 서면 지연이 점점 커진다"),
            unchanged_case(([0, 33], [0, 33]), [0, 0], "지연 0도 가능하다 (기록상)"),
            unchanged_case(([], []), [], "빈 기록"),
            refused(([0, 33], [50]), "길이가 다름"),
            refused(([100], [90]), "촬영보다 먼저 보였다: 시계가 다르거나 기록이 틀렸다"),
        )),
        FunctionSpecification("dropped_frames", (
            unchanged_case(([0, 1, 3, 4, 7], 8), [2, 5, 6], ""),
            unchanged_case(([0, 1, 2], 3), [], "빠진 프레임 없음"),
            unchanged_case(([], 3), [0, 1, 2], "하나도 처리하지 못함"),
            unchanged_case(([2], 3), [0, 1], "처음 프레임도 빠질 수 있다"),
            refused(([0, 2, 2], 3), "같은 번호 두 번"),
            refused(([0, 3], 3), "범위 밖 (0~2)"),
            refused(([2, 1], 3), "증가 순서가 아님"),
            refused(([-1, 0], 3), "음수 번호"),
        )),
    )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FPS·지연 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, specifications())


if __name__ == "__main__":
    sys.exit(main())
