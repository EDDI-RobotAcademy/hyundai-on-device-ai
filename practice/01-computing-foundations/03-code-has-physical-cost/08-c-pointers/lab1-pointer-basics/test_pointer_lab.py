"""Lab 1 단위 테스트: 조각 도구, 조각의 실제 결과, 연습 점검기.

C 컴파일러가 없으면 컴파일이 필요한 테스트는 건너뛴다(skip). 학습자의 연습 파일이 비어 있어도 통과한다.
실행: python3 -m unittest discover -s lab1-pointer-basics -v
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

import c_build  # noqa: E402
import c_snippets  # noqa: E402
import pointer_lab  # noqa: E402

COMPILER = c_build.find_compiler()
NEEDS_COMPILER = unittest.skipIf(COMPILER is None, "C 컴파일러가 없다")

CORRECT_POINTERS = r"""
#include "pointer_exercises.h"
#include <limits.h>
#include <stddef.h>

PointerResult swap_values(int *first, int *second)
{
    if (first == NULL || second == NULL) {
        return POINTER_RESULT_NULL_ARGUMENT;
    }
    const int saved = *first;
    *first = *second;
    *second = saved;
    return POINTER_RESULT_OK;
}

PointerResult divide_with_remainder(int dividend, int divisor, int *quotient, int *remainder)
{
    if (quotient == NULL || remainder == NULL) {
        return POINTER_RESULT_NULL_ARGUMENT;
    }
    if (divisor == 0 || (dividend == INT_MIN && divisor == -1) || quotient == remainder) {
        return POINTER_RESULT_INVALID_VALUE;
    }
    *quotient = dividend / divisor;
    *remainder = dividend % divisor;
    return POINTER_RESULT_OK;
}

PointerResult clamp_in_place(int *value, int minimum, int maximum)
{
    if (value == NULL) {
        return POINTER_RESULT_NULL_ARGUMENT;
    }
    if (minimum > maximum) {
        return POINTER_RESULT_INVALID_VALUE;
    }
    if (*value < minimum) {
        *value = minimum;
    } else if (*value > maximum) {
        *value = maximum;
    }
    return POINTER_RESULT_OK;
}
"""


def run_reveal(section: int) -> str:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = pointer_lab.main(["reveal", str(section)])
    assert code == 0
    return output.getvalue()


def run_checker(implementation: str | None) -> c_build.CheckerRun:
    with tempfile.TemporaryDirectory() as folder_text:
        folder = Path(folder_text)
        source = HERE / "pointer_exercises.c"
        if implementation is not None:
            source = folder / "pointer_exercises.c"
            source.write_text(implementation, encoding="utf-8")
        return c_build.run_exercise_checker(COMPILER, folder, HERE, source, "check_pointer_exercises")


class SnippetToolTest(unittest.TestCase):
    def test_simplify_diagnostics_keeps_kind_and_message(self):
        text = ("C:\\temp\\x\\snippet.c: In function 'main':\n"
                "C:\\temp\\x\\snippet.c:12:10: warning: unused variable 'copy' [-Wunused-variable]\n"
                "/tmp/a/snippet.c:3:1: error: expected ';' before '}' token\n"
                "   12 |     int copy;\n")
        self.assertEqual(c_snippets.simplify_diagnostics(text),
                         ("경고: unused variable 'copy' [-Wunused-variable]", "오류: expected ';' before '}' token"))

    def test_source_text_places_declarations_before_main(self):
        snippet = c_snippets.Snippet("t", 'printf("%d\\n", 1);', declarations="static int helper(void);")
        source = c_snippets.source_text(snippet, prelude="typedef int Number;")
        self.assertLess(source.index("typedef int Number;"), source.index("static int helper"))
        self.assertLess(source.index("static int helper"), source.index("int main(void)"))
        self.assertIn("#include <stdio.h>", source)
        self.assertTrue(source.rstrip().endswith("return 0;\n}"))

    def test_predict_shows_code_without_running(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(pointer_lab.main(["predict", "3"]), 0)
        text = output.getvalue()
        self.assertIn("change_copy(number);", text)
        self.assertIn("/* main 안에서 */", text)
        self.assertNotIn("→", text)

    def test_unknown_section_and_missing_compiler(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(pointer_lab.main(["predict", "9"]), 2)
            self.assertEqual(pointer_lab.main(["reveal", "1", "--compiler", "no-such-compiler-xyz"]), 2)

    def test_outcome_text_for_each_kind(self):
        failed = c_snippets.format_outcome(c_snippets.SnippetOutcome(False, ("오류: x",), None, None))
        self.assertEqual(failed, ["  컴파일 오류: x", "  → 컴파일 실패 (실행 파일이 만들어지지 않았다)"])
        not_run = c_snippets.format_outcome(c_snippets.SnippetOutcome(True, (), None, None))
        self.assertIn("실행하지 않는다", not_run[0])
        crashed = c_snippets.format_outcome(c_snippets.SnippetOutcome(True, (), "1\n2\n", 3))
        self.assertEqual(crashed, ["  → 1", "  → 2", "  → 종료 상태 3"])


@NEEDS_COMPILER
class SnippetBuildTest(unittest.TestCase):
    def test_not_running_snippet_is_only_compiled(self):
        outcome = c_snippets.run_snippet(c_snippets.Snippet("t", 'printf("ran\\n");', runs=False), COMPILER)
        self.assertEqual((outcome.compiled, outcome.output, outcome.exit_code), (True, None, None))

    def test_warning_flags_are_enabled(self):
        outcome = c_snippets.run_snippet(c_snippets.Snippet("t", "int unused_number = 1;"), COMPILER)
        self.assertTrue(any("-Wunused" in line and line.startswith("경고") for line in outcome.diagnostics),
                        outcome.diagnostics)


FRAMEWORK_PROGRAM = r"""
#include "exercise_check.h"

