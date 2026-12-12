"""Lab 2 연습 문제 점검기.

사용: python3 check_frequency_exercises.py [--file frequency_exercises.py]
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

DEFAULT_FILE = HERE / "frequency_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)
CUTOFF = 4.82


def lowpass(frequency: float, cutoff: float) -> float:
    return 1 / math.sqrt(1 + (frequency / cutoff) ** 2)


def highpass(frequency: float, cutoff: float) -> float:
    return (frequency / cutoff) / math.sqrt(1 + (frequency / cutoff) ** 2)


SPECIFICATIONS = (
    FunctionSpecification("cutoff_frequency_hertz", (
        Case((3300.0, 10e-6), 1 / (2 * math.pi * 3300 * 10e-6), "본문 09절: 약 4.82Hz"),
        Case((1000.0, 10e-6), 1 / (2 * math.pi * 1000 * 10e-6), "R이 작으면 fc가 높다: 약 15.9Hz"),
        Case((10000.0, 10e-6), 1 / (2 * math.pi * 10000 * 10e-6), "R이 크면 fc가 낮다: 약 1.59Hz (본문 24절 ②)"),
        Case((10000.0, 100e-9), 1 / (2 * math.pi * 10000 * 100e-9), "10kΩ, 100nF: 약 159Hz"),
        Case((0.0, 10e-6), REJECT, "0Ω"),
        Case((3300.0, 0.0), REJECT, "0F"),
        Case((NAN, 10e-6), REJECT),
    )),
    FunctionSpecification("lowpass_amplitude_ratio", (
        Case((0.5, CUTOFF), lowpass(0.5, CUTOFF), "본문 10절: 약 99.5%"),
        Case((CUTOFF, CUTOFF), 1 / math.sqrt(2), "차단 주파수: 약 70.7%"),
        Case((50.0, CUTOFF), lowpass(50.0, CUTOFF), "본문 10절: 약 9.6%"),
        Case((0.0, CUTOFF), 1.0, "직류는 그대로"),
        Case((482.0, CUTOFF), lowpass(482.0, CUTOFF), "100배 주파수: 약 1%. 0이 되지는 않는다"),
        Case((-1.0, CUTOFF), REJECT, "음수 주파수"),
        Case((1.0, 0.0), REJECT, "fc 0"),
        Case((INFINITY, CUTOFF), REJECT),
    )),
    FunctionSpecification("highpass_amplitude_ratio", (
        Case((0.0, CUTOFF), 0.0, "직류는 통과하지 못한다"),
        Case((CUTOFF, CUTOFF), 1 / math.sqrt(2), "차단 주파수에서 저역통과와 같은 70.7%"),
        Case((50.0, CUTOFF), highpass(50.0, CUTOFF), "빠른 성분은 거의 그대로"),
        Case((0.5, CUTOFF), highpass(0.5, CUTOFF), "느린 성분은 약해진다: 약 10.3%"),
        Case((-1.0, CUTOFF), REJECT),
        Case((1.0, -4.82), REJECT),
    )),
    FunctionSpecification("amplitude_ratio_decibels", (
        Case((1 / math.sqrt(2),), 20 * math.log10(1 / math.sqrt(2)), "-3dB"),
        Case((0.1,), -20.0, "10분의 1 = -20dB"),
        Case((1.0,), 0.0),
        Case((2.0,), 20 * math.log10(2.0), "키우면 양수"),
        Case((0.0,), REJECT, "0은 -무한대"),
        Case((-0.5,), REJECT),
        Case((NAN,), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
