"""loop_cost 테스트. 시간 비교는 차이가 큰 경우만 확인한다 (장비마다 절대값이 다르다)."""

import contextlib
import io
import unittest

import loop_cost as cost


class DataTest(unittest.TestCase):
    def test_readings_are_reproducible_and_in_range(self):
        first, second = cost.make_readings(1000), cost.make_readings(1000)
        self.assertEqual(first, second)
        self.assertTrue(all(20.0 <= value <= 40.0 for value in first))
        self.assertTrue(300 < cost.count_with_for(first) < 700)
        with self.assertRaises(ValueError):
            cost.make_readings(cost.MAX_ITEMS + 1)

    def test_first_hot_position(self):
        readings = cost.readings_with_first_hot_at(100, 37)
        self.assertEqual(len(readings), 100)
        self.assertTrue(all(value < 30 for value in readings[:37]))
        self.assertGreaterEqual(readings[37], 30)
        with self.assertRaises(ValueError):
            cost.readings_with_first_hot_at(10, 10)


class SameResultTest(unittest.TestCase):
    def test_all_methods_agree_including_boundary(self):
        readings = [29.9, 30, 30.0, 31, 12, 45.5]
        for label, method in cost.COUNTING_METHODS:
            self.assertEqual(method(readings, 30), 4, label)
            self.assertEqual(method([], 30), 0, label)

    def test_print_counts_and_writes_each_warning(self):
        destination = io.StringIO()
        self.assertEqual(cost.count_and_print([27, 31, 35, 29], destination), 2)
        self.assertEqual(destination.getvalue(), "고온 감지: 31\n고온 감지: 35\n")


class EarlyStopTest(unittest.TestCase):
    def test_break_checks_fewer_items(self):
        readings = cost.readings_with_first_hot_at(1000, 99)
        with_break = cost.find_first_with_break(readings)
        without_break = cost.find_first_without_break(readings)
        self.assertEqual((with_break.position, with_break.items_checked), (99, 100))
        self.assertEqual((without_break.position, without_break.items_checked), (99, 1000))

    def test_not_found(self):
        self.assertEqual(cost.find_first_with_break([1, 2, 3]), cost.SearchResult(None, 3))


class CostDirectionTest(unittest.TestCase):
    """장비가 달라도 뒤집히지 않을 만큼 큰 차이만 확인한다."""

    def test_ten_times_more_items_takes_clearly_longer(self):
        small, large = cost.run_scale([20_000, 200_000])
        self.assertGreater(large.best_seconds, small.best_seconds * 3)

    def test_printing_costs_more_than_counting(self):
        counting, to_memory, to_discard = cost.run_print_cost(20_000)
        self.assertEqual(counting.result, to_memory.result)
        self.assertGreater(to_memory.best_seconds, counting.best_seconds * 2)
        self.assertGreater(to_discard.best_seconds, counting.best_seconds * 2)

    def test_busy_wait_uses_cpu_and_sleeping_wait_does_not(self):
        busy = cost.wait_until(0.6, 0.0, "busy")
        sleeping = cost.wait_until(0.6, cost.POLL_SLEEP_SECONDS, "sleep")
        self.assertGreaterEqual(busy.wall_seconds, 0.6)
        self.assertGreater(busy.cpu_share, 0.5)
        self.assertLess(sleeping.cpu_share, 0.3)
        self.assertGreater(busy.checks, sleeping.checks * 100)


class CommandLineTest(unittest.TestCase):
    def test_commands(self):
        for arguments in (["scale", "--sizes", "1000"], ["same-result", "--items", "1000"],
                          ["print-cost", "--items", "100"], ["early-stop", "--items", "100"],
                          ["wait", "--seconds", "0.1"]):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(cost.main(arguments), 0, arguments)
            self.assertIn("Python", output.getvalue())

    def test_bounds(self):
        for arguments in (["scale", "--sizes", "0"], ["print-cost", "--items", str(cost.MAX_PRINT_ITEMS + 1)],
                          ["wait", "--seconds", "6"], ["early-stop", "--items", "5"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cost.main(arguments)


if __name__ == "__main__":
    unittest.main()
