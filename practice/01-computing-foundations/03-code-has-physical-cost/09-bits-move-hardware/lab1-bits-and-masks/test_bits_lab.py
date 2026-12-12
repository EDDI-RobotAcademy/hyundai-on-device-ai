"""Lab 1 단위 테스트: 조각의 실제 결과, bit_view, 비트 연습 점검기.

C 컴파일러가 없으면 컴파일이 필요한 테스트는 건너뛴다. 실행: python3 -m unittest discover -s lab1-bits-and-masks -v
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bit_view  # noqa: E402
import bits_lab  # noqa: E402  (8차시 Lab 1 폴더를 sys.path에 넣는다)
import c_build  # noqa: E402

COMPILER = c_build.find_compiler()
NEEDS_COMPILER = unittest.skipIf(COMPILER is None, "C 컴파일러가 없다")

CORRECT_BITS = r"""
#include "bit_exercises.h"
#include <stddef.h>

BitResult test_bit(uint8_t value, unsigned position, bool *is_set)
{
    if (is_set == NULL) {
        return BIT_RESULT_NULL_ARGUMENT;
    }
    if (position >= BIT_POSITION_COUNT) {
        return BIT_RESULT_INVALID_POSITION;
    }
    *is_set = (value & (1u << position)) != 0u;
    return BIT_RESULT_OK;
}

BitResult set_bit(uint8_t *value, unsigned position)
{
    if (value == NULL) {
        return BIT_RESULT_NULL_ARGUMENT;
    }
    if (position >= BIT_POSITION_COUNT) {
        return BIT_RESULT_INVALID_POSITION;
    }
    *value = (uint8_t)(*value | (1u << position));
    return BIT_RESULT_OK;
}

BitResult clear_bit(uint8_t *value, unsigned position)
{
    if (value == NULL) {
        return BIT_RESULT_NULL_ARGUMENT;
    }
    if (position >= BIT_POSITION_COUNT) {
        return BIT_RESULT_INVALID_POSITION;
    }
    *value = (uint8_t)(*value & (uint8_t)~(1u << position));
    return BIT_RESULT_OK;
}

BitResult toggle_bit(uint8_t *value, unsigned position)
{
    if (value == NULL) {
        return BIT_RESULT_NULL_ARGUMENT;
    }
    if (position >= BIT_POSITION_COUNT) {
        return BIT_RESULT_INVALID_POSITION;
    }
    *value = (uint8_t)(*value ^ (1u << position));
    return BIT_RESULT_OK;
}

