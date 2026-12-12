"""Lab 2 연습 문제 점검기.

사용: python3 check_divider_exercises.py [--file divider_exercises.py]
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

DEFAULT_FILE = HERE / "divider_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("divider_output_volts", (
        Case((3.3, 10000.0, 10000.0), 1.65, "본문 10절"),
        Case((3.3, 10000.0, 1000.0), 3.3 / 11, "본문 11절 표: 0.30V"),
        Case((3.3, 10000.0, 4700.0), 3.3 * 4700 / 14700, "본문 11절 표: 약 1.06V"),
        Case((3.3, 10000.0, 47000.0), 3.3 * 47000 / 57000, "본문 11절 표: 약 2.72V"),
        Case((3.3, 1000.0, 10000.0), 3.3 * 10000 / 11000, "위아래를 바꾸면 3.0V (본문 10절)"),
        Case((5.0, 1000.0, 2000.0), 10 / 3, "본문 04절의 직렬 회로: R₂ 양단"),
        Case((0.0, 1000.0, 1000.0), 0.0, "전원 0V"),
        Case((3.3, 0.0, 1000.0), REJECT, "0Ω"),
        Case((3.3, 1000.0, -1000.0), REJECT, "음수 저항"),
        Case((NAN, 1000.0, 1000.0), REJECT, "nan 전압"),
        Case((3.3, INFINITY, 1000.0), REJECT, "inf 저항"),
    )),
    FunctionSpecification("loaded_output_volts", (
        Case((3.3, 10000.0, 10000.0, 10000.0), 1.1, "본문 13절: 1.65V → 1.10V"),
        Case((3.3, 10000.0, 10000.0, 10_000_000.0), 3.3 * (1e11 / 10_010_000) / (10000 + 1e11 / 10_010_000),
             "10MΩ 부하: 거의 그대로"),
        Case((3.3, 1000.0, 1000.0, 10000.0), 3.3 * (1e7 / 11000) / (1000 + 1e7 / 11000), "같은 비율, 작은 저항: 덜 처진다"),
        Case((3.3, 100000.0, 100000.0, 10000.0), 3.3 * (1e9 / 110000) / (100000 + 1e9 / 110000), "같은 비율, 큰 저항: 많이 처진다"),
        Case((5.0, 1000.0, 2000.0, 2000.0), 2.5, "본문 14절의 혼합 회로와 같은 모양"),
        Case((3.3, 10000.0, 10000.0, 0.0), REJECT, "0Ω 부하 (단락)"),
        Case((3.3, 10000.0, 10000.0, INFINITY), REJECT, "inf 부하"),
        Case((3.3, 10000.0, 0.0, 10000.0), REJECT, "0Ω 아래쪽 저항"),
    )),
    FunctionSpecification("bottom_resistor_for_output_ohms", (
        Case((3.3, 10000.0, 1.65), 10000.0, "절반"),
        Case((5.0, 10000.0, 3.3), 10000 * 3.3 / 1.7, "5V를 3.3V로"),
        Case((3.3, 10000.0, 0.3), 10000 * 0.3 / 3.0, "본문 11절 표 거꾸로: 1kΩ"),
        Case((3.3, 10000.0, 3.3), REJECT, "Vin과 같은 목표"),
        Case((3.3, 10000.0, 0.0), REJECT, "0V 목표"),
        Case((3.3, 10000.0, 4.0), REJECT, "Vin보다 큰 목표"),
        Case((0.0, 10000.0, 1.0), REJECT, "전원 0V"),
        Case((3.3, -10000.0, 1.0), REJECT, "음수 위쪽 저항"),
        Case((3.3, 10000.0, NAN), REJECT, "nan 목표"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
