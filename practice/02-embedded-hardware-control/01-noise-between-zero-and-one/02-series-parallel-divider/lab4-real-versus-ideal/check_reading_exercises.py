"""Lab 4 연습 문제 점검기.

사용: python3 check_reading_exercises.py [--file reading_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                                                               # reading_model
sys.path.insert(1, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402
from reading_model import ReadingVerdict  # noqa: E402

DEFAULT_FILE = HERE / "reading_exercises.py"
NAN = float("nan")
REJECT = ExpectedError(ValueError)
WITHIN = ReadingVerdict.WITHIN_TOLERANCE
LOWER = ReadingVerdict.LOWER_THAN_EXPECTED
HIGHER = ReadingVerdict.HIGHER_THAN_EXPECTED
ZERO = ReadingVerdict.NEAR_ZERO
SUPPLY = ReadingVerdict.NEAR_SUPPLY
DIVIDER = (3.3, 10000.0, 10000.0, 5.0)   # Vin, 위, 아래, 허용오차: 범위 1.5675 ~ 1.7325V


def power_case(values: dict[str, tuple[float, float]], rating: float, expected: object, note: str) -> Case:
    """인자 딕셔너리가 그대로인지도 확인한다."""
    snapshot = {label: tuple(pair) for label, pair in values.items()}
    return Case((values, rating), expected, note, arguments_after=(snapshot, rating))


SPECIFICATIONS = (
    FunctionSpecification("divider_output_range_volts", (
        Case((3.3, 10000.0, 10000.0, 5.0), (3.3 * 9500 / 20000, 3.3 * 10500 / 20000), "본문 10절 회로, ±5%"),
        Case((3.3, 10000.0, 10000.0, 1.0), (3.3 * 9900 / 20000, 3.3 * 10100 / 20000), "±1%"),
        Case((3.3, 10000.0, 10000.0, 0.0), (1.65, 1.65), "허용오차 0"),
        Case((3.3, 10000.0, 4700.0, 5.0), (3.3 * 4465 / (10500 + 4465), 3.3 * 4935 / (9500 + 4935)),
             "같은 비율이 아니면 위·아래를 반대로 흔든다"),
        Case((0.0, 10000.0, 10000.0, 5.0), (0.0, 0.0), "전원 0V"),
        Case((3.3, 10000.0, 10000.0, 100.0), REJECT, "100%"),
        Case((3.3, 10000.0, 10000.0, -1.0), REJECT, "음수 허용오차"),
        Case((3.3, 0.0, 10000.0, 5.0), REJECT, "0Ω"),
        Case((-3.3, 10000.0, 10000.0, 5.0), REJECT, "음수 전원"),
        Case((3.3, 10000.0, 10000.0, NAN), REJECT, "nan 허용오차"),
    )),
    FunctionSpecification("classify_divider_reading", (
        Case((1.65, *DIVIDER), WITHIN, "계산 그대로"),
        Case((1.58, *DIVIDER), WITHIN, "허용오차 안"),
        Case((1.5675, *DIVIDER), WITHIN, "범위 경계"),
        Case((1.10, *DIVIDER), LOWER, "본문 13절: 10kΩ 부하"),
        Case((1.80, *DIVIDER), HIGHER),
        Case((0.0, *DIVIDER), ZERO, "위쪽 경로 단절"),
        Case((0.06, *DIVIDER), ZERO, "Vin의 2%(0.066V) 아래"),
        Case((0.07, *DIVIDER), LOWER, "2%를 조금 넘는다"),
        Case((3.3, *DIVIDER), SUPPLY, "GND 쪽 단절"),
        Case((3.25, *DIVIDER), SUPPLY, "Vin의 98% 이상"),
        Case((0.0327, 3.3, 10000.0, 100.0, 1.0), WITHIN, "범위가 0V 근처면 범위 판정이 먼저다"),
        Case((-1.65, *DIVIDER), REJECT, "음수: 리드를 바꿔 꼈다"),
        Case((NAN, *DIVIDER), REJECT),
        Case((1.0, 0.0, 10000.0, 10000.0, 5.0), REJECT, "전원 0V"),
    )),
    FunctionSpecification("elements_over_rating", (
        power_case({"R1": (5.0, 0.005), "R2": (12.0, 0.03)}, 0.25, ["R2"], "25mW, 360mW"),
        power_case({"R2": (12.0, 0.03), "R1": (16.0, 0.016)}, 0.25, ["R1", "R2"], "이름순"),
        power_case({"R1": (0.5, 0.5)}, 0.25, [], "정확히 정격은 넘지 않는다"),
        power_case({"R1": (12.0, -0.03)}, 0.25, ["R1"], "전류를 반대 방향 기준으로 잰 값 (|V × I|)"),
        power_case({}, 0.25, [], "빈 회로"),
        power_case({"R1": (5.0, 0.005)}, 0.0, REJECT, "정격 0W"),
        power_case({"R1": (NAN, 0.005)}, 0.25, REJECT, "nan 전압"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
