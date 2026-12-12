"""Lab 4 연습 문제 점검기.

사용: python3 check_decision_exercises.py [--file decision_exercises.py]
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

DEFAULT_FILE = HERE / "decision_exercises.py"
NAN = float("nan")
REJECT = ExpectedError(ValueError)
CHATTER = [29.9, 30.1, 29.8, 30.2]


def unchanged(arguments: tuple, expected: object, note: str = "") -> Case:
    """인자로 받은 list를 바꾸지 않았는지도 확인한다."""
    return Case(arguments, expected, note, arguments_after=arguments)


SPECIFICATIONS = (
    FunctionSpecification("count_transitions", (
        unchanged(([False, True, False, True],), 3, "본문 14절의 채터링"),
        Case(([False, False, True, True, True],), 1),
        Case(([True, False],), 1, "ON → OFF도 센다"),
        Case(([True, True, True],), 0),
        Case(([True],), 0),
        Case(([],), 0, "빈 목록"),
        Case(([False, True] * 5,), 9),
        Case(([0, 1, 0],), REJECT, "0과 1은 bool이 아니다"),
        Case(([False, None],), REJECT),
    )),
    FunctionSpecification("hysteresis_states", (
        unchanged((list(CHATTER), 30.4, 29.6), [False, False, False, False], "본문 15절: 띠 안에서는 켜지지 않는다"),
        Case(([30.5, 30.0, 29.6, 30.0], 30.4, 29.6), [True, True, False, False], "29.6 '이하'에서 꺼진다"),
        Case(([30.4, 29.7, 29.61], 30.4, 29.6), [True, True, True], "30.4 '이상'에서 켜진다"),
        Case(([30.39, 30.41, 29.59, 30.39], 30.4, 29.6), [False, True, False, False]),
        Case(([31, 29, 31, 29], 30.4, 29.6), [True, False, True, False], "띠를 넘나들면 매번 바뀐다"),
        Case(([], 30.4, 29.6), []),
        Case((list(CHATTER), 30.0, 30.0), REJECT, "켜는 기준 = 끄는 기준"),
        Case((list(CHATTER), 29.6, 30.4), REJECT, "기준을 거꾸로"),
        Case(([30.0, NAN], 30.4, 29.6), REJECT),
        Case((list(CHATTER), NAN, 29.6), REJECT),
    )),
    FunctionSpecification("acceleration_g", (
        Case((0x40, 0x00), 1.0, "+1g (16384)"),
        Case((0xC0, 0x00), -1.0, "-1g (-16384)"),
        Case((0x00, 0x00), 0.0),
        Case((0xFF, 0xFF), -1 / 16384, "65535 → -1"),
        Case((0x7F, 0xFF), 32767 / 16384, "가장 큰 양수"),
        Case((0x80, 0x00), -2.0, "32768 → -32768"),
        Case((0x00, 0x10), 16 / 16384, "하위 바이트만"),
        Case((0x40, 0x08), 16392 / 16384),
        Case((256, 0), REJECT),
        Case((0, -1), REJECT),
        Case((64.0, 0), REJECT, "실수"),
        Case((True, 0), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
