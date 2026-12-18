"""Lab 3 연습 문제 점검기.

사용: python3 check_output_exercises.py [--file output_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (모듈 1 · 1차시 공통 점검기)

DEFAULT_FILE = HERE / "output_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("led_current_amps", (
        Case((3.3, 2.0, 330.0), 1.3 / 330, "본문 11절: 3.94mA"),
        Case((3.3, 3.0, 330.0), 0.3 / 330, "Vf 3.0V LED (가정)"),
        Case((3.3, 2.0, 100.0), 0.013),
        Case((5.0, 2.0, 1000.0), 0.003),
        Case((3.3, 3.3, 330.0), 0.0, "Vf = 전원: 켜지지 않음"),
        Case((3.3, 3.6, 330.0), 0.0, "Vf > 전원: 음수 전류가 아니다"),
        Case((3.3, 2.0, 0.0), REJECT, "저항 없음"),
        Case((0.0, 2.0, 330.0), REJECT),
        Case((3.3, -2.0, 330.0), REJECT),
        Case((NAN, 2.0, 330.0), REJECT),
        Case((3.3, 2.0, True), REJECT, "bool"),
    )),
    FunctionSpecification("divider_output_volts", (
        Case((5.0, 10000.0, 15000.0), 3.0, "5V → 3.0V"),
        Case((5.0, 10000.0, 20000.0), 5.0 * 2 / 3, "3.33V: 3.3V를 살짝 넘는다"),
        Case((5.0, 1000.0, 2000.0), 5.0 * 2 / 3, "비율만 같으면 같은 전압"),
        Case((3.3, 10000.0, 10000.0), 1.65),
        Case((0.0, 10000.0, 15000.0), 0.0),
        Case((5.0, 0.0, 15000.0), REJECT),
        Case((5.0, 10000.0, 0.0), REJECT),
        Case((-5.0, 10000.0, 15000.0), REJECT),
        Case((5.0, INFINITY, 15000.0), REJECT),
        Case((False, 10000.0, 15000.0), REJECT, "bool"),
    )),
    FunctionSpecification("open_drain_line_level", (
        Case(([False, False],), 1, "아무도 안 당김 → 풀업", arguments_after=([False, False],)),
        Case(([False, True],), 0),
        Case(([True, True],), 0, "둘 다 당겨도 충돌이 아니다"),
        Case(([True],), 0),
        Case(([],), 1, "장치 없음 → 풀업"),
        Case(([False] * 5 + [True],), 0, "여섯 번째 장치"),
        Case(([0, 1],), REJECT, "정수"),
        Case(([False, None],), REJECT),
        Case((["low"],), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
