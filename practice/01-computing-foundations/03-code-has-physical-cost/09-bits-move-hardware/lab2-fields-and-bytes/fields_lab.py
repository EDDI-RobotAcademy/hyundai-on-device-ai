"""Lab 2 · 레지스터, 비트 필드, 바이트 결합, 부호 — 예측하고 확인하기 (본문 09~13절).

    python3 fields_lab.py predict 1
    python3 fields_lab.py reveal 1
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

SUPPORT_FOLDER = Path(__file__).resolve().parents[2] / "08-c-pointers" / "lab1-pointer-basics"
sys.path.insert(0, str(SUPPORT_FOLDER))

from c_snippets import Snippet, main as run_snippet_lab  # noqa: E402

PRELUDE = "#include <stdbool.h>\n"

READ_MODIFY_WRITE = [
    Snippet("읽고, bit 2만 바꾸고, 쓴다 (본문 10절)", r"""
uint8_t register_value = 0xA1u;
register_value = (uint8_t)(register_value | (1u << 2));
printf("0x%02X\n", (unsigned)register_value);
"""),
    Snippet("읽지 않고 마스크만 쓰면", r"""
uint8_t register_value = 0xA1u;
register_value = (uint8_t)(1u << 2);
printf("0x%02X\n", (unsigned)register_value);
"""),
    Snippet("0이 '눌림'인 입력 (Active Low, 본문 09절)", r"""
uint8_t input_pins = 0xFEu;                    /* bit 0이 0 */
bool button_pressed = (input_pins & 0x01u) == 0u;
printf("%d\n", button_pressed);
"""),
]

BIT_FIELDS = [
    Snippet("bit 6~4의 동작 모드 (본문 11절)", r"""
uint8_t status = 0xB2u;
uint8_t mode = (uint8_t)((status >> 4) & 0x07u);
printf("%u\n", (unsigned)mode);
"""),
    Snippet("bit 3~0의 측정 범위 번호", r"""
uint8_t status = 0xB2u;
printf("%u\n", (unsigned)(status & 0x0Fu));
"""),
    Snippet("마스크를 빼먹으면", r"""
uint8_t status = 0xB2u;
printf("%u\n", (unsigned)(status >> 4));
"""),
    Snippet("모드만 5로 바꾸고 나머지는 그대로", r"""
uint8_t status = 0xB2u;
status = (uint8_t)((status & (uint8_t)~(0x07u << 4)) | (5u << 4));
printf("0x%02X\n", (unsigned)status);
"""),
]

BYTES = [
    Snippet("상위 바이트 먼저: 0x01, 0x2C (본문 12절)", r"""
uint8_t high = 0x01u;
uint8_t low = 0x2Cu;
uint16_t raw = (uint16_t)(((uint16_t)high << 8) | low);
float temperature_celsius = raw / 10.0f;
printf("%u %.1f\n", (unsigned)raw, temperature_celsius);
"""),
    Snippet("순서를 바꿔 결합하면", r"""
uint8_t high = 0x01u;
uint8_t low = 0x2Cu;
printf("%u\n", (unsigned)(uint16_t)(((uint16_t)low << 8) | high));
"""),
    Snippet("두 바이트를 그냥 더하면 (본문 25절)", r"""
uint8_t high = 0x01u;
uint8_t low = 0x2Cu;
printf("%u\n", (unsigned)(high + low));
"""),
    Snippet("16비트 값을 두 바이트로 나누기", r"""
uint16_t value = 0x0102u;
uint8_t high = (uint8_t)(value >> 8);
uint8_t low = (uint8_t)(value & 0xFFu);
printf("%02X %02X\n", (unsigned)high, (unsigned)low);
"""),
    Snippet("같은 값을 memcpy로 바이트에 옮기면 (CPU의 바이트 순서)", r"""
uint16_t value = 0x0102u;
uint8_t bytes[2];
memcpy(bytes, &value, sizeof value);
printf("%02X %02X\n", (unsigned)bytes[0], (unsigned)bytes[1]);
"""),
    Snippet("uint8_t를 24칸 이동하면 (int로 승격된 뒤 이동)", r"""
uint8_t high = 0x80u;
uint32_t value = high << 24;
printf("0x%08X\n", (unsigned)value);
""", runs=False),
    Snippet("먼저 uint32_t로 바꾸고 이동하면", r"""
uint8_t high = 0x80u;
uint32_t value = (uint32_t)high << 24;
printf("0x%08X\n", (unsigned)value);
"""),
]

SIGNED = [
    Snippet("0xFF9C를 2의 보수로 해석 (본문 13절)", r"""
uint16_t raw = 0xFF9Cu;
int32_t signed_value = (raw >= 0x8000u) ? ((int32_t)raw - 65536) : (int32_t)raw;
printf("%d\n", (int)signed_value);
"""),
    Snippet("0x0064는", r"""
uint16_t raw = 0x0064u;
int32_t signed_value = (raw >= 0x8000u) ? ((int32_t)raw - 65536) : (int32_t)raw;
printf("%d\n", (int)signed_value);
"""),
    Snippet("부호 해석을 잊으면", r"""
uint16_t raw = 0xFF9Cu;
int32_t value = raw;
printf("%d\n", (int)value);
"""),
    Snippet("가장 작은 값 0x8000", r"""
uint16_t raw = 0x8000u;
int32_t signed_value = (raw >= 0x8000u) ? ((int32_t)raw - 65536) : (int32_t)raw;
printf("%d\n", (int)signed_value);
"""),
    Snippet("int16_t로 바로 바꾸면", r"""
uint16_t raw = 0xFF9Cu;
printf("%d\n", (int)(int16_t)raw);
"""),
]

SECTIONS = [
    ("레지스터와 Read-Modify-Write", READ_MODIFY_WRITE),
    ("한 바이트에 담긴 여러 필드", BIT_FIELDS),
    ("두 바이트가 하나의 값이 된다", BYTES),
    ("부호 있는 값", SIGNED),
]


def main(arguments: Sequence[str] | None = None) -> int:
    return run_snippet_lab(arguments, SECTIONS, "Lab 2 · 레지스터, 비트 필드, 바이트 결합, 부호", PRELUDE)


if __name__ == "__main__":
    sys.exit(main())
