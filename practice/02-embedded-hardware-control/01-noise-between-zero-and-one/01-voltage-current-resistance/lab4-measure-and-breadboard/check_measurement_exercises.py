"""Lab 4 연습 문제 점검기.

사용: python3 check_measurement_exercises.py [--file measurement_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
judge_meter_setup은 전압·전류·저항 × 병렬·직렬 × 전원 켜짐·꺼짐의 12가지를 모두 확인한다.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                              # 학습자 파일이 meter_model을 불러올 수 있게
sys.path.insert(1, str(HERE.parent / "lab1-ohms-law"))
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (Lab 1의 공통 점검기)
from meter_model import Connection, MeterVerdict, Quantity  # noqa: E402

DEFAULT_FILE = HERE / "measurement_exercises.py"
NAN = float("nan")
REJECT = ExpectedError(ValueError)
POWERED, UNPOWERED = True, False

METER_RULES = (   # (측정할 값, 연결, 전원, 기대 판단, 설명) — 본문 14절 표와 20절 오해 6
    (Quantity.VOLTAGE, Connection.PARALLEL, POWERED, MeterVerdict.SAFE_TO_MEASURE, "전압은 양 끝에 병렬"),
    (Quantity.VOLTAGE, Connection.PARALLEL, UNPOWERED, MeterVerdict.MISLEADING_READING, "전원이 꺼져 있으면 0V"),
    (Quantity.VOLTAGE, Connection.SERIES, POWERED, MeterVerdict.MISLEADING_READING, "전압계의 높은 입력 저항이 경로를 막는다"),
    (Quantity.VOLTAGE, Connection.SERIES, UNPOWERED, MeterVerdict.MISLEADING_READING, "연결도 전원도 틀렸다"),
    (Quantity.CURRENT, Connection.SERIES, POWERED, MeterVerdict.SAFE_TO_MEASURE, "전류는 경로를 끊고 직렬"),
    (Quantity.CURRENT, Connection.SERIES, UNPOWERED, MeterVerdict.MISLEADING_READING, "전원이 꺼져 있으면 0A"),
    (Quantity.CURRENT, Connection.PARALLEL, POWERED, MeterVerdict.SHORT_CIRCUIT_RISK, "전류 모드를 양 끝에: 단락"),
    (Quantity.CURRENT, Connection.PARALLEL, UNPOWERED, MeterVerdict.SHORT_CIRCUIT_RISK, "켜는 순간 단락이다"),
    (Quantity.RESISTANCE, Connection.PARALLEL, UNPOWERED, MeterVerdict.SAFE_TO_MEASURE, "전원을 끄고 양 끝에"),
    (Quantity.RESISTANCE, Connection.PARALLEL, POWERED, MeterVerdict.DO_NOT_MEASURE_POWERED, "통전 중에는 재지 않는다"),
    (Quantity.RESISTANCE, Connection.SERIES, POWERED, MeterVerdict.DO_NOT_MEASURE_POWERED, "규칙 1이 먼저다"),
    (Quantity.RESISTANCE, Connection.SERIES, UNPOWERED, MeterVerdict.MISLEADING_READING, "경로 사이에 넣으면 뜻이 없다"),
)

SPECIFICATIONS = (
    FunctionSpecification("resistance_range_ohms", (
        Case((330, 5), (313.5, 346.5), "본문 13절: 주황-주황-갈색-금색"),
        Case((1000, 1), (990.0, 1010.0)),
        Case((470, 10), (423.0, 517.0)),
        Case((330, 0), (330.0, 330.0), "허용오차 0: 범위가 한 점"),
        Case((0, 5), REJECT, "0Ω"),
        Case((330, -1), REJECT, "음수 허용오차"),
        Case((330, 100), REJECT, "100% 이상: 0Ω까지 포함하는 범위는 뜻이 없다"),
        Case((NAN, 5), REJECT, "nan"),
    )),
    FunctionSpecification("current_range_amperes", (
        Case((3.3, 330, 5), (3.3 / 346.5, 3.3 / 313.5), "본문 21절: 약 9.52~10.53mA"),
        Case((3.3, 330, 0), (0.01, 0.01)),
        Case((5.0, 1000, 1), (5.0 / 1010, 5.0 / 990)),
        Case((0.0, 330, 5), (0.0, 0.0), "전압 0"),
        Case((-3.3, 330, 5), REJECT, "음수 전압은 다루지 않는다"),
        Case((3.3, 0, 5), REJECT, "0Ω"),
        Case((3.3, 330, 100), REJECT, "100% 허용오차"),
    )),
    FunctionSpecification("judge_meter_setup", tuple(
        Case((quantity, connection, is_powered), verdict,
             f"{quantity.value}, {connection.name}, 전원 {'켜짐' if is_powered else '꺼짐'}: {note}")
        for quantity, connection, is_powered, verdict, note in METER_RULES)),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
