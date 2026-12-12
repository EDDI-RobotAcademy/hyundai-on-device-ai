"""Lab 2 단위 테스트: 조각의 실제 결과와 바이트 연습 점검기.

C 컴파일러가 없으면 건너뛴다. 실행: python3 -m unittest discover -s lab2-fields-and-bytes -v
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

import fields_lab  # noqa: E402  (8차시 Lab 1 폴더를 sys.path에 넣는다)
import c_build  # noqa: E402

COMPILER = c_build.find_compiler()
NEEDS_COMPILER = unittest.skipIf(COMPILER is None, "C 컴파일러가 없다")

CORRECT_BYTES = r"""
#include "byte_exercises.h"
#include <stdbool.h>

static bool is_valid_field(unsigned shift, unsigned width)
{
    return width >= 1u && width <= 8u && shift <= 8u - width;
}

ByteResult extract_field(uint8_t value, unsigned shift, unsigned width, uint8_t *field)
{
    if (field == NULL) {
        return BYTE_RESULT_NULL_ARGUMENT;
    }
    if (!is_valid_field(shift, width)) {
        return BYTE_RESULT_INVALID_FIELD;
    }
    *field = (uint8_t)((value >> shift) & ((1u << width) - 1u));
    return BYTE_RESULT_OK;
}

ByteResult insert_field(uint8_t *value, unsigned shift, unsigned width, uint8_t field)
{
    if (value == NULL) {
        return BYTE_RESULT_NULL_ARGUMENT;
    }
    if (!is_valid_field(shift, width)) {
        return BYTE_RESULT_INVALID_FIELD;
    }
    const unsigned field_mask = (1u << width) - 1u;
    if (field > field_mask) {
        return BYTE_RESULT_VALUE_TOO_LARGE;
    }
    *value = (uint8_t)((*value & ~(field_mask << shift)) | ((unsigned)field << shift));
    return BYTE_RESULT_OK;
}

ByteResult read_u16_big_endian(const uint8_t *bytes, size_t length, size_t offset, uint16_t *value)
{
    if (bytes == NULL || value == NULL) {
        return BYTE_RESULT_NULL_ARGUMENT;
    }
    if (offset > length || length - offset < 2u) {
        return BYTE_RESULT_OUT_OF_BOUNDS;
    }
    *value = (uint16_t)(((uint16_t)bytes[offset] << 8) | bytes[offset + 1u]);
    return BYTE_RESULT_OK;
}

ByteResult write_u16_big_endian(uint16_t value, uint8_t *bytes, size_t length, size_t offset)
{
    if (bytes == NULL) {
        return BYTE_RESULT_NULL_ARGUMENT;
    }
    if (offset > length || length - offset < 2u) {
        return BYTE_RESULT_OUT_OF_BOUNDS;
    }
    bytes[offset] = (uint8_t)(value >> 8);
    bytes[offset + 1u] = (uint8_t)(value & 0xFFu);
    return BYTE_RESULT_OK;
}

