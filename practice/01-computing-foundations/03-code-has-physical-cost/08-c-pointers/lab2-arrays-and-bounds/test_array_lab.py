"""Lab 2 단위 테스트: 조각의 실제 결과와 연습 점검기.

C 컴파일러가 없으면 건너뛴다. 실행: python3 -m unittest discover -s lab2-arrays-and-bounds -v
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

import array_lab  # noqa: E402  (Lab 1 폴더를 sys.path에 넣는다)
import c_build  # noqa: E402

COMPILER = c_build.find_compiler()
NEEDS_COMPILER = unittest.skipIf(COMPILER is None, "C 컴파일러가 없다")

CORRECT_ARRAYS = r"""
#include "array_exercises.h"

ArrayResult sum_samples(const int16_t *samples, size_t count, int64_t *sum)
{
    if (samples == NULL || sum == NULL) {
        return ARRAY_RESULT_NULL_ARGUMENT;
    }
    int64_t total = 0;
    for (size_t i = 0; i < count; ++i) {
        total += samples[i];
    }
    *sum = total;
    return ARRAY_RESULT_OK;
}

ArrayResult copy_samples(int16_t *destination, size_t destination_capacity,
                         const int16_t *source, size_t source_count)
{
    if (destination == NULL || source == NULL) {
        return ARRAY_RESULT_NULL_ARGUMENT;
    }
    if (destination_capacity < source_count) {
        return ARRAY_RESULT_TOO_SMALL;
    }
    for (size_t i = 0; i < source_count; ++i) {
        destination[i] = source[i];
    }
    return ARRAY_RESULT_OK;
}

ArrayResult find_first_at_least(const int16_t *samples, size_t count, int16_t threshold, size_t *index)
{
    if (samples == NULL || index == NULL) {
        return ARRAY_RESULT_NULL_ARGUMENT;
    }
    for (size_t i = 0; i < count; ++i) {
        if (samples[i] >= threshold) {
            *index = i;
            return ARRAY_RESULT_OK;
        }
    }
    return ARRAY_RESULT_NOT_FOUND;
}

ArrayResult reverse_samples(int16_t *samples, size_t count)
{
    if (samples == NULL) {
        return ARRAY_RESULT_NULL_ARGUMENT;
    }
    if (count < 2) {
        return ARRAY_RESULT_OK;
    }
    int16_t *left = samples;
    int16_t *right = samples + count - 1;
    while (left < right) {
        const int16_t saved = *left;
        *left = *right;
        *right = saved;
        ++left;
        --right;
    }
    return ARRAY_RESULT_OK;
}
"""


def run_reveal(section: int) -> list[str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert array_lab.main(["reveal", str(section)]) == 0
    return output.getvalue().splitlines()


def shown(lines: list[str]) -> list[str]:
    return [line.removeprefix("  → ") for line in lines if line.startswith("  → ")]


def run_checker(implementation: str | None) -> c_build.CheckerRun:
    with tempfile.TemporaryDirectory() as folder_text:
        folder = Path(folder_text)
        source = HERE / "array_exercises.c"
        if implementation is not None:
            source = folder / "array_exercises.c"
            source.write_text(implementation, encoding="utf-8")
        return c_build.run_exercise_checker(COMPILER, folder, HERE, source, "check_array_exercises")


@NEEDS_COMPILER
class RevealTest(unittest.TestCase):
    def test_arrays(self):
        lines = run_reveal(1)
        self.assertEqual(shown(lines), ["10 40", "16", "4", "8", "8", "20 20 20", "10 0 0 0"])
        self.assertTrue(any("-Wsizeof-array-argument" in line for line in lines))

    def test_pointer_arithmetic_counts_elements(self):
        self.assertEqual(shown(run_reveal(2)), ["4", "8", "3", "12", "30", "100"])

    def test_out_of_bounds_snippets_compile_but_do_not_run(self):
        values = shown(run_reveal(3))
        self.assertEqual(len([value for value in values if "실행하지 않는다" in value]), 2)
        self.assertEqual(values[2:], ["1", "100"])


@NEEDS_COMPILER
class ArrayExerciseCheckerTest(unittest.TestCase):
    def assert_caught(self, original: str, mutated: str) -> None:
        self.assertEqual(CORRECT_ARRAYS.count(original), 1, original)
        run = run_checker(CORRECT_ARRAYS.replace(original, mutated))
        self.assertTrue(run.build.succeeded, run.build.diagnostics)
        self.assertNotEqual(run.exit_code, 0, f"잡지 못한 결함: {mutated!r}\n{run.output}")

    def test_starter_is_reported_as_not_written(self):
        run = run_checker(None)
        self.assertEqual(run.exit_code, 1, run.build.diagnostics)
        self.assertEqual(run.output.count("아직 작성하지 않았다"), 4)

    def test_correct_implementation_passes_without_warnings(self):
        run = run_checker(CORRECT_ARRAYS)
        self.assertEqual(run.exit_code, 0, run.output)
        self.assertNotIn("warning", run.build.diagnostics)
        for line in ("■ sum_samples: 10/10 통과", "■ copy_samples: 15/15 통과",
                     "■ find_first_at_least: 12/12 통과", "■ reverse_samples: 9/9 통과"):
            self.assertIn(line, run.output)

    def test_over_read_is_caught_by_guard_values(self):
        run = run_checker(CORRECT_ARRAYS.replace("for (size_t i = 0; i < count; ++i) {\n        total",
                                                 "for (size_t i = 0; i <= count; ++i) {\n        total"))
        self.assertEqual(run.exit_code, 1)
        self.assertIn("{1, 2, 3, 4} → 10", run.output)

    def test_sum_mutations(self):
        self.assert_caught("    int64_t total = 0;", "    int16_t total = 0;")
        self.assert_caught("if (samples == NULL || sum == NULL) {", "if (sum == NULL) {")

    def test_copy_mutations(self):
        self.assert_caught("if (destination_capacity < source_count)", "if (destination_capacity + 1 < source_count)")
        self.assert_caught("for (size_t i = 0; i < source_count; ++i)", "for (size_t i = 0; i <= source_count; ++i)")
        self.assert_caught("for (size_t i = 0; i < source_count; ++i)",
                           "for (size_t i = 0; i < destination_capacity; ++i)")
        self.assert_caught("if (destination == NULL || source == NULL)", "if (destination == NULL)")
        # 용량 바로 뒤 한 칸에만 쓰는 결함: 경계 표시값으로만 드러난다
        self.assert_caught("        destination[i] = source[i];\n    }\n",
                           "        destination[i] = source[i];\n    }\n    destination[destination_capacity] = 0;\n")

    def test_find_mutations(self):
        self.assert_caught("if (samples[i] >= threshold)", "if (samples[i] > threshold)")
        self.assert_caught("    return ARRAY_RESULT_NOT_FOUND;", "    *index = 0;\n    return ARRAY_RESULT_NOT_FOUND;")
        self.assert_caught("for (size_t i = 0; i < count; ++i) {\n        if (samples[i]",
                           "for (size_t i = 0; i <= count; ++i) {\n        if (samples[i]")

    def test_reverse_mutations(self):
        self.assert_caught("int16_t *right = samples + count - 1;", "int16_t *right = samples + count;")
        self.assert_caught("    while (left < right) {", "    while (left + 1 < right) {")
        self.assert_caught("        *right = saved;\n", "")


if __name__ == "__main__":
    unittest.main()
