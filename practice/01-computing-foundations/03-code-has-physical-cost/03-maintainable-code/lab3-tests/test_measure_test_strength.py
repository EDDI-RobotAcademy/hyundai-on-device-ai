"""Lab 3 테스트: 테스트의 힘 재기 도구가 실수를 '잡음'과 '살아남음'으로 올바르게 나누는지 확인한다.

맞는 프로젝트와 학습자 테스트는 임시 폴더에만 만든다.
"""

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import measure_test_strength as strength

HERE = Path(__file__).resolve().parent
LECTURE_TESTS = (HERE / "lecture_tests.py").read_text(encoding="utf-8")

CORRECT_MAIN = '''
from rules import classify_temperature, parse_temperature


def summarize(readings):
    lines = []
    for raw in readings:
        try:
            temperature = parse_temperature(raw)
        except ValueError as error:
            lines.append(f"{raw!r} → 입력 무시: {error}")
            continue
        lines.append(f"{temperature:.1f}℃ → {classify_temperature(temperature)}")
    return lines
'''

EXTRA_TESTS = '''

class TestMoreRules(unittest.TestCase):
    def test_none_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_temperature(None)

    def test_range_ends_are_accepted(self):
        self.assertEqual(parse_temperature("-40"), -40.0)
        self.assertEqual(parse_temperature("150"), 150.0)

    def test_nan_reason(self):
        with self.assertRaisesRegex(ValueError, "유효한 유한 숫자가 아닙니다"):
            parse_temperature("nan")

    def test_read_readings(self):
        import tempfile
        from pathlib import Path
        from rules import read_readings
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "readings.txt"
            path.write_text("23.5\\n\\n 52 \\n", encoding="utf-8")
            self.assertEqual(read_readings(path), ["23.5", "52"])
            with self.assertRaises(FileNotFoundError):
                read_readings(Path(folder) / "missing.txt")
'''


class StrengthTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)

    def make_project(self, tests, rules=strength.REFERENCE_RULES):
        project = self.folder / "project"
        project.mkdir(exist_ok=True)
        (project / "rules.py").write_text(rules, encoding="utf-8")
        (project / "main.py").write_text(CORRECT_MAIN, encoding="utf-8")
        (project / "test_rules.py").write_text(tests, encoding="utf-8")
        return project

    def survived(self, report):
        return {mistake.description for mistake in report.survived}

    def test_every_mistake_changes_the_reference(self):
        for mistake in strength.MISTAKES:
            self.assertNotEqual(mistake.apply(strength.REFERENCE_RULES), strength.REFERENCE_RULES, mistake.description)
            compile(mistake.apply(strength.REFERENCE_RULES), mistake.description, "exec")

    def test_lecture_tests_catch_some_and_miss_some(self):
        report = strength.measure_strength(self.make_project(LECTURE_TESTS), "test_rules.py")
        self.assertTrue(report.own.passed)
        self.assertEqual(report.reference.tests_run, 7)
        self.assertTrue(report.reference.passed)
        self.assertEqual(self.survived(report), {
            "None 같은 자료형 오류(TypeError)를 잡지 않음",
            "허용 범위의 양 끝(-40, 150)을 거절함",
            "nan, inf 검사를 빼먹음 (범위 검사가 대신 거절하지만 이유가 틀림)",
            "read_readings가 빈 줄을 남김 (심화)",
            "read_readings가 없는 파일을 빈 리스트로 숨김 (심화)",
        })

    def test_extra_tests_catch_everything(self):
        report = strength.measure_strength(self.make_project(LECTURE_TESTS.replace(
            'if __name__ == "__main__":', EXTRA_TESTS + '\n\nif __name__ == "__main__":')), "test_rules.py")
        self.assertEqual(report.reference.tests_run, 11)
        self.assertEqual(report.survived, [])
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(strength.main(["--project", str(self.folder / "project")]), 0)
        self.assertIn(f"{len(strength.MISTAKES)}개 중 {len(strength.MISTAKES)}개를 잡았다", output.getvalue())

    def test_wrong_expectation_is_reported(self):
        wrong = LECTURE_TESTS.replace('classify_temperature(50.0), "주의"', 'classify_temperature(50.0), "정상"')
        report = strength.measure_strength(self.make_project(wrong), "test_rules.py")
        self.assertFalse(report.reference.passed)
        self.assertEqual(report.reference.failed_tests, ("test_warning_boundary",))
        self.assertIn("기대값", strength.format_strength(report))

    def test_own_rules_regression(self):
        broken_rules = strength.MISTAKES[0].apply(strength.REFERENCE_RULES)
        report = strength.measure_strength(self.make_project(LECTURE_TESTS, rules=broken_rules), "test_rules.py")
        self.assertFalse(report.own.passed)
        self.assertEqual(report.own.failed_tests, ("test_danger_boundary",))

    def test_test_file_that_cannot_load(self):
        report = strength.measure_strength(self.make_project("import unittest\nfrom rules import nothing_here\n"),
                                           "test_rules.py")
        self.assertTrue(report.reference.problem)
        self.assertIn("테스트를 찾지 못했다", strength.format_strength(report))

    def test_missing_test_file_and_bad_name(self):
        project = self.make_project(LECTURE_TESTS)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(strength.main(["--project", str(project), "--tests", "test_other.py"]), 2)
        self.assertIn("lecture_tests.py", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(strength.main(["--project", str(project), "--tests", "../test_rules.py"]), 2)


class ExampleTest(unittest.TestCase):
    def run_example(self, *arguments):
        return subprocess.run([sys.executable, *arguments], cwd=HERE / "examples", capture_output=True, text=True,
                              encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}, timeout=60)

    def test_assert_and_optimize_flag(self):
        normal = self.run_example("01_assert.py")
        self.assertEqual(normal.stdout, "첫 번째 assert 통과\n")
        self.assertIn("AssertionError: 2 + 3은 6이 아니다", normal.stderr)
        optimized = self.run_example("-O", "01_assert.py")
        self.assertEqual(optimized.stdout, "첫 번째 assert 통과\n두 번째 assert 다음 줄\n")

    def test_first_unittest(self):
        result = self.run_example("02_first_unittest.py", "-v")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Ran 3 tests", result.stderr)


if __name__ == "__main__":
    unittest.main()
