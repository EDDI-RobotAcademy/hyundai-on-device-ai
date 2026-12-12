"""Lab 1 · 수의 표현, 비트 연산, 마스크 — 예측하고 확인하기 (본문 03~08, 26절).

    python3 bits_lab.py predict 1
    python3 bits_lab.py reveal 1

조각 도구는 모듈 3 · 8차시 Lab 1의 c_snippets.py를 쓴다 (같은 상위 폴더에 08-c-pointers가 있어야 한다).
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

SUPPORT_FOLDER = Path(__file__).resolve().parents[2] / "08-c-pointers" / "lab1-pointer-basics"
sys.path.insert(0, str(SUPPORT_FOLDER))

from c_snippets import Snippet, main as run_snippet_lab  # noqa: E402

PRELUDE = "#include <stdbool.h>\n"

NUMBERS = [
    Snippet("16진수 리터럴의 10진수 값 (본문 03절)", r"""
printf("%d %d %d\n", 0xA5, 0x80, 0x07);
"""),
    Snippet("10진수 165를 16진수로 출력", r"""
printf("0x%02X\n", 165);
"""),
    Snippet("고정 폭 정수의 크기 (본문 04절)", r"""
printf("%zu %zu %zu\n", sizeof(uint8_t), sizeof(uint16_t), sizeof(uint32_t));
"""),
    Snippet("uint8_t 255에 1을 더하면", r"""
uint8_t status = 255u;
status = (uint8_t)(status + 1u);
printf("%u\n", (unsigned)status);
"""),
    Snippet("uint8_t에 256을 넣으면", r"""
uint8_t too_large = 256;
printf("%u\n", (unsigned)too_large);
"""),
]

AND_OR_XOR = [
    Snippet("AND, OR, XOR (본문 05절)", r"""
unsigned first = 0xAu;     /* 1010 */
unsigned second = 0xCu;    /* 1100 */
printf("%X %X %X\n", first & second, first | second, first ^ second);
"""),
    Snippet("& 와 && 는 다르다", r"""
printf("%u %d\n", 0x82u & 0x02u, 0x82u && 0x02u);
"""),
    Snippet("bit 1이 꺼진 값에서", r"""
printf("%u %d\n", 0x80u & 0x02u, 0x80u && 0x02u);
"""),
]

NOT_AND_SHIFT = [
    Snippet("1을 왼쪽으로 두 칸 (본문 06절)", r"""
uint8_t mask = (uint8_t)(1u << 2);
printf("0x%02X\n", (unsigned)mask);
"""),
    Snippet("0xA0을 오른쪽으로 다섯 칸", r"""
printf("0x%02X\n", 0xA0u >> 5);
"""),
    Snippet("uint8_t에 ~를 쓰면 (정수 승격)", r"""
uint8_t alarm = 0x02u;
printf("0x%X\n", (unsigned)~alarm);
"""),
    Snippet("8비트로 다시 좁히면", r"""
uint8_t alarm = 0x02u;
printf("0x%02X\n", (unsigned)(uint8_t)~alarm);
"""),
    Snippet("~alarm이 0xFD와 같은가", r"""
uint8_t alarm = 0x02u;
printf("%d\n", ~alarm == 0xFD);
"""),
]

MASKS = [
    Snippet("마스크로 bit 1 확인 (본문 07절)", r"""
uint8_t status = 0x82u;
uint8_t mask = (uint8_t)(1u << 1);
if ((status & mask) != 0u) {
    puts("경고 플래그 ON");
} else {
    puts("경고 플래그 OFF");
}
"""),
    Snippet("켜고, 끄고, 뒤집기 (본문 08절)", r"""
uint8_t register_value = 0x80u;
const uint8_t alarm = (uint8_t)(1u << 1);
register_value = (uint8_t)(register_value | alarm);
printf("set:    0x%02X\n", (unsigned)register_value);
printf("alarm:  %s\n", (register_value & alarm) ? "ON" : "OFF");
register_value = (uint8_t)(register_value & (uint8_t)~alarm);
printf("clear:  0x%02X\n", (unsigned)register_value);
register_value = (uint8_t)(register_value ^ alarm);
printf("toggle: 0x%02X\n", (unsigned)register_value);
"""),
    Snippet("두 플래그를 각각 확인 (본문 26절 ②)", r"""
uint8_t status = 0x82u;
bool valid = (status & 0x80u) != 0u;
bool alert = (status & 0x02u) != 0u;
printf("%d %d\n", valid, alert);
"""),
    Snippet("= 는 대입이다 (본문 26절 ③)", r"""
uint8_t status = 0x82u;
status = 0x02u;
printf("0x%02X\n", (unsigned)status);
"""),
    Snippet("<< 는 이동이다 (본문 26절 ④)", r"""
uint8_t status = 0x82u;
printf("0x%X\n", (unsigned)(status << 1));
"""),
]

SECTIONS = [
    ("2진수, 16진수, 고정 폭 정수", NUMBERS),
    ("AND, OR, XOR와 논리 연산", AND_OR_XOR),
    ("NOT과 Shift", NOT_AND_SHIFT),
    ("마스크로 확인하고 바꾸기", MASKS),
]


def main(arguments: Sequence[str] | None = None) -> int:
    return run_snippet_lab(arguments, SECTIONS, "Lab 1 · 수의 표현, 비트 연산, 마스크", PRELUDE)


if __name__ == "__main__":
    sys.exit(main())
