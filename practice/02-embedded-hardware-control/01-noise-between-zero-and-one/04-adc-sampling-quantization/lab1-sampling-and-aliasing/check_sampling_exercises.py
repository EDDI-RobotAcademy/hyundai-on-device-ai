"""Lab 1 연습 문제 점검기.

사용: python3 check_sampling_exercises.py [--file sampling_exercises.py]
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
sys.path.insert(0, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402

DEFAULT_FILE = HERE / "sampling_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)


def cosines(frequency: float, rate: float, count: int) -> list[float]:
    return [math.cos(2 * math.pi * frequency * index / rate) for index in range(count)]


SPECIFICATIONS = (
    FunctionSpecification("sample_period_seconds", (
        Case((10.0,), 0.1, "본문 04절: 10Hz → 0.1초"),
        Case((100.0,), 0.01),
        Case((1000.0,), 0.001),
        Case((44100.0,), 1 / 44100, "오디오"),
        Case((0.5,), 2.0, "2초에 한 번"),
        Case((0.0,), REJECT),
        Case((-10.0,), REJECT),
        Case((NAN,), REJECT),
    )),
    FunctionSpecification("cosine_samples", (
        Case((2.0, 10.0, 6), cosines(2, 10, 6), "본문 23절: 2Hz를 10Hz로"),
        Case((8.0, 10.0, 6), cosines(8, 10, 6), "본문 23절: 8Hz도 같은 값"),
        Case((1.0, 4.0, 4), cosines(1, 4, 4), "한 주기에 네 점"),
        Case((0.0, 10.0, 3), [1.0, 1.0, 1.0], "0Hz는 늘 1"),
        Case((2.0, 10.0, 0), [], "count 0"),
        Case((2.0, 10.0, 1), [1.0], "t = 0 한 점"),
        Case((2.0, 0.0, 3), REJECT, "샘플링 0Hz"),
        Case((-2.0, 10.0, 3), REJECT),
        Case((2.0, 10.0, -1), REJECT),
        Case((2.0, 10.0, 3.0), REJECT, "count가 실수"),
        Case((2.0, 10.0, True), REJECT, "count가 bool"),
        Case((INFINITY, 10.0, 3), REJECT),
    )),
    FunctionSpecification("satisfies_nyquist", (
        Case((100.0, 40.0), True, "본문 07절: 40Hz에는 80Hz보다 빠르게"),
        Case((80.0, 40.0), False, "정확히 두 배는 부족"),
        Case((80.1, 40.0), True),
        Case((10.0, 8.0), False, "본문 06절: 8Hz를 10Hz로"),
        Case((10.0, 2.0), True),
        Case((10.0, 0.0), True, "직류"),
        Case((0.0, 1.0), REJECT),
        Case((10.0, -1.0), REJECT),
        Case((NAN, 1.0), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
