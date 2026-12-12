"""Lab 3 연습 문제 점검기.

사용: python3 check_filter_exercises.py [--file filter_exercises.py]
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

DEFAULT_FILE = HERE / "filter_exercises.py"
NAN = float("nan")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("duty_from_count", (
        Case((64, 8), 25.0, "본문 22절"),
        Case((128, 8), 50.0),
        Case((0, 8), 0.0),
        Case((255, 8), 99.609375, "8비트 최댓값 255는 100%가 아니다 (이 실습의 약속)"),
        Case((256, 8), 100.0),
        Case((1, 3), 12.5, "본문 14절: 3비트 한 단계"),
        Case((4, 3), 50.0),
        Case((512, 10), 50.0),
        Case((257, 8), REJECT),
        Case((-1, 8), REJECT),
        Case((64, 0), REJECT),
        Case((64, 25), REJECT),
        Case((64.0, 8), REJECT, "count가 실수"),
        Case((True, 8), REJECT, "count가 bool"),
    )),
    FunctionSpecification("largest_resolution_bits", (
        Case((80e6, 1000.0), 16, "80000번 셈"),
        Case((80e6, 5000.0), 13),
        Case((80e6, 20000.0), 11),
        Case((80e6, 1e6), 6),
        Case((1024e3, 1000.0), 10, "딱 2^10"),
        Case((1023e3, 1000.0), 9, "2^10에 하나 모자람"),
        Case((80e6, 40e6), 1, "2번 셈 = 1비트"),
        Case((80e6, 80e6), REJECT, "1번 셈: 1비트도 안 된다"),
        Case((0.0, 1000.0), REJECT),
        Case((80e6, 0.0), REJECT),
        Case((NAN, 1000.0), REJECT),
    )),
    FunctionSpecification("settling_seconds", (
        Case((0.005, 1.0), 0.005 * math.log(100), "τ 5ms, 1% → 약 23ms"),
        Case((0.005, 100 * math.exp(-1)), 0.005, "1τ 뒤에는 36.8%가 남는다"),
        Case((0.001, 1.0), 0.001 * math.log(100)),
        Case((0.02, 1.0), 0.02 * math.log(100)),
        Case((0.005, 5.0), 0.005 * math.log(20)),
        Case((0.005, 50.0), 0.005 * math.log(2), "반으로 줄어드는 시간"),
        Case((0.0, 1.0), REJECT),
        Case((0.005, 0.0), REJECT, "0%는 영원히 도착하지 않는다"),
        Case((0.005, 100.0), REJECT),
        Case((0.005, NAN), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
