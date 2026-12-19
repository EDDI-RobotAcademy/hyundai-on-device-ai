"""Lab 2 연습 문제 점검기.

사용: python3 check_message_exercises.py [--file message_exercises.py]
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

DEFAULT_FILE = HERE / "message_exercises.py"
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("hex_text", (
        Case((b"OK\n",), "4F 4B 0A", "본문 07절"),
        Case((b"A",), "41", "본문 05절 'A'"),
        Case((b"\x00\x0f\xff",), "00 0F FF", "두 자리, 대문자"),
        Case((b"",), ""),
        Case((b"TEMP:24.5\n",), "54 45 4D 50 3A 32 34 2E 35 0A"),
        Case((bytes([0xAA, 0x01]),), "AA 01"),
        Case(("OK",), REJECT, "문자열은 바이트가 아니다"),
        Case(([79, 75],), REJECT, "리스트"),
        Case((None,), REJECT),
        Case((65,), REJECT, "정수"),
    )),
    FunctionSpecification("split_lines", (
        Case((b"TEMP:24.5\nTEMP:2",), ([b"TEMP:24.5"], b"TEMP:2"), "다음 조각을 기다리는 나머지"),
        Case((b"OK\n",), ([b"OK"], b""), "본문 07절"),
        Case((b"A\nB\nC\n",), ([b"A", b"B", b"C"], b"")),
        Case((b"TEMP:24",), ([], b"TEMP:24"), "아직 줄바꿈 없음"),
        Case((b"",), ([], b"")),
        Case((b"\n\n",), ([b"", b""], b""), "빈 메시지 두 개"),
        Case((b"\nX",), ([b""], b"X")),
        Case((b"24.5\r\n",), ([b"24.5\r"], b""), "\\r은 지우지 않는다 (규칙은 \\n 하나)"),
        Case(("A\nB",), REJECT, "문자열"),
        Case((None,), REJECT),
    )),
    FunctionSpecification("checksum8", (
        Case((b"\x01\x02\x03",), 6),
        Case((b"\xff\x01",), 0, "256 → 아래 8비트는 0"),
        Case((b"TEMP:24.5",), 0x39, "Lab 2 corrupt 명령의 체크섬"),
        Case((b"TEMP:64.1",), 0x39, "두 비트가 바뀌어도 합이 같다 (체크섬의 한계)"),
        Case((b"TEMP:64.5",), 0x3D, "비트 하나가 바뀌면 달라진다"),
        Case((b"",), 0),
        Case((bytes([200, 100]),), 44),
        Case(("abc",), REJECT, "문자열"),
        Case(([1, 2],), REJECT, "리스트"),
        Case((7,), REJECT, "정수"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
