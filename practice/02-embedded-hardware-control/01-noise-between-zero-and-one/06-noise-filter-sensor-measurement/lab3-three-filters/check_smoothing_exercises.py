"""Lab 3 연습 문제 점검기.

사용: python3 check_smoothing_exercises.py [--file smoothing_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402

DEFAULT_FILE = HERE / "smoothing_exercises.py"
NAN = float("nan")
REJECT = ExpectedError(ValueError)
STEP = [25.0, 25.0, 25.0, 27.0, 27.0, 27.0]


def unchanged(arguments: tuple, expected: object, note: str = "") -> Case:
    """인자로 받은 list를 바꾸지 않았는지도 확인한다."""
    return Case(arguments, expected, note, arguments_after=arguments)


SPECIFICATIONS = (
    FunctionSpecification("moving_average", (
        unchanged(([24, 25, 26, 30], 3), [24.0, 24.5, 25.0, 27.0], "앞부분은 있는 만큼"),
        Case((list(STEP), 3), [25.0, 25.0, 25.0, 77 / 3, 79 / 3, 27.0], "계단을 늦게 따라간다"),
        Case(([25.0, 25.2, 47.0], 3), [25.0, 25.1, 97.2 / 3], "본문 10절: 튐이 평균을 끈다"),
        Case(([1.0, 2.0, 3.0], 1), [1.0, 2.0, 3.0], "window 1 = 원본"),
        Case(([1.0, 2.0, 3.0], 10), [1.0, 1.5, 2.0], "window가 길이보다 길다"),
        Case(([], 3), [], "빈 목록"),
        Case(([1.0, 2.0], 0), REJECT),
        Case(([1.0, 2.0], 2.0), REJECT, "window가 실수"),
        Case(([1.0, 2.0], True), REJECT, "window가 bool"),
        Case(([1.0, NAN], 2), REJECT),
    )),
    FunctionSpecification("moving_median", (
        unchanged(([25.0, 25.2, 47.0, 25.1], 3), [25.0, 25.1, 25.2, 25.2], "튐을 무시한다"),
        Case(([3.0, 1.0, 2.0], 3), [3.0, 2.0, 2.0], "정렬한 뒤 가운데"),
        Case(([25.0, 29.0, 29.0, 25.0, 25.0], 5), [25.0, 27.0, 29.0, 27.0, 25.0], "짝수 개는 가운데 둘의 평균"),
        Case(([25.0, 25.0, 25.0, 29.0, 29.0, 25.0, 25.0, 25.0], 5), [25.0, 25.0, 25.0, 25.0, 25.0, 25.0, 25.0, 25.0],
             "진짜 2샘플 사건도 지운다"),
        Case((list(STEP), 3), [25.0, 25.0, 25.0, 25.0, 27.0, 27.0]),
        Case(([5], 1), [5.0], "결과는 float"),
        Case(([], 5), []),
        Case(([1.0, 2.0], -1), REJECT),
        Case(([1.0, 2.0], True), REJECT),
        Case(([1.0, True], 2), REJECT, "값이 bool"),
    )),
    FunctionSpecification("exponential_moving_average", (
        unchanged(([25, 27, 27], 0.5), [25.0, 26.0, 26.5]),
        Case((list(STEP), 0.2), [25.0, 25.0, 25.0, 25.4, 25.72, 25.976], "α 0.2: 26°C에 아직 못 닿는다"),
        Case(([25.0, 47.0, 25.0], 0.2), [25.0, 29.4, 28.52], "튐이 다음 값에도 남는다"),
        Case(([1.0, 2.0, 3.0], 1.0), [1.0, 2.0, 3.0], "α 1 = 원본"),
        Case(([7.0], 0.3), [7.0], "첫 출력은 첫 측정값"),
        Case(([], 0.2), []),
        Case(([1.0, 2.0], 0.0), REJECT, "α 0은 영원히 바뀌지 않는다"),
        Case(([1.0, 2.0], 1.5), REJECT),
        Case(([1.0, 2.0], NAN), REJECT),
        Case(([1.0, 2.0], True), REJECT),
        Case(([1.0, NAN], 0.2), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
