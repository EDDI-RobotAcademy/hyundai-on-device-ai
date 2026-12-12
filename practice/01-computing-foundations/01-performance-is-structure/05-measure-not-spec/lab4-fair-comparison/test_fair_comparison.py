"""fair_comparison 테스트. 기록은 모두 합성 값이며 Raspberry Pi·Jetson 측정 결과가 아니다."""

import contextlib
import dataclasses
import io
import tempfile
import unittest
from pathlib import Path

import fair_comparison as comparison
import measurement
from measurement import MeasurementRecord, MeasurementScope, PowerMeasurement, PowerScope, WorkloadDescription

BASE_WORKLOAD = WorkloadDescription("pipeline", "1", "synthetic input", "float32", "CPU",
                                    MeasurementScope.END_TO_END, "digest-a")
BASE_ENVIRONMENT = {"os": "Linux", "cpu_model": "core-x", "power_mode": "default", "cooling": "fan"}


def make_record(label="device-a", workload_changes=None, environment_changes=None, **overrides):
    workload = dataclasses.replace(BASE_WORKLOAD, **(workload_changes or {}))
    fields = dict(device_label=label, recorded_at_utc="2026-01-01T00:00:00+00:00",
                  environment={**BASE_ENVIRONMENT, **(environment_changes or {})}, workload=workload,
                  warm_up_count=3, samples_ms=tuple(float(value) for value in range(10, 40)))
    fields.update(overrides)
    return MeasurementRecord(**fields)


class ClassificationTest(unittest.TestCase):
    def test_same_conditions_is_hardware_comparison(self):
        verdict = comparison.classify_comparison(make_record(), make_record("device-b",
                                                                            environment_changes={"cpu_model": "core-y"}))
        self.assertIs(verdict.kind, comparison.ComparisonKind.HARDWARE)

    def test_different_workload_or_scope_is_not_comparable(self):
        for changes in ({"name": "other"}, {"version": "2"}, {"input_description": "other input"},
                        {"measurement_scope": MeasurementScope.INFERENCE_ONLY}):
            verdict = comparison.classify_comparison(make_record(), make_record("device-b", changes))
            self.assertIs(verdict.kind, comparison.ComparisonKind.NOT_COMPARABLE, changes)

    def test_different_precision_or_unit_is_solution_comparison(self):
        verdict = comparison.classify_comparison(
            make_record(), make_record("device-b", {"precision": "int8", "execution_unit": "GPU", "results_digest": "b"}))
        self.assertIs(verdict.kind, comparison.ComparisonKind.SOLUTION)
        self.assertTrue(any("정확도" in reason for reason in verdict.reasons))

    def test_same_precision_but_different_result_is_not_comparable(self):
        verdict = comparison.classify_comparison(make_record(), make_record("device-b", {"results_digest": "other"}))
        self.assertIs(verdict.kind, comparison.ComparisonKind.NOT_COMPARABLE)

    def test_cautions(self):
        right = make_record("device-b", environment_changes={"power_mode": measurement.NOT_REPORTED},
                            warm_up_count=0, samples_ms=(1.0, 2.0))
        cautions = comparison.classify_comparison(make_record(), right).cautions
        self.assertTrue(any("warm-up" in caution for caution in cautions))
        self.assertIn("device-b: 전력 모드 기록 없음", cautions)
        self.assertTrue(any("2개뿐" in caution for caution in cautions))


