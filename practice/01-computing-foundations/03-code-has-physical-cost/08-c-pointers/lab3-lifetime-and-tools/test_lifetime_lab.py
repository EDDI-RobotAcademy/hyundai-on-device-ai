"""Lab 3 단위 테스트: 경고 조사 도구, 결함 예제의 정상 시나리오, 할당 추적 점검기.

C 컴파일러가 없으면 컴파일이 필요한 테스트는 건너뛴다. 결함 시나리오는 실행하지 않는다 (correct만 실행).
실행: python3 -m unittest discover -s lab3-lifetime-and-tools -v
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

import warning_survey  # noqa: E402  (Lab 1 폴더를 sys.path에 넣는다)
import c_build  # noqa: E402

COMPILER = c_build.find_compiler()
GCC = c_build.find_compiler("gcc")
NEEDS_COMPILER = unittest.skipIf(COMPILER is None, "C 컴파일러가 없다")
NEEDS_WRAP = unittest.skipIf(COMPILER is None or sys.platform == "darwin",
                             "C 컴파일러가 없거나 링커가 --wrap을 지원하지 않는다 (macOS)")

CORRECT_BUFFER = r"""
#include "sample_buffer.h"
#include <stdlib.h>

struct SampleBuffer {
    int16_t *samples;
    size_t capacity;
    size_t count;
};

SampleBufferResult sample_buffer_create(size_t capacity, SampleBuffer **created)
{
    if (created == NULL) {
        return SAMPLE_BUFFER_NULL_ARGUMENT;
    }
    if (capacity == 0 || capacity > SAMPLE_BUFFER_MAX_CAPACITY) {
        return SAMPLE_BUFFER_INVALID_CAPACITY;
    }
    SampleBuffer *buffer = malloc(sizeof *buffer);
    if (buffer == NULL) {
        return SAMPLE_BUFFER_OUT_OF_MEMORY;
    }
    buffer->samples = malloc(capacity * sizeof *buffer->samples);
    if (buffer->samples == NULL) {
        free(buffer);
        return SAMPLE_BUFFER_OUT_OF_MEMORY;
    }
    buffer->capacity = capacity;
    buffer->count = 0;
    *created = buffer;
    return SAMPLE_BUFFER_OK;
}

SampleBufferResult sample_buffer_append(SampleBuffer *buffer, int16_t sample)
{
    if (buffer == NULL) {
        return SAMPLE_BUFFER_NULL_ARGUMENT;
    }
    if (buffer->count == buffer->capacity) {
        return SAMPLE_BUFFER_FULL;
    }
    buffer->samples[buffer->count] = sample;
    ++buffer->count;
    return SAMPLE_BUFFER_OK;
}

SampleBufferResult sample_buffer_get(const SampleBuffer *buffer, size_t index, int16_t *sample)
{
    if (buffer == NULL || sample == NULL) {
        return SAMPLE_BUFFER_NULL_ARGUMENT;
    }
    if (index >= buffer->count) {
        return SAMPLE_BUFFER_OUT_OF_RANGE;
    }
    *sample = buffer->samples[index];
    return SAMPLE_BUFFER_OK;
}

SampleBufferResult sample_buffer_count(const SampleBuffer *buffer, size_t *count)
{
    if (buffer == NULL || count == NULL) {
        return SAMPLE_BUFFER_NULL_ARGUMENT;
    }
    *count = buffer->count;
    return SAMPLE_BUFFER_OK;
}

