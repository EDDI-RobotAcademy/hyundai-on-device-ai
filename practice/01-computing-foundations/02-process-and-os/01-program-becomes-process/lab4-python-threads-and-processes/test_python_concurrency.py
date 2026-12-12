"""python_concurrency 테스트. 시간에 대한 판정은 하지 않고(장비마다 다르다) 결과·구조·입력 검증만 확인한다."""

import contextlib
import io
import os
import unittest

import python_concurrency as concurrency


class IdentityTest(unittest.TestCase):
    def test_same_pid_distinct_tids(self):
        identities = concurrency.collect_thread_identities(4)
        self.assertEqual(len(identities), 5)
        self.assertEqual({identity.process_id for identity in identities}, {os.getpid()})
        self.assertEqual(len({identity.native_thread_id for identity in identities}), 5)
        self.assertEqual(identities[0].name, "main")

    def test_invalid_worker_count(self):
        for worker_count in (0, concurrency.MAX_WORKERS + 1):
            with self.assertRaises(ValueError):
                concurrency.collect_thread_identities(worker_count)


class SplitTest(unittest.TestCase):
    def test_split_covers_range_without_overlap(self):
        for total, parts in ((10, 3), (8, 4), (3, 5), (0, 2)):
            ranges = concurrency.split_range(total, parts)
            self.assertEqual(len(ranges), parts)
            self.assertEqual(ranges[0][0], 0)
            self.assertEqual(ranges[-1][1], total)
            for (_, previous_stop), (next_start, _) in zip(ranges, ranges[1:]):
                self.assertEqual(previous_stop, next_start)
        self.assertEqual(concurrency.split_range(10, 3), [(0, 4), (4, 7), (7, 10)])

    def test_split_invalid(self):
        with self.assertRaises(ValueError):
            concurrency.split_range(10, 0)

    def test_partial_sums_equal_whole(self):
        whole = concurrency.sum_squares_range(0, 1000)
        self.assertEqual(sum(concurrency.sum_squares_range(start, stop)
                             for start, stop in concurrency.split_range(1000, 7)), whole)


class ExecutorTest(unittest.TestCase):
    def test_thread_and_process_give_same_result(self):
        original_total = concurrency.CPU_TOTAL_ITERATIONS
        concurrency.CPU_TOTAL_ITERATIONS = 20_000
        try:
            thread_result = concurrency.measure_executor("thread", "cpu", 2)
            process_result = concurrency.measure_executor("process", "cpu", 2)
        finally:
            concurrency.CPU_TOTAL_ITERATIONS = original_total
        self.assertEqual(thread_result.work_result, process_result.work_result)
        self.assertEqual(thread_result.work_result, concurrency.sum_squares_range(0, 20_000))

    def test_wait_work_overlaps_in_threads(self):
        result = concurrency.measure_executor("thread", "wait", concurrency.WAIT_TASK_COUNT)
        serial_ms = concurrency.WAIT_TASK_COUNT * concurrency.WAIT_SECONDS_PER_TASK * 1000
        self.assertLess(result.elapsed_ms, serial_ms / 2)  # 8개가 겹쳐 진행되면 약 0.1초

    def test_format_comparison(self):
        results = [concurrency.ConcurrencyResult("thread", 1, 100.0, 28), concurrency.ConcurrencyResult("thread", 2, 50.0, 28)]
        text = concurrency.format_comparison(results, "wait")
        self.assertIn("2.00배", text)
        self.assertIn("결과 일치: 예", text)


class CommandLineTest(unittest.TestCase):
    def test_worker_count_parsing(self):
        self.assertEqual(concurrency.parse_worker_counts("4,1,2,2"), [1, 2, 4])
        for text in ("2,4", "0,1", "1,x", "1,17"):
            with self.assertRaises(Exception):
                concurrency.parse_worker_counts(text)

    def test_identity_cli(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(concurrency.main(["identity", "--workers", "2"]), 0)
        self.assertIn("PID 종류 1개, TID 종류 3개", output.getvalue())

    def test_gil_status_mentions_version(self):
        self.assertIn("GIL", concurrency.describe_gil_status())


if __name__ == "__main__":
    unittest.main()
