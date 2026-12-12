"""system_load 테스트. 형식 예시는 proc(5) 기준의 합성 텍스트다."""

import contextlib
import io
import os
import time
import unittest
from pathlib import Path

import system_load as load

LINUX = Path("/proc/stat").exists()
STAT_TEXT = """cpu  100 20 30 800 40 5 5 0 0 0
cpu0 50 10 15 400 20 2 3 0 0 0
intr 12345
procs_running 3
procs_blocked 1
"""


def counters(user, system, idle, iowait, swap_in=0, swap_out=0, running=None):
    return load.KernelCounters(load.CpuTimes(user, system, idle, iowait, 0), running, None, swap_in, swap_out, None)


class ParseTest(unittest.TestCase):
    def test_loadavg(self):
        parsed = load.parse_loadavg("3.60 2.40 1.30 5/812 4242\n")
        self.assertEqual((parsed.one_minute, parsed.five_minutes, parsed.fifteen_minutes), (3.6, 2.4, 1.3))
        self.assertEqual((parsed.runnable_entities, parsed.total_entities), (5, 812))
        with self.assertRaises(ValueError):
            load.parse_loadavg("3.60 2.40")

    def test_stat_groups_like_vmstat(self):
        cpu, running, blocked = load.parse_stat(STAT_TEXT)
        self.assertEqual((cpu.user, cpu.system, cpu.idle, cpu.iowait), (120, 40, 800, 40))  # us=user+nice, sy=+irq+softirq
        self.assertEqual((running, blocked), (3, 1))
        self.assertEqual(cpu.total, 1000)
        with self.assertRaises(ValueError):
            load.parse_stat("intr 1\n")

    def test_old_kernel_short_cpu_line(self):
        cpu = load.parse_cpu_line("cpu 1 2 3 4")
        self.assertEqual((cpu.user, cpu.system, cpu.idle, cpu.iowait), (3, 3, 4, 0))

    def test_swap_pages(self):
        self.assertEqual(load.parse_swap_pages("nr_free_pages 10\npswpin 7\npswpout 9\n"), (7, 9))
        self.assertEqual(load.parse_swap_pages("nr_free_pages 10\n"), (None, None))


class IntervalTest(unittest.TestCase):
    def test_shares_use_differences(self):
        row = load.interval_row(counters(1000, 500, 8000, 500, 10, 0), counters(1050, 510, 8020, 520, 30, 0), 2.0)
        self.assertEqual((row.user_percent, row.system_percent, row.idle_percent, row.iowait_percent),
                         (50.0, 10.0, 20.0, 20.0))
        self.assertEqual((row.swap_in_pages_per_second, row.swap_out_pages_per_second), (10.0, 0.0))

    def test_unreported_fields_stay_unreported(self):
        windows_like = load.KernelCounters(load.CpuTimes(0, 0, 0, None, None), None, None, None, None, None)
        later = load.KernelCounters(load.CpuTimes(10, 10, 80, None, None), None, None, None, None, None)
        row = load.interval_row(windows_like, later, 1.0)
        self.assertIsNone(row.iowait_percent)
        self.assertIsNone(row.swap_in_pages_per_second)
        self.assertIn(" -", load.format_row(row))

    def test_rejects_empty_interval(self):
        with self.assertRaises(ValueError):
            load.interval_row(counters(1, 1, 1, 1), counters(1, 1, 1, 1), 1.0)
        with self.assertRaises(ValueError):
            load.interval_row(counters(1, 1, 1, 1), counters(2, 1, 1, 1), 0.0)


class DescribeLoadTest(unittest.TestCase):
    def test_per_core(self):
        text = load.describe_load(load.LoadAverage(3.6, 2.4, 1.3, 2, 100), 4)
        self.assertIn("0.90", text)
        self.assertIn("사용률(%)이 아니다", text)
        self.assertIn("제공하지 않는다", load.describe_load(None, 4))


class RealCountersTest(unittest.TestCase):
    def test_busy_workers_raise_user_share(self):
        logical_cpus = os.cpu_count() or 1
        busy = max(1, logical_cpus // 2)
        with contextlib.redirect_stdout(io.StringIO()):
            rows = load.watch(load.BackgroundPlan(busy=busy), 0.7, 2, 5)
        expected_percent = 100.0 * busy / logical_cpus
        self.assertGreater(rows[-1].user_percent, expected_percent * 0.5)
        if LINUX:
            self.assertGreaterEqual(rows[-1].running, 1)
            self.assertIsNotNone(rows[-1].load_one_minute)

    def test_workers_end_by_themselves(self):
        started = time.monotonic()
        children = load.start_background(load.BackgroundPlan(busy=1, sleepers=1, writers=1), 1.0)
        for child in children:
            self.assertEqual(child.wait(timeout=30), 0)
        self.assertLess(time.monotonic() - started, 30)

    def test_stop_background_reaps(self):
        children = load.start_background(load.BackgroundPlan(sleepers=2), 60)
        load.stop_background(children)
        self.assertTrue(all(child.poll() is not None for child in children))


class ArgumentTest(unittest.TestCase):
    def test_bounds(self):
        for arguments in (["watch", "--writers", "5"], ["watch", "--busy", str(2 * (os.cpu_count() or 1) + 1)],
                          ["watch", "--interval", "0.1"], ["worker", "cpu", "--seconds", "121"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                load.main(arguments)


if __name__ == "__main__":
    unittest.main()
