"""pipeline_benchmark 테스트. 시간은 모의 시계로 만들며 장비 측정값이 아니다."""

import argparse
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import pipeline_benchmark as benchmark
from measurement import MeasurementScope, read_record


class SimulatedClock:
    """읽을 때마다 work_per_read_ns만큼 시간이 흐르고, sleep은 그만큼 시간을 건너뛴다."""

    def __init__(self, work_per_read_ns):
        self.now_ns = 0
        self.work_per_read_ns = work_per_read_ns

    def read(self):
        current = self.now_ns
        self.now_ns += self.work_per_read_ns
        return current

    def sleep(self, seconds):
        self.now_ns += max(0, int(seconds * 1e9))


class FrameSelectionTest(unittest.TestCase):
    def test_waits_when_next_frame_has_not_arrived(self):
        selection = benchmark.choose_next_frame(now_ns=5, start_ns=0, frame_interval_ns=10, next_index=1)
        self.assertIsNone(selection.frame_index)
        self.assertEqual(selection.wait_until_ns, 10)

    def test_processes_arrived_frame_without_drop(self):
        selection = benchmark.choose_next_frame(now_ns=12, start_ns=0, frame_interval_ns=10, next_index=1)
        self.assertEqual((selection.frame_index, selection.dropped_count), (1, 0))

    def test_keeps_only_latest_frame_and_counts_drops(self):
        selection = benchmark.choose_next_frame(now_ns=45, start_ns=0, frame_interval_ns=10, next_index=1)
        self.assertEqual((selection.frame_index, selection.dropped_count), (4, 3))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            benchmark.choose_next_frame(0, 0, 0, 0)
        with self.assertRaises(ValueError):
            benchmark.choose_next_frame(-1, 0, 10, 0)


class StageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = benchmark.make_reference_frames()
        cls.weights = benchmark.make_weights()

    def test_capture_copies_frame(self):
        captured = benchmark.capture_frame(self.frames[0])
        captured[0] ^= 0xFF
        self.assertNotEqual(captured[0], self.frames[0][0])

    def test_preprocess_shape_and_range(self):
        features = benchmark.preprocess_frame(bytearray(self.frames[0]))
        self.assertEqual(len(features), benchmark.MODEL_INPUT_SIDE ** 2)
        self.assertTrue(all(0.0 <= feature <= 1.0 for feature in features))
        with self.assertRaises(ValueError):
            benchmark.preprocess_frame(bytearray(10))

    def test_inference_repeat_does_not_change_result(self):
        features = benchmark.preprocess_frame(bytearray(self.frames[1]))
        self.assertEqual(benchmark.run_stand_in_inference(features, self.weights, 1),
                         benchmark.run_stand_in_inference(features, self.weights, 3))
        with self.assertRaises(ValueError):
            benchmark.run_stand_in_inference(features, self.weights, 0)

    def test_postprocess_picks_largest_score(self):
        detection = benchmark.postprocess_scores([0.1, 2.0, -1.0], frame_index=7)
        self.assertEqual(detection["class"], 1)
        self.assertEqual(detection["frame"], 7)
        self.assertGreater(detection["confidence"], 0.5)

    def test_digest_is_deterministic(self):
        self.assertEqual(benchmark.reference_results_digest(self.frames, self.weights),
                         benchmark.reference_results_digest(benchmark.make_reference_frames(), benchmark.make_weights()))


class PipelineRunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = benchmark.make_reference_frames()[:2]
        cls.weights = benchmark.make_weights()

    def run_simulated(self, camera_fps, work_per_read_ms):
        clock = SimulatedClock(int(work_per_read_ms * 1e6))
        return benchmark.run_pipeline(self.frames, self.weights, camera_fps, duration_seconds=1.0,
                                      inference_repeat=1, read_clock_ns=clock.read, sleep_seconds=clock.sleep)

    def test_fast_processing_drops_nothing(self):
        run = self.run_simulated(camera_fps=10, work_per_read_ms=1)  # 한 프레임 처리에 약 7 ms < 100 ms
        self.assertEqual(run.dropped_count, 0)
        self.assertGreater(run.processed_count, 0)

    def test_slow_processing_drops_frames_and_e2e_exceeds_stage_sum(self):
        run = self.run_simulated(camera_fps=100, work_per_read_ms=5)  # 처리 약 35 ms > 프레임 간격 10 ms
        self.assertGreater(run.dropped_count, 0)
        for frame_position, end_to_end_ms in enumerate(run.end_to_end_samples_ms):
            stage_sum = sum(run.stage_samples_ms[name][frame_position] for name in benchmark.STAGE_NAMES)
            self.assertGreaterEqual(end_to_end_ms + 1e-9, stage_sum)
        self.assertEqual(len(run.stage_samples_ms["inference"]), run.processed_count)

    def test_windowed_throughput(self):
        self.assertEqual(benchmark.windowed_throughput([0.5, 1.5, 6.0, 6.5, 12.0], 5, 12.5), [0.4, 0.4])


class RecordTest(unittest.TestCase):
    def make_options(self, folder, **overrides):
        options = dict(camera_fps=30.0, inference_repeat=1, device_label="test-pc",
                       output_prefix=Path(folder) / "run", power_watts=None, power_scope=None, power_method="")
        options.update(overrides)
        return argparse.Namespace(**options)

    def test_two_scopes_are_written_with_same_digest(self):
        run = benchmark.PipelineRun({name: [1.0, 2.0] for name in benchmark.STAGE_NAMES}, [5.0, 6.0], 2, 1, 1.0, [0.2, 0.6])
        with tempfile.TemporaryDirectory() as folder:
            options = self.make_options(folder, power_watts=5.0, power_scope="board_input", power_method="meter")
            written = []
            for path, record in benchmark.build_records(run, options, {"os": "test"}, "digest123"):
                benchmark.measurement.write_record(record, path)
                written.append(read_record(path))
        scopes = {record.workload.measurement_scope for record in written}
        self.assertEqual(scopes, {MeasurementScope.END_TO_END, MeasurementScope.INFERENCE_ONLY})
        self.assertEqual({record.workload.results_digest for record in written}, {"digest123"})
        end_to_end = next(r for r in written if r.workload.measurement_scope is MeasurementScope.END_TO_END)
        self.assertEqual(end_to_end.throughput_fps, 2.0)
        self.assertEqual(end_to_end.power.average_watts, 5.0)
        inference_only = next(r for r in written if r.workload.measurement_scope is MeasurementScope.INFERENCE_ONLY)
        self.assertIsNone(inference_only.power)
        self.assertIsNone(inference_only.throughput_fps)

    def test_power_without_scope_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(benchmark.main(["--power-watts", "5"]), 2)
            self.assertEqual(benchmark.main(["--power-watts", "5", "--power-scope", "board_input"]), 2)

    def test_output_requires_label(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(benchmark.main(["--output-prefix", "x"]), 2)

    def test_out_of_range_arguments(self):
        for arguments in (["--camera-fps", "0"], ["--duration", "4"], ["--inference-repeat", "51"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                benchmark.main(arguments)


if __name__ == "__main__":
    unittest.main()
