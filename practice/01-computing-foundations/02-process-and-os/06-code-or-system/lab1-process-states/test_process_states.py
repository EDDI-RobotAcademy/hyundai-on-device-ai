"""process_states 테스트. 실제 자식 프로세스를 짧게 띄운다."""

import os
import sys
import time
import unittest
from pathlib import Path

import process_states as states

LINUX = Path("/proc/self/stat").exists()
SAMPLE_STAT = ("4242 (my (odd) name) S 1 4242 4242 0 -1 4194560 100 0 0 0 "
               "250 30 0 0 20 0 3 0 12345 10000000 512 18446744073709551615")


def sample(user_seconds, system_seconds=0.0):
    return states.ProcessSample(user_seconds, system_seconds, 0, None, None, None, None, None, None)


class ParseStatTest(unittest.TestCase):
    def test_fields_after_last_parenthesis(self):
        parsed = states.parse_stat_line(SAMPLE_STAT)
        self.assertEqual((parsed.process_id, parsed.command_name, parsed.state, parsed.parent_process_id),
                         (4242, "my (odd) name", "S", 1))
        self.assertEqual((parsed.user_ticks, parsed.system_ticks, parsed.thread_count, parsed.resident_pages),
                         (250, 30, 3, 512))

    def test_rejects_malformed(self):
        for text in ("4242 S 1", "4242 (name) S 1 2 3"):
            with self.assertRaises(ValueError):
                states.parse_stat_line(text)

    @unittest.skipUnless(LINUX, "Linux /proc 필요")
    def test_own_stat(self):
        parsed = states.parse_stat_line(Path("/proc/self/stat").read_text())
        self.assertEqual(parsed.process_id, os.getpid())
        self.assertEqual(parsed.state, "R")  # 읽고 있는 자신은 실행 중


class CpuPercentFormulaTest(unittest.TestCase):
    def test_lifetime_is_average_since_start(self):
        self.assertAlmostEqual(states.lifetime_cpu_percent(2.0, 4.0), 50.0)
        with self.assertRaises(ValueError):
            states.lifetime_cpu_percent(1.0, 0.0)

    def test_interval_uses_difference_and_can_exceed_hundred(self):
        self.assertAlmostEqual(states.interval_cpu_percent(sample(1.0), sample(1.5, 0.5), 1.0), 100.0)
        self.assertAlmostEqual(states.interval_cpu_percent(sample(1.0), sample(5.0), 1.0), 400.0)
        self.assertEqual(states.interval_cpu_percent(sample(2.0), sample(2.0), 1.0), 0.0)
        with self.assertRaises(ValueError):
            states.interval_cpu_percent(sample(0), sample(1), 0.0)


class RealProcessTest(unittest.TestCase):
    def test_own_sample(self):
        own = states.read_process_sample(os.getpid())
        self.assertGreater(own.resident_bytes, 0)
        self.assertGreaterEqual(own.cpu_seconds, 0.0)

    def test_missing_process(self):
        child = states._spawn_python(["-c", "pass"])
        child.wait()
        with self.assertRaises(ProcessLookupError):
            states.read_process_sample(child.pid)

    def test_busy_then_idle(self):
        rows = states.observe_cpu_percent(1.0, 1.5, 1, interval_seconds=0.25)
        busy = [row for row in rows if row.elapsed_seconds <= 1.0]
        idle = [row for row in rows if row.elapsed_seconds >= 1.75]
        self.assertTrue(busy and idle)
        self.assertGreater(max(row.interval_percent for row in busy), 60)
        self.assertLess(idle[-1].interval_percent, 20)              # top 방식: 쉬면 바로 0 근처
        self.assertGreater(idle[-1].lifetime_percent, 25)           # ps 방식: 평균이라 천천히 내려간다
        self.assertGreater(idle[-1].lifetime_percent, idle[-1].interval_percent)

    @unittest.skipUnless((os.cpu_count() or 1) >= 2, "코어 2개 이상 필요")
    def test_threads_exceed_one_core(self):
        rows = states.observe_cpu_percent(1.5, 0.0, 2, interval_seconds=0.25)
        self.assertGreater(max(row.interval_percent for row in rows), 130)

    @unittest.skipUnless(LINUX and hasattr(os, "fork"), "Linux 필요")
    def test_states(self):
        before, after = states.observe_states()
        observed = {item.role: item.sample.state for item in before}
        self.assertEqual(observed["계산 (busy)"], "R")
        self.assertEqual(observed["대기 (sleep)"], "S")
        self.assertEqual(observed["정지 (SIGSTOP)"], "T")
        self.assertEqual(observed["종료, 회수 전"], "Z")
        self.assertTrue(all(item.sample.parent_process_id == os.getpid() for item in before))
        self.assertTrue(all(item.sample is None for item in after))


class InterpreterTest(unittest.TestCase):
    def test_child_interpreter_runs(self):
        self.assertTrue(Path(states.child_interpreter()).is_file())
        started = time.monotonic()
        child = states._spawn_python(["-c", "pass"])
        self.assertEqual(child.wait(timeout=30), 0)
        self.assertLess(time.monotonic() - started, 30)


class ArgumentTest(unittest.TestCase):
    def test_bounds(self):
        for arguments in (["cpu-percent", "--busy-seconds", "61"], ["cpu-percent", "--threads", "0"],
                          ["cpu-percent", "--threads", str((os.cpu_count() or 1) + 1)], ["states", "--hold", "-1"]):
            with self.assertRaises(SystemExit):
                with open(os.devnull, "w") as quiet:
                    stderr, sys.stderr = sys.stderr, quiet
                    try:
                        states.main(arguments)
                    finally:
                        sys.stderr = stderr


if __name__ == "__main__":
    unittest.main()
