"""measurement, cpu_workloads 테스트. 측정값은 계산 검증용 값이며 장비 측정 결과가 아니다."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import cpu_workloads
import measurement
from measurement import MeasurementRecord, MeasurementScope, PowerMeasurement, PowerScope, WorkloadDescription


def make_record(**overrides):
    fields = dict(
        device_label="test-device",
        recorded_at_utc="2026-01-01T00:00:00+00:00",
        environment={"os": "test"},
        workload=WorkloadDescription("work", "1", "input", "int64", "CPU", MeasurementScope.CODE_SECTION, "abc"),
        warm_up_count=2,
        samples_ms=(1.0, 2.0, 3.0),
    )
    fields.update(overrides)
    return MeasurementRecord(**fields)


class FakeClock:
    """호출할 때마다 정해진 값을 돌려주는 시계."""

    def __init__(self, readings_ns):
        self.readings_ns = list(readings_ns)

    def __call__(self):
        return self.readings_ns.pop(0)


class StatisticsTest(unittest.TestCase):
    def test_lecture_example_mean_and_median(self):
        summary = measurement.summarize_latencies(cpu_workloads.LECTURE_SAMPLES_MS)
        self.assertAlmostEqual(summary.mean_ms, 28.8)
        self.assertEqual(summary.p50_ms, 24.0)
        self.assertEqual(summary.p95_ms, 48.0)
        self.assertEqual(summary.maximum_ms, 48.0)

    def test_nearest_rank_definition(self):
        ordered = [float(value) for value in range(1, 101)]
        self.assertEqual(measurement.percentile_nearest_rank(ordered, 50.0), 50.0)
        self.assertEqual(measurement.percentile_nearest_rank(ordered, 95.0), 95.0)
        self.assertEqual(measurement.percentile_nearest_rank(ordered, 99.0), 99.0)
        self.assertEqual(measurement.percentile_nearest_rank([7.0], 95.0), 7.0)

    def test_one_slow_sample_moves_mean_but_not_median(self):
        steady = measurement.summarize_latencies([30.0] * 99 + [300.0])
        self.assertEqual(steady.p50_ms, 30.0)
        self.assertGreater(steady.mean_ms, 32.0)
        self.assertEqual(steady.p99_ms, 30.0)
        self.assertEqual(steady.maximum_ms, 300.0)

    def test_invalid_samples_are_rejected(self):
        for invalid in ([], [float("nan")], [-1.0], [float("inf")], [True]):
            with self.assertRaises(ValueError):
                measurement.summarize_latencies(invalid)
        with self.assertRaises(ValueError):
            measurement.percentile_nearest_rank([1.0], 0.0)

    def test_histogram_puts_outlier_in_last_bin(self):
        histogram_lines = measurement.format_histogram([1.0, 1.0, 1.0, 10.0], bin_count=3).splitlines()
        self.assertTrue(histogram_lines[0].endswith(" 3"))
        self.assertTrue(histogram_lines[-1].endswith(" 1"))


class MeasureRepeatedlyTest(unittest.TestCase):
    def test_warm_up_is_measured_separately(self):
        clock = FakeClock([0, 5_000_000, 5_000_000, 6_000_000, 6_000_000, 8_000_000])
        warm_up, samples, result = measurement.measure_repeatedly(lambda: 42, repetitions=2, warm_up_count=1,
                                                                  read_clock_ns=clock)
        self.assertEqual(warm_up, [5.0])
        self.assertEqual(samples, [1.0, 2.0])
        self.assertEqual(result, 42)

    def test_backward_clock_is_an_error(self):
        with self.assertRaises(RuntimeError):
            measurement.measure_repeatedly(lambda: 0, 1, 0, FakeClock([10, 5]))

    def test_invalid_counts(self):
        with self.assertRaises(ValueError):
            measurement.measure_repeatedly(lambda: 0, 0, 0, FakeClock([]))
        with self.assertRaises(ValueError):
            measurement.measure_repeatedly(lambda: 0, 1, -1, FakeClock([]))


class RecordTest(unittest.TestCase):
    def test_round_trip_keeps_all_fields(self):
        original = make_record(throughput_fps=12.5,
                               power=PowerMeasurement(6.5, PowerScope.BOARD_INPUT, "external meter"),
                               notes=("note",))
        restored = measurement.record_from_json_text(measurement.record_to_json_text(original))
        self.assertEqual(restored, original)

    def test_invalid_device_label(self):
        for label in ("", "has space", "x" * 41, "../escape"):
            with self.assertRaises(ValueError):
                make_record(device_label=label)

    def test_untrusted_json_is_validated(self):
        valid_document = json.loads(measurement.record_to_json_text(make_record()))
        broken_documents = [
            "not json",
            "[]",
            json.dumps({**valid_document, "schema_version": 99}),
            json.dumps({**valid_document, "samples_ms": ["fast"]}),
            json.dumps({**valid_document, "samples_ms": []}),
            json.dumps({**valid_document, "warm_up_count": "3"}),
            json.dumps({**valid_document, "workload": {**valid_document["workload"], "measurement_scope": "magic"}}),
            json.dumps({**valid_document, "power": {"average_watts": -1, "scope": "board_input", "method": "m"}}),
            json.dumps({**valid_document, "power": {"average_watts": 5, "scope": "wall", "method": "m"}}),
        ]
        for document_text in broken_documents:
            with self.assertRaises(ValueError, msg=document_text[:60]):
                measurement.record_from_json_text(document_text)

    def test_oversized_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "huge.json"
            path.write_bytes(b" " * (measurement.MAX_RECORD_FILE_BYTES + 1))
            with self.assertRaises(ValueError):
                measurement.read_record(path)


class EnvironmentTest(unittest.TestCase):
    def test_reads_linux_files_and_skips_identifiers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "proc/device-tree").mkdir(parents=True)
            (root / "sys/devices/system/cpu/cpu0/cpufreq").mkdir(parents=True)
            (root / "sys/class/thermal/thermal_zone0").mkdir(parents=True)
            (root / "proc/cpuinfo").write_text("processor : 0\nModel : Synthetic Board\nSerial : 1234abcd\n")
            (root / "proc/device-tree/model").write_bytes(b"Synthetic Board\x00")
            (root / "sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq").write_text("1500000\n")
            (root / "sys/class/thermal/thermal_zone0/temp").write_text("45500\n")
            environment = measurement.collect_environment("MAXN", "fan", root=root)
        self.assertEqual(environment["cpu0_clock_at_start"], "1500.0 MHz")
        self.assertEqual(environment["thermal_zone0_at_start"], "45.5 C")
        self.assertEqual(environment["device_model"], "Synthetic Board")
        self.assertEqual(environment["power_mode"], "MAXN")
        self.assertNotIn("1234abcd", json.dumps(environment))

    def test_missing_files_are_reported_as_such(self):
        with tempfile.TemporaryDirectory() as folder:
            environment = measurement.collect_environment("", "", root=Path(folder))
        self.assertEqual(environment["cpu0_clock_at_start"], measurement.NOT_REPORTED)
        self.assertEqual(environment["power_mode"], measurement.NOT_REPORTED)


class WorkloadTest(unittest.TestCase):
    def test_results_are_deterministic(self):
        first = cpu_workloads.build_workloads()
        second = cpu_workloads.build_workloads()
        for name in first:
            self.assertEqual(first[name].run(), second[name].run(), name)

    def test_lookup_table_is_built_only_once(self):
        lookup = cpu_workloads.build_lookup_workload()
        self.assertEqual(lookup(), lookup())

    def test_cli_writes_record_that_can_be_read_back(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            output = Path(folder) / "result.json"
            exit_code = cpu_workloads.main(["run", "sum_squares", "--repetitions", "5", "--warm-up", "1",
                                            "--device-label", "test-pc", "--output", str(output)])
            record = measurement.read_record(output)
        self.assertEqual(exit_code, 0)
        self.assertEqual(len(record.samples_ms), 5)
        self.assertEqual(record.workload.measurement_scope, MeasurementScope.CODE_SECTION)
        self.assertEqual(record.workload.results_digest,
                         cpu_workloads.digest_result(cpu_workloads.sum_squares()))

    def test_cli_requires_label_with_output(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cpu_workloads.main(["run", "sum_squares", "--output", "x.json"]), 2)

    def test_cli_rejects_out_of_range_repetitions(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            cpu_workloads.main(["run", "sum_squares", "--repetitions", "2"])


if __name__ == "__main__":
    unittest.main()
