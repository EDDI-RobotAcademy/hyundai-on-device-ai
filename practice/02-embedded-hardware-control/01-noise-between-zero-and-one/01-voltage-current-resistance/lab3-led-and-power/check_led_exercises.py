"""Lab 3 연습 문제 점검기.

사용: python3 check_led_exercises.py [--file led_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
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

DEFAULT_FILE = HERE / "led_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)


def bands(arguments: list[str], expected: object, note: str = "") -> Case:
    """색 띠 사례: 호출 뒤 목록이 그대로인지도 본다."""
    return Case((arguments,), expected, note, arguments_after=(arguments,))


SPECIFICATIONS = (
    FunctionSpecification("led_current_amperes", (
        Case((3.3, 2.0, 470), 1.3 / 470, "본문 11절: 약 2.8mA (3.3 ÷ 470이 아니다)"),
        Case((3.3, 1.8, 330), 1.5 / 330, "Vf 1.8V 가정"),
        Case((5.0, 2.0, 1000), 0.003),
        Case((2.0, 2.0, 470), 0.0, "남는 전압 0: 켜지지 않는다"),
        Case((1.5, 2.0, 470), 0.0, "전원이 Vf보다 낮다: 음수 전류가 아니라 0"),
        Case((3.3, 2.0, 0), REJECT, "저항 없음: 이 모델로 정할 수 없다"),
        Case((3.3, 2.0, -470), REJECT, "음수 저항"),
        Case((3.3, 0.0, 470), REJECT, "Vf 0: LED 모델이 아니다"),
        Case((NAN, 2.0, 470), REJECT, "nan 전원"),
    )),
    FunctionSpecification("minimum_series_resistance_ohms", (
        Case((3.3, 2.0, 0.005), 260.0, "1.3V ÷ 5mA"),
        Case((5.0, 2.0, 0.010), 300.0),
        Case((3.3, 2.0, 0.0), REJECT, "전류 한도 0"),
        Case((3.3, 2.0, -0.005), REJECT, "음수 전류 한도"),
        Case((2.0, 2.0, 0.005), REJECT, "남는 전압 0: 저항으로 맞출 수 없다"),
        Case((1.8, 2.0, 0.005), REJECT, "전원이 Vf보다 낮다"),
        Case((3.3, -1.0, 0.005), REJECT, "음수 Vf"),
        Case((3.3, 2.0, INFINITY), REJECT, "inf 전류"),
    )),
    FunctionSpecification("resistor_power_watts", (
        Case((0.01, 330), 0.033, "본문 12절: 33mW"),
        Case((1.3 / 470, 470), 1.3 * 1.3 / 470, "본문 11절의 저항: 약 3.6mW"),
        Case((-0.01, 330), 0.033, "전류 방향이 반대여도 열은 난다 (I²)"),
        Case((0.0, 330), 0.0),
        Case((0.01, 0), REJECT, "0Ω"),
        Case((0.01, NAN), REJECT, "nan 저항"),
    )),
    FunctionSpecification("decode_four_bands", (
        bands(["orange", "orange", "brown", "gold"], (330.0, 5.0), "본문 13절"),
        bands(["yellow", "violet", "brown", "gold"], (470.0, 5.0)),
        bands(["red", "red", "brown", "gold"], (220.0, 5.0)),
        bands(["brown", "black", "red", "gold"], (1000.0, 5.0), "1kΩ"),
        bands(["brown", "black", "orange", "silver"], (10000.0, 10.0), "10kΩ ±10%"),
        bands(["brown", "black", "green", "brown"], (1000000.0, 1.0), "1MΩ ±1%"),
        bands(["orange", "orange", "gold", "gold"], (3.3, 5.0), "배수 gold = 0.1"),
        bands(["brown", "black", "silver", "red"], (0.1, 2.0), "배수 silver = 0.01"),
        bands(["orange", "orange", "brown"], REJECT, "3개"),
        bands(["orange", "orange", "brown", "gold", "gold"], REJECT, "5개: 5색 띠는 읽는 법이 다르다"),
        bands(["gold", "orange", "brown", "gold"], REJECT, "gold는 숫자 띠가 아니다"),
        bands(["orange", "pink", "brown", "gold"], REJECT, "모르는 색"),
        bands(["orange", "orange", "brown", "black"], REJECT, "black은 허용오차 띠가 아니다"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
