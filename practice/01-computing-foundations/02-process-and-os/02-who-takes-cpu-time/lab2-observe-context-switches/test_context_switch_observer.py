"""context_switch_observer 테스트. /proc 내용은 합성 텍스트다. 시간이 걸리는 실제 실행은 짧게 한다."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

import context_switch_observer as observer
import cpu_placement

SYNTHETIC_STATUS = "Name:\tpython3\nvoluntary_ctxt_switches:\t21\nnonvoluntary_ctxt_switches:\t8\n"


class ParseTest(unittest.TestCase):
    def test_parse_counts(self):
        self.assertEqual(observer.parse_context_switches(SYNTHETIC_STATUS), observer.ContextSwitchCounts(21, 8))

    def test_missing_or_bad_fields(self):
        self.assertIsNone(observer.parse_context_switches("Name:\tx\n"))
        self.assertIsNone(observer.parse_context_switches("voluntary_ctxt_switches:\tx\nnonvoluntary_ctxt_switches:\t1\n"))

    def test_read_missing_file_is_none(self):
        self.assertIsNone(observer.read_context_switches(Path("/definitely/not/here/status")))

    def test_read_oversized_file_is_none(self):
        with tempfile.TemporaryDirectory() as folder:
            status_path = Path(folder) / "status"
            status_path.write_text(SYNTHETIC_STATUS + "x" * observer.MAX_STATUS_BYTES)
            self.assertIsNone(observer.read_context_switches(status_path))

    def test_difference(self):
        later = observer.ContextSwitchCounts(30, 10)
        self.assertEqual(later.minus(observer.ContextSwitchCounts(21, 8)), observer.ContextSwitchCounts(9, 2))


class WorkloadTest(unittest.TestCase):
    def test_compute_uses_cpu_and_sleep_does_not(self):
        compute = observer.run_workload(observer.WorkloadKind.COMPUTE, 0.5)
        sleep_loop = observer.run_workload(observer.WorkloadKind.SLEEP_LOOP, 0.5)
        self.assertGreater(compute.cpu_share, 0.5)
        self.assertLess(sleep_loop.cpu_share, 0.5)
        self.assertGreater(sleep_loop.iterations, 0)

    @unittest.skipUnless(observer.THREAD_STATUS_PATH.exists(), "Linux /proc 필요")
    def test_sleep_loop_switches_voluntarily(self):
        sleep_loop = observer.run_workload(observer.WorkloadKind.SLEEP_LOOP, 0.5)
        self.assertIsNotNone(sleep_loop.switches)
        self.assertGreaterEqual(sleep_loop.switches.voluntary, sleep_loop.iterations // 2)

    def test_spin_compute_with_fake_clock(self):
        readings = iter([0.0, 0.0, 0.0, 1.0])
        self.assertEqual(observer.spin_compute(0.5, read_clock=lambda: next(readings)), 3)


class ShareTest(unittest.TestCase):
    def test_two_processes_report_back(self):
        observations = observer.run_compute_processes(2, 0.5, single_core=False)
        self.assertEqual([observation.label for observation in observations], ["worker-1", "worker-2"])
        self.assertTrue(all(observation.iterations > 0 for observation in observations))

    @unittest.skipIf(cpu_placement.choose_single_cpu() is None, "CPU 고정 미지원")
    def test_single_core_splits_the_core(self):
        observations = observer.run_compute_processes(2, 1.0, single_core=True)
        total_share = sum(observation.cpu_share for observation in observations)
        self.assertLess(total_share, 1.3)  # 코어 하나를 나눠 쓰므로 합이 약 1
        self.assertEqual({observation.cpu_index for observation in observations}, {cpu_placement.choose_single_cpu()})

    def test_invalid_process_count(self):
        with self.assertRaises(ValueError):
            observer.run_compute_processes(0, 1.0, single_core=False)


class PlacementTest(unittest.TestCase):
    def test_invalid_cpu_index(self):
        for cpu_index in (-1, cpu_placement.MAX_CPU_INDEX + 1):
            with self.assertRaises(ValueError):
                cpu_placement.pin_current_process(cpu_index)

    def test_choose_single_cpu_in_range(self):
        cpu_index = cpu_placement.choose_single_cpu()
        if cpu_index is not None:
            self.assertTrue(0 <= cpu_index < (os.cpu_count() or 1024))


class CommandLineTest(unittest.TestCase):
    def test_invalid_arguments(self):
        for arguments in (["workload", "--kind", "io"], ["workload", "--kind", "compute", "--seconds", "0.1"],
                          ["share", "--processes", "33"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                observer.main(arguments)

    def test_workload_output_marks_unreported(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(observer.main(["workload", "--kind", "sleep_loop", "--seconds", "0.5"]), 0)
        if not observer.THREAD_STATUS_PATH.exists():
            self.assertIn(observer.NOT_REPORTED, output.getvalue())


if __name__ == "__main__":
    unittest.main()
