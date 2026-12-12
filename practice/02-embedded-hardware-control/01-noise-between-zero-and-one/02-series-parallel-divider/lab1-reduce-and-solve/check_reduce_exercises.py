"""Lab 1 연습 문제 점검기.

사용: python3 check_reduce_exercises.py [--file reduce_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                                                               # network_model
sys.path.insert(1, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402
from network_model import (LECTURE_DIVIDER, LECTURE_MIXED, LECTURE_PARALLEL, LECTURE_SERIES,  # noqa: E402
                           Parallel, Resistor, Series)

DEFAULT_FILE = HERE / "reduce_exercises.py"
NAN = float("nan")
REJECT = ExpectedError(ValueError)
NESTED = Parallel((Series((Resistor("Ra", 1000.0), Resistor("Rb", 1000.0))), Resistor("Rc", 2000.0)))   # (1k + 1k) ∥ 2k
DEEP = Series((Resistor("R1", 1000.0), Parallel((Resistor("R2", 2000.0),
                                                 Series((Resistor("R3", 1000.0), Resistor("R4", 1000.0)))))))

SPECIFICATIONS = (
    FunctionSpecification("equivalent_resistance_ohms", (
        Case((LECTURE_SERIES,), 3000.0, "본문 03절: 1kΩ + 2kΩ"),
        Case((LECTURE_PARALLEL,), 2000000.0 / 3000.0, "본문 06절: 약 666.7Ω (1kΩ보다 작다)"),
        Case((LECTURE_MIXED,), 2000.0, "본문 14절: 1kΩ + (2kΩ ∥ 2kΩ)"),
        Case((LECTURE_DIVIDER,), 20000.0, "본문 10절"),
        Case((NESTED,), 1000.0, "(1k + 1k) ∥ 2k: 묶음 안의 묶음"),
        Case((DEEP,), 2000.0, "1k + (2k ∥ (1k + 1k))"),
        Case((Resistor("R1", 470.0),), 470.0, "저항 하나"),
        Case((Parallel((Resistor("R1", 1000.0), Resistor("R2", 1000.0), Resistor("R3", 1000.0))),), 1000.0 / 3,
             "세 가지 병렬"),
        Case((Series(()),), REJECT, "부품 없는 Series"),
        Case((Parallel(()),), REJECT, "부품 없는 Parallel"),
        Case((Resistor("R1", 0.0),), REJECT, "0Ω"),
        Case((Parallel((Resistor("R1", 1000.0), Resistor("R2", -2000.0))),), REJECT, "음수 저항"),
        Case((Series((Resistor("R1", NAN),)),), REJECT, "nan 저항"),
    )),
    FunctionSpecification("element_values", (
        Case((LECTURE_SERIES, 5.0), {"R1": (5 / 3, 5 / 3000), "R2": (10 / 3, 5 / 3000)}, "본문 04절: 같은 전류, 나뉜 전압"),
        Case((LECTURE_PARALLEL, 5.0), {"R1": (5.0, 0.005), "R2": (5.0, 0.0025)}, "본문 05절: 같은 전압, 나뉜 전류"),
        Case((LECTURE_MIXED, 5.0), {"R1": (2.5, 0.0025), "R2": (2.5, 0.00125), "R3": (2.5, 0.00125)}, "본문 14절"),
        Case((LECTURE_DIVIDER, 3.3), {"R1": (1.65, 0.000165), "R2": (1.65, 0.000165)}, "본문 10절"),
        Case((NESTED, 2.0), {"Ra": (1.0, 0.001), "Rb": (1.0, 0.001), "Rc": (2.0, 0.001)}, "묶음 안의 묶음"),
        Case((DEEP, 4.0), {"R1": (2.0, 0.002), "R2": (2.0, 0.001), "R3": (1.0, 0.001), "R4": (1.0, 0.001)}),
        Case((LECTURE_SERIES, 0.0), {"R1": (0.0, 0.0), "R2": (0.0, 0.0)}, "전원 0V"),
        Case((Resistor("R1", 330.0), 3.3), {"R1": (3.3, 0.01)}, "저항 하나"),
        Case((Series((Resistor("R1", 1000.0), Resistor("R1", 2000.0))), 5.0), REJECT, "같은 이름 두 번"),
        Case((LECTURE_SERIES, NAN), REJECT, "nan 전압"),
        Case((Parallel(()), 5.0), REJECT, "부품 없는 Parallel"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
