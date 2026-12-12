"""입력 → 해석 → 판단 → 출력을 단계별로 확인한다 (본문 21~24절). 출력은 가상 표시등이다. 실제 GPIO를 쓰지 않는다.

    python3 verification_stages.py                              # 본문 20절의 일곱 프레임
    python3 verification_stages.py --packet "A5 80 01 2D"       # 직접 만든 프레임
    python3 verification_stages.py --fault disconnected         # 표시등 배선이 끊긴 상황

출력 단계는 "켜라고 요청했다"와 "켜진 것을 관측했다"를 따로 적는다 (본문 23절: 요청 ≠ 결과).
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Sequence

PACKET_LENGTH = 4
PACKET_HEADER = 0xA5
STATUS_VALID = 0x80
STATUS_ALERT = 0x02
STATUS_RESERVED = 0x7D
RAW_MAXIMUM_DECICELSIUS = 1000
APP_WARNING_ABOVE_DECICELSIUS = 300          # 학습용 프로그램 기준: 30.0 °C 초과

LECTURE_PACKETS = [
    "A5 80 00 FA", "A5 82 01 5E", "A5 80 01 2C", "FF 80 00 FA", "A5 00 00 FA", "A5 84 00 FA", "A5 80 04 01",
]


class PacketResult(Enum):
    OK = "OK"
    BAD_INPUT = "BAD_INPUT"            # 입력 단계: 16진수 두 자리 바이트로 읽을 수 없다
    BAD_LENGTH = "BAD_LENGTH"
    BAD_HEADER = "BAD_HEADER"
    BAD_STATUS = "BAD_STATUS"
    BAD_RANGE = "BAD_RANGE"


class IndicatorFault(Enum):
    NONE = "none"
    DISCONNECTED = "disconnected"      # 요청은 받지만 표시등이 켜지지 않는다 (배선 끊김)
    STUCK_ON = "stuck-on"              # 요청과 무관하게 계속 켜져 있다


@dataclass(frozen=True)
class SensorReading:
    temperature_decicelsius: int
    sensor_alert: bool                 # 장치가 보고한 상태


@dataclass(frozen=True)
class StageReport:
    packet_text: str
    input_bytes: bytes | None
    result: PacketResult
    reading: SensorReading | None
    app_warning: bool | None           # 프로그램의 판단 (해석에 실패하면 판단하지 않는다)
    requested_on: bool | None
    observed_on: bool | None


class VirtualIndicator:
    """가상 경고 표시등. request()는 요청만 기록하고, observe()가 실제로 켜졌는지를 따로 알려 준다."""

    def __init__(self, fault: IndicatorFault = IndicatorFault.NONE) -> None:
        self._fault = fault
        self._requested_on = False

    def request(self, turn_on: bool) -> None:
        self._requested_on = turn_on

    def observe(self) -> bool:
        if self._fault is IndicatorFault.DISCONNECTED:
            return False
        if self._fault is IndicatorFault.STUCK_ON:
            return True
        return self._requested_on


def read_input(packet_text: str) -> bytes | None:
    """입력 단계: "A5 80 00 FA" → 4바이트. 두 자리 16진수가 아닌 토큰이 있으면 None."""
    tokens = packet_text.split()
    if any(len(token) != 2 for token in tokens):
        return None
    try:
        return bytes(int(token, 16) for token in tokens)
    except ValueError:
        return None


def interpret_packet(packet: bytes) -> tuple[PacketResult, SensorReading | None]:
    """해석 단계: Lab 3의 C 파서와 같은 규칙을 Python으로 다시 쓴 기준 구현."""
    if len(packet) != PACKET_LENGTH:
        return PacketResult.BAD_LENGTH, None
    if packet[0] != PACKET_HEADER:
        return PacketResult.BAD_HEADER, None
    status = packet[1]
    if not status & STATUS_VALID or status & STATUS_RESERVED:
        return PacketResult.BAD_STATUS, None
    raw = int.from_bytes(packet[2:4], "big")
    if raw > RAW_MAXIMUM_DECICELSIUS:
        return PacketResult.BAD_RANGE, None
    return PacketResult.OK, SensorReading(raw, bool(status & STATUS_ALERT))


def judge_warning(reading: SensorReading) -> bool:
    """판단 단계: 프로그램 기준. 장치의 sensor_alert와 섞지 않는다."""
    return reading.temperature_decicelsius > APP_WARNING_ABOVE_DECICELSIUS


def run_stages(packet_text: str, indicator: VirtualIndicator) -> StageReport:
    packet = read_input(packet_text)
    if packet is None:
        return StageReport(packet_text, None, PacketResult.BAD_INPUT, None, None, None, None)
    result, reading = interpret_packet(packet)
    if reading is None:
        return StageReport(packet_text, packet, result, None, None, None, None)
    app_warning = judge_warning(reading)
    indicator.request(app_warning)
    return StageReport(packet_text, packet, result, reading, app_warning, app_warning, indicator.observe())


def output_verdict(report: StageReport) -> str:
    if report.requested_on is None:
        return "출력 없음 (판단 전 거절)"
    if report.requested_on == report.observed_on:
        return "요청 = 관측"
    return "불일치: 요청 " + ("ON" if report.requested_on else "OFF") + ", 관측 " + ("ON" if report.observed_on else "OFF")


def format_reports(reports: Sequence[StageReport]) -> str:
    lines = ["프레임         해석        온도      장치 경고  프로그램 경고  출력"]
    for report in reports:
        temperature = "-"
        alert = "-"
        if report.reading is not None:
            whole, tenth = divmod(report.reading.temperature_decicelsius, 10)
            temperature = f"{whole}.{tenth} °C"
            alert = "1" if report.reading.sensor_alert else "0"
        warning = "-" if report.app_warning is None else ("1" if report.app_warning else "0")
        lines.append(f"{report.packet_text:<14} {report.result.value:<11} {temperature:<9} {alert:<10} "
                     f"{warning:<14} {output_verdict(report)}")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="입력 → 해석 → 판단 → 출력 단계 확인 (가상 표시등)")
    parser.add_argument("--packet", action="append", help='"A5 80 01 2D" 처럼 두 자리 16진수 네 개')
    parser.add_argument("--fault", choices=[fault.value for fault in IndicatorFault], default=IndicatorFault.NONE.value)
    options = parser.parse_args(arguments)
    indicator = VirtualIndicator(IndicatorFault(options.fault))
    reports = [run_stages(text, indicator) for text in (options.packet or LECTURE_PACKETS)]
    print(format_reports(reports))
    mismatches = sum(1 for report in reports if report.requested_on is not None and report.requested_on != report.observed_on)
    if mismatches:
        print(f"\n요청과 관측이 다른 출력 {mismatches}건: 코드가 요청한 것과 실제로 일어난 것은 따로 확인해야 한다.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
