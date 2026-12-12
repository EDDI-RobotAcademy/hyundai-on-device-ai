"""값을 비트 위치와 함께 보여 주는 도구 (Lab 1·2, 본문 03·09·11절).

    python3 bit_view.py 0x82
    python3 bit_view.py 0x82 --field 7=VALID --field 1=ALERT
    python3 bit_view.py 0xB2 --field 7=VALID --field 6-4=MODE --field 3-0=RANGE
    python3 bit_view.py 0x012C --bits 16

값은 16진수(0x..), 2진수(0b..), 10진수로 줄 수 있다. 필드는 "높은 위치-낮은 위치=이름" 또는 "위치=이름"이다.
필드 이름과 의미는 사용자가 정한다. 도구는 장치 규격을 알지 못한다 (본문 01절: 규격이 비트에 의미를 부여한다).
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from typing import Sequence

ALLOWED_WIDTHS = (8, 16, 32)
FIELD_PATTERN = re.compile(r"^(\d+)(?:-(\d+))?=([A-Za-z_][A-Za-z0-9_]*)$")


@dataclass(frozen=True)
class BitField:
    name: str
    high: int        # 가장 높은 비트 위치 (포함)
    low: int         # 가장 낮은 비트 위치 (포함)

    @property
    def width(self) -> int:
        return self.high - self.low + 1


def parse_value(text: str) -> int:
    """0x / 0b / 10진수 문자열을 음이 아닌 정수로. 형식이 틀리면 ValueError."""
    cleaned = text.strip().replace("_", "").lower()
    try:
        if cleaned.startswith("0x"):
            value = int(cleaned[2:], 16)
        elif cleaned.startswith("0b"):
            value = int(cleaned[2:], 2)
        else:
            value = int(cleaned, 10)
    except ValueError:
        raise ValueError(f"숫자로 읽을 수 없다: {text!r} (예: 0x82, 0b10000010, 130)") from None
    if value < 0:
        raise ValueError(f"음수는 받지 않는다: {text!r}")
    return value


def parse_field(text: str, width: int) -> BitField:
    match = FIELD_PATTERN.match(text.strip())
    if not match:
        raise ValueError(f"필드 형식이 틀리다: {text!r} (예: 7=VALID, 6-4=MODE)")
    high = int(match.group(1))
    low = int(match.group(2)) if match.group(2) is not None else high
    if high < low:
        raise ValueError(f"높은 위치를 먼저 쓴다: {text!r} (예: 6-4)")
    if high >= width:
        raise ValueError(f"{width}비트 값에는 bit {high}가 없다: {text!r}")
    return BitField(match.group(3), high, low)


def check_no_overlap(fields: Sequence[BitField]) -> None:
    used: dict[int, str] = {}
    for field in fields:
        for position in range(field.low, field.high + 1):
            if position in used:
                raise ValueError(f"bit {position}이 {used[position]}와 {field.name}에 겹친다")
            used[position] = field.name


def field_value(value: int, field: BitField) -> int:
    return (value >> field.low) & ((1 << field.width) - 1)


def grouped_binary(value: int, width: int) -> str:
    digits = format(value, f"0{width}b")
    return " ".join(digits[i:i + 4] for i in range(0, width, 4))


def format_view(value: int, width: int, fields: Sequence[BitField]) -> str:
    hex_digits = width // 4
    lines = [f"값 0x{value:0{hex_digits}X} = {value} = {grouped_binary(value, width)} ({width}비트)", ""]
    positions = list(range(width - 1, -1, -1))
    lines.append("위치 " + " ".join(f"{position:>2}" for position in positions))
    lines.append("비트 " + " ".join(f"{(value >> position) & 1:>2}" for position in positions))
    if fields:
        lines += ["", "필드:"]
        for field in sorted(fields, key=lambda item: item.high, reverse=True):
            span = f"bit {field.high}" if field.width == 1 else f"bit {field.high}~{field.low}"
            extracted = field_value(value, field)
            binary = format(extracted, f"0{field.width}b")
            lines.append(f"  {span:<10} {field.name:<12} = {binary}₂ = {extracted}")
        covered = {position for field in fields for position in range(field.low, field.high + 1)}
        others = [position for position in positions if position not in covered]
        set_others = [position for position in others if (value >> position) & 1]
        if set_others:
            lines.append(f"  필드가 아닌 위치 중 1인 비트: {', '.join(str(position) for position in set_others)}")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="값을 비트 위치와 함께 보여 준다")
    parser.add_argument("values", nargs="+", help="0x82, 0b10000010, 130 등")
    parser.add_argument("--bits", type=int, default=8, choices=ALLOWED_WIDTHS)
    parser.add_argument("--field", action="append", default=[], help="7=VALID, 6-4=MODE 처럼 쓴다")
    options = parser.parse_args(arguments)
    try:
        fields = [parse_field(text, options.bits) for text in options.field]
        check_no_overlap(fields)
        values = [parse_value(text) for text in options.values]
    except ValueError as error:
        print(error)
        return 2
    too_large = [text for text, value in zip(options.values, values) if value >= 1 << options.bits]
    if too_large:
        print(f"{options.bits}비트에 담기지 않는 값: {', '.join(too_large)} (--bits 16 또는 32)")
        return 2
    print("\n\n".join(format_view(value, options.bits, fields) for value in values))
    return 0


if __name__ == "__main__":
    sys.exit(main())
