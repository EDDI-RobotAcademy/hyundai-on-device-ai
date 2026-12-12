"""Lab 4 연습 문제 점검기.

사용: python3 check_sampling_exercises.py [--file sampling_exercises.py]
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
sys.path.insert(0, str(HERE))                                                               # design_model
sys.path.insert(1, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402
from design_model import FilterVerdict  # noqa: E402

DEFAULT_FILE = HERE / "sampling_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)


def window(deadline: float, fraction: float, noise: float, ratio: float) -> tuple[float, float]:
    return (math.sqrt(1 / ratio ** 2 - 1) / (2 * math.pi * noise), deadline / -math.log(1 - fraction))


MONITOR = (1.0, 0.95, 50.0, 0.1)        # 온도 감시: 1초 안에 95%, 50Hz는 10% 이하
PROTECTION = (0.02, 0.95, 50.0, 0.1)    # 보호 장치: 20ms 안에 95% (본문 08절), 50Hz는 10% 이하

SPECIFICATIONS = (
    FunctionSpecification("alias_frequency_hertz", (
        Case((9.0, 10.0), 1.0, "본문 15절: 9Hz를 10Hz로 → 1Hz처럼 보인다"),
        Case((49.0, 50.0), 1.0),
        Case((11.0, 10.0), 1.0, "샘플링보다 조금 빠른 신호"),
        Case((3.0, 10.0), 3.0, "절반보다 낮으면 그대로"),
        Case((5.0, 10.0), 5.0, "정확히 절반"),
        Case((10.0, 10.0), 0.0, "샘플링 주파수와 같으면 멈춘 것처럼 보인다"),
        Case((0.0, 10.0), 0.0, "직류"),
        Case((26.0, 10.0), 4.0),
        Case((-1.0, 10.0), REJECT),
        Case((9.0, 0.0), REJECT, "샘플링 0Hz"),
        Case((NAN, 10.0), REJECT),
    )),
    FunctionSpecification("time_constant_window_seconds", (
        Case(MONITOR, window(*MONITOR), "온도 감시: 약 31.7ms ~ 334ms"),
        Case(PROTECTION, window(*PROTECTION), "보호 장치: 최소 31.7ms > 최대 6.7ms (범위 없음)"),
        Case((0.1, 0.632, 50.0, 0.5), window(0.1, 0.632, 50.0, 0.5)),
        Case((1.0, 0.95, 50.0, 1.0), REJECT, "비율 1: 줄일 필요 없음은 범위 밖"),
        Case((1.0, 1.0, 50.0, 0.1), REJECT, "100% 도달은 영원히"),
        Case((0.0, 0.95, 50.0, 0.1), REJECT, "마감 0"),
        Case((1.0, 0.95, -50.0, 0.1), REJECT),
        Case((1.0, 0.95, 50.0, 0.0), REJECT, "잡음 0%는 1차 RC로 불가능"),
        Case((INFINITY, 0.95, 50.0, 0.1), REJECT),
    )),
    FunctionSpecification("judge_filter_design", (
        Case((0.033, *MONITOR), FilterVerdict.MEETS_BOTH, "본문의 τ 33ms"),
        Case((0.5, *MONITOR), FilterVerdict.TOO_SLOW, "τ 500ms"),
        Case((0.01, *MONITOR), FilterVerdict.TOO_LITTLE_NOISE_REDUCTION, "τ 10ms"),
        Case((0.032, *MONITOR), FilterVerdict.MEETS_BOTH, "최소(31.7ms) 바로 위"),
        Case((0.33, *MONITOR), FilterVerdict.MEETS_BOTH, "최대(334ms) 바로 아래"),
        Case((0.02, *PROTECTION), FilterVerdict.NEITHER, "보호 장치: 6.7ms < τ < 31.7ms"),
        Case((0.005, *PROTECTION), FilterVerdict.TOO_LITTLE_NOISE_REDUCTION),
        Case((0.033, *PROTECTION), FilterVerdict.TOO_SLOW, "본문 08절: 잡음은 줄지만 늦다"),
        Case((0.0, *MONITOR), REJECT, "τ 0"),
        Case((0.033, 1.0, 0.95, 50.0, 1.5), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