int main(void)
{
    check_function("first");
    check_integer(3, 3, "같은 값");
    check_integer(3, 4, "다른 값");
    check_function("second");
    exercise_not_written("helper");
    check_that(true, "도우미를 쓰는 사례");
    check_function("third");
    exercise_not_written("third");
    check_that(true, "통과처럼 보이는 사례");
    return check_summary();
}
"""


@NEEDS_COMPILER
class ExerciseCheckFrameworkTest(unittest.TestCase):
    def test_report_lines_and_exit_code(self):
        with tempfile.TemporaryDirectory() as folder_text:
            folder = Path(folder_text)
            source = folder / "framework_program.c"
            source.write_text(FRAMEWORK_PROGRAM, encoding="utf-8")
            executable = c_build.executable_path(folder, "framework_program")
            build = c_build.build_program(COMPILER, [source, HERE / "exercise_check.c"], executable, (f"-I{HERE}",))
            self.assertTrue(build.succeeded, build.diagnostics)
            completed = c_build.run_program(executable)
        self.assertEqual(completed.returncode, 1)
        self.assertIn("■ first: 1/2 통과\n    [실패] 다른 값: 기대 3, 실제 4", completed.stdout)
        self.assertIn("■ second: 0/1 통과\n    먼저 helper를 작성한다", completed.stdout)
        self.assertIn("■ third: 0/1 통과\n    아직 작성하지 않았다", completed.stdout)


@NEEDS_COMPILER
class RevealTest(unittest.TestCase):
    def assert_outputs(self, text: str, expected: list[str]) -> None:
        shown = [line.removeprefix("  → ") for line in text.splitlines() if line.startswith("  → ")]
        self.assertEqual(shown, expected)

    def test_value_and_address(self):
        self.assert_outputs(run_reveal(1), ["25", "25", "1", "25 99", "30 30", "1 20", "50"])

    def test_types_and_sizes(self):
        text = run_reveal(2)
        shown = [line.removeprefix("  → ") for line in text.splitlines() if line.startswith("  → ")]
        self.assertEqual(shown[:3], ["4", "8", "8 8"])
        self.assertIn(shown[3], ("4", "8"))     # Windows 4, 64비트 Linux 8
        # float* → int*: 최근 GCC·Clang은 오류, 오래된 컴파일러는 경고
        self.assertIn("incompatible", text.split("[2-5]")[1])

    def test_function_arguments(self):
        self.assert_outputs(run_reveal(3), ["10", "99", "1 2", "10", "7"])
        self.assertNotIn("컴파일 경고", run_reveal(3))


@NEEDS_COMPILER
class PointerExerciseCheckerTest(unittest.TestCase):
    def assert_caught(self, original: str, mutated: str) -> None:
        self.assertEqual(CORRECT_POINTERS.count(original), 1, original)
        run = run_checker(CORRECT_POINTERS.replace(original, mutated))
        self.assertTrue(run.build.succeeded, run.build.diagnostics)
        # 1: 점검기가 실패를 보고했다. 그 밖의 0이 아닌 값: 학습자 코드가 프로그램을 멈췄다 (NULL 역참조 등)
        self.assertNotEqual(run.exit_code, 0, f"잡지 못한 결함: {mutated!r}\n{run.output}")

    def test_crash_leaves_function_name_without_count(self):
        run = run_checker(CORRECT_POINTERS.replace("if (first == NULL || second == NULL)", "if (first == NULL)"))
        self.assertNotIn(run.exit_code, (0, 1))
        self.assertTrue(run.output.rstrip().endswith("■ swap_values"), run.output)

    def test_starter_is_reported_as_not_written(self):
        run = run_checker(None)
        self.assertTrue(run.build.succeeded, run.build.diagnostics)
        self.assertEqual(run.exit_code, 1)
        self.assertEqual(run.output.count("아직 작성하지 않았다"), 3)

    def test_correct_implementation_passes_without_warnings(self):
        run = run_checker(CORRECT_POINTERS)
        self.assertEqual(run.exit_code, 0, run.output)
        self.assertNotIn("warning", run.build.diagnostics)
        self.assertIn("■ swap_values: 10/10 통과", run.output)
        self.assertIn("■ divide_with_remainder: 17/17 통과", run.output)
        self.assertIn("■ clamp_in_place: 9/9 통과", run.output)

    def test_swap_mutations(self):
        self.assert_caught("    *second = saved;\n", "")
        self.assert_caught("if (first == NULL || second == NULL)", "if (first == NULL)")
        self.assert_caught("    *first = *second;\n    *second = saved;",
                           "    *first = *second;\n    *second = *first;")

    def test_division_mutations(self):
        self.assert_caught(" || quotient == remainder", "")
        self.assert_caught("(dividend == INT_MIN && divisor == -1) || ", "")
        self.assert_caught("*remainder = dividend % divisor;", "*remainder = dividend - divisor;")
        self.assert_caught("    if (quotient == NULL || remainder == NULL) {\n        return POINTER_RESULT_NULL_ARGUMENT;\n    }\n    if (divisor == 0",
                           "    if (divisor == 0")

    def test_clamp_mutations(self):
        self.assert_caught("if (minimum > maximum)", "if (minimum >= maximum)")
        self.assert_caught("} else if (*value > maximum) {", "} else if (*value >= maximum + 1 && 0) {")
        self.assert_caught("    if (minimum > maximum) {\n        return POINTER_RESULT_INVALID_VALUE;\n    }\n", "")


if __name__ == "__main__":
    unittest.main()
