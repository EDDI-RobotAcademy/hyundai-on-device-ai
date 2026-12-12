"""wall_and_cpu_time 테스트. 분류 테스트는 모의 시계 값을 쓴다 (장비 측정값 아님)."""

import contextlib
import io
import unittest

import wall_and_cpu_time as timing
from wall_and_cpu_time import TimeMeasurement, TimeProfile


class SequenceClock:
    def __init__(self, readings):
        self.readings = list(readings)

    def __call__(self):
        return self.readings.pop(0)


class ClassificationTest(unittest.TestCase):
    def test_boundaries(self):
        cases = [(1000, 1000, TimeProfile.CPU_BOUND), (1000, 900, TimeProfile.CPU_BOUND),
                 (1000, 1100, TimeProfile.CPU_BOUND), (1000, 1101, TimeProfile.PARALLEL),
                 (1000, 3900, TimeProfile.PARALLEL), (1000, 899, TimeProfile.MIXED),
                 (1000, 501, TimeProfile.MIXED), (1000, 500, TimeProfile.WAITING), (1000, 0, TimeProfile.WAITING)]
        for wall_time_ns, cpu_time_ns, expected in cases:
            self.assertIs(timing.classify_time_profile(TimeMeasurement(wall_time_ns, cpu_time_ns)), expected,
                          (wall_time_ns, cpu_time_ns))

    def test_invalid_measurement(self):
        with self.assertRaises(ValueError):
            TimeMeasurement(0, 0)
        with self.assertRaises(ValueError):
            TimeMeasurement(10, -1)


class MeasureTest(unittest.TestCase):
    def test_uses_both_clocks(self):
        measured = timing.measure_wall_and_cpu(lambda: None, SequenceClock([100, 400]), SequenceClock([10, 40]))
        self.assertEqual((measured.wall_time_ns, measured.cpu_time_ns), (300, 30))

    def test_backward_clock_is_error(self):
        with self.assertRaises(RuntimeError):
            timing.measure_wall_and_cpu(lambda: None, SequenceClock([100, 50]), SequenceClock([0, 1]))

    def test_real_sleep_is_waiting(self):
        import time
        measured = timing.measure_wall_and_cpu(lambda: time.sleep(0.05), time.perf_counter_ns, time.process_time_ns)
        self.assertGreaterEqual(measured.wall_time_ns, 40_000_000)
        self.assertIs(timing.classify_time_profile(measured), TimeProfile.WAITING)

    def test_real_compute_is_cpu_bound(self):
        import time
        measured = timing.measure_wall_and_cpu(lambda: timing.sum_squares(4_000_000), time.perf_counter_ns,
                                               time.process_time_ns)
        # CPU Time 해상도(Windows는 약 15.6 ms)를 고려해 충분히 긴 계산으로 확인한다
        self.assertGreater(measured.cpu_to_wall_ratio, 0.5)


class WorkloadTest(unittest.TestCase):
    def test_sum_squares(self):
        self.assertEqual(timing.sum_squares(4), 0 + 1 + 4 + 9)

    def test_file_sync_runs(self):
        timing.write_and_sync_blocks()

    def test_cli(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(timing.main(["run", "sleep_wait", "--repetitions", "1"]), 0)
        self.assertIn("기다림 위주", output.getvalue())
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            timing.main(["run", "compute", "--repetitions", "0"])


if __name__ == "__main__":
    unittest.main()
