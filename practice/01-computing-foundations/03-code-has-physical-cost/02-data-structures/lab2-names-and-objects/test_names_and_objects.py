"""Lab 2 테스트: 예제가 본문과 같은 결과를 내는지, #번호가 같은 객체를 드러내는지,
점검기가 '받은 리스트를 바꾸는 실수'와 '바꿔야 하는데 안 바꾸는 실수'를 잡는지 확인한다.

맞는 구현과 일부러 틀린 구현은 임시 폴더에만 만든다.
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import check_collections
import exercise_checker as checker   # check_collections가 경로를 추가해 둔 모듈 3 · 1차시 점검기
import trace_objects

tracer = trace_objects.trace_flow

EXAMPLES = Path(__file__).resolve().parent / "examples"

CORRECT_COLLECTIONS = """
def count_labels(detections):
    counts = {}
    for detection in detections:
        label = detection["label"]
        if label in counts:
            counts[label] += 1
        else:
            counts[label] = 1
    return counts

def unique_labels(detections):
    return sorted({detection["label"] for detection in detections})

def sensor_unit(sensor):
    return sensor.get("unit", "단위 미설정")

def add_detection(detections, label, confidence):
    detections.append({"label": label, "confidence": confidence})
    return len(detections)

def without_label(detections, label):
    kept = []
    for detection in detections:
        if detection["label"] != label:
            kept.append(detection)
    return kept
