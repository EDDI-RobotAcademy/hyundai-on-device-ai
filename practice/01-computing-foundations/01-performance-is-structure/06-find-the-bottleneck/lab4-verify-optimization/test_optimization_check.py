"""optimization_check 테스트. 기록은 합성 값이며 장비 측정 결과가 아니다."""

import contextlib
import dataclasses
import io
import tempfile
import unittest
from pathlib import Path

import optimization_check as check
import measurement
from measurement import MeasurementRecord, MeasurementScope, WorkloadDescription
from optimization_check import ImprovementVerdict

ENVIRONMENT = {"device_model": "board", "cpu_model": "core", "os": "Linux", "python": "3.12", "power_mode": "default",
               "cooling": "fan"}


def make_record(version="baseline", samples=None, digest="same", environment_changes=None, workload_changes=None,
                **overrides):
    workload = WorkloadDescription("alarm_pipeline", version, "synthetic", "float64", "CPU",
                                   MeasurementScope.CODE_SECTION, digest)
    workload = dataclasses.replace(workload, **(workload_changes or {}))
    fields = dict(device_label="test-pc", recorded_at_utc="2026-01-01T00:00:00+00:00",
                  environment={**ENVIRONMENT, **(environment_changes or {})}, workload=workload, warm_up_count=3,
                  samples_ms=tuple(samples if samples is not None else [10.0 + 0.1 * i for i in range(30)]))
    fields.update(overrides)
    return MeasurementRecord(**fields)


FAST_SAMPLES = [5.0 + 0.1 * i for i in range(30)]
SLOW_SAMPLES = [20.0 + 0.1 * i for i in range(30)]
OVERLAPPING_SAMPLES = [9.5 + 0.1 * i for i in range(30)]


class VerdictTest(unittest.TestCase):
    def test_confirmed_improvement(self):
        judgement = check.judge_optimization(make_record(), make_record("optimized", FAST_SAMPLES))
        self.assertIs(judgement.verdict, ImprovementVerdict.CONFIRMED)
        self.assertAlmostEqual(judgement.p50_speedup, 11.4 / 6.4)

    def test_regression(self):
        judgement = check.judge_optimization(make_record(), make_record("optimized", SLOW_SAMPLES))
        self.assertIs(judgement.verdict, ImprovementVerdict.REGRESSED)

    def test_overlap_is_unclear(self):
        judgement = check.judge_optimization(make_record(), make_record("optimized", OVERLAPPING_SAMPLES))
        self.assertIs(judgement.verdict, ImprovementVerdict.UNCLEAR)

    def test_boundary_equal_is_not_confirmed(self):
        baseline = make_record(samples=[10.0] * 20)
        candidate = make_record("optimized", samples=[10.0] * 20)
        self.assertIs(check.judge_optimization(baseline, candidate).verdict, ImprovementVerdict.UNCLEAR)

    def test_changed_result_blocks_speedup_claim(self):
        judgement = check.judge_optimization(make_record(), make_record("optimized", FAST_SAMPLES, digest="other"))
        self.assertIs(judgement.verdict, ImprovementVerdict.NOT_COMPARABLE)
        self.assertTrue(any("결과 해시" in problem for problem in judgement.blocking_problems))

    def test_changed_conditions_block(self):
        cases = [dict(environment_changes={"power_mode": "MAXN"}), dict(environment_changes={"cooling": "none"}),
                 dict(workload_changes={"measurement_scope": MeasurementScope.END_TO_END}),
                 dict(workload_changes={"input_description": "smaller frames"}),
                 dict(workload_changes={"precision": "int8"})]
        for changes in cases:
            judgement = check.judge_optimization(make_record(), make_record("optimized", FAST_SAMPLES, **changes))
            self.assertIs(judgement.verdict, ImprovementVerdict.NOT_COMPARABLE, changes)

    def test_cautions(self):
        cautions = check.judge_optimization(make_record(), make_record(samples=[1.0] * 5, warm_up_count=0)).cautions
        self.assertTrue(any("코드 버전이 같다" in caution for caution in cautions))
        self.assertTrue(any("warm-up" in caution for caution in cautions))
        self.assertTrue(any("5개뿐" in caution for caution in cautions))


class PredictionTest(unittest.TestCase):
    def test_lecture_numbers(self):
        self.assertEqual(check.predict_sequential_total(check.LECTURE_SECTION_07_STAGES, {"inference": 1 / 0.9})[1],
                         760.0)
        self.assertAlmostEqual(check.predict_sequential_total(check.LECTURE_SECTION_07_STAGES,
                                                              {"input_decode": 1 / 0.9})[1], 791.0)
        self.assertAlmostEqual(check.amdahl_speedup(0.8, 4.0), 2.5)
        self.assertAlmostEqual(check.predict_sequential_total(check.LECTURE_SECTION_18_STAGES,
                                                              {"preprocess": 310 / 110})[1], 300.0)
        text = check.format_lecture_examples()
        for expected in ("800 → 760", "800 → 791", "2.50배", "500 → 300", "18%"):
            self.assertIn(expected, text)

    def test_amdahl_edges(self):
        self.assertEqual(check.amdahl_speedup(0.0, 100.0), 1.0)
        self.assertAlmostEqual(check.amdahl_speedup(1.0, 4.0), 4.0)
        with self.assertRaises(ValueError):
            check.amdahl_speedup(1.5, 2.0)

    def test_invalid_prediction_input(self):
        with self.assertRaises(ValueError):
            check.predict_sequential_total({}, {})
        with self.assertRaises(ValueError):
            check.predict_sequential_total({"a": 1.0}, {"b": 2.0})
        with self.assertRaises(ValueError):
            check.predict_sequential_total({"a": 1.0}, {"a": 0.0})
        with self.assertRaises(ValueError):
            check.predict_sequential_total({"a": -1.0}, {})


class CommandLineTest(unittest.TestCase):
    def test_verify_from_files(self):
        with tempfile.TemporaryDirectory() as folder:
            baseline_path, candidate_path = Path(folder) / "before.json", Path(folder) / "after.json"
            measurement.write_record(make_record(), baseline_path)
            measurement.write_record(make_record("optimized", FAST_SAMPLES), candidate_path)
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(check.main(["verify", str(baseline_path), str(candidate_path),
                                             "--predicted-speedup", "2"]), 0)
        self.assertIn("개선 확인", output.getvalue())
        self.assertIn("예측 2.00배", output.getvalue())

    def test_not_comparable_has_no_speedup(self):
        judgement = check.judge_optimization(make_record(), make_record("optimized", FAST_SAMPLES, digest="x"))
        text = check.format_judgement(judgement, make_record(), make_record("optimized"), 3.0)
        self.assertIn("계산하지 않음", text)
        self.assertNotIn("예측 3.00배", text)

    def test_predict_cli(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(check.main(["predict", "--stage", "a=80", "--stage", "b=20", "--speed-up", "a=4"]), 0)
        self.assertIn("2.50배", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(check.main(["predict", "--stage", "a=1", "--stage", "a=2"]), 2)
            self.assertEqual(check.main(["predict", "--stage", "a=1", "--speed-up", "missing=2"]), 2)
        for arguments in (["predict", "--stage", "a"], ["predict", "--stage", "a=nan"],
                          ["verify", "x", "y", "--predicted-speedup", "0"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                check.main(arguments)

    def test_missing_file(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(check.main(["verify", "missing-a.json", "missing-b.json"]), 1)


if __name__ == "__main__":
    unittest.main()