unsigned count_set_bits(uint8_t value)
{
    unsigned count = 0u;
    for (unsigned position = 0u; position < BIT_POSITION_COUNT; ++position) {
        if ((value & (1u << position)) != 0u) {
            ++count;
        }
    }
    return count;
}
"""


def run_reveal(section: int) -> list[str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert bits_lab.main(["reveal", str(section)]) == 0
    return output.getvalue().splitlines()


def shown(lines: list[str]) -> list[str]:
    return [line.removeprefix("  → ") for line in lines if line.startswith("  → ")]


def run_checker(implementation: str | None) -> c_build.CheckerRun:
    with tempfile.TemporaryDirectory() as folder_text:
        folder = Path(folder_text)
        source = HERE / "bit_exercises.c"
        if implementation is not None:
            source = folder / "bit_exercises.c"
            source.write_text(implementation, encoding="utf-8")
        return c_build.run_exercise_checker(COMPILER, folder, HERE, source, "check_bit_exercises")


def run_view(arguments: list[str]) -> tuple[int, str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = bit_view.main(arguments)
    return code, output.getvalue()


class BitViewTest(unittest.TestCase):
    def test_parse_value_formats(self):
        self.assertEqual([bit_view.parse_value(text) for text in ("0x82", "0b1000_0010", "130", "0XA5")],
                         [130, 130, 130, 165])
        for bad in ("-1", "0xZZ", "twelve", ""):
            with self.assertRaises(ValueError):
                bit_view.parse_value(bad)

    def test_fields_of_lecture_example(self):
        code, text = run_view(["0xB2", "--field", "7=VALID", "--field", "6-4=MODE", "--field", "3-0=RANGE"])
        self.assertEqual(code, 0)
        self.assertIn("값 0xB2 = 178 = 1011 0010 (8비트)", text)
        self.assertIn("MODE         = 011₂ = 3", text)          # 본문 11절
        self.assertIn("RANGE        = 0010₂ = 2", text)

    def test_reserved_bits_are_reported(self):
        _, text = run_view(["0x84", "--field", "7=VALID", "--field", "1=ALERT"])
        self.assertIn("필드가 아닌 위치 중 1인 비트: 2", text)    # 본문 20절 case 6
        _, clean = run_view(["0x82", "--field", "7=VALID", "--field", "1=ALERT"])
        self.assertNotIn("필드가 아닌 위치", clean)

    def test_sixteen_bits(self):
        code, text = run_view(["0x012C", "--bits", "16"])
        self.assertEqual(code, 0)
        self.assertIn("= 300 = 0000 0001 0010 1100 (16비트)", text)

    def test_refuses_bad_input(self):
        self.assertEqual(run_view(["0x100"])[0], 2)                         # 8비트 초과
        self.assertEqual(run_view(["0x82", "--field", "8=TOO_HIGH"])[0], 2)
        self.assertEqual(run_view(["0x82", "--field", "4-6=REVERSED"])[0], 2)
        self.assertEqual(run_view(["0x82", "--field", "6-4=A", "--field", "4=B"])[0], 2)   # 겹침
        self.assertEqual(run_view(["0x82", "--field", "7=1BAD"])[0], 2)


@NEEDS_COMPILER
class RevealTest(unittest.TestCase):
    def test_numbers(self):
        lines = run_reveal(1)
        self.assertEqual(shown(lines), ["165 128 7", "0xA5", "1 2 4", "0", "0"])
        self.assertTrue(any("256" in line and "경고" in line for line in lines))

    def test_and_or_xor(self):
        self.assertEqual(shown(run_reveal(2)), ["8 E 6", "2 1", "0 1"])

    def test_not_and_shift(self):
        self.assertEqual(shown(run_reveal(3)), ["0x04", "0x05", "0xFFFFFFFD", "0xFD", "0"])

    def test_masks_and_quiz(self):
        self.assertEqual(shown(run_reveal(4)), ["경고 플래그 ON", "set:    0x82", "alarm:  ON", "clear:  0x80",
                                                "toggle: 0x82", "1 1", "0x02", "0x104"])


@NEEDS_COMPILER
class BitExerciseCheckerTest(unittest.TestCase):
    def assert_caught(self, original: str, mutated: str) -> None:
        self.assertEqual(CORRECT_BITS.count(original), 1, original)
        run = run_checker(CORRECT_BITS.replace(original, mutated))
        self.assertTrue(run.build.succeeded, run.build.diagnostics)
        self.assertNotEqual(run.exit_code, 0, f"잡지 못한 결함: {mutated!r}\n{run.output}")

    def test_starter_is_reported_as_not_written(self):
        run = run_checker(None)
        self.assertEqual(run.exit_code, 1, run.build.diagnostics)
        self.assertEqual(run.output.count("아직 작성하지 않았다"), 5)

    def test_correct_implementation_passes_without_warnings(self):
        run = run_checker(CORRECT_BITS)
        self.assertEqual(run.exit_code, 0, run.output)
        self.assertNotIn("warning", run.build.diagnostics)
        for line in ("■ test_bit: 15/15 통과", "■ set_bit: 12/12 통과", "■ clear_bit: 12/12 통과",
                     "■ toggle_bit: 12/12 통과", "■ count_set_bits: 5/5 통과"):
            self.assertIn(line, run.output)

    def test_test_bit_mutations(self):
        self.assert_caught("*is_set = (value & (1u << position)) != 0u;", "*is_set = (value && (1u << position)) != 0u;")
        self.assert_caught("*is_set = (value & (1u << position)) != 0u;", "*is_set = (value & (1u << position)) == 1u;")
        self.assert_caught("    if (position >= BIT_POSITION_COUNT) {\n        return BIT_RESULT_INVALID_POSITION;\n    }\n    *is_set",
                           "    *is_set")

    def test_change_mutations(self):
        self.assert_caught("*value = (uint8_t)(*value | (1u << position));", "*value = (uint8_t)(1u << position);")
        self.assert_caught("*value = (uint8_t)(*value & (uint8_t)~(1u << position));",
                           "*value = (uint8_t)(*value & (1u << position));")
        self.assert_caught("*value = (uint8_t)(*value ^ (1u << position));", "*value = (uint8_t)(*value | (1u << position));")
        self.assert_caught("*value = (uint8_t)(*value ^ (1u << position));", "*value = (uint8_t)(*value ^ (2u << position));")

    def test_count_mutation(self):
        self.assert_caught("for (unsigned position = 0u; position < BIT_POSITION_COUNT; ++position) {\n        if ((value",
                           "for (unsigned position = 0u; position + 1u < BIT_POSITION_COUNT; ++position) {\n        if ((value")


if __name__ == "__main__":
    unittest.main()
