"""Lab 1 연습 문제 점검기.

사용: python3 check_time_constant_exercises.py [--file time_constant_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402

DEFAULT_FILE = HERE / "time_constant_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)
TAU = 0.033

SPECIFICATIONS = (
    FunctionSpecification("time_constant_seconds", (
        Case((3300.0, 10e-6), 3300 * 10e-6, "본문 06절: 33ms"),
        Case((1000.0, 10e-6), 1000 * 10e-6, "본문 08절 표: 10ms"),
        Case((10000.0, 10e-6), 10000 * 10e-6, "본문 08절 표: 100ms"),
        Case((10000.0, 100e-9), 10000 * 100e-9, "10kΩ, 100nF: 1ms"),
        Case((0.0, 10e-6), REJECT, "0Ω"),
        Case((3300.0, -10e-6), REJECT, "음수 정전용량"),
        Case((NAN, 10e-6), REJECT, "nan"),
        Case((3300.0, INFINITY), REJECT, "inf"),
    )),
    FunctionSpecification("capacitor_volts", (
        Case((3.3, 0.0, TAU, 0.0), 0.0, "막 바뀐 순간: 아직 0V"),
        Case((3.3, 0.0, TAU, TAU), 3.3 * (1 - math.exp(-1)), "1τ: 63.2% (2.09V)"),
        Case((3.3, 0.0, TAU, 2 * TAU), 3.3 * (1 - math.exp(-2)), "2τ: 86.5% (2.85V)"),
        Case((3.3, 0.0, TAU, 3 * TAU), 3.3 * (1 - math.exp(-3)), "3τ: 95.0% (3.14V)"),
        Case((3.3, 0.0, TAU, 5 * TAU), 3.3 * (1 - math.exp(-5)), "5τ: 99.3% (3.28V)"),
        Case((0.0, 3.3, TAU, TAU), 3.3 * math.exp(-1), "방전: 1τ 뒤 36.8% 남는다"),
        Case((3.3, 1.0, TAU, TAU), 3.3 + (1.0 - 3.3) * math.exp(-1), "0V가 아닌 곳에서 출발"),
        Case((2.0, 2.0, TAU, 1.0), 2.0, "이미 최종값"),
        Case((3.3, 0.0, 0.0, TAU), REJECT, "τ = 0"),
        Case((3.3, 0.0, TAU, -0.001), REJECT, "음수 시간"),
        Case((3.3, NAN, TAU, TAU), REJECT, "nan 전압"),
    )),
    FunctionSpecification("time_to_reach_fraction_seconds", (
        Case((TAU, 1 - math.exp(-1)), TAU, "63.2%는 정확히 1τ"),
        Case((TAU, 0.95), -TAU * math.log(0.05), "95%: 약 3τ"),
        Case((TAU, 0.5), TAU * math.log(2), "절반: 0.693τ"),
        Case((TAU, 0.0), 0.0, "0%는 바로"),
        Case((0.1, 0.99), -0.1 * math.log(0.01), "99%: 약 4.6τ"),
        Case((TAU, 1.0), REJECT, "100%는 도달하지 못한다"),
        Case((TAU, 1.2), REJECT),
        Case((TAU, -0.1), REJECT),
        Case((0.0, 0.5), REJECT, "τ = 0"),
        Case((TAU, NAN), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
