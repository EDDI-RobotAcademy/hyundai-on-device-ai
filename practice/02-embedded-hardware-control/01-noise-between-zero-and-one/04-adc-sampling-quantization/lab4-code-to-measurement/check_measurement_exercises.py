"""Lab 4 연습 문제 점검기.

사용: python3 check_measurement_exercises.py [--file measurement_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))   # 1차시 공통 점검기
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402

DEFAULT_FILE = HERE / "measurement_exercises.py"
NAN = float("nan")
INFINITY = float("inf")
REJECT = ExpectedError(ValueError)
HOUR_SECONDS = 3600.0

SPECIFICATIONS = (
    FunctionSpecification("volts_to_celsius", (
        Case((0.75, 0.50, 0.01), (0.75 - 0.50) / 0.01, "본문 21절: 25°C"),
        Case((0.50, 0.50, 0.01), 0.0, "0°C"),
        Case((0.40, 0.50, 0.01), (0.40 - 0.50) / 0.01, "영하 10°C"),
        Case((1.50, 0.50, 0.01), (1.50 - 0.50) / 0.01, "100°C"),
        Case((0.75, 0.0, 0.01), 0.75 / 0.01, "0°C에서 0V인 센서"),
        Case((0.75, 0.50, 0.0), REJECT, "기울기 0"),
        Case((0.75, 0.50, -0.01), REJECT, "음수 기울기는 이 함수의 범위 밖"),
        Case((NAN, 0.50, 0.01), REJECT),
        Case((0.75, INFINITY, 0.01), REJECT),
    )),
    FunctionSpecification("raw_bits_per_second", (
        Case((1, 1000.0, 12), 12000.0, "본문 25절: 12,000 bit/s"),
        Case((4, 1000.0, 12), 48000.0, "채널 4개"),
        Case((1, 10.0, 12), 120.0, "온도 감시 10Hz"),
        Case((2, 44100.0, 16), 2 * 44100 * 16.0, "오디오 스테레오"),
        Case((0, 1000.0, 12), REJECT, "채널 0"),
        Case((1, 0.0, 12), REJECT),
        Case((1, 1000.0, 0), REJECT, "0비트"),
        Case((1.0, 1000.0, 12), REJECT, "채널이 실수"),
        Case((True, 1000.0, 12), REJECT, "채널이 bool"),
        Case((1, NAN, 12), REJECT),
    )),
    FunctionSpecification("stored_bytes", (
        Case((1, 1000.0, 1.0, 2, 0), 2000.0, "16비트로 저장: 1,500이 아니라 2,000"),
        Case((1, 1000.0, 1.0, 2, 8), 10000.0, "타임스탬프 8바이트"),
        Case((4, 1000.0, 1.0, 2, 8), 16000.0, "채널 4개가 타임스탬프 하나를 나눠 쓴다"),
        Case((1, 1000.0, HOUR_SECONDS, 2, 8), 10000.0 * HOUR_SECONDS, "한 시간"),
        Case((1, 0.1, 86400.0, 2, 8), 0.1 * 86400 * 10, "10초에 한 번, 하루"),
        Case((1, 1000.0, 1.0, 0, 8), REJECT, "샘플 0바이트"),
        Case((1, 1000.0, 1.0, 2, -1), REJECT),
        Case((1, 1000.0, 0.0, 2, 0), REJECT, "0초"),
        Case((1, 1000.0, 1.0, 2.0, 0), REJECT, "바이트가 실수"),
        Case((1, INFINITY, 1.0, 2, 0), REJECT),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
