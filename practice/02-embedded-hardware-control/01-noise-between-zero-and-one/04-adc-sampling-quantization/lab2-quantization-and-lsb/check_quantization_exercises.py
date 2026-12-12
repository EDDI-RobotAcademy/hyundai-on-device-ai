"""Lab 2 연습 문제 점검기.

사용: python3 check_quantization_exercises.py [--file quantization_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
경계에 딱 걸리는 입력은 본문의 값(0.825, 1.65, 2.475V)만 쓴다. 이 값들은 계산 순서와 관계없이 같은 코드가 된다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402

DEFAULT_FILE = HERE / "quantization_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)


def sar(volts: float, reference: float, bits: int) -> list[int]:
    step = reference / 2 ** bits
    code = 0
    trials = []
    for bit in reversed(range(bits)):
        trial = code | (1 << bit)
        if volts >= trial * step:
            code = trial
        trials.append(trial)
    return trials


SPECIFICATIONS = (
    FunctionSpecification("lsb_volts", (
        Case((3.3, 12), 3.3 / 4096, "본문 11절: 약 0.806mV"),
        Case((3.3, 8), 3.3 / 256, "약 12.891mV"),
        Case((3.3, 10), 3.3 / 1024),
        Case((3.3, 16), 3.3 / 65536, "약 0.050mV"),
        Case((3.0, 12), 3.0 / 4096, "기준 3.0V (본문 16절)"),
        Case((3.3, 0), REJECT, "0비트"),
        Case((3.3, 12.0), REJECT, "bits가 실수"),
        Case((3.3, True), REJECT, "bits가 bool"),
        Case((0.0, 12), REJECT, "기준 0V"),
        Case((NAN, 12), REJECT),
    )),
    FunctionSpecification("adc_code", (
        Case((0.0, 3.3, 12), 0, "본문 22절"),
        Case((0.825, 3.3, 12), 1024),
        Case((1.65, 3.3, 12), 2048, "본문 12절"),
        Case((2.475, 3.3, 12), 3072),
        Case((3.3, 3.3, 12), 4095, "최대 코드는 4095"),
        Case((5.0, 3.3, 12), 4095, "범위 위: 포화 (본문 15절)"),
        Case((-0.2, 3.3, 12), 0, "범위 아래"),
        Case((1.65, 3.0, 12), 2252, "본문 16절: 기준 3.0V면 약 2252"),
        Case((1.0, 3.3, 3), 2, "3비트"),
        Case((0.75, 3.3, 12), 930, "본문 21절의 0.75V"),
        Case((1.65, 3.3, 25), REJECT, "25비트는 이 실습 범위 밖"),
        Case((NAN, 3.3, 12), REJECT),
        Case((1.0, -3.3, 12), REJECT),
    )),
    FunctionSpecification("code_midpoint_volts", (
        Case((0, 3.3, 3), 0.5 * 3.3 / 8, "가장 아래 구간의 가운데"),
        Case((7, 3.3, 3), 7.5 * 3.3 / 8, "가장 위 구간"),
        Case((2048, 3.3, 12), 2048.5 * 3.3 / 4096),
        Case((4095, 3.3, 12), 4095.5 * 3.3 / 4096),
        Case((8, 3.3, 3), REJECT, "3비트에 코드 8은 없다"),
        Case((-1, 3.3, 12), REJECT),
        Case((2.0, 3.3, 3), REJECT, "코드가 실수"),
        Case((True, 3.3, 3), REJECT, "코드가 bool"),
        Case((1, INFINITY, 3), REJECT),
    )),
    FunctionSpecification("successive_approximation_codes", (
        Case((1.65, 3.3, 3), [4, 6, 5], "본문 14절: 절반부터 묻는다"),
        Case((1.0, 3.3, 4), [8, 4, 6, 5]),
        Case((3.3, 3.3, 3), [4, 6, 7], "끝까지 모두 남긴다"),
        Case((0.0, 3.3, 3), [4, 2, 1], "모두 버린다"),
        Case((1.0, 3.3, 8), sar(1.0, 3.3, 8), "8비트: 마지막에 남는 코드 77"),
        Case((2.0, 3.3, 12), sar(2.0, 3.3, 12), "12비트: 12번 비교"),
        Case((1.0, 3.3, 0), REJECT),
        Case((1.0, 0.0, 3), REJECT),
        Case((NAN, 3.3, 3), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