int32_t to_signed_16(uint16_t raw)
{
    return (raw >= 0x8000u) ? (int32_t)raw - 65536 : (int32_t)raw;
}
"""


def run_reveal(section: int) -> list[str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert fields_lab.main(["reveal", str(section)]) == 0
    return output.getvalue().splitlines()


def shown(lines: list[str]) -> list[str]:
    return [line.removeprefix("  → ") for line in lines if line.startswith("  → ")]


def run_checker(implementation: str | None) -> c_build.CheckerRun:
    with tempfile.TemporaryDirectory() as folder_text:
        folder = Path(folder_text)
        source = HERE / "byte_exercises.c"
        if implementation is not None:
            source = folder / "byte_exercises.c"
            source.write_text(implementation, encoding="utf-8")
        return c_build.run_exercise_checker(COMPILER, folder, HERE, source, "check_byte_exercises")


@NEEDS_COMPILER
class RevealTest(unittest.TestCase):
    def test_read_modify_write(self):
        self.assertEqual(shown(run_reveal(1)), ["0xA5", "0x04", "1"])

    def test_bit_fields(self):
        self.assertEqual(shown(run_reveal(2)), ["3", "2", "11", "0xD2"])

    def test_bytes(self):
        values = shown(run_reveal(3))
        self.assertEqual(values[:4], ["300 30.0", "11265", "45", "01 02"])
        self.assertIn(values[4], ("02 01", "01 02"))          # CPU 바이트 순서: 리틀 엔디언이면 02 01
        self.assertIn("실행하지 않는다", values[5])            # int로 승격된 값의 넘치는 이동
        self.assertEqual(values[6], "0x80000000")

    def test_signed(self):
        self.assertEqual(shown(run_reveal(4)), ["-100", "100", "65436", "-32768", "-100"])


@NEEDS_COMPILER
class ByteExerciseCheckerTest(unittest.TestCase):
    def assert_caught(self, original: str, mutated: str) -> None:
        self.assertEqual(CORRECT_BYTES.count(original), 1, original)
        run = run_checker(CORRECT_BYTES.replace(original, mutated))
        self.assertTrue(run.build.succeeded, run.build.diagnostics)
        self.assertNotEqual(run.exit_code, 0, f"잡지 못한 결함: {mutated!r}\n{run.output}")

    def test_starter_is_reported_as_not_written(self):
        run = run_checker(None)
        self.assertEqual(run.exit_code, 1, run.build.diagnostics)
        self.assertEqual(run.output.count("아직 작성하지 않았다"), 5)

    def test_correct_implementation_passes_without_warnings(self):
        run = run_checker(CORRECT_BYTES)
        self.assertEqual(run.exit_code, 0, run.output)
        self.assertNotIn("warning", run.build.diagnostics)
        for line in ("■ extract_field: 16/16 통과", "■ insert_field: 15/15 통과", "■ read_u16_big_endian: 11/11 통과",
                     "■ write_u16_big_endian: 8/8 통과", "■ to_signed_16: 6/6 통과"):
            self.assertIn(line, run.output)

    def test_field_mutations(self):
        self.assert_caught("return width >= 1u && width <= 8u && shift <= 8u - width;",
                           "return width >= 1u && width <= 8u && shift + width <= 8u;")      # 큰 shift에서 덧셈이 넘친다
        self.assert_caught("*field = (uint8_t)((value >> shift) & ((1u << width) - 1u));",
                           "*field = (uint8_t)(value >> shift);")
        self.assert_caught("    if (field > field_mask) {", "    if (field > field_mask + 1u) {")
        self.assert_caught("*value = (uint8_t)((*value & ~(field_mask << shift)) | ((unsigned)field << shift));",
                           "*value = (uint8_t)(*value | ((unsigned)field << shift));")

    def test_byte_order_mutations(self):
        self.assert_caught("*value = (uint16_t)(((uint16_t)bytes[offset] << 8) | bytes[offset + 1u]);",
                           "*value = (uint16_t)(((uint16_t)bytes[offset + 1u] << 8) | bytes[offset]);")
        self.assert_caught("*value = (uint16_t)(((uint16_t)bytes[offset] << 8) | bytes[offset + 1u]);",
                           "*value = (uint16_t)(bytes[offset] + bytes[offset + 1u]);")
        self.assert_caught("    bytes[offset] = (uint8_t)(value >> 8);\n    bytes[offset + 1u] = (uint8_t)(value & 0xFFu);",
                           "    bytes[offset] = (uint8_t)(value & 0xFFu);\n    bytes[offset + 1u] = (uint8_t)(value >> 8);")

    def test_bounds_mutations(self):
        self.assert_caught("    if (offset > length || length - offset < 2u) {\n        return BYTE_RESULT_OUT_OF_BOUNDS;\n    }\n    *value",
                           "    if (offset + 2u > length) {\n        return BYTE_RESULT_OUT_OF_BOUNDS;\n    }\n    *value")
        self.assert_caught("    if (offset > length || length - offset < 2u) {\n        return BYTE_RESULT_OUT_OF_BOUNDS;\n    }\n    bytes[offset]",
                           "    if (length - offset < 1u) {\n        return BYTE_RESULT_OUT_OF_BOUNDS;\n    }\n    bytes[offset]")

    def test_signed_mutation(self):
        self.assert_caught("return (raw >= 0x8000u) ? (int32_t)raw - 65536 : (int32_t)raw;",
                           "return (raw > 0x8000u) ? (int32_t)raw - 65536 : (int32_t)raw;")
        self.assert_caught("return (raw >= 0x8000u) ? (int32_t)raw - 65536 : (int32_t)raw;", "return (int32_t)raw;")


if __name__ == "__main__":
    unittest.main()
