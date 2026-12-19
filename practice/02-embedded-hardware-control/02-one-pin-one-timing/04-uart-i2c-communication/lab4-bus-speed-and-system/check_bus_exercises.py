"""Lab 4 연습 문제 점검기.

사용: python3 check_bus_exercises.py [--file bus_exercises.py]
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

DEFAULT_FILE = HERE / "bus_exercises.py"
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("rise_time_ns", (
        Case((4700, 100), 398.22999438198576, "4.7kΩ, 100pF"),
        Case((10000, 200), 1694.5957207744073, "10kΩ, 200pF: Standard-mode 한계 1000ns를 넘는다"),
        Case((2200, 100), 186.4055292851848, "2.2kΩ, 100pF"),
        Case((1000, 400), 338.91914415488145),
        Case((1800, 50), 76.25680743484833),
        Case((0, 100), REJECT, "R = 0"),
        Case((4700, -100), REJECT, "음수 C"),
        Case((4700, 0), REJECT, "C = 0"),
        Case((True, 100), REJECT, "bool"),
        Case(("4.7k", 100), REJECT, "문자열"),
    )),
    FunctionSpecification("i2c_read_bits", (
        Case((1,), 39, "WHO_AM_I 한 바이트"),
        Case((2,), 48),
        Case((6,), 84, "가속도 3축"),
        Case((14,), 156, "MPU-6050 14바이트 연속 읽기"),
        Case((100,), 930),
        Case((0,), REJECT, "0바이트"),
        Case((-1,), REJECT),
        Case((1.0,), REJECT, "정수가 아님"),
        Case((True,), REJECT, "bool"),
        Case(("1",), REJECT, "문자열"),
    )),
    FunctionSpecification("combine_signed_16", (
        Case((0x40, 0x00), 16384, "±2g에서 +1g"),
        Case((0xC0, 0x00), -16384, "±2g에서 −1g"),
        Case((0x00, 0x40), 64, "순서를 바꾸면 전혀 다른 값"),
        Case((0x7F, 0xFF), 32767, "가장 큰 값"),
        Case((0x80, 0x00), -32768, "가장 작은 값"),
        Case((0xFF, 0xFF), -1),
        Case((0x00, 0x00), 0),
        Case((256, 0), REJECT, "바이트가 아님"),
        Case((0, -1), REJECT, "음수"),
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
