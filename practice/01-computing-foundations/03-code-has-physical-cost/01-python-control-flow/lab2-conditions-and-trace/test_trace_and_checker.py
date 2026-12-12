"""trace_flow, exercise_checker, check_conditions 테스트.

점검기 테스트용 구현(맞는 것과 일부러 틀린 것)은 임시 폴더에만 만든다. 저장소에는 정답 파일을 두지 않는다.
"""

import contextlib
import io
import tempfile
import textwrap
import unittest
from pathlib import Path

import check_conditions
import exercise_checker as checker
import trace_flow as tracer

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE / "examples"

CORRECT_CONDITIONS = """
def pass_or_retry(score: int) -> str:
    if score >= 60:
        return "통과"
    return "재도전"

def grade(score: int) -> str:
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    else:
        return "C"

def temperature_status(temperature: float, sensor_ok: bool) -> str:
    if not sensor_ok:
        return "센서 점검"
    if temperature >= 30:
        return "고온 경고"
    return "정상"

def next_year_age(age_text: str) -> int:
    return int(age_text) + 1
"""


def trace_example(name, inputs=(), max_steps=tracer.DEFAULT_MAX_STEPS):
    path = EXAMPLES / name
    return tracer.trace_program(tracer.read_program(path), str(path), inputs, max_steps)


class TraceExamplesTest(unittest.TestCase):
    def test_sequence(self):
        result = trace_example("01_sequence.py")
        self.assertEqual([step.line_number for step in result.steps], [2, 3, 4])
        self.assertEqual([step.output for step in result.steps], ["첫 번째\n", "두 번째\n", "세 번째\n"])

    def test_else_is_skipped(self):
        result = trace_example("03_pass_or_retry.py")
        self.assertEqual([step.line_number for step in result.steps], [2, 4, 5])
        self.assertEqual(result.steps[0].changes, ("score=75",))
        self.assertIn(7, result.code_lines - result.executed_lines)

    def test_elif_stops_at_first_true(self):
        result = trace_example("04_grade.py")
        self.assertEqual([step.line_number for step in result.steps], [2, 4, 6, 7])
        self.assertEqual(result.code_lines - result.executed_lines, {5, 9})

    def test_indentation_decides_block(self):
        result = trace_example("05_indentation.py")
        self.assertEqual([step.line_number for step in result.steps], [2, 4, 8])
        self.assertEqual(result.steps[-1].output, "측정 종료\n")

    def test_input_is_text(self):
        result = trace_example("07_input_age.py", ["20"])
        self.assertEqual(result.steps[0].changes, ("age_text='20'",))
        self.assertEqual(result.steps[1].changes, ("age=20",))
        self.assertEqual(result.steps[2].output, "21\n")

    def test_reassignment_is_a_change(self):
        result = tracer.trace_program("count = 1\ncount = 2\ncount = 2\n", "<reassign>")
        self.assertEqual([step.changes for step in result.steps], [("count=1",), ("count=2",), ()])

    def test_inputs_are_used_in_order(self):
        source = 'first = input("A: ")\nsecond = input("B: ")\n'
        result = tracer.trace_program(source, "<inputs>", ["민수", "20"])
        self.assertEqual([step.changes for step in result.steps], [("first='민수'",), ("second='20'",)])
        self.assertEqual(result.steps[0].output, "A: 민수\n")

    def test_bad_or_missing_input(self):
        self.assertEqual(trace_example("07_input_age.py", ["스무살"]).runtime_error.error_name, "ValueError")
        self.assertEqual(trace_example("07_input_age.py").runtime_error.error_name, "EOFError")


