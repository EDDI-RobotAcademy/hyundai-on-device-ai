"""Lab 2 연습 문제 점검기.

사용: python3 check_network_exercises.py [--file network_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
목록을 받는 사례는 호출 뒤 그 목록이 그대로인지도 확인한다 ("인자 다름").
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-ohms-law"))
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (Lab 1의 공통 점검기)

DEFAULT_FILE = HERE / "network_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)


def unchanged(arguments: tuple, expected: object, note: str = "") -> Case:
    """호출 뒤 인자가 그대로여야 하는 사례."""
    return Case(arguments, expected, note, arguments_after=arguments)


SPECIFICATIONS = (
    FunctionSpecification("series_resistance_ohms", (
        unchanged(([220, 330],), 550.0, "본문 09절"),
        unchanged(([100, 200, 300],), 600.0),
        unchanged(([1000],), 1000.0, "저항 하나"),
        unchanged(([],), REJECT, "빈 목록: 회로가 없다"),
        unchanged(([220, 0],), REJECT, "0Ω"),
        unchanged(([220, -330],), REJECT, "음수 저항"),
        unchanged(([220, NAN],), REJECT, "nan"),
    )),
    FunctionSpecification("parallel_resistance_ohms", (
        unchanged(([1000, 1000],), 500.0, "같은 저항 두 개: 절반"),
        unchanged(([220, 330],), 132.0, "각 저항(220Ω)보다 작다"),
        unchanged(([1000, 1000, 1000, 1000],), 250.0),
        unchanged(([1000],), 1000.0, "저항 하나"),
        unchanged(([],), REJECT, "빈 목록"),
        unchanged(([1000, 0],), REJECT, "0Ω 가지: 단락"),
        unchanged(([1000, INFINITY],), REJECT, "inf"),
    )),
    FunctionSpecification("series_voltage_drops_volts", (
        unchanged((3.3, [220, 330]), [1.32, 1.98], "본문 09절: 1.32V + 1.98V = 3.3V"),
        unchanged((3.3, [1000, 1000]), [1.65, 1.65], "같은 저항이면 반씩"),
        unchanged((3.3, [100, 1000, 10000]), [3.3 * 100 / 11100, 3.3 * 1000 / 11100, 3.3 * 10000 / 11100],
                  "큰 저항이 큰 몫을 가져간다"),
        unchanged((5.0, [1000]), [5.0], "저항 하나는 전원 전압 전부"),
        unchanged((0.0, [220, 330]), [0.0, 0.0], "전원 0V"),
        unchanged((3.3, []), REJECT, "빈 목록"),
        unchanged((3.3, [220, 0]), REJECT, "0Ω"),
        unchanged((NAN, [220, 330]), REJECT, "nan 전압"),
    )),
    FunctionSpecification("parallel_branch_currents_amperes", (
        unchanged((3.3, [1000, 1000]), [0.0033, 0.0033], "본문 10절: 3.3mA씩"),
        unchanged((3.3, [330, 1000]), [0.01, 0.0033], "가지마다 따로 I = V ÷ R"),
        unchanged((5.0, [1000]), [0.005]),
        unchanged((3.3, []), REJECT, "빈 목록"),
        unchanged((3.3, [1000, 0]), REJECT, "0Ω 가지: 단락"),
        unchanged((INFINITY, [1000]), REJECT, "inf 전압"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 2 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
