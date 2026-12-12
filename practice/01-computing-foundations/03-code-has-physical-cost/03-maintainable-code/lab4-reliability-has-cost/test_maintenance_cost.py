"""maintenance_cost 테스트: 변환 판단이 맞는지, 측정이 '몇 배' 수준의 큰 차이를 보이는지 확인한다.

시간 비교는 바쁜 장비에서도 흔들리지 않도록 큰 차이만 확인한다.
"""

import contextlib
import io
import unittest

import maintenance_cost as cost


class ConversionTest(unittest.TestCase):
    def test_try_and_check_agree_on_plain_numbers(self):
        for raw in ("52.5", "0", "150"):
            self.assertEqual(cost.convert_with_try(raw), cost.convert_with_check(raw))
        self.assertIsNone(cost.convert_with_try("오류"))
        self.assertIsNone(cost.convert_with_check("오류"))

    def test_check_disagrees_with_float(self):
        self.assertEqual(cost.convert_with_try("-5"), -5.0)
        self.assertIsNone(cost.convert_with_check("-5"))
        self.assertEqual(cost.describe_check("²"), "검사 통과 후 ValueError")   # isdigit은 참, float는 거절
        disagreements = [raw for raw in cost.DISAGREEMENT_INPUTS if cost.describe_float(raw) != cost.describe_check(raw)]
        self.assertEqual(disagreements, ["-5", "1e3", " 7", "nan", "²", "3.5.1"])


class MeasurementTest(unittest.TestCase):
    def test_failure_path_costs_more(self):
        measured = cost.measure_exception_cost()
        self.assertGreater(measured.try_failure_seconds, measured.try_success_seconds * 2)

    def test_top_level_work_runs_at_import(self):
        rows = {row.description: row.seconds for row in cost.measure_imports(runs=3)}
        heavy = rows["import heavy_module (맨 위에서 계산)"]
        guarded = rows["import guarded_module (main 보호)"]
        self.assertGreater(heavy - guarded, 0.005)   # 3백만 개 합은 수십 ms. 보호한 모듈은 계산하지 않는다
        self.assertLess(rows["같은 프로그램 안에서 두 번째 import json"], 0.001)

    def test_lecture_suite(self):
        measured = cost.measure_test_suite(runs=2)
        self.assertEqual(measured.tests_run, 7)
        self.assertGreater(measured.fresh_process_seconds, measured.in_process_seconds * 10)


class CommandTest(unittest.TestCase):
    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cost.main(["exceptions"]), 0)
            self.assertEqual(cost.main(["tests", "--runs", "1"]), 0)
        self.assertIn("← 다르다", output.getvalue())
        self.assertIn("본문 21절 테스트 7개", output.getvalue())

    def test_input_limits(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cost.main(["imports", "--runs", "0"]), 2)
            self.assertEqual(cost.main(["imports", "--runs", str(cost.MAX_STARTUP_RUNS + 1)]), 2)
            self.assertEqual(cost.main(["tests", "--runs", str(cost.MAX_STARTUP_RUNS + 1)]), 2)


if __name__ == "__main__":
    unittest.main()
