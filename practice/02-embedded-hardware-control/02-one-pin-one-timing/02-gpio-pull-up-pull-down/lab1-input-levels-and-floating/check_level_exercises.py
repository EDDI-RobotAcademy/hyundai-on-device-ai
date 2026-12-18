"""Lab 1 연습 문제 점검기.

사용: python3 check_level_exercises.py [--file level_exercises.py]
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

DEFAULT_FILE = HERE / "level_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)
MAINS_PEAK = 311.13

SPECIFICATIONS = (
    FunctionSpecification("logic_level", (
        Case((0.5, 0.8, 2.0), 0),
        Case((3.3, 0.8, 2.0), 1),
        Case((1.65, 0.8, 2.0), None, "본문 03절: 가운데는 보장되지 않는다"),
        Case((0.8, 0.8, 2.0), 0, "VIL 경계는 LOW"),
        Case((2.0, 0.8, 2.0), 1, "VIH 경계는 HIGH"),
        Case((1.2, 1.0, 1.5), None, "다른 문턱"),
        Case((0.0, 0.8, 2.0), 0),
        Case((1.0, 2.0, 0.8), REJECT, "VIL > VIH"),
        Case((1.0, 1.0, 1.0), REJECT, "VIL = VIH"),
        Case((NAN, 0.8, 2.0), REJECT),
        Case((True, 0.8, 2.0), REJECT, "bool"),
    )),
    FunctionSpecification("coupled_amplitude_volts", (
        Case((MAINS_PEAK, 0.1e-12, 10e-12), MAINS_PEAK * 0.1 / 10.1, "220V·60Hz, 0.1pF 결합 (가정)"),
        Case((MAINS_PEAK, 0.0, 10e-12), 0.0, "결합 없음"),
        Case((100.0, 1e-12, 9e-12), 10.0),
        Case((MAINS_PEAK, 1e-12, 10e-12), MAINS_PEAK / 11, "손을 가까이 대면 결합이 커진다"),
        Case((0.0, 1e-12, 10e-12), 0.0),
        Case((MAINS_PEAK, 0.1e-12, 0.0), REJECT, "핀 정전용량 0"),
        Case((MAINS_PEAK, -0.1e-12, 10e-12), REJECT, "음의 결합"),
        Case((-1.0, 0.1e-12, 10e-12), REJECT),
        Case((NAN, 0.1e-12, 10e-12), REJECT),
        Case((MAINS_PEAK, INFINITY, 10e-12), REJECT),
    )),
    FunctionSpecification("noise_margins_volts", (
        Case((3.0, 0.3, 2.0, 0.8), (1.0, 0.5)),
        Case((2.4, 0.4, 2.0, 0.8), (0.4, 0.4), "TTL 계열 예"),
        Case((1.8, 0.2, 2.0, 0.8), (-0.2, 0.6), "1.8V 출력 → HIGH가 보장되지 않는다"),
        Case((3.3, 0.0, 2.0, 0.8), (1.3, 0.8), "이상적 3.3V 출력"),
        Case((0.3, 3.0, 2.0, 0.8), REJECT, "출력 규격이 뒤집힘"),
        Case((3.0, 0.3, 0.8, 2.0), REJECT, "입력 규격이 뒤집힘"),
        Case((3.0, 0.3, 2.0, 2.0), REJECT),
        Case((NAN, 0.3, 2.0, 0.8), REJECT),
        Case((3.0, False, 2.0, 0.8), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
