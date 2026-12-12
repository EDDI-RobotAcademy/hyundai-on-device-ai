"""Lab 3: vcgencmd get_throttled 값을 비트별로 풀어 읽는다 (본문 11, 14절).

Raspberry Pi OS의 `vcgencmd get_throttled`는 `throttled=0x50000` 같은 비트 묶음을 돌려준다.
0이 아니라고 해서 "지금 온도 때문에 느려지고 있다"는 뜻이 아니다. 어떤 비트가 켜졌는지,
그 비트가 **지금** 상태인지 **부팅 이후 한 번이라도** 일어난 일인지 구분해야 한다.

비트 의미는 Raspberry Pi 공식 문서(vcgencmd, get_throttled)의 표를 옮긴 것이다.
표에 없는 비트는 "문서 확인 필요"로 표시하고 의미를 추측하지 않는다.

실행 예:
    python3 throttled_flags.py 0x50000          # 값을 직접 넣어 해석 (어느 컴퓨터에서나)
    python3 throttled_flags.py --read           # Raspberry Pi에서 vcgencmd를 실행해 읽고 해석
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Sequence

MAX_FLAG_VALUE = 0xFFFFFFFF
VCGENCMD_TIMEOUT_SECONDS = 5


class FlagTiming(Enum):
    NOW = "지금"
    SINCE_BOOT = "부팅 이후 발생한 적 있음"


@dataclass(frozen=True)
class ThrottleFlag:
    bit: int
    meaning: str
    timing: FlagTiming


DOCUMENTED_FLAGS = (
    ThrottleFlag(0, "저전압 감지 (Under-voltage detected)", FlagTiming.NOW),
    ThrottleFlag(1, "ARM 클록 상한 제한 (Arm frequency capped)", FlagTiming.NOW),
    ThrottleFlag(2, "스로틀링 중 (Currently throttled)", FlagTiming.NOW),
    ThrottleFlag(3, "소프트 온도 제한 동작 중 (Soft temperature limit active)", FlagTiming.NOW),
    ThrottleFlag(16, "저전압 발생 (Under-voltage has occurred)", FlagTiming.SINCE_BOOT),
    ThrottleFlag(17, "ARM 클록 상한 제한 발생 (Arm frequency capping has occurred)", FlagTiming.SINCE_BOOT),
    ThrottleFlag(18, "스로틀링 발생 (Throttling has occurred)", FlagTiming.SINCE_BOOT),
    ThrottleFlag(19, "소프트 온도 제한 발생 (Soft temperature limit has occurred)", FlagTiming.SINCE_BOOT),
)
FLAGS_BY_BIT = {flag.bit: flag for flag in DOCUMENTED_FLAGS}


@dataclass(frozen=True)
class ThrottleReport:
    raw_value: int
    active_flags: tuple[ThrottleFlag, ...]
    undocumented_bits: tuple[int, ...]

    @property
    def limited_now(self) -> bool:
        return any(flag.timing is FlagTiming.NOW for flag in self.active_flags)


def parse_throttled_text(text: str) -> int:
    """'throttled=0x50000', '0x50000', '327680' 형식을 받는다. 형식이 틀리면 ValueError."""
    value_text = text.strip()
    if value_text.startswith("throttled="):
        value_text = value_text[len("throttled="):]
    try:
        value = int(value_text, 16) if value_text.lower().startswith("0x") else int(value_text, 10)
    except ValueError as error:
        raise ValueError(f"get_throttled 값으로 읽을 수 없다: {text!r}") from error
    if not 0 <= value <= MAX_FLAG_VALUE:
        raise ValueError(f"32비트 범위를 벗어난 값이다: {text!r}")
    return value


def decode_throttled(value: int) -> ThrottleReport:
    if not 0 <= value <= MAX_FLAG_VALUE:
        raise ValueError("32비트 범위를 벗어난 값이다")
    set_bits = [bit for bit in range(32) if value >> bit & 1]
    return ThrottleReport(value, tuple(FLAGS_BY_BIT[bit] for bit in set_bits if bit in FLAGS_BY_BIT),
                          tuple(bit for bit in set_bits if bit not in FLAGS_BY_BIT))


def format_report(report: ThrottleReport) -> str:
    lines = [f"get_throttled = 0x{report.raw_value:X}"]
    if report.raw_value == 0:
        lines.append("켜진 비트 없음: 부팅 이후 저전압·클록 제한·스로틀링이 기록되지 않았다")
        return "\n".join(lines)
    for timing in FlagTiming:
        flags = [flag for flag in report.active_flags if flag.timing is timing]
        if flags:
            lines.append(f"[{timing.value}]")
            lines += [f"  비트 {flag.bit:>2}: {flag.meaning}" for flag in flags]
    for bit in report.undocumented_bits:
        lines.append(f"  비트 {bit:>2}: 표에 없는 비트 (공식 문서를 확인한다)")
    if report.limited_now:
        lines.append("해석: 지금 제한이 걸려 있다. 이 상태에서 잰 성능은 제한된 상태의 성능이다")
    else:
        lines.append("해석: 지금은 제한이 없다. 과거 기록만 남아 있다 (지금 측정이 느린 이유로 바로 쓰지 않는다)")
    return "\n".join(lines)


def read_from_vcgencmd() -> str:
    executable = shutil.which("vcgencmd")
    if executable is None:
        raise FileNotFoundError("vcgencmd를 찾을 수 없다 (Raspberry Pi OS에서 실행한다)")
    completed = subprocess.run([executable, "get_throttled"], capture_output=True, text=True,
                               timeout=VCGENCMD_TIMEOUT_SECONDS, check=False)
    if completed.returncode != 0:
        raise OSError(f"vcgencmd 실패 (종료 코드 {completed.returncode}): {completed.stderr.strip()[:200]}")
    return completed.stdout


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="vcgencmd get_throttled 값 해석")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("value_text", nargs="?", help="예: 0x50000 또는 throttled=0x50000")
    source.add_argument("--read", action="store_true", help="vcgencmd get_throttled를 실행해 읽는다")
    options = parser.parse_args(arguments)
    try:
        text = read_from_vcgencmd() if options.read else options.value_text
        print(format_report(decode_throttled(parse_throttled_text(text))))
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
