"""Lab 3 테스트: 예제가 본문과 같은 결과를 내는지, 함수 호출이 '호출'과 '돌아옴'으로 보이는지,
점검기가 print/return 혼동·기본값 리스트 공유·받은 리스트 정렬 같은 실수를 잡는지 확인한다.

맞는 구현과 일부러 틀린 구현은 임시 폴더에만 만든다.
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import check_functions
import exercise_checker as checker   # check_functions가 경로를 추가해 둔 모듈 3 · 1차시 점검기
import trace_flow as tracer

EXAMPLES = Path(__file__).resolve().parent / "examples"

CORRECT_FUNCTIONS = """
def count_label(detections, target):
    count = 0
    for detection in detections:
        if detection["label"] == target:
            count += 1
    return count

def make_detection(label, confidence=1.0):
    return {"label": label, "confidence": confidence}

def add_item(item, items=None):
    if items is None:
        items = []
    items.append(item)
    return items

def half_resolution(resolution):
    width, height = resolution
    return (width // 2, height // 2)

def reading_range(readings):
    if not readings:
        return None
    smallest = readings[0]
    largest = readings[0]
    for value in readings:
        if value < smallest:
            smallest = value
        if value > largest:
            largest = value
    return (smallest, largest)
"""


class FunctionCheckerTest(unittest.TestCase):
    def check(self, source):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_functions.SPECIFICATIONS)

    def statuses(self, report, name):
        return {result.status for result in report[name]}

    def mutated(self, original, replacement):
        self.assertEqual(CORRECT_FUNCTIONS.count(original), 1, original)
        return self.check(CORRECT_FUNCTIONS.replace(original, replacement))

    def test_correct_passes(self):
        self.assertTrue(checker.all_passed(self.check(CORRECT_FUNCTIONS)))

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(check_functions.DEFAULT_FILE),
                                      check_functions.SPECIFICATIONS)
        self.assertEqual({status for name in report for status in self.statuses(report, name)},
                         {checker.CaseStatus.NOT_WRITTEN})

    def test_print_instead_of_return_is_explained(self):
        report = self.mutated("            count += 1\n    return count\n", "            count += 1\n    print(count)\n")
        self.assertEqual(self.statuses(report, "count_label"), {checker.CaseStatus.FAIL})
        self.assertIn("return이 필요하다", checker.format_report(report))

    def test_shared_default_list(self):
        report = self.mutated("def add_item(item, items=None):\n    if items is None:\n        items = []\n",
                              "def add_item(item, items=[]):\n")
        results = report["add_item"]
        self.assertEqual(results[0].status, checker.CaseStatus.PASS)
        self.assertEqual(results[1].status, checker.CaseStatus.FAIL)
        self.assertIn("'car', 'person'", results[1].actual_text)

    def test_ignoring_given_list(self):
        report = self.mutated("    if items is None:\n        items = []\n", "    items = []\n")
        self.assertIn(checker.CaseStatus.FAIL, self.statuses(report, "add_item"))

    def test_true_division_gives_float(self):
        report = self.mutated("return (width // 2, height // 2)", "return (width / 2, height / 2)")
        self.assertEqual(self.statuses(report, "half_resolution"), {checker.CaseStatus.FAIL})

    def test_rounding_up_is_caught_by_odd_case(self):
        report = self.mutated("return (width // 2, height // 2)", "return ((width + 1) // 2, (height + 1) // 2)")
        self.assertEqual([result.status for result in report["half_resolution"]],
                         [checker.CaseStatus.PASS, checker.CaseStatus.PASS, checker.CaseStatus.FAIL])

    def test_list_instead_of_tuple(self):
        report = self.mutated("return (width // 2, height // 2)", "return [width // 2, height // 2]")
        self.assertEqual(self.statuses(report, "half_resolution"), {checker.CaseStatus.FAIL})

    def test_sorting_received_list_is_caught(self):
        start = CORRECT_FUNCTIONS.index("def reading_range")
        sorting = ("def reading_range(readings):\n"
                   "    if not readings:\n"
                   "        return None\n"
                   "    readings.sort()\n"
                   "    return (readings[0], readings[-1])\n")
        report = self.check(CORRECT_FUNCTIONS[:start] + sorting)
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, self.statuses(report, "reading_range"))

    def test_sorted_copy_is_fine(self):
        start = CORRECT_FUNCTIONS.index("def reading_range")
        sorted_copy = ("def reading_range(readings):\n"
                       "    if not readings:\n"
                       "        return None\n"
                       "    ordered = sorted(readings)\n"
                       "    return (ordered[0], ordered[-1])\n")
        report = self.check(CORRECT_FUNCTIONS[:start] + sorted_copy)
        self.assertEqual(self.statuses(report, "reading_range"), {checker.CaseStatus.PASS})

    def test_empty_list_error(self):
        report = self.mutated("    if not readings:\n        return None\n", "")
        self.assertIn(checker.CaseStatus.ERROR, self.statuses(report, "reading_range"))

    def test_command(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(check_functions.main([]), 1)
        self.assertIn("아직 작성하지 않았다", output.getvalue())


class FunctionTraceTest(unittest.TestCase):
    def trace(self, name):
        path = EXAMPLES / name
        return tracer.trace_program(tracer.read_program(path), str(path), show_objects=True)

    def outputs(self, result):
        return "".join(step.output for step in result.steps)

    def test_lecture_outputs(self):
        expected = {
            "01_def_then_call.py": "시작\n안녕하세요\n",
            "02_print_vs_return.py": "8\nNone\n16\n",
            "03_default_arguments.py": "안녕하세요, 민수\n안녕하세요, 지연\n안녕하세요, 지연\n['car']\n['person']\n",
            "04_shared_default_list.py": "['car']\n['car', 'person']\n",
            "05_local_and_global.py": "지역\n전역\n1100.0\n",
            "06_legb.py": "중간\n3\n",
            "07_detection_summary.py": "차량 수: 2\n객체 종류 수: 2\n객체 종류: ['car', 'person']\n",
        }
        for name, output in expected.items():
            result = self.trace(name)
            self.assertIsNone(result.runtime_error, name)
            self.assertEqual(self.outputs(result), output, name)

    def test_error_examples(self):
        expected = {"errors/name_error.py": ("NameError", 11), "errors/unbound_local.py": ("UnboundLocalError", 7)}
        for name, (error_name, line_number) in expected.items():
            error = self.trace(name).runtime_error
            self.assertIsNotNone(error, name)
            self.assertEqual((error.error_name, error.line_number), (error_name, line_number), name)

    def test_call_and_return_order(self):
        result = self.trace("02_print_vs_return.py")
        rows = [(step.line_number, step.call_note, step.changes) for step in result.steps]
        self.assertEqual(rows[2:5], [
            (10, "→ show_total 호출", ("a=3", "b=5")),
            (3, "", ()),
            (10, "← 돌아옴", ("value=None",)),
        ])
        self.assertEqual(result.steps[3].output, "8\n")   # 함수 안의 print는 부르는 줄이 끝나기 전에 나온다

    def test_def_line_runs_once_body_runs_on_call(self):
        result = self.trace("01_def_then_call.py")
        self.assertEqual([step.line_number for step in result.steps if not step.is_call], [2, 6, 3, 7])
        self.assertEqual(result.line_counts, {2: 1, 6: 1, 3: 1, 7: 1})

    def test_shared_default_is_one_object(self):
        changes = [change for step in self.trace("04_shared_default_list.py").steps for change in step.changes]
        self.assertIn("items=#1 ['car']", changes)
        self.assertIn("items=#1 ['car', 'person']", changes)

    def test_local_name_does_not_change_global(self):
        result = self.trace("05_local_and_global.py")
        inside = [step.changes for step in result.steps if step.function_name == "show_name" and not step.is_call]
        self.assertIn(("name='지역'",), inside)
        self.assertEqual(self.outputs(result).splitlines()[1], "전역")


if __name__ == "__main__":
    unittest.main()
