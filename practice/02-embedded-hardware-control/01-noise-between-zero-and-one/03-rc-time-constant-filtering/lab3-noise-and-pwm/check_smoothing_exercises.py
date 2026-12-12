"""Lab 3 연습 문제 점검기.

사용: python3 check_smoothing_exercises.py [--file smoothing_exercises.py]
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

DEFAULT_FILE = HERE / "smoothing_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)


def expected_rc(samples: list[float], period: float, tau: float) -> list[float]:
    alpha = math.exp(-period / tau)
    filtered = [samples[0]]
    for sample in samples[1:]:
        filtered.append(alpha * filtered[-1] + (1 - alpha) * sample)
    return filtered


def list_case(samples: list[float], *rest: object, expected: object, note: str = "") -> Case:
    """인자 리스트가 그대로인지도 확인한다."""
    return Case((list(samples), *rest), expected, note, arguments_after=(list(samples), *rest))


STEP = [0.0, 3.3, 3.3, 3.3, 3.3]
NOISY = [1.0, 1.4, 0.6, 1.4, 0.6, 1.4]

SPECIFICATIONS = (
    FunctionSpecification("rc_filter_samples", (
        list_case(STEP, 0.033, 0.033, expected=expected_rc(STEP, 0.033, 0.033), note="Δt = τ: 한 칸마다 63.2%"),
        list_case(STEP, 0.0002, 0.033, expected=expected_rc(STEP, 0.0002, 0.033), note="본문 20절의 Δt (5000Hz)"),
        list_case(NOISY, 0.01, 0.033, expected=expected_rc(NOISY, 0.01, 0.033), note="흔들림이 줄어든다"),
        list_case([2.0, 2.0, 2.0], 0.01, 0.033, expected=[2.0, 2.0, 2.0], note="일정한 입력은 그대로"),
        list_case([1.5], 0.01, 0.033, expected=[1.5], note="샘플 하나"),
        list_case([], 0.01, 0.033, expected=[], note="빈 리스트"),
        list_case(STEP, 0.0, 0.033, expected=REJECT, note="Δt = 0"),
        list_case(STEP, 0.01, -0.033, expected=REJECT, note="음수 τ"),
        list_case([1.0, NAN, 1.0], 0.01, 0.033, expected=REJECT, note="nan 샘플"),
    )),
    FunctionSpecification("moving_average_samples", (
        list_case([1.0, 2.0, 3.0, 4.0], 2, expected=[1.0, 1.5, 2.5, 3.5]),
        list_case(NOISY, 2, expected=[1.0, 1.2, 1.0, 1.0, 1.0, 1.0], note="2칸 평균이 위아래 흔들림을 지운다"),
        list_case([1.0, 2.0, 3.0], 1, expected=[1.0, 2.0, 3.0], note="window 1은 그대로"),
        list_case([3.0, 6.0], 5, expected=[3.0, 4.5], note="window가 길이보다 길다"),
        list_case([], 3, expected=[]),
        list_case([1.0, 2.0], 0, expected=REJECT, note="window 0"),
        list_case([1.0, 2.0], 2.0, expected=REJECT, note="window가 실수"),
        list_case([1.0, 2.0], True, expected=REJECT, note="window가 bool"),
        list_case([1.0, INFINITY], 2, expected=REJECT, note="inf 샘플"),
    )),
    FunctionSpecification("pwm_average_volts", (
        Case((3.3, 0.30), 3.3 * 0.30, "본문 13절: 0.99V"),
        Case((3.3, 0.0), 0.0, "늘 LOW"),
        Case((3.3, 1.0), 3.3, "늘 HIGH"),
        Case((5.0, 0.5), 2.5),
        Case((3.3, 1.2), REJECT, "120%"),
        Case((3.3, -0.1), REJECT),
        Case((-3.3, 0.5), REJECT, "음수 HIGH"),
        Case((NAN, 0.5), REJECT),
    )),
    FunctionSpecification("loaded_final_volts", (
        Case((3.3, 3300.0, 10000.0), 3.3 * 10000 / 13300, "본문 16절: 약 2.48V"),
        Case((3.3, 3300.0, 10_000_000.0), 3.3 * 10_000_000 / 10_003_300, "10MΩ 입력: 거의 3.3V"),
        Case((3.3, 3300.0, 3300.0), 1.65, "부하가 R과 같으면 절반"),
        Case((0.0, 3300.0, 10000.0), 0.0),
        Case((3.3, 0.0, 10000.0), REJECT),
        Case((3.3, 3300.0, 0.0), REJECT, "0Ω 부하"),
        Case((3.3, 3300.0, NAN), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