void sample_buffer_destroy(SampleBuffer **buffer)
{
    if (buffer == NULL || *buffer == NULL) {
        return;
    }
    free((*buffer)->samples);
    free(*buffer);
    *buffer = NULL;
}
"""

SURVEY_SOURCE = """#include <stdlib.h>
static int helper(void) { return 1; }
/* scenario: first */
static int run_first(void) { return helper(); }
/* scenario: second-one */
static int run_second(void) { return 2; }
"""


def run_checker(implementation: str | None) -> c_build.CheckerRun:
    with tempfile.TemporaryDirectory() as folder_text:
        folder = Path(folder_text)
        source = HERE / "sample_buffer.c"
        if implementation is not None:
            source = folder / "sample_buffer.c"
            source.write_text(implementation, encoding="utf-8")
        return c_build.run_exercise_checker(COMPILER, folder, HERE, source, "check_sample_buffer",
                                            extra_sources=[HERE / "allocation_tracker.c"],
                                            extra_flags=c_build.ALLOCATION_WRAP_FLAGS)


class SurveyParsingTest(unittest.TestCase):
    def test_scenario_ranges_and_lookup(self):
        ranges = warning_survey.scenario_ranges(SURVEY_SOURCE)
        self.assertEqual(ranges, [(3, "first"), (5, "second-one")])
        self.assertEqual(warning_survey.scenario_of_line(ranges, 2), warning_survey.OUTSIDE_SCENARIO)
        self.assertEqual(warning_survey.scenario_of_line(ranges, 4), "first")
        self.assertEqual(warning_survey.scenario_of_line(ranges, 5), "second-one")
        self.assertEqual(warning_survey.scenario_of_line(ranges, 60), "second-one")

    def test_parse_warnings_reads_line_and_flag(self):
        text = ("C:\\x\\pointer_faults.c:106:12: warning: function returns address of local variable "
                "[-Wreturn-local-addr]\n"
                "/a/pointer_faults.c:149:9: warning: pointer 'saved' may be used after 'free' [-Wuse-after-free=]\n"
                "/a/pointer_faults.c:7:1: warning: no flag here\n"
                "/a/other.c:5:1: warning: other file [-Wunused]\n"
                "1 warning generated.\n")
        warnings = warning_survey.parse_warnings(text, "pointer_faults.c")
        self.assertEqual([(w.line, w.flag) for w in warnings],
                         [(106, "-Wreturn-local-addr"), (149, "-Wuse-after-free"), (7, "(기본 경고)")])
        self.assertEqual(warnings[0].message, "function returns address of local variable")

    def test_rejects_missing_source_and_compilers(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                warning_survey.main(["--levels", "O9"])
            self.assertEqual(warning_survey.main(["--source", str(HERE / "none.c")]), 2)
            self.assertEqual(warning_survey.main(["--compilers", "no-such-compiler-xyz"]), 2)


@NEEDS_COMPILER
class FaultProgramTest(unittest.TestCase):
    def test_every_scenario_has_marker_and_table_row(self):
        source_text = (HERE / "pointer_faults.c").read_text(encoding="utf-8")
        names = [name for _, name in warning_survey.scenario_ranges(source_text)]
        self.assertEqual(names, ["correct", "null-dereference", "stack-out-of-bounds", "dangling-local",
                                 "uninitialized-heap", "use-after-free-alias", "double-free-copy"])
        for name in names:
            self.assertIn(f'{{"{name}", ', source_text)

    def test_correct_scenario_runs_and_unknown_is_refused(self):
        with tempfile.TemporaryDirectory() as folder_text:
            executable = c_build.executable_path(Path(folder_text), "pointer_faults_plain")
            build = c_build.build_program(COMPILER, [HERE / "pointer_faults.c"], executable, ("-O0",))
            self.assertTrue(build.succeeded, build.diagnostics)
            correct = c_build.run_program(executable, ["correct"])
            self.assertEqual(correct.returncode, 0)
            self.assertIn("합계 94, 센서 3의 온도 26", correct.stdout)
            self.assertNotEqual(c_build.run_program(executable, ["no-such-scenario"]).returncode, 0)
            self.assertNotEqual(c_build.run_program(executable, []).returncode, 0)

    @unittest.skipIf(GCC is None, "gcc가 없다")
    def test_gcc_survey_flags_dangling_local_but_not_correct(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(warning_survey.main(["--compilers", "gcc", "--levels", "O0"]), 0)
        rows = {line.split("|")[1].strip(): line for line in output.getvalue().splitlines()
                if line.startswith("| ") and not line.startswith("| 시나리오")}
        self.assertIn("-Wreturn-local-addr", rows["dangling-local"])
        self.assertTrue(rows["correct"].endswith("| - |"))
        self.assertTrue(rows["double-free-copy"].endswith("| - |"))     # 경고 없이 지나가는 결함


@NEEDS_WRAP
class SampleBufferCheckerTest(unittest.TestCase):
    def assert_caught(self, original: str, mutated: str) -> None:
        self.assertEqual(CORRECT_BUFFER.count(original), 1, original)
        run = run_checker(CORRECT_BUFFER.replace(original, mutated))
        self.assertTrue(run.build.succeeded, run.build.diagnostics)
        self.assertNotEqual(run.exit_code, 0, f"잡지 못한 결함: {mutated!r}\n{run.output}")

    def test_starter_is_reported_as_not_written(self):
        run = run_checker(None)
        self.assertTrue(run.build.succeeded, run.build.diagnostics)
        self.assertEqual(run.exit_code, 1)
        self.assertEqual(run.output.count("아직 작성하지 않았다"), 5)

    def test_correct_implementation_passes_without_warnings(self):
        run = run_checker(CORRECT_BUFFER)
        self.assertEqual(run.exit_code, 0, run.output)
        self.assertNotIn("warning", run.build.diagnostics)
        self.assertIn("■ sample_buffer_create: 20/20 통과", run.output)     # 할당 2번 → 실패 사례 2묶음
        self.assertIn("■ sample_buffer_destroy: 4/4 통과", run.output)

    def test_single_allocation_design_also_passes(self):
        single = CORRECT_BUFFER.replace(
            "    SampleBuffer *buffer = malloc(sizeof *buffer);\n    if (buffer == NULL) {\n"
            "        return SAMPLE_BUFFER_OUT_OF_MEMORY;\n    }\n"
            "    buffer->samples = malloc(capacity * sizeof *buffer->samples);\n"
            "    if (buffer->samples == NULL) {\n        free(buffer);\n        return SAMPLE_BUFFER_OUT_OF_MEMORY;\n    }\n",
            "    SampleBuffer *buffer = malloc(sizeof *buffer + capacity * sizeof(int16_t));\n"
            "    if (buffer == NULL) {\n        return SAMPLE_BUFFER_OUT_OF_MEMORY;\n    }\n"
            "    buffer->samples = (int16_t *)(void *)(buffer + 1);\n")
        single = single.replace("    free((*buffer)->samples);\n", "")
        self.assertNotEqual(single, CORRECT_BUFFER)
        run = run_checker(single)
        self.assertEqual(run.exit_code, 0, run.output)

    def test_unwritten_dependency_is_named(self):
        unwritten_destroy = CORRECT_BUFFER.replace(
            "    if (buffer == NULL || *buffer == NULL) {\n        return;\n    }\n    free((*buffer)->samples);\n"
            "    free(*buffer);\n    *buffer = NULL;\n",
            "    (void)buffer;\n    exercise_not_written(__func__);\n")
        unwritten_destroy = '#include "exercise_todo.h"\n' + unwritten_destroy
        run = run_checker(unwritten_destroy)
        self.assertEqual(run.exit_code, 1)
        self.assertIn("먼저 sample_buffer_destroy를 작성한다", run.output)
        self.assertIn("■ sample_buffer_destroy: 0/", run.output)

    def test_create_mutations(self):
        self.assert_caught("        free(buffer);\n        return SAMPLE_BUFFER_OUT_OF_MEMORY;", "        return SAMPLE_BUFFER_OUT_OF_MEMORY;")
        self.assert_caught("if (capacity == 0 || capacity > SAMPLE_BUFFER_MAX_CAPACITY)", "if (capacity == 0)")
        self.assert_caught("if (capacity == 0 || capacity > SAMPLE_BUFFER_MAX_CAPACITY)",
                           "if (capacity > SAMPLE_BUFFER_MAX_CAPACITY)")
        self.assert_caught("capacity > SAMPLE_BUFFER_MAX_CAPACITY)", "capacity >= SAMPLE_BUFFER_MAX_CAPACITY)")
        self.assert_caught("    if (created == NULL) {\n        return SAMPLE_BUFFER_NULL_ARGUMENT;\n    }\n    if (capacity",
                           "    if (capacity")

    def test_access_mutations(self):
        self.assert_caught("if (buffer->count == buffer->capacity)", "if (buffer->count > buffer->capacity)")
        self.assert_caught("if (index >= buffer->count)", "if (index >= buffer->capacity)")
        self.assert_caught("    *count = buffer->count;", "    *count = buffer->capacity;")

    def test_destroy_mutations(self):
        self.assert_caught("    free((*buffer)->samples);\n", "")
        self.assert_caught("    free((*buffer)->samples);\n", "    free((*buffer)->samples);\n    free((*buffer)->samples);\n")
        self.assert_caught("    *buffer = NULL;\n}", "}")
        self.assert_caught("    if (buffer == NULL || *buffer == NULL) {\n        return;\n    }\n    free((*buffer)",
                           "    free((*buffer)")


if __name__ == "__main__":
    unittest.main()
