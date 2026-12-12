"""pipeline_latency 테스트."""

import contextlib
import io
import unittest

import pipeline_latency as pipeline


class PercentileTest(unittest.TestCase):
    def test_nearest_rank(self):
        values = list(range(1, 101))
        self.assertEqual(pipeline.percentile(values, 50), 50)
        self.assertEqual(pipeline.percentile(values, 95), 95)
        self.assertEqual(pipeline.percentile(values, 100), 100)
        self.assertEqual(pipeline.percentile([30] * 19 + [250], 95), 30)    # 20개 중 1개 느림: p95에 안 보인다
        self.assertEqual(pipeline.percentile([30] * 18 + [250] * 2, 95), 250)
        for bad in ((([], 50)), ([1], 0), ([1], 101)):
            with self.assertRaises(ValueError):
                pipeline.percentile(*bad)


class DurationsTest(unittest.TestCase):
    def test_spikes(self):
        durations = pipeline.build_durations([1, 2, 3], 6, spike_every=3, spike_stage_index=1, spike_ms=50)
        self.assertEqual([frame[1] for frame in durations], [2, 2, 50, 2, 2, 50])
        self.assertEqual(pipeline.merge_stages(durations)[2], (54,))
        with self.assertRaises(ValueError):
            pipeline.build_durations([1, -1], 3)


class SimulationTest(unittest.TestCase):
    def test_lecture_sequential(self):
        durations = pipeline.merge_stages(pipeline.build_durations([16, 14, 52, 8, 10], 200))
        summary = pipeline.summarize(pipeline.simulate_pipeline(1000 / 30, durations, 1))
        self.assertAlmostEqual(summary.latency_p95_ms, 100.0)
        self.assertAlmostEqual(summary.throughput_fps, 10.0, delta=0.2)

    def test_pipelined_throughput_is_bottleneck_and_latency_grows_with_buffer(self):
        durations = pipeline.build_durations([16, 14, 52, 8, 10], 400)
        small = pipeline.summarize(pipeline.simulate_pipeline(1000 / 30, durations, 2))
        large = pipeline.summarize(pipeline.simulate_pipeline(1000 / 30, durations, 16))
        self.assertAlmostEqual(large.throughput_fps, 1000 / 52, delta=0.5)
        self.assertGreater(large.throughput_fps, 10.0)                  # 순차보다 처리량은 높다
        self.assertGreaterEqual(small.latency_p50_ms, 100.0)            # 지연은 단계 합보다 짧아질 수 없다
        self.assertGreater(large.latency_p50_ms, 3 * small.latency_p50_ms)
        self.assertLess(large.dropped, small.dropped)

    def test_no_queue_when_camera_slower_than_bottleneck(self):
        durations = pipeline.build_durations([16, 14, 52, 8, 10], 50)
        summary = pipeline.summarize(pipeline.simulate_pipeline(60.0, durations, 4))
        self.assertEqual(summary.dropped, 0)
        self.assertAlmostEqual(summary.latency_max_ms, 100.0)

    def test_exact_stage_order(self):
        # 단계 (10, 30): 프레임 0은 0→10→40, 프레임 1(도착 10)은 10→20, 두 번째 단계는 40까지 바쁘다 → 70
        records = pipeline.simulate_pipeline(10.0, [(10, 30), (10, 30)], 4)
        self.assertEqual([record.finish_ms for record in records], [40.0, 70.0])

    def test_spike_shows_in_tail_not_median(self):
        durations = pipeline.merge_stages(pipeline.build_durations([16, 14, 52, 8, 10], 300, spike_every=20,
                                                                   spike_ms=250))
        summary = pipeline.summarize(pipeline.simulate_pipeline(1000 / 30, durations, 1))
        self.assertAlmostEqual(summary.latency_p50_ms, 100.0)
        self.assertAlmostEqual(summary.latency_max_ms, 298.0)
        self.assertGreater(summary.latency_mean_ms, summary.latency_p50_ms)

    def test_rejects_bad_configuration(self):
        with self.assertRaises(ValueError):
            pipeline.simulate_pipeline(0, [(1,)], 1)
        with self.assertRaises(ValueError):
            pipeline.simulate_pipeline(10, [(1,)], 0)
        with self.assertRaises(ValueError):
            pipeline.summarize([pipeline.FrameRecord(0, None)])


class MeasureTest(unittest.TestCase):
    def test_real_threads_agree_with_simulation(self):
        # 도착 간격 25 ms, 가장 긴 단계 40 ms: 경계가 딱 맞아떨어지지 않는 구성
        durations = pipeline.build_durations([5, 40, 10], 40)
        simulated = pipeline.summarize(pipeline.simulate_pipeline(25.0, durations, 3))
        measured = pipeline.summarize(pipeline.measure_pipeline(25.0, durations, 3))
        self.assertAlmostEqual(measured.throughput_fps, simulated.throughput_fps, delta=simulated.throughput_fps * 0.15)
        self.assertAlmostEqual(measured.latency_p50_ms, simulated.latency_p50_ms, delta=20)
        self.assertGreaterEqual(measured.latency_p50_ms, 55 - 2)


class CommandLineTest(unittest.TestCase):
    def test_lecture(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(pipeline.main(["lecture"]), 0)
        self.assertIn("100 → 74 ms", output.getvalue())
        self.assertIn("26% 감소", output.getvalue())
        self.assertIn("19.2 FPS", output.getvalue())

    def test_bounds(self):
        for arguments in (["measure", "--frames", "301"], ["simulate", "--camera-fps", "0"],
                          ["simulate", "--max-in-flight", "0"], ["simulate", "--inference-ms", "1001"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                pipeline.main(arguments)


if __name__ == "__main__":
    unittest.main()
