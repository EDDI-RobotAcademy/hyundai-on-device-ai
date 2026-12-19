"""Lab 1 연습 문제 점검기.

사용: python3 check_uart_exercises.py [--file uart_exercises.py]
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

DEFAULT_FILE = HERE / "uart_exercises.py"
REJECT = ExpectedError(ValueError)
LETTER_A = [0, 1, 0, 0, 0, 0, 0, 1, 0, 1]

SPECIFICATIONS = (
    FunctionSpecification("frame_bits_8n1", (
        Case((0x41,), LETTER_A, "본문 05절 'A'"),
        Case((0x00,), [0, 0, 0, 0, 0, 0, 0, 0, 0, 1], "데이터가 모두 0"),
        Case((0xFF,), [0, 1, 1, 1, 1, 1, 1, 1, 1, 1], "데이터가 모두 1"),
        Case((0x01,), [0, 1, 0, 0, 0, 0, 0, 0, 0, 1], "LSB가 먼저 나간다"),
        Case((0x80,), [0, 0, 0, 0, 0, 0, 0, 0, 1, 1], "MSB는 정지 비트 바로 앞"),
        Case((0x0A,), [0, 0, 1, 0, 1, 0, 0, 0, 0, 1], "줄바꿈 LF (본문 07절)"),
        Case((256,), REJECT, "8비트를 넘음"),
        Case((-1,), REJECT, "음수"),
        Case(("A",), REJECT, "문자는 바이트 값이 아니다"),
        Case((True,), REJECT, "bool"),
    )),
    FunctionSpecification("decode_frame_8n1", (
        Case((LETTER_A,), 0x41, "본문 05절 'A'"),
        Case(([0, 1, 1, 0, 1, 0, 0, 1, 0, 1],), 0x4B, "'K'"),
        Case(([0, 0, 0, 0, 0, 0, 0, 0, 0, 1],), 0x00),
        Case(([0, 1, 1, 1, 1, 1, 1, 1, 1, 1],), 0xFF),
        Case(([0, 0, 0, 0, 0, 0, 0, 0, 1, 1],), 0x80, "마지막 데이터 비트가 MSB"),
        Case(([1, 1, 0, 0, 0, 0, 0, 1, 0, 1],), REJECT, "시작 비트가 1"),
        Case(([0, 1, 0, 0, 0, 0, 0, 1, 0, 0],), REJECT, "정지 비트가 0 (프레이밍 오류)"),
        Case(([0, 1, 0, 0, 0, 0, 0, 1, 0],), REJECT, "비트 9개"),
        Case(([0, 1, 0, 0, 2, 0, 0, 1, 0, 1],), REJECT, "0·1이 아닌 값"),
        Case(([0, True, 0, 0, 0, 0, 0, 1, 0, 1],), REJECT, "bool"),
    )),
    FunctionSpecification("bytes_per_second", (
        Case((9600, 10), 960.0, "본문 06절 9600 baud 8N1"),
        Case((115200, 10), 11520.0, "본문 06절 115200 baud 8N1"),
        Case((9600, 11), 872.7272727272727, "패리티를 붙이면 (8E1)"),
        Case((9600, 12), 800.0, "8E2"),
        Case((300, 10), 30.0),
        Case((0, 10), REJECT, "baud 0"),
        Case((-9600, 10), REJECT, "음수 baud"),
        Case((9600, 2), REJECT, "프레임이 너무 짧음"),
        Case((9600, 10.0), REJECT, "비트 수는 정수"),
        Case((True, 10), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
