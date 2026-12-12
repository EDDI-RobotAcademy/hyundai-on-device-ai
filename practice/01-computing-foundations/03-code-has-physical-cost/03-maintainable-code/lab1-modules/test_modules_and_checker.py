"""Lab 1 테스트: 예제가 본문대로 동작하는지, check_project가 구조와 규칙의 흔한 실수를 잡는지 확인한다.

맞는 구현과 일부러 틀린 구현은 임시 폴더에만 만든다 (저장소에 정답 파일이 없다).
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

import check_project
from exercise_checker import CaseStatus, all_passed, check_module

HERE = Path(__file__).resolve().parent
EXAMPLES = HERE / "examples"
ENVIRONMENT = {**os.environ, "PYTHONUTF8": "1"}

CORRECT_RULES = '''
from math import isfinite
from pathlib import Path

WARNING_THRESHOLD_CELSIUS = 50.0
DANGER_THRESHOLD_CELSIUS = 70.0
MINIMUM_ACCEPTED_CELSIUS = -40.0
MAXIMUM_ACCEPTED_CELSIUS = 150.0


def classify_temperature(temperature):
    if temperature >= DANGER_THRESHOLD_CELSIUS:
        return "위험"
    if temperature >= WARNING_THRESHOLD_CELSIUS:
        return "주의"
    return "정상"


def parse_temperature(raw):
    try:
        temperature = float(raw)
    except (TypeError, ValueError) as error:
        raise ValueError("온도 값은 숫자여야 합니다.") from error
    if not isfinite(temperature):
        raise ValueError("유효한 유한 숫자가 아닙니다.")
    if not MINIMUM_ACCEPTED_CELSIUS <= temperature <= MAXIMUM_ACCEPTED_CELSIUS:
        raise ValueError("허용 범위(-40~150℃)를 벗어났습니다.")
    return temperature


def read_readings(path):
    with open(path, encoding="utf-8") as file:
        return [line.strip() for line in file if line.strip()]
'''

CORRECT_MAIN = '''
from pathlib import Path

from rules import classify_temperature, parse_temperature, read_readings

SAMPLE_READINGS_FILE = Path(__file__).with_name("sample_readings.txt")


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


def main():
    for line in summarize(read_readings(SAMPLE_READINGS_FILE)):
        print(line)


if __name__ == "__main__":
    main()
'''


def run_example(script, folder):
    return subprocess.run([sys.executable, script], cwd=folder, capture_output=True, text=True, encoding="utf-8",
                          env=ENVIRONMENT, timeout=30)


class ExampleTest(unittest.TestCase):
    def test_monolith_screens_disagree_then_crash(self):
        result = run_example("monolith.py", HERE)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("[화면 A] 52.0℃ → 주의", result.stdout)
        self.assertIn("[화면 B] 52.0℃ → 정상", result.stdout)   # 같은 52도, 다른 판단 (본문 05절)
        self.assertNotIn("155", result.stdout)                    # "오류"에서 멈춰 뒤 입력은 처리하지 못한다
        self.assertIn("ValueError", result.stderr)

    def test_name_when_run_and_when_imported(self):
        direct = run_example("greeting.py", EXAMPLES / "name_demo")
        self.assertEqual(direct.stdout.splitlines(), ["greeting.py 맨 위 줄 실행, __name__ = '__main__'", "안녕하세요, 민수"])
        imported = run_example("use_greeting.py", EXAMPLES / "name_demo")
        self.assertEqual(imported.stdout.splitlines(), ["greeting.py 맨 위 줄 실행, __name__ = 'greeting'",
                                                        "use_greeting.py의 __name__ = '__main__'", "안녕하세요, 지연"])

    def test_same_name_as_standard_library(self):
        result = run_example("pick_reading.py", EXAMPLES / "shadowing")
        self.assertIn("직접 만든 random.py를 가져왔다", result.stdout)
        self.assertIn("AttributeError", result.stderr)

    def test_missing_module(self):
        result = run_example("use_rules.py", EXAMPLES / "missing_module")
        self.assertEqual(result.stdout, "import 전\n")
        self.assertIn("ModuleNotFoundError", result.stderr)


class ProjectCheckerTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.addCleanup(lambda: [sys.modules.pop(name, None) for name in ("rules", "main")])

    def make_project(self, rules=CORRECT_RULES, main=CORRECT_MAIN):
        project = self.folder / "project"
        project.mkdir(exist_ok=True)
        (project / "rules.py").write_text(rules, encoding="utf-8")
        (project / "main.py").write_text(main, encoding="utf-8")
        shutil.copy(check_project.DEFAULT_PROJECT / "sample_readings.txt", project)
        return project

    def reports(self, project):
        loaded = check_project.load_project(project)
        with tempfile.TemporaryDirectory() as folder:
            rules_report = check_module(loaded.rules, check_project.rules_specifications(Path(folder)))
        main_report = check_module(loaded.main, check_project.MAIN_SPECIFICATIONS) if loaded.main else {}
        structure = {result.description: result for result in check_project.structure_results(project, loaded)}
        return rules_report, main_report, structure

    def statuses(self, report, name):
        return {result.status for result in report[name]}

    def structure_status(self, structure, keyword):
        return next(result.status for description, result in structure.items() if keyword in description)

    def changed(self, text, original, replacement):
        self.assertEqual(text.count(original), 1, original)
        return text.replace(original, replacement)

    def test_correct_project_passes(self):
        project = self.make_project()
        rules_report, main_report, structure = self.reports(project)
        self.assertTrue(all_passed(rules_report))
        self.assertTrue(all_passed(main_report))
        self.assertEqual({result.status for result in structure.values()}, {CaseStatus.PASS})
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_project.main(["--project", str(project)]), 0)

    def test_starter_is_not_written(self):
        rules_report, main_report, structure = self.reports(check_project.DEFAULT_PROJECT)
        for report in (rules_report, main_report):
            self.assertEqual({status for name in report for status in self.statuses(report, name)},
                             {CaseStatus.NOT_WRITTEN})
        self.assertIs(self.structure_status(structure, "import rules"), CaseStatus.PASS)
        self.assertIs(self.structure_status(structure, "기준 상수"), CaseStatus.NOT_WRITTEN)

    def test_boundary_mistake(self):
        rules = self.changed(CORRECT_RULES, "temperature >= DANGER_THRESHOLD_CELSIUS", "temperature > DANGER_THRESHOLD_CELSIUS")
        rules_report, _, _ = self.reports(self.make_project(rules=rules))
        self.assertIn(CaseStatus.FAIL, self.statuses(rules_report, "classify_temperature"))

    def test_hard_coded_threshold(self):
        rules = self.changed(CORRECT_RULES, "temperature >= DANGER_THRESHOLD_CELSIUS", "temperature >= 70")
        rules_report, _, structure = self.reports(self.make_project(rules=rules))
        self.assertTrue(all_passed({"classify_temperature": rules_report["classify_temperature"]}))
        self.assertIs(self.structure_status(structure, "기준 상수"), CaseStatus.FAIL)

    def test_main_judging_by_itself(self):
        main = self.changed(CORRECT_MAIN, "{classify_temperature(temperature)}",
                            "{'위험' if temperature >= 70 else '주의' if temperature >= 50 else '정상'}")
        _, main_report, structure = self.reports(self.make_project(main=main))
        self.assertTrue(all_passed(main_report))
        self.assertIs(self.structure_status(structure, "기준 상수"), CaseStatus.FAIL)

    def test_print_at_import(self):
        rules = CORRECT_RULES + '\nprint("규칙 불러옴")\n'
        _, _, structure = self.reports(self.make_project(rules=rules))
        self.assertIs(self.structure_status(structure, "import rules"), CaseStatus.FAIL)

    def test_missing_guard(self):
        main = self.changed(CORRECT_MAIN, 'if __name__ == "__main__":\n    main()\n', "")
        _, _, structure = self.reports(self.make_project(main=main))
        self.assertIs(self.structure_status(structure, "import main"), CaseStatus.PASS)
        direct = next(result for description, result in structure.items() if "직접 실행" in description)
        self.assertIs(direct.status, CaseStatus.FAIL)
        self.assertIn('if __name__ == "__main__"', direct.detail)   # 무엇을 빠뜨렸는지 알려 준다

    def test_unguarded_main_call(self):
        main = self.changed(CORRECT_MAIN, 'if __name__ == "__main__":\n    main()\n', "main()\n")
        _, _, structure = self.reports(self.make_project(main=main))
        self.assertIs(self.structure_status(structure, "import main"), CaseStatus.FAIL)
        self.assertIs(self.structure_status(structure, "직접 실행"), CaseStatus.PASS)

    def test_zero_instead_of_rejecting(self):   # 본문 25절 ④
        rules = self.changed(CORRECT_RULES, '        raise ValueError("온도 값은 숫자여야 합니다.") from error\n',
                             "        return 0.0\n")
        rules_report, _, _ = self.reports(self.make_project(rules=rules))
        self.assertIn(CaseStatus.FAIL, self.statuses(rules_report, "parse_temperature"))

    def test_missing_cause_chain(self):
        rules = self.changed(CORRECT_RULES, 'raise ValueError("온도 값은 숫자여야 합니다.") from error',
                             'raise ValueError("온도 값은 숫자여야 합니다.")')
        rules_report, _, _ = self.reports(self.make_project(rules=rules))
        self.assertIn(CaseStatus.FAIL, self.statuses(rules_report, "parse_temperature"))

    def test_only_value_error_caught(self):
        rules = self.changed(CORRECT_RULES, "except (TypeError, ValueError) as error:", "except ValueError as error:")
        rules_report, _, _ = self.reports(self.make_project(rules=rules))
        self.assertIn(CaseStatus.ERROR, self.statuses(rules_report, "parse_temperature"))

    def test_missing_finite_and_inclusive_range(self):
        no_finite = self.changed(CORRECT_RULES, "    if not isfinite(temperature):\n        raise ValueError(\"유효한 유한 숫자가 아닙니다.\")\n", "")
        rules_report, _, _ = self.reports(self.make_project(rules=no_finite))
        self.assertIn(CaseStatus.FAIL, self.statuses(rules_report, "parse_temperature"))
        exclusive = self.changed(CORRECT_RULES, "MINIMUM_ACCEPTED_CELSIUS <= temperature <= MAXIMUM_ACCEPTED_CELSIUS",
                                 "MINIMUM_ACCEPTED_CELSIUS < temperature < MAXIMUM_ACCEPTED_CELSIUS")
        rules_report, _, _ = self.reports(self.make_project(rules=exclusive))
        self.assertIn(CaseStatus.ERROR, self.statuses(rules_report, "parse_temperature"))   # -40, 150을 거절해 버린다
        for upper_only in ("MINIMUM_ACCEPTED_CELSIUS <= temperature < MAXIMUM_ACCEPTED_CELSIUS",
                           "MINIMUM_ACCEPTED_CELSIUS < temperature <= MAXIMUM_ACCEPTED_CELSIUS"):
            one_end = self.changed(CORRECT_RULES, "MINIMUM_ACCEPTED_CELSIUS <= temperature <= MAXIMUM_ACCEPTED_CELSIUS",
                                   upper_only)
            rules_report, _, _ = self.reports(self.make_project(rules=one_end))
            self.assertIn(CaseStatus.ERROR, self.statuses(rules_report, "parse_temperature"), upper_only)

    def test_read_readings_mistakes(self):
        keeps_blank = self.changed(CORRECT_RULES, "[line.strip() for line in file if line.strip()]",
                                   "[line.strip() for line in file]")
        report, _, _ = self.reports(self.make_project(rules=keeps_blank))
        self.assertIn(CaseStatus.FAIL, self.statuses(report, "read_readings"))
        hides_missing = self.changed(CORRECT_RULES, "    with open(path, encoding=\"utf-8\") as file:\n        return",
                                     "    if not Path(path).exists():\n        return []\n    with open(path, encoding=\"utf-8\") as file:\n        return")
        report, _, _ = self.reports(self.make_project(rules=hides_missing))
        self.assertIn(CaseStatus.FAIL, self.statuses(report, "read_readings"))

    def test_summarize_stops_at_first_bad_input(self):
        main = self.changed(CORRECT_MAIN, "            continue\n", "            break\n")
        _, main_report, _ = self.reports(self.make_project(main=main))
        self.assertIn(CaseStatus.FAIL, self.statuses(main_report, "summarize"))

    def test_syntax_error_is_load_failure(self):
        project = self.make_project(rules="def classify_temperature(temperature)\n    return '정상'\n")
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(check_project.main(["--project", str(project)]), 2)
        self.assertIn("SyntaxError", output.getvalue())


if __name__ == "__main__":
    unittest.main()
