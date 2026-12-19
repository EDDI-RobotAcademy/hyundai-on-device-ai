"""Lab 4 연습 문제 점검기.

사용: python3 check_board_exercises.py [--file board_exercises.py]
종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함.
학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
read_adc_code는 아래의 가상 포트로만 확인한다. 실제 SPI 장치에 접근하지 않는다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from circuit_check import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (모듈 1 · 1차시 공통 점검기)

DEFAULT_FILE = HERE / "board_exercises.py"
REJECT = ExpectedError(ValueError)
NOT_FOUND = ExpectedError(FileNotFoundError)
ASSUMED_CODES = (564, 0, 1023, 300, 512, 7, 900, 128)     # 가상 채널 0~7의 코드


class FakeMcp3008Port:
    """명령이 맞으면 그 채널의 코드를, 틀리면 FF FF FF(응답 없음)를 돌려주는 가상 포트."""

    def __init__(self, codes: Sequence[int] = ASSUMED_CODES, undefined_bits_high: bool = False) -> None:
        self.codes = tuple(codes)
        self.undefined_bits_high = undefined_bits_high

    def xfer2(self, data: Sequence[int]) -> list[int]:
        data = list(data)
        valid = len(data) == 3 and data[0] == 1 and data[2] == 0 and data[1] & 0x8F == 0x80
        if not valid:
            return [0xFF] * len(data)
        code = self.codes[(data[1] >> 4) & 0x07]
        undefined = 0xF8 if self.undefined_bits_high else 0x00             # 널 비트(0x04)는 항상 0
        return [0xFF if self.undefined_bits_high else 0x00, undefined | (code >> 8), code & 0xFF]

    def __repr__(self) -> str:
        return f"FakeMcp3008Port(undefined_bits_high={self.undefined_bits_high})"


class SilentPort:
    """아무도 MISO를 구동하지 않아 풀업 값만 읽히는 포트 (CS 미연결·전원 없음 등)."""

    def xfer2(self, data: Sequence[int]) -> list[int]:
        return [0xFF] * len(list(data))

    def __repr__(self) -> str:
        return "SilentPort()"


class ShortReplyPort:
    def xfer2(self, data: Sequence[int]) -> list[int]:
        return [0x00, 0x02]

    def __repr__(self) -> str:
        return "ShortReplyPort()"


PI_FILES = ["/dev/spidev0.0", "/dev/spidev0.1"]
ASSUMED_JETSON_FILES = ["/dev/spidev1.0", "/dev/spidev1.1"]          # 버스 번호는 가정

SPECIFICATIONS = (
    FunctionSpecification("parse_spidev_path", (
        Case(("/dev/spidev0.0",), (0, 0), "본문 13절"),
        Case(("/dev/spidev0.1",), (0, 1)),
        Case(("/dev/spidev1.0",), (1, 0), "Jetson 등: 버스 번호가 0이 아닐 수 있다"),
        Case(("/dev/spidev12.3",), (12, 3), "두 자리 번호"),
        Case(("/dev/spidev0",), REJECT, "C가 없다"),
        Case(("/dev/i2c-1",), REJECT, "SPI 장치 파일이 아니다"),
        Case(("spidev0.0",), REJECT, "/dev/ 없음"),
        Case(("/dev/spidev0.0.1",), REJECT),
        Case(("/dev/spidev-1.0",), REJECT, "음수"),
        Case((0,), REJECT, "문자열이 아님"),
    )),
    FunctionSpecification("find_spidev_path", (
        Case((PI_FILES, 0, 0), "/dev/spidev0.0", "Raspberry Pi CE0"),
        Case((PI_FILES, 0, 1), "/dev/spidev0.1"),
        Case((ASSUMED_JETSON_FILES, 1, 0), "/dev/spidev1.0"),
        Case((ASSUMED_JETSON_FILES, 0, 0), NOT_FOUND, "Pi 코드 open(0, 0)을 그대로 쓴 경우"),
        Case(([], 0, 0), NOT_FOUND, "SPI를 켜지 않았다"),
        Case((["/dev/spidev0.1", "/dev/spidev0.0"], 0, 0), "/dev/spidev0.0", "순서와 무관, 목록을 바꾸지 않는다",
             arguments_after=(["/dev/spidev0.1", "/dev/spidev0.0"], 0, 0)),
        Case((["/dev/spidev10.0", "/dev/spidev1.0"], 1, 0), "/dev/spidev1.0", "spidev10과 spidev1을 구분"),
        Case((["/dev/spidev0.0", "/dev/i2c-1"], 0, 0), REJECT, "형식이 다른 항목"),
        Case((PI_FILES, -1, 0), REJECT),
        Case((PI_FILES, 0, True), REJECT, "bool"),
    )),
    FunctionSpecification("read_adc_code", (
        Case((FakeMcp3008Port(), 0), 564, "본문 18, 19절"),
        Case((FakeMcp3008Port(), 3), 300),
        Case((FakeMcp3008Port(), 7), 128, "마지막 채널"),
        Case((FakeMcp3008Port(), 2), 1023, "가장 큰 코드"),
        Case((FakeMcp3008Port(undefined_bits_high=True), 0), 564, "정해지지 않은 비트가 1: 마스크가 필요하다"),
        Case((SilentPort(), 0), REJECT, "FF FF FF: 널 비트가 1"),
        Case((ShortReplyPort(), 0), REJECT, "두 바이트만 돌아옴"),
        Case((FakeMcp3008Port(), 8), REJECT, "채널은 0~7"),
        Case((FakeMcp3008Port(), -1), REJECT),
        Case((FakeMcp3008Port(), True), REJECT, "bool"),
    )),
)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lab 4 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, SPECIFICATIONS)


if __name__ == "__main__":
    sys.exit(main())
