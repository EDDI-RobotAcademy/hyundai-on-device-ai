"""Lab 3 연습 문제 점검기.

사용: python3 check_choice_exercises.py [--file choice_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (모듈 1 · 1차시 공통 점검기)

DEFAULT_FILE = HERE / "choice_exercises.py"
REJECT = ExpectedError(ValueError)

SPECIFICATIONS = (
    FunctionSpecification("spi_signal_wires", (
        Case((1,), 4, "SCLK·MOSI·MISO + CS0"),
        Case((2,), 5, "본문 07절: ADC와 디스플레이"),
        Case((4,), 7),
        Case((8,), 11),
        Case((100,), 103),
        Case((0,), REJECT, "장치가 없다"),
        Case((-2,), REJECT),
        Case((2.0,), REJECT, "정수가 아님"),
        Case((True,), REJECT, "bool"),
        Case(("2",), REJECT, "문자열"),
    )),
    FunctionSpecification("whole_read_speedup", (
        Case((10.0, 0.05, 2), 10.05 / 10.025, "본문 23절: 변환 10ms, SPI 0.05ms"),
        Case((0.0, 0.05, 2), 2.0, "고정 시간이 없으면 클록 배율 그대로"),
        Case((10.0, 0.0, 2), 1.0, "선 위 시간이 없으면 그대로"),
        Case((0.32, 921.6, 8), 921.92 / (0.32 + 115.2), "화면 전송: 거의 8배"),
        Case((10.0, 0.05, 0.5), 10.05 / 10.1, "클록을 낮추면 1보다 작다"),
        Case((-1.0, 0.05, 2), REJECT, "음수 시간"),
        Case((10.0, -0.05, 2), REJECT),
        Case((0.0, 0.0, 2), REJECT, "시간이 모두 0"),
        Case((10.0, 0.05, 0), REJECT, "배율 0"),
        Case((10.0, 0.05, True), REJECT, "bool"),
    )),
    FunctionSpecification("frames_per_second_limit", (
        Case((115200, 8e6), 8e6 / (115200 * 8), "240×240 RGB565 (가정), 8MHz"),
        Case((115200, 1e6), 1e6 / (115200 * 8)),
        Case((115200, 32e6), 32e6 / (115200 * 8)),
        Case((3, 1e6), 1e6 / 24, "본문 10절: 24µs마다 한 번"),
        Case((1, 8), 1.0),
        Case((0, 1e6), REJECT, "0바이트"),
        Case((115200.0, 1e6), REJECT, "정수가 아닌 바이트 수"),
        Case((115200, 0), REJECT, "클록 0"),
        Case((115200, -1e6), REJECT),
        Case((True, 1e6), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 3 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
