"""Lab 1 연습 문제 점검기.

사용: python3 check_ohm_exercises.py [--file ohm_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker

HERE = Path(__file__).resolve().parent
DEFAULT_FILE = HERE / "ohm_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("parse_quantity", (
        Case(("3mA", "A"), 0.003, "본문 06절: 3mA = 0.003A"),
        Case(("470Ω", "Ω"), 470.0, "접두어 없음"),
        Case(("4.7kΩ", "Ω"), 4700.0, "k = 1000"),
        Case(("3.3V", "V"), 3.3),
        Case(("10 mA", "A"), 0.01, "숫자와 단위 사이 빈칸"),
        Case(("33mW", "W"), 0.033, "본문 12절: 33mW"),
        Case(("330ohm", "Ω"), 330.0, "Ω 대신 ohm"),
        Case(("1MΩ", "Ω"), 1000000.0, "대문자 M = 1000000"),
        Case(("1mΩ", "Ω"), 0.001, "소문자 m = 0.001 — 1MΩ과 10억 배 차이"),
        Case(("100uA", "A"), 0.0001, "u = 0.000001"),
        Case(("100µA", "A"), 0.0001, "µ = 0.000001"),
        Case(("-3.3V", "V"), -3.3, "음수 전압 (기준점보다 낮은 점)"),
        Case(("330", "Ω"), REJECT, "단위가 없으면 330Ω인지 330kΩ인지 알 수 없다"),
        Case(("3mA", "V"), REJECT, "전류 글자를 전압으로 읽지 않는다"),
        Case(("10KΩ", "Ω"), REJECT, "대문자 K는 접두어가 아니다"),
        Case(("mA", "A"), REJECT, "숫자가 없다"),
        Case(("nanV", "V"), REJECT, "유한하지 않은 숫자"),
        Case(("3.3V", "Hz"), REJECT, "이 함수가 다루지 않는 단위"),
    )),
    FunctionSpecification("calculate_current_amperes", (
        Case((3.3, 330), 0.01, "본문 07절 사례 A: 10mA"),
        Case((3.3, 660), 0.005, "본문 05절: 저항이 두 배면 전류는 절반"),
        Case((3.3, 1000), 0.0033, "본문 10절: 1kΩ 한 가지"),
        Case((6, 300), 0.02, "본문 22절 개념 확인: 20mA"),
        Case((0.0, 330), 0.0, "전압이 없으면 전류도 없다"),
        Case((-3.3, 330), -0.01, "전압 방향이 반대면 전류도 반대"),
        Case((5.0, 0.0), REJECT, "0Ω: 단락 — 식으로 정할 수 없다"),
        Case((3.3, -330), REJECT, "음수 저항"),
        Case((NAN, 330), REJECT, "nan 전압"),
        Case((3.3, INFINITY), REJECT, "inf 저항"),
    )),
    FunctionSpecification("calculate_voltage_volts", (
        Case((0.005, 680), 3.4, "본문 07절 사례 B"),
        Case((0.006, 220), 1.32, "본문 09절: 첫 저항의 전압"),
        Case((0.006, 330), 1.98, "본문 09절: 두 번째 저항의 전압"),
        Case((0.0, 330), 0.0, "전류가 없으면 저항 양단 전압도 없다"),
        Case((0.01, 0), REJECT, "0Ω"),
        Case((0.01, -330), REJECT, "음수 저항"),
        Case((INFINITY, 330), REJECT, "inf 전류"),
    )),
    FunctionSpecification("calculate_resistance_ohms", (
        Case((5.0, 0.010), 500.0, "본문 07절 사례 C"),
        Case((3.3, 0.01), 330.0),
        Case((-3.3, -0.01), 330.0, "둘 다 반대 방향이면 같은 저항"),
        Case((0.0, 0.01), 0.0, "전압 강하가 없는 도선"),
        Case((5.0, 0.0), REJECT, "열린 회로: 전류 0으로 나눌 수 없다"),
        Case((3.3, -0.01), REJECT, "부호가 반대: 음수 저항"),
        Case((NAN, 0.01), REJECT, "nan 전압"),
    )),
    FunctionSpecification("calculate_power_watts", (
        Case((3.3, 0.01), 0.033, "본문 12절: 33mW"),
        Case((1.3, 1.3 / 470), 1.3 * 1.3 / 470, "본문 11절의 저항: 약 3.6mW"),
        Case((5.0, 0.0), 0.0, "전류가 없으면 전력도 없다"),
        Case((NAN, 0.01), REJECT, "nan 전압"),
        Case((3.3, INFINITY), REJECT, "inf 전류"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 1 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
