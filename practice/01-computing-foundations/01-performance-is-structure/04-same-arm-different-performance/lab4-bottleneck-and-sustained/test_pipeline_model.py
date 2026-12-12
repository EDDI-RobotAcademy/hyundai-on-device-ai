"""pipeline_model 테스트. 단계 시간은 계산 검증용 값이며 장비 측정값이 아니다."""

import contextlib
import io
import unittest

import pipeline_model
from pipeline_model import PipelineStage

SIMPLE_STAGES = [PipelineStage("camera", 30.0), PipelineStage("inference", 50.0), PipelineStage("transmit", 20.0)]


def run_main(arguments):
    output_buffer, error_buffer = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(output_buffer), contextlib.redirect_stderr(error_buffer):
        exit_code = pipeline_model.main(arguments)
    return exit_code, output_buffer.getvalue(), error_buffer.getvalue()


class EstimateTest(unittest.TestCase):
    def test_latency_is_sum_and_pipelined_throughput_follows_bottleneck(self):
        estimate = pipeline_model.estimate_pipeline(SIMPLE_STAGES)
        self.assertAlmostEqual(estimate.frame_latency_ms, 100.0)
        self.assertAlmostEqual(estimate.sequential_throughput_fps, 10.0)
        self.assertAlmostEqual(estimate.pipelined_throughput_fps, 20.0)
        self.assertEqual(estimate.bottleneck_stage_name, "inference")

    def test_speeding_up_bottleneck_moves_the_bottleneck(self):
        improved = pipeline_model.speed_up_stage(SIMPLE_STAGES, "inference", 5.0)
        estimate = pipeline_model.estimate_pipeline(improved)
        self.assertAlmostEqual(estimate.frame_latency_ms, 60.0)
        self.assertEqual(estimate.bottleneck_stage_name, "camera")
        self.assertAlmostEqual(estimate.pipelined_throughput_fps, 1000.0 / 30.0)

    def test_speeding_up_non_bottleneck_does_not_change_pipelined_throughput(self):
        improved = pipeline_model.speed_up_stage(SIMPLE_STAGES, "transmit", 2.0)
        self.assertAlmostEqual(pipeline_model.estimate_pipeline(improved).pipelined_throughput_fps, 20.0)

    def test_original_stages_are_not_modified(self):
        pipeline_model.speed_up_stage(SIMPLE_STAGES, "inference", 2.0)
        self.assertEqual(SIMPLE_STAGES[1].duration_ms, 50.0)

    def test_lecture_example_two_times_faster_inference_is_not_two_times_faster_system(self):
        improved = pipeline_model.speed_up_stage(pipeline_model.LECTURE_STAGES, "inference", 2.0)
        before = pipeline_model.estimate_pipeline(pipeline_model.LECTURE_STAGES)
        after = pipeline_model.estimate_pipeline(improved)
        self.assertLess(before.frame_latency_ms / after.frame_latency_ms, 1.5)
        self.assertEqual(after.bottleneck_stage_name, "camera")


class AmdahlTest(unittest.TestCase):
    def test_known_values(self):
        self.assertAlmostEqual(pipeline_model.amdahl_speedup(0.0, 4), 4.0)
        self.assertAlmostEqual(pipeline_model.amdahl_speedup(0.2, 4), 2.5)
        self.assertAlmostEqual(pipeline_model.amdahl_speedup(1.0, 8), 1.0)

    def test_more_workers_never_exceed_inverse_serial_fraction(self):
        self.assertLess(pipeline_model.amdahl_speedup(0.2, 1000000), 5.0)


class ValidationTest(unittest.TestCase):
    def test_invalid_stage_values(self):
        for duration in (0.0, -1.0, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                PipelineStage("camera", duration)
        with self.assertRaises(ValueError):
            PipelineStage("", 1.0)

    def test_invalid_pipeline_and_speed_up(self):
        with self.assertRaises(ValueError):
            pipeline_model.estimate_pipeline([])
        with self.assertRaises(ValueError):
            pipeline_model.estimate_pipeline([PipelineStage("a", 1.0), PipelineStage("a", 2.0)])
        with self.assertRaises(ValueError):
            pipeline_model.speed_up_stage(SIMPLE_STAGES, "missing", 2.0)
        with self.assertRaises(ValueError):
            pipeline_model.speed_up_stage(SIMPLE_STAGES, "camera", 0.5)

    def test_invalid_amdahl_inputs(self):
        with self.assertRaises(ValueError):
            pipeline_model.amdahl_speedup(1.5, 2)
        with self.assertRaises(ValueError):
            pipeline_model.amdahl_speedup(0.5, 0)


class CommandLineTest(unittest.TestCase):
    def test_lecture_command_marks_values_as_hypothetical(self):
        exit_code, output, _ = run_main(["lecture"])
        self.assertEqual(exit_code, 0)
        self.assertIn("가상 값", output)
        self.assertIn("병목: inference", output)
        self.assertIn("병목: camera", output)

    def test_custom_command_with_speed_up(self):
        exit_code, output, _ = run_main(["custom", "--stage", "camera=30", "--stage", "inference=50",
                                         "--speed-up", "inference=2"])
        self.assertEqual(exit_code, 0)
        self.assertIn("한 프레임 지연          : 55.0 ms", output)

    def test_custom_command_rejects_unknown_stage_speed_up(self):
        exit_code, _, error = run_main(["custom", "--stage", "camera=30", "--speed-up", "gpu=2"])
        self.assertEqual(exit_code, 2)
        self.assertIn("없는 단계", error)

    def test_bad_stage_text_is_rejected_by_parser(self):
        with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(io.StringIO()):
            pipeline_model.main(["custom", "--stage", "camera"])
        self.assertEqual(raised.exception.code, 2)

    def test_amdahl_command_rejects_out_of_range_fraction(self):
        exit_code, _, _ = run_main(["amdahl", "--serial-fraction", "2"])
        self.assertEqual(exit_code, 2)

    def test_amdahl_command_prints_nothing_when_any_worker_count_is_invalid(self):
        exit_code, output, _ = run_main(["amdahl", "--serial-fraction", "0.2", "--workers", "2", "0"])
        self.assertEqual(exit_code, 2)
        self.assertEqual(output, "")


if __name__ == "__main__":
    unittest.main()
