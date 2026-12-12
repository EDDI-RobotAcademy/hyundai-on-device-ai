"""check_loops 테스트: 반복문의 흔한 실수를 점검기가 잡는지 확인한다.

맞는 구현과 일부러 틀린 구현은 임시 폴더에만 만든다.
"""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import check_loops

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab2-conditions-and-trace"))
import exercise_checker as checker  # noqa: E402
import trace_flow as tracer  # noqa: E402

EXAMPLES = Path(__file__).resolve().parent / "examples"

CORRECT_LOOPS = """
def count_label(labels: list, target: str) -> int:
    count = 0
    for label in labels:
        if label == target:
            count += 1
    return count

def count_at_or_above(readings: list, threshold: float) -> int:
    count = 0
    for value in readings:
        if value >= threshold:
            count += 1
    return count

def first_at_or_above(readings: list, threshold: float):
    found = None
    for index in range(len(readings)):
        if readings[index] >= threshold:
            found = index
            break
    return found

def sum_valid_readings(readings: list) -> float:
    total = 0.0
    for value in readings:
        if value is None:
            continue
        total += value
    return total

def checks_until_ready(states: list):
    index = 0
    while index < len(states):
        if states[index] == "ready":
            return index + 1
        index += 1
    return None
"""


class LoopCheckerTest(unittest.TestCase):
    def check(self, source):
        self.assertTrue(source.strip())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_loops.SPECIFICATIONS)

    def statuses(self, report, name):
        return {result.status for result in report[name]}

    def mutated(self, original, replacement):
        self.assertEqual(CORRECT_LOOPS.count(original), 1, original)
        return self.check(CORRECT_LOOPS.replace(original, replacement))

    def test_correct_passes(self):
        self.assertTrue(checker.all_passed(self.check(CORRECT_LOOPS)))

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(check_loops.DEFAULT_FILE), check_loops.SPECIFICATIONS)
        self.assertEqual({status for name in report for status in self.statuses(report, name)},
                         {checker.CaseStatus.NOT_WRITTEN})

    def test_boundary(self):
        report = self.mutated("if value >= threshold:", "if value > threshold:")
        self.assertIn(checker.CaseStatus.FAIL, self.statuses(report, "count_at_or_above"))

    def test_missing_break_returns_last(self):
        report = self.mutated("            found = index\n            break\n", "            found = index\n")
        self.assertIn(checker.CaseStatus.FAIL, self.statuses(report, "first_at_or_above"))

    def test_zero_instead_of_none(self):
        report = self.mutated("    found = None\n", "    found = 0\n")
        self.assertIn(checker.CaseStatus.FAIL, self.statuses(report, "first_at_or_above"))

    def test_integer_total_for_empty(self):
        report = self.mutated("    total = 0.0\n", "    total = 0\n")
        self.assertIn(checker.CaseStatus.FAIL, self.statuses(report, "sum_valid_readings"))

    def test_skipping_continue_adds_none(self):
        report = self.mutated("            continue\n", "            pass\n")
        self.assertIn(checker.CaseStatus.ERROR, self.statuses(report, "sum_valid_readings"))

    def test_missing_increment_is_infinite(self):
        report = self.mutated("        index += 1\n", "")
        self.assertIn(checker.CaseStatus.STEP_LIMIT, self.statuses(report, "checks_until_ready"))

    def test_off_by_one_while(self):
        report = self.mutated("while index < len(states):", "while index <= len(states):")
        self.assertIn(checker.CaseStatus.ERROR, self.statuses(report, "checks_until_ready"))

    def test_command(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(check_loops.main([]), 1)
        self.assertIn("아직 작성하지 않았다", output.getvalue())


class LoopExamplesTest(unittest.TestCase):
    def trace(self, name, max_steps=tracer.DEFAULT_MAX_STEPS):
        path = EXAMPLES / name
        return tracer.trace_program(tracer.read_program(path), str(path), max_steps=max_steps)

    def outputs(self, result):
        return "".join(step.output for step in result.steps)

    def test_lecture_outputs(self):
        expected = {
            "01_for_range.py": "확인 1\n확인 2\n확인 3\n",
            "02_range_variants.py": "0\n1\n2\n2\n4\n6\n",
            "03_while_count.py": "0\n1\n2\n",
            "05_break_continue.py": "break 예: 1\nbreak 예: 2\ncontinue 예: 1\ncontinue 예: 2\n"
                                    "continue 예: 4\ncontinue 예: 5\n",
            "06_count_cars.py": "차량 수: 2\n",
            "07_temperature_readings.py": "고온 감지: 31\n고온 감지: 35\n경고 횟수: 2\n",
            "08_concept_check.py": "2\n",
        }
        for name, output in expected.items():
            result = self.trace(name)
            self.assertIsNone(result.runtime_error, name)
            self.assertFalse(result.stopped_at_limit, name)
            self.assertEqual(self.outputs(result), output, name)

    def test_while_condition_checked_once_more_than_body(self):
        result = self.trace("03_while_count.py")
        lines = [step.line_number for step in result.steps]
        self.assertEqual((lines.count(4), lines.count(5)), (4, 3))

    def test_infinite_example_is_stopped(self):
        result = self.trace("04_infinite_while.txt", max_steps=30)
        self.assertTrue(result.stopped_at_limit)
        self.assertTrue(all(step.output in ("", "0\n") for step in result.steps))


if __name__ == "__main__":
    unittest.main()