"""


class CollectionCheckerTest(unittest.TestCase):
    def check(self, source):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_collections.SPECIFICATIONS)

    def statuses(self, report, name):
        return {result.status for result in report[name]}

    def mutated(self, original, replacement):
        self.assertEqual(CORRECT_COLLECTIONS.count(original), 1, original)
        return self.check(CORRECT_COLLECTIONS.replace(original, replacement))

    def test_correct_passes(self):
        self.assertTrue(checker.all_passed(self.check(CORRECT_COLLECTIONS)))

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(check_collections.DEFAULT_FILE),
                                      check_collections.SPECIFICATIONS)
        self.assertEqual({status for name in report for status in self.statuses(report, name)},
                         {checker.CaseStatus.NOT_WRITTEN})

    def test_bracket_lookup_on_first_label_is_key_error(self):
        report = self.mutated("        if label in counts:\n            counts[label] += 1\n"
                              "        else:\n            counts[label] = 1\n",
                              "        counts[label] += 1\n")
        self.assertIn(checker.CaseStatus.ERROR, self.statuses(report, "count_labels"))

    def test_returning_set_is_wrong_type(self):
        report = self.mutated('return sorted({detection["label"] for detection in detections})',
                              'return {detection["label"] for detection in detections}')
        self.assertIn(checker.CaseStatus.FAIL, self.statuses(report, "unique_labels"))

    def test_bracket_lookup_for_missing_unit(self):
        report = self.mutated('return sensor.get("unit", "단위 미설정")', 'return sensor["unit"]')
        self.assertIn(checker.CaseStatus.ERROR, self.statuses(report, "sensor_unit"))

    def test_get_without_default_returns_none(self):
        report = self.mutated('return sensor.get("unit", "단위 미설정")', 'return sensor.get("unit")')
        self.assertIn(checker.CaseStatus.FAIL, self.statuses(report, "sensor_unit"))

    def test_adding_to_a_copy_is_caught(self):
        report = self.mutated('    detections.append({"label": label, "confidence": confidence})\n'
                              "    return len(detections)\n",
                              "    copied = detections.copy()\n"
                              '    copied.append({"label": label, "confidence": confidence})\n'
                              "    return len(copied)\n")
        self.assertEqual(self.statuses(report, "add_detection"), {checker.CaseStatus.ARGUMENT_CHANGED})

    def test_length_before_append(self):
        report = self.mutated('    detections.append({"label": label, "confidence": confidence})\n'
                              "    return len(detections)\n",
                              "    count = len(detections)\n"
                              '    detections.append({"label": label, "confidence": confidence})\n'
                              "    return count\n")
        self.assertIn(checker.CaseStatus.FAIL, self.statuses(report, "add_detection"))

    def test_remove_from_received_list_is_caught(self):
        wrong = ("def without_label(detections, label):\n"
                 "    for detection in detections:\n"
                 '        if detection["label"] == label:\n'
                 "            detections.remove(detection)\n"
                 "    return detections\n")
        start = CORRECT_COLLECTIONS.index("def without_label")
        report = self.check(CORRECT_COLLECTIONS[:start] + wrong)
        statuses = self.statuses(report, "without_label")
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, statuses)   # 본문 순서: 바깥 리스트가 바뀐다
        self.assertIn(checker.CaseStatus.FAIL, statuses)               # 연속된 car: 하나를 건너뛴다

    def test_report_explains_argument_change(self):
        report = self.mutated('    detections.append({"label": label, "confidence": confidence})\n'
                              "    return len(detections)\n",
                              "    copied = detections.copy()\n"
                              '    copied.append({"label": label, "confidence": confidence})\n'
                              "    return len(copied)\n")
        text = checker.format_report(report)
        self.assertIn("[인자 다름]", text)
        self.assertIn("반환값은 맞다", text)

    def test_command(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(check_collections.main([]), 1)
        self.assertIn("아직 작성하지 않았다", output.getvalue())


class ObjectTraceTest(unittest.TestCase):
    def trace(self, name):
        path = EXAMPLES / name
        return tracer.trace_program(tracer.read_program(path), str(path), show_objects=True)

    def outputs(self, result):
        return "".join(step.output for step in result.steps)

    def changes(self, result):
        return [change for step in result.steps for change in step.changes]

    def test_lecture_outputs(self):
        expected = {
            "01_alias.py": "[1, 2, 3]\n[1, 2, 3]\n",
            "02_copy.py": "[1, 2]\n[1, 2, 3]\nFalse\n",
            "03_shallow_copy.py": "[[1, 2, 9], [3]]\n[[1, 2, 9], [3], [7]]\n",
            "04_function_append.py": "[70, 80, 90]\n",
            "05_function_rebind.py": "[70, 80]\n",
            "06_concept_check.py": "2 ['person', 'car']\n",
            "07_remove_while_looping.py": "['car', 'person']\n",
        }
        for name, output in expected.items():
            result = self.trace(name)
            self.assertIsNone(result.runtime_error, name)
            self.assertEqual(self.outputs(result), output, name)

    def test_alias_has_same_number(self):
        changes = self.changes(self.trace("01_alias.py"))
        self.assertIn("a=#1 [1, 2]", changes)
        self.assertIn("b=#1 [1, 2]", changes)

    def test_copy_has_new_number(self):
        changes = self.changes(self.trace("02_copy.py"))
        self.assertIn("b=#2 [1, 2]", changes)

    def test_rebind_inside_function_is_new_object(self):
        changes = self.changes(self.trace("05_function_rebind.py"))
        self.assertIn("numbers=#1 [70, 80]", changes)
        self.assertIn("scores=#2 [90]", changes)

    def test_append_inside_function_changes_same_object(self):
        changes = self.changes(self.trace("04_function_append.py"))
        self.assertIn("scores=#1 [70, 80, 90]", changes)
        self.assertIn("numbers=#1 [70, 80, 90]", changes)

    def test_numbers_only_with_option(self):
        path = EXAMPLES / "01_alias.py"
        plain = tracer.trace_program(tracer.read_program(path), str(path))
        self.assertIn("a=[1, 2]", [change for step in plain.steps for change in step.changes])

    def test_wrapper_adds_option(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(trace_objects.main([str(EXAMPLES / "01_alias.py")]), 0)
        self.assertIn("#1", output.getvalue())


if __name__ == "__main__":
    unittest.main()
