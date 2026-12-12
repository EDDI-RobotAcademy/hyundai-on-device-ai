"""alarm_pipeline, stack_sampler 테스트. 프레임은 합성 데이터이며 시간 값은 모의 시계 또는 계산 검증용이다."""

import contextlib
import io
import sys
import tempfile
import threading
import time
import unittest
from collections import Counter
from pathlib import Path

import alarm_pipeline as pipeline
import stack_sampler
from alarm_pipeline import PreprocessVariant
from measurement import MeasurementScope, read_record


class StepClock:
    def __init__(self, step_ns):
        self.now_ns = 0
        self.step_ns = step_ns

    def __call__(self):
        self.now_ns += self.step_ns
        return self.now_ns


class PreprocessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = pipeline.make_reference_frames()
        cls.weights = pipeline.make_weights()

    def test_variants_produce_identical_features(self):
        for frame in self.frames:
            self.assertEqual(pipeline.preprocess_baseline(bytearray(frame)),
                             pipeline.preprocess_single_pass(bytearray(frame)))

    def test_feature_shape_and_range(self):
        features = pipeline.preprocess_single_pass(bytearray(self.frames[0]))
        self.assertEqual(len(features), pipeline.MODEL_INPUT_SIDE ** 2)
        self.assertTrue(all(0.0 <= feature <= 1.0 for feature in features))

    def test_wrong_frame_size_rejected(self):
        for preprocess in pipeline.PREPROCESS_FUNCTIONS.values():
            with self.assertRaises(ValueError):
                preprocess(bytearray(30))

    def test_digest_same_for_both_variants(self):
        digests = {pipeline.results_digest(pipeline.run_frames(self.frames, self.weights, variant, 4, StepClock(1)).decisions)
                   for variant in PreprocessVariant}
        self.assertEqual(len(digests), 1)

    def test_alarm_decision(self):
        hazard = min(pipeline.HAZARD_CLASS_INDICES)
        scores = [0.0] * pipeline.CLASS_COUNT
        scores[hazard] = 1.0
        self.assertTrue(pipeline.decide_alarm(scores, 3).alarm_raised)
        scores[hazard] = -1.0
        scores[0] = 2.0
        decision = pipeline.decide_alarm(scores, 4)
        self.assertEqual((decision.class_index, decision.alarm_raised), (0, False))


class TimingTest(unittest.TestCase):
    def test_stage_samples_follow_clock(self):
        frames, weights = pipeline.make_reference_frames()[:1], pipeline.make_weights()
        timing = pipeline.run_frames(frames, weights, PreprocessVariant.SINGLE_PASS, 3, StepClock(1_000_000))
        for stage_name in pipeline.STAGE_NAMES:
            self.assertEqual(timing.stage_samples_ms[stage_name], [1.0, 1.0, 1.0])
        self.assertEqual(timing.frame_samples_ms, [4.0, 4.0, 4.0])
        self.assertIn("프레임 3개 처리", pipeline.format_stage_table(timing))

    def test_profile_reports_functions_and_overhead(self):
        report, plain_ms, profiled_ms = pipeline.profile_frames(pipeline.make_reference_frames(), pipeline.make_weights(),
                                                                PreprocessVariant.BASELINE, 2)
        self.assertIn("preprocess_baseline", report)
        self.assertIn("cumtime", report)
        self.assertGreater(plain_ms, 0.0)
        self.assertGreater(profiled_ms, 0.0)


class RecordTest(unittest.TestCase):
    def test_run_writes_comparable_records(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            records = []
            for variant in PreprocessVariant:
                output = Path(folder) / f"{variant.value}.json"
                self.assertEqual(pipeline.main(["run", "--variant", variant.value, "--frames", "5", "--warm-up", "0",
                                                "--device-label", "test-pc", "--output", str(output)]), 0)
                records.append(read_record(output))
        baseline, single_pass = records
        self.assertEqual(baseline.workload.version, "baseline")
        self.assertEqual(single_pass.workload.version, "single-pass")
        self.assertEqual(baseline.workload.results_digest, single_pass.workload.results_digest)
        self.assertIs(baseline.workload.measurement_scope, MeasurementScope.CODE_SECTION)
        self.assertEqual(len(baseline.samples_ms), 5)

    def test_output_requires_label(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(pipeline.main(["run", "--output", "x.json"]), 2)

    def test_argument_ranges(self):
        for arguments in (["run", "--frames", "4"], ["sample", "--interval-ms", "0"], ["run", "--variant", "magic"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                pipeline.main(arguments)


class StackSamplerTest(unittest.TestCase):
    def test_fold_stack_is_outermost_first(self):
        def inner():
            return stack_sampler.fold_stack(sys._getframe())

        def outer():
            return inner()

        stack = outer()
        self.assertEqual(stack[-2:], ("test_alarm_pipeline.outer", "test_alarm_pipeline.inner"))
        self.assertEqual(len(stack_sampler.fold_stack(sys._getframe(), max_depth=2)), 2)

    def test_flame_text_widths_and_trimming(self):
        counts = Counter({("runner.main", "app.run_frames", "app.preprocess"): 3,
                          ("runner.main", "app.run_frames", "app.inference"): 1})
        text = stack_sampler.format_flame_text(counts, minimum_percent=0.0, start_at_function="run_frames")
        lines = text.splitlines()
        self.assertTrue(lines[1].startswith("app.run_frames"))
        self.assertIn("100.0%", lines[1])
        self.assertIn("75.0%", lines[2])
        self.assertIn("25.0%", lines[3])
        self.assertNotIn("runner.main", text)

    def test_small_nodes_are_hidden(self):
        counts = Counter({("a.big",): 99, ("a.tiny",): 1})
        self.assertNotIn("a.tiny", stack_sampler.format_flame_text(counts, minimum_percent=2.0))

    def test_empty_samples(self):
        self.assertIn("표본 없음", stack_sampler.format_flame_text(Counter()))

    def test_sampler_sees_sleeping_thread(self):
        def wait_here():
            time.sleep(0.3)

        with stack_sampler.StackSampler(threading.get_ident(), 0.005) as sampler:
            wait_here()
        stacks = sampler.stack_counts
        self.assertGreater(sum(stacks.values()), 0)
        self.assertTrue(any(stack[-1].endswith("wait_here") for stack in stacks))

    def test_invalid_use(self):
        with self.assertRaises(ValueError):
            stack_sampler.StackSampler(threading.get_ident(), 0.0)
        sampler = stack_sampler.StackSampler(threading.get_ident())
        with self.assertRaises(RuntimeError):
            sampler.stop()
        with self.assertRaises(RuntimeError):
            _ = sampler.stack_counts


if __name__ == "__main__":
    unittest.main()
