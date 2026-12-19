"""Lab 3 연습 문제 점검기.

사용: python3 check_i2c_exercises.py [--file i2c_exercises.py]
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

DEFAULT_FILE = HERE / "i2c_exercises.py"
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("address_byte", (
        Case((0x68, 0), 0xD0, "본문 13절 쓰기"),
        Case((0x68, 1), 0xD1, "본문 13절 읽기"),
        Case((0x69, 0), 0xD2, "AD0 HIGH"),
        Case((0x00, 0), 0x00),
        Case((0x7F, 1), 0xFF, "가장 큰 7비트 주소"),
        Case((0x48, 1), 0x91),
        Case((0xD0, 0), REJECT, "8비트 첫 바이트를 주소로 넘김"),
        Case((-1, 0), REJECT, "음수"),
        Case((0x68, 2), REJECT, "R/W는 0 또는 1"),
        Case((0x68, True), REJECT, "bool"),
    )),
    FunctionSpecification("split_address_byte", (
        Case((0xD1,), (0x68, 1), "본문 13절"),
        Case((0xD0,), (0x68, 0)),
        Case((0xD2,), (0x69, 0)),
        Case((0x91,), (0x48, 1)),
        Case((0x00,), (0x00, 0)),
        Case((0xFF,), (0x7F, 1)),
        Case((256,), REJECT, "한 바이트를 넘음"),
        Case((-1,), REJECT, "음수"),
        Case(("0xD0",), REJECT, "문자열"),
        Case((False,), REJECT, "bool"),
    )),
    FunctionSpecification("bus_level", (
        Case(([1, 1],), 1, "모두 놓음 → 풀업이 HIGH"),
        Case(([1, 0],), 0, "하나라도 당기면 LOW"),
        Case(([0, 1],), 0),
        Case(([0, 0],), 0),
        Case(([],), 1, "장치 없음 → 풀업"),
        Case(([1, 1, 1, 0],), 0, "여러 장치"),
        Case(([1],), 1),
        Case(([1, 2],), REJECT, "0·1이 아님"),
        Case(([1, True],), REJECT, "bool"),
        Case(([1, -1],), REJECT, "음수"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
