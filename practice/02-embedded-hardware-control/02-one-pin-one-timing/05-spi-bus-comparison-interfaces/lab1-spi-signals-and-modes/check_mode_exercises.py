"""Lab 1 연습 문제 점검기.

사용: python3 check_mode_exercises.py [--file mode_exercises.py]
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

DEFAULT_FILE = HERE / "mode_exercises.py"
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("mode_settings", (
        Case((0,), (0, 0), "Mode 0"),
        Case((1,), (0, 1)),
        Case((2,), (1, 0)),
        Case((3,), (1, 1)),
        Case((4,), REJECT, "모드는 0~3"),
        Case((-1,), REJECT),
        Case((1.0,), REJECT, "정수가 아님"),
        Case((True,), REJECT, "bool"),
        Case(("0",), REJECT, "문자열"),
        Case((None,), REJECT),
    )),
    FunctionSpecification("sample_edge", (
        Case((0,), "rising", "유휴 LOW, 첫 에지"),
        Case((1,), "falling", "유휴 LOW, 두 번째 에지"),
        Case((2,), "falling", "유휴 HIGH, 첫 에지"),
        Case((3,), "rising", "유휴 HIGH, 두 번째 에지"),
        Case((4,), REJECT),
        Case((-1,), REJECT),
        Case((0.0,), REJECT, "정수가 아님"),
        Case((False,), REJECT, "bool"),
        Case(("Mode 0",), REJECT, "문자열"),
        Case((None,), REJECT),
    )),
    FunctionSpecification("wire_time_microseconds", (
        Case((1_000_000, 1), 8.0, "본문 05절: 1바이트 8µs"),
        Case((1_000_000, 3), 24.0, "본문 10절: 3바이트 24µs"),
        Case((500_000, 3), 48.0, "본문 19절 예제의 500kHz"),
        Case((8_000_000, 1), 1.0),
        Case((100_000.0, 2), 160.0),
        Case((0, 3), REJECT, "클록 0"),
        Case((-1_000_000, 3), REJECT, "음수 클록"),
        Case((1_000_000, 0), REJECT, "0바이트"),
        Case((1_000_000, 1.5), REJECT, "정수가 아닌 바이트 수"),
        Case((True, 3), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