class TraceErrorsTest(unittest.TestCase):
    def test_syntax_errors_before_running(self):
        for name, error_name, line in (("missing_colon.txt", "SyntaxError", 4),
                                       ("missing_indentation.txt", "IndentationError", 5)):
            result = trace_example(f"errors/{name}")
            self.assertEqual((result.compile_error.error_name, result.compile_error.line_number), (error_name, line))
            self.assertEqual(result.steps, [])

    def test_runtime_error_line_and_output_before_it(self):
        result = trace_example("errors/string_plus_number.py")
        self.assertEqual((result.runtime_error.error_name, result.runtime_error.line_number), ("TypeError", 4))
        self.assertEqual(result.steps[1].output, "나이를 출력한다\n")
        self.assertNotIn(5, result.executed_lines)

    def test_step_limit_stops_infinite_loop(self):
        source = "count = 0\nwhile count < 3:\n    print(count)\n"
        result = tracer.trace_program(source, "<infinite>", max_steps=20)
        self.assertTrue(result.stopped_at_limit)
        self.assertEqual(len(result.steps), 20)
        self.assertIn("단계 한도", tracer.format_trace(result))

    def test_function_frames_are_followed(self):
        source = "def double(value):\n    result = value * 2\n    return result\n\nanswer = double(4)\n"
        result = tracer.trace_program(source, "<function>")
        inside = [step for step in result.steps if step.function_name == "double"]
        self.assertEqual(inside[0].changes, ("result=8",))
        self.assertEqual(result.steps[-1].changes, ("answer=8",))

    def test_limits(self):
        with self.assertRaises(ValueError):
            tracer.trace_program("x = 1", "<x>", max_steps=0)
        with tempfile.TemporaryDirectory() as folder:
            large = Path(folder) / "large.py"
            large.write_text("#" * (tracer.MAX_SOURCE_BYTES + 1))
            with self.assertRaises(ValueError):
                tracer.read_program(large)

    def test_command_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(tracer.main([str(EXAMPLES / "02_temperature_alert.py")]), 0)
            self.assertEqual(tracer.main([str(EXAMPLES / "errors" / "missing_colon.txt")]), 1)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(tracer.main([str(EXAMPLES / "nothing.py")]), 2)


class ConditionCheckerTest(unittest.TestCase):
    def check(self, source):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(textwrap.dedent(source), encoding="utf-8")
            module = checker.load_exercise_module(path)
            return checker.check_module(module, check_conditions.SPECIFICATIONS)

    def statuses(self, report, name):
        return [result.status for result in report[name]]

    def test_correct_implementation_passes(self):
        self.assertTrue(checker.all_passed(self.check(CORRECT_CONDITIONS)))

    def test_starter_is_not_written(self):
        module = checker.load_exercise_module(check_conditions.DEFAULT_FILE)
        report = checker.check_module(module, check_conditions.SPECIFICATIONS)
        for results in report.values():
            self.assertTrue(all(result.status is checker.CaseStatus.NOT_WRITTEN for result in results))
        self.assertIn("아직 작성하지 않았다", checker.format_report(report))

    def test_boundary_bug_is_caught(self):
        report = self.check(CORRECT_CONDITIONS.replace("score >= 60", "score > 60"))
        failed = [result.case.arguments for result in report["pass_or_retry"]
                  if result.status is checker.CaseStatus.FAIL]
        self.assertEqual(failed, [(60,)])
        self.assertIn("경계값", checker.format_report(report))

    def test_order_bug_is_caught(self):
        swapped = CORRECT_CONDITIONS.replace(
            '    if not sensor_ok:\n        return "센서 점검"\n    if temperature >= 30:\n        return "고온 경고"\n',
            '    if temperature >= 30:\n        return "고온 경고"\n    if not sensor_ok:\n        return "센서 점검"\n')
        self.assertNotEqual(swapped, CORRECT_CONDITIONS)
        report = self.check(swapped)
        self.assertIn(checker.CaseStatus.FAIL, self.statuses(report, "temperature_status"))

    def test_type_must_match(self):
        report = self.check(CORRECT_CONDITIONS.replace("return int(age_text) + 1", "return str(int(age_text) + 1)"))
        self.assertEqual(set(self.statuses(report, "next_year_age")), {checker.CaseStatus.FAIL})
        report = self.check(CORRECT_CONDITIONS.replace("return int(age_text) + 1", "return age_text + 1"))
        self.assertEqual(set(self.statuses(report, "next_year_age")), {checker.CaseStatus.ERROR})


