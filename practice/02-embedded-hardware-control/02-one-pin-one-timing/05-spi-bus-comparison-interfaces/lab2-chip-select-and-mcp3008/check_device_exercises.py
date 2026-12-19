"""Lab 2 연습 문제 점검기.

사용: python3 check_device_exercises.py [--file device_exercises.py]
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

DEFAULT_FILE = HERE / "device_exercises.py"
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("mcp3008_command", (
        Case((0,), [1, 128, 0], "본문 18절"),
        Case((1,), [1, 144, 0]),
        Case((5,), [1, 208, 0]),
        Case((7,), [1, 240, 0], "마지막 채널"),
        Case((8,), REJECT, "채널은 0~7"),
        Case((-1,), REJECT),
        Case((0.0,), REJECT, "정수가 아님"),
        Case((True,), REJECT, "bool"),
        Case(("0",), REJECT, "문자열"),
        Case((None,), REJECT),
    )),
    FunctionSpecification("mcp3008_code", (
        Case(([0x00, 0x02, 0x34],), 564, "본문 18절 가상 응답", arguments_after=([0x00, 0x02, 0x34],)),
        Case(([0x00, 0x00, 0x00],), 0),
        Case(([0x00, 0x03, 0xFF],), 1023, "가장 큰 코드"),
        Case(([0xFF, 0xFA, 0x34],), 564, "정해지지 않은 비트가 1로 읽힘: 아래 2비트만 쓴다"),
        Case(([0x00, 0x01, 0x00],), 256),
        Case(([0x00, 0x02],), REJECT, "두 바이트뿐"),
        Case(([0x00, 0x02, 0x34, 0x00],), REJECT, "네 바이트"),
        Case(([0x00, 0x02, 0x134],), REJECT, "바이트 범위를 넘음"),
        Case(([0x00, -1, 0x34],), REJECT, "음수"),
        Case(([0x00, True, 0x34],), REJECT, "bool"),
    )),
    FunctionSpecification("code_to_volts", (
        Case((564, 3.3), 1.817578125, "564 × 3.3 / 1024"),
        Case((0, 3.3), 0.0),
        Case((1023, 3.3), 3.296777343750, "Vref가 아니라 Vref × 1023/1024"),
        Case((512, 5.0), 2.5),
        Case((256, 3.3), 0.825),
        Case((1024, 3.3), REJECT, "10비트를 넘음"),
        Case((-1, 3.3), REJECT),
        Case((564.0, 3.3), REJECT, "정수가 아닌 코드"),
        Case((564, 0), REJECT, "기준 전압 0"),
        Case((True, 3.3), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
