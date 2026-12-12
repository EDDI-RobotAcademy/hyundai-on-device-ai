"""Lab 3 연습 문제 점검기.

사용: python3 check_sensor_exercises.py [--file sensor_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                                                               # sensor_model
sys.path.insert(1, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402
from sensor_model import SensorPosition  # noqa: E402

DEFAULT_FILE = HERE / "sensor_exercises.py"
NAN = float("nan")
REJECT = ExpectedError(ValueError)
BOTTOM = SensorPosition.BOTTOM
TOP = SensorPosition.TOP

SPECIFICATIONS = (
    FunctionSpecification("adc_code", (
        Case((1.65, 3.3, 10), 512, "본문 10절의 1.65V를 10비트로"),
        Case((1.1, 3.3, 10), 341, "부하가 걸린 1.10V (본문 13절)"),
        Case((0.0, 3.3, 10), 0, "0V"),
        Case((3.3, 3.3, 10), 1023, "기준 전압 = 가장 큰 숫자"),
        Case((5.0, 3.3, 10), 1023, "범위 위는 자른다"),
        Case((-0.1, 3.3, 10), 0, "범위 아래는 자른다"),
        Case((1.65, 3.3, 4), 8, "4비트"),
        Case((0.00322, 3.3, 10), 0, "한 칸(3.22mV)보다 작으면 0"),
        Case((2.0, 3.3, 12), 2482, "12비트"),
        Case((1.0, 0.0, 10), REJECT, "기준 0V"),
        Case((1.0, 3.3, 0), REJECT, "0비트"),
        Case((1.0, 3.3, 10.0), REJECT, "비트 수가 실수"),
        Case((1.0, 3.3, True), REJECT, "비트 수가 bool"),
        Case((1.0, 3.3, 25), REJECT, "25비트"),
        Case((NAN, 3.3, 10), REJECT, "nan 전압"),
    )),
    FunctionSpecification("code_to_volts", (
        Case((512, 3.3, 10), 1.65),
        Case((0, 3.3, 10), 0.0),
        Case((1, 3.3, 10), 3.3 / 1024, "한 칸의 크기"),
        Case((1023, 3.3, 10), 3.3 * 1023 / 1024, "가장 큰 숫자도 3.3V보다 한 칸 낮다"),
        Case((8, 3.3, 4), 1.65, "4비트"),
        Case((1024, 3.3, 10), REJECT, "범위 밖 숫자"),
        Case((-1, 3.3, 10), REJECT, "음수 숫자"),
        Case((512.0, 3.3, 10), REJECT, "숫자가 실수"),
        Case((True, 3.3, 10), REJECT, "숫자가 bool"),
        Case((1, -3.3, 10), REJECT, "음수 기준"),
    )),
    FunctionSpecification("sensor_resistance_ohms", (
        Case((1.65, 3.3, 10000.0, BOTTOM), 10000.0, "절반이면 센서 = 고정 저항"),
        Case((1.1, 3.3, 10000.0, TOP), 20000.0, "센서가 위"),
        Case((1.1, 3.3, 10000.0, BOTTOM), 5000.0, "같은 전압, 센서가 아래"),
        Case((3.0, 3.3, 10000.0, BOTTOM), 100000.0),
        Case((0.3, 3.3, 10000.0, TOP), 100000.0, "위아래를 바꾸면 같은 저항이 반대쪽 전압이 된다"),
        Case((0.0, 3.3, 10000.0, BOTTOM), REJECT, "0V: 센서가 붙었는지 끊겼는지 모른다"),
        Case((3.3, 3.3, 10000.0, TOP), REJECT, "Vin과 같음"),
        Case((4.0, 3.3, 10000.0, BOTTOM), REJECT, "Vin보다 큼"),
        Case((1.0, 3.3, 0.0, BOTTOM), REJECT, "고정 저항 0Ω"),
        Case((1.0, 3.3, 10000.0, "bottom"), REJECT, "위치가 문자열"),
        Case((NAN, 3.3, 10000.0, BOTTOM), REJECT, "nan 전압"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