class TraceFunctionsAndObjectsTest(unittest.TestCase):   # 모듈 3 · 2차시에서 추가한 기능
    SOURCE = "def grow(items):\n    items.append(3)\n    return len(items)\n\nnumbers = [1, 2]\nsize = grow(numbers)\n"

    def test_call_shows_parameters_before_body(self):
        result = tracer.trace_program(self.SOURCE, "<calls>")
        rows = [(step.line_number, step.call_note, step.changes) for step in result.steps]
        self.assertEqual(rows, [(1, "", ()), (5, "", ("numbers=[1, 2]",)),
                                (6, "→ grow 호출", ("items=[1, 2]",)),
                                (2, "", ("items=[1, 2, 3]",)), (3, "", ()),
                                (6, "← 돌아옴", ("numbers=[1, 2, 3]", "size=3"))])
        self.assertEqual(result.line_counts[6], 1)

    def test_object_numbers(self):
        result = tracer.trace_program(self.SOURCE + "copied = numbers.copy()\n", "<objects>", show_objects=True)
        changes = [change for step in result.steps for change in step.changes]
        self.assertIn("items=#1 [1, 2]", changes)
        self.assertIn("copied=#2 [1, 2, 3]", changes)
        self.assertIn("size=3", changes)   # 숫자에는 번호를 붙이지 않는다

    def test_new_object_after_old_one_is_gone_gets_new_number(self):
        # 앞 리스트가 사라진 뒤 Python이 같은 메모리(id)를 다시 써도 번호가 섞이지 않아야 한다
        source = "".join(f"values = [{number}]\n" for number in range(6))
        result = tracer.trace_program(source, "<rebind>", show_objects=True)
        numbers = [step.changes[0].split()[0] for step in result.steps]
        self.assertEqual(numbers, [f"values=#{number}" for number in range(1, 7)])

    def test_generator_expression_has_no_call_rows(self):
        result = tracer.trace_program("total = sum(value for value in [1, 2, 3])\n", "<genexpr>")
        self.assertFalse(any(step.is_call for step in result.steps))
        self.assertEqual(result.steps[-1].changes, ("total=6",))

    def test_call_counts_toward_step_limit(self):
        source = "def again():\n    return 1\n\nwhile True:\n    again()\n"
        result = tracer.trace_program(source, "<calls>", max_steps=20)
        self.assertTrue(result.stopped_at_limit)
        self.assertEqual(len(result.steps), 20)


