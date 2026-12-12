"""polling_vs_event 테스트. 사건 간격은 시드로 고정한 합성 값이다. 시간 판정은 넉넉한 경계만 쓴다."""

import contextlib
import io
import unittest

import polling_vs_event as detection


class IntervalTest(unittest.TestCase):
    def test_same_seed_same_intervals(self):
        first = detection.generate_intervals_seconds(50, 10.0, seed=7)
        self.assertEqual(first, detection.generate_intervals_seconds(50, 10.0, seed=7))
        self.assertNotEqual(first, detection.generate_intervals_seconds(50, 10.0, seed=8))
        self.assertTrue(all(interval >= 0 for interval in first))

    def test_mean_is_close(self):
        intervals = detection.generate_intervals_seconds(5000, 10.0, seed=1)
        self.assertAlmostEqual(sum(intervals) / len(intervals), 0.010, delta=0.001)

    def test_invalid(self):
        for arguments in ((0, 10.0), (detection.MAX_EVENTS + 1, 10.0), (10, 0.1), (10, 2000.0)):
            with self.assertRaises(ValueError):
                detection.generate_intervals_seconds(*arguments, seed=1)


class PercentileTest(unittest.TestCase):
    def test_nearest_rank(self):
        values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
        self.assertEqual(detection.percentile_nearest_rank(values, 50), 50)
        self.assertEqual(detection.percentile_nearest_rank(values, 95), 100)
        with self.assertRaises(ValueError):
            detection.percentile_nearest_rank([], 50)


class DetectionTest(unittest.TestCase):
    INTERVALS = detection.generate_intervals_seconds(40, 5.0, seed=3)

    def test_every_event_is_detected_once(self):
        for mode, interval in ((detection.DetectionMode.POLL, 0.0), (detection.DetectionMode.POLL, 2.0),
                               (detection.DetectionMode.EVENT, None)):
            result = detection.run_detection(mode, self.INTERVALS, interval)
            self.assertEqual(len(result.latencies_ns), 40, result.label)
            self.assertTrue(all(latency >= 0 for latency in result.latencies_ns))

    def test_slow_polling_has_larger_latency_than_event(self):
        polled = detection.run_detection(detection.DetectionMode.POLL, self.INTERVALS, 20.0)
        waited = detection.run_detection(detection.DetectionMode.EVENT, self.INTERVALS)
        polled_median_ns = sorted(polled.latencies_ns)[len(polled.latencies_ns) // 2]
        self.assertGreater(polled_median_ns, sorted(waited.latencies_ns)[len(waited.latencies_ns) // 2])
        self.assertGreater(polled_median_ns, 2_000_000)  # 20 ms 간격이면 기대값은 약 10 ms
        self.assertLess(polled.check_count, 200)  # 약 0.2초 동안 20 ms마다 → 수십 번

    def test_busy_polling_burns_cpu_event_does_not(self):
        intervals = detection.generate_intervals_seconds(30, 10.0, seed=5)
        busy = detection.run_detection(detection.DetectionMode.POLL, intervals, 0.0)
        waited = detection.run_detection(detection.DetectionMode.EVENT, intervals)
        self.assertGreater(busy.consumer_cpu_share, 0.5)
        self.assertLess(waited.consumer_cpu_share, 0.5)
        self.assertGreater(busy.check_count, waited.check_count)

    def test_event_wakes_about_once_per_event(self):
        waited = detection.run_detection(detection.DetectionMode.EVENT, self.INTERVALS)
        self.assertLessEqual(waited.check_count, 41)  # 사건 수 + 끝 알림

    def test_invalid_poll_interval(self):
        for interval in (None, -1.0, detection.MAX_POLL_INTERVAL_MS + 1):
            with self.assertRaises(ValueError):
                detection.run_detection(detection.DetectionMode.POLL, self.INTERVALS, interval)


class LoadTest(unittest.TestCase):
    def test_background_load_starts_and_stops(self):
        with detection.BackgroundLoad(2) as load:
            self.assertTrue(all(process.is_alive() for process in load.processes))
        self.assertTrue(all(not process.is_alive() for process in load.processes))

    def test_invalid_load(self):
        with self.assertRaises(ValueError):
            detection.BackgroundLoad(detection.MAX_LOAD_PROCESSES + 1)


class CommandLineTest(unittest.TestCase):
    def test_small_run(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(detection.main(["--events", "20", "--mean-interval-ms", "2", "--poll-intervals", "1"]), 0)
        self.assertIn("event", output.getvalue())

    def test_invalid_arguments(self):
        for arguments in (["--poll-intervals", "-1"], ["--poll-intervals", "x"], ["--load", "65"],
                          ["--mean-interval-ms", "0.1"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                detection.main(arguments)


if __name__ == "__main__":
    unittest.main()