class EfficiencyTest(unittest.TestCase):
    def test_lecture_example(self):
        text = comparison.format_lecture_efficiency()
        self.assertIn("2.0 FPS/W", text)
        self.assertIn("1.5 FPS/W", text)

    def test_same_power_scope_is_compared(self):
        left = make_record(throughput_fps=20.0, power=PowerMeasurement(10.0, PowerScope.BOARD_INPUT, "meter"))
        right = make_record("device-b", throughput_fps=30.0, power=PowerMeasurement(20.0, PowerScope.BOARD_INPUT, "meter"))
        text = comparison.explain_efficiency_comparison(left, right)
        self.assertIn("2.00 FPS/W", text)
        self.assertIn("1.50 FPS/W", text)
        self.assertIn("프레임당 500.0 mJ", text)

    def test_different_power_scope_is_not_compared(self):
        left = make_record(throughput_fps=20.0, power=PowerMeasurement(10.0, PowerScope.MODULE_SENSOR, "sensor"))
        right = make_record("device-b", throughput_fps=30.0, power=PowerMeasurement(20.0, PowerScope.BOARD_INPUT, "meter"))
        text = comparison.explain_efficiency_comparison(left, right)
        self.assertIn("비교하지 않음", text)
        self.assertNotIn("FPS/W (", text)

    def test_missing_power_or_throughput(self):
        self.assertIn("전력을 측정하지 않은", comparison.explain_efficiency_comparison(
            make_record(throughput_fps=1.0), make_record("device-b", throughput_fps=1.0)))
        self.assertIn("처리량", comparison.explain_efficiency_comparison(make_record(), make_record("device-b")))


class ReportTest(unittest.TestCase):
    def test_not_comparable_report_has_no_ratio(self):
        report = comparison.format_comparison(make_record(), make_record("device-b", {"name": "other"}))
        self.assertIn("p50 비율: 계산하지 않음", report)

    def test_comparable_report_has_ratio(self):
        faster = make_record("device-b", samples_ms=tuple(float(value) / 2 for value in range(10, 40)))
        report = comparison.format_comparison(make_record(), faster)
        self.assertIn("p50 비율 (왼쪽/오른쪽): 2.00", report)
        self.assertIn("[같음] 결과 해시", report)

    def test_table_fills_only_measured_cells(self):
        cpu_record = make_record("pi4", {"name": "sort_numbers", "measurement_scope": MeasurementScope.CODE_SECTION})
        pipeline_record = make_record("orin", throughput_fps=25.0)
        table = comparison.build_measurement_table([cpu_record, pipeline_record])
        lines = {line.split(" | ")[0].lstrip("| "): line for line in table.splitlines() if line.startswith("| ")}
        self.assertTrue(lines["CPU 작업 p50 ms (sort_numbers)"].endswith(f"| {comparison.NOT_MEASURED} |"))
        self.assertIn(f"| {comparison.NOT_MEASURED} |", lines["처리량 FPS (pipeline)"])
        self.assertTrue(lines["처리량 FPS (pipeline)"].endswith("| 25.0 |"))
        self.assertEqual(lines["최대 메모리 사용량"].count(comparison.NOT_MEASURED), 2)
        self.assertNotIn("FPS/W", table.split("'미측정'")[0])

    def test_table_rejects_duplicate_cells(self):
        with self.assertRaises(ValueError):
            comparison.build_measurement_table([make_record(), make_record()])


class CommandLineTest(unittest.TestCase):
    def test_compare_and_table_from_files(self):
        with tempfile.TemporaryDirectory() as folder:
            left_path, right_path = Path(folder) / "a.json", Path(folder) / "b.json"
            measurement.write_record(make_record(), left_path)
            measurement.write_record(make_record("device-b"), right_path)
            for arguments in (["compare", str(left_path), str(right_path)], ["table", str(left_path), str(right_path)]):
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(comparison.main(arguments), 0)
                self.assertIn("device-b", output.getvalue())

    def test_broken_file_exits_with_error(self):
        with tempfile.TemporaryDirectory() as folder:
            broken = Path(folder) / "broken.json"
            broken.write_text("{}", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(comparison.main(["compare", str(broken), str(broken)]), 1)
                self.assertEqual(comparison.main(["table", str(Path(folder) / "missing.json")]), 1)

    def test_too_many_files(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(comparison.main(["table"] + ["x.json"] * (comparison.MAX_TABLE_FILES + 1)), 2)


if __name__ == "__main__":
    unittest.main()