class GenericCheckerTest(unittest.TestCase):
    def test_infinite_loop_is_stopped(self):
        source = "def stuck(n):\n    count = 0\n    while count < n:\n        pass\n    return count\n"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "stuck.py"
            path.write_text(source)
            module = checker.load_exercise_module(path)
            result = checker.run_case(module.stuck, checker.Case((3,), 3), step_limit=1000)
        self.assertIs(result.status, checker.CaseStatus.STEP_LIMIT)

    def test_arguments_are_copied(self):
        source = "def take(values: list) -> int:\n    values.clear()\n    return 0\n"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "take.py"
            path.write_text(source)
            module = checker.load_exercise_module(path)
            case = checker.Case(([1, 2],), 0)
            checker.run_case(module.take, case)
        self.assertEqual(case.arguments, ([1, 2],))

    def test_same_value_checks_type(self):
        self.assertTrue(checker.same_value(21, 21))
        self.assertFalse(checker.same_value("21", 21))
        self.assertFalse(checker.same_value(True, 1))
        self.assertFalse(checker.same_value(2.0, 2))

    def test_same_value_checks_inner_types(self):   # 모듈 3 · 2차시 컬렉션 문제에서 쓴다
        self.assertTrue(checker.same_value((960, 540), (960, 540)))
        self.assertFalse(checker.same_value((960.0, 540.0), (960, 540)))
        self.assertFalse(checker.same_value([960, 540], (960, 540)))
        self.assertTrue(checker.same_value({"person": 1, "car": 2}, {"car": 2, "person": 1}))
        self.assertFalse(checker.same_value({"car": 2.0}, {"car": 2}))
        self.assertFalse(checker.same_value([{"car": 1}], [{"car": 1}, {"car": 1}]))

    def test_same_value_treats_nan_as_missing(self):   # 모듈 3 · 4차시: 결측끼리는 같다고 본다
        self.assertTrue(checker.same_value(float("nan"), float("nan")))
        self.assertTrue(checker.same_value([22.0, float("nan")], [22.0, float("nan")]))
        self.assertFalse(checker.same_value(0.0, float("nan")))
        self.assertFalse(checker.same_value(float("nan"), 0.0))

    def run_source(self, source, case):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(source, encoding="utf-8")
            module = checker.load_exercise_module(path)
            return checker.run_case(module.attempt, case)

    def test_arguments_after_call(self):
        appending = "def attempt(values):\n    values.append(1)\n    return len(values)\n"
        copying = "def attempt(values):\n    values = values + [1]\n    return len(values)\n"
        must_change = checker.Case(([],), 1, arguments_after=([1],))
        must_keep = checker.Case(([],), 1, arguments_after=([],))
        self.assertIs(self.run_source(appending, must_change).status, checker.CaseStatus.PASS)
        self.assertIs(self.run_source(copying, must_change).status, checker.CaseStatus.ARGUMENT_CHANGED)
        self.assertIs(self.run_source(appending, must_keep).status, checker.CaseStatus.ARGUMENT_CHANGED)
        self.assertIs(self.run_source(copying, must_keep).status, checker.CaseStatus.PASS)
        self.assertIs(self.run_source(copying, checker.Case(([],), 1)).status, checker.CaseStatus.PASS)

    def test_expected_error(self):   # 모듈 3 · 3차시: 잘못된 입력은 거절해야 한다
        rejecting = "def attempt(text):\n    try:\n        return float(text)\n    except ValueError as error:\n        raise ValueError('숫자가 아니다') from error\n"
        unchained = "def attempt(text):\n    try:\n        return float(text)\n    except ValueError:\n        raise ValueError('숫자가 아니다')\n"
        silent = "def attempt(text):\n    try:\n        return float(text)\n    except ValueError:\n        return 0.0\n"
        wrong_kind = "def attempt(text):\n    return {}[text]\n"
        must_reject = checker.Case(("오류",), checker.ExpectedError(ValueError))
        must_chain = checker.Case(("오류",), checker.ExpectedError(ValueError, caused_by_original=True))
        self.assertIs(self.run_source(rejecting, must_chain).status, checker.CaseStatus.PASS)
        self.assertIs(self.run_source(unchained, must_reject).status, checker.CaseStatus.PASS)
        self.assertIs(self.run_source(unchained, must_chain).status, checker.CaseStatus.FAIL)
        silent_result = self.run_source(silent, must_reject)
        self.assertIs(silent_result.status, checker.CaseStatus.FAIL)
        self.assertIn("받아들였다", silent_result.actual_text)
        self.assertIs(self.run_source(wrong_kind, must_reject).status, checker.CaseStatus.ERROR)
        report = checker.format_report({"attempt": [silent_result]})
        self.assertIn("기대 ValueError 발생", report)
        with_message = checker.Case(("오류",), checker.ExpectedError(ValueError, message="숫자가 아니다"))
        other_message = checker.Case(("오류",), checker.ExpectedError(ValueError, message="범위 밖"))
        self.assertIs(self.run_source(rejecting, with_message).status, checker.CaseStatus.PASS)
        self.assertIs(self.run_source(rejecting, other_message).status, checker.CaseStatus.FAIL)

    def test_print_without_return_is_explained(self):
        result = self.run_source("def attempt(a):\n    print(a + 1)\n", checker.Case((2,), 3))
        self.assertIs(result.status, checker.CaseStatus.FAIL)
        self.assertIn("화면 출력 '3'", result.actual_text)
        self.assertIn("return이 필요하다", result.actual_text)

    def test_missing_function_and_load_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            empty = Path(folder) / "empty.py"
            empty.write_text("x = 1\n")
            report = checker.check_module(checker.load_exercise_module(empty), check_conditions.SPECIFICATIONS)
            self.assertIsInstance(report["grade"], str)
            self.assertFalse(checker.all_passed(report))
            broken = Path(folder) / "broken.py"
            broken.write_text("def grade(score)\n    return 'A'\n")
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(check_conditions.main(["--file", str(broken)]), 2)
            self.assertIn("SyntaxError", output.getvalue())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_conditions.main(["--file", str(Path(folder) / "none.py")]), 2)


if __name__ == "__main__":
    unittest.main()
