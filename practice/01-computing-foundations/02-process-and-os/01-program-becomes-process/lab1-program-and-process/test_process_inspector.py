"""process_inspector 테스트. /proc 내용은 합성 텍스트이며 실제 장비에서 읽은 값이 아니다."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

import process_inspector as inspector

SYNTHETIC_STATUS = """Name:\tsynthetic
Umask:\t0022
State:\tS (sleeping)
Tgid:\t5200
Pid:\t5200
PPid:\t1000
Uid:\t1000\t1000\t1000\t1000
Threads:\t3
VmRSS:\t   12345 kB
voluntary_ctxt_switches:\t10
nonvoluntary_ctxt_switches:\t2
"""


def write_synthetic_process_filesystem(root: Path) -> None:
    (root / "5200" / "task").mkdir(parents=True)
    (root / "5200" / "status").write_text(SYNTHETIC_STATUS)
    for tid, state in ((5200, "S (sleeping)"), (5201, "R (running)"), (5202, "S (sleeping)")):
        (root / "5200" / "task" / str(tid)).mkdir()
        (root / "5200" / "task" / str(tid) / "status").write_text(
            f"Name:\tsynthetic\nState:\t{state}\nTgid:\t5200\nPid:\t{tid}\nUid:\t1000\n"
            "voluntary_ctxt_switches:\t1\nnonvoluntary_ctxt_switches:\t0\n")


class StatusTest(unittest.TestCase):
    def test_only_allowed_keys_are_kept(self):
        fields = inspector.parse_status_text(SYNTHETIC_STATUS)
        self.assertEqual(fields["Pid"], "5200")
        self.assertEqual(fields["VmRSS"], "12345 kB")
        self.assertNotIn("Uid", fields)
        self.assertNotIn("Umask", fields)

    def test_state_descriptions(self):
        self.assertIn("Waiting", inspector.describe_linux_state("S (sleeping)"))
        self.assertIn("Running / Ready", inspector.describe_linux_state("R (running)"))
        self.assertIn("좀비", inspector.describe_linux_state("Z (zombie)"))
        self.assertIn("표에 없는 상태", inspector.describe_linux_state("W (paging)"))

    def test_process_view_from_synthetic_process_filesystem(self):
        with tempfile.TemporaryDirectory() as folder:
            write_synthetic_process_filesystem(Path(folder))
            process_fields, task_fields = inspector.read_process_view(5200, Path(folder))
        self.assertEqual(process_fields["Threads"], "3")
        self.assertEqual([task["Pid"] for task in task_fields], ["5200", "5201", "5202"])
        self.assertEqual({task["Tgid"] for task in task_fields}, {"5200"})
        self.assertTrue(all("Uid" not in task for task in task_fields))
        text = inspector.format_process_view(process_fields, task_fields)
        self.assertIn("스레드 3개", text)
        self.assertIn("교육 모델: Waiting", text)

    def test_missing_process_and_invalid_pid(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FileNotFoundError):
                inspector.read_process_view(1234, Path(folder))
        for pid in (0, -1, inspector.MAX_PID + 1):
            with self.assertRaises(ValueError):
                inspector.validate_pid(pid)

    @unittest.skipUnless(Path("/proc/self/status").exists(), "Linux /proc 필요")
    def test_real_self_view(self):
        process_fields, task_fields = inspector.read_process_view(os.getpid())
        self.assertEqual(int(process_fields["Pid"]), os.getpid())
        self.assertGreaterEqual(len(task_fields), 1)


class ChildReportTest(unittest.TestCase):
    def test_parse_last_line(self):
        report = inspector.parse_child_report('warning\n{"marker": 2, "pid": 7, "ppid": 3, '
                                              '"program_name": "python3", "value_after_change": 200}\n')
        self.assertEqual((report.marker, report.pid, report.value_after_change), (2, 7, 200))

    def test_parse_rejects_garbage(self):
        for text in ("", "not json", '{"marker": 1}', '{"marker": "x", "pid": 1, "ppid": 1, '
                                                       '"program_name": "p", "value_after_change": 1}'):
            with self.assertRaises(ValueError):
                inspector.parse_child_report(text)

    def test_real_instances_have_distinct_pids_and_parent_unchanged(self):
        reports = inspector.launch_instances(3)
        self.assertEqual(sorted(report.marker for report in reports), [1, 2, 3])
        self.assertEqual(len({report.pid for report in reports}), 3)
        self.assertNotIn(os.getpid(), {report.pid for report in reports})
        self.assertEqual([report.value_after_change for report in reports], [100, 200, 300])
        self.assertEqual(inspector.process_local_value, 0)


class CommandLineTest(unittest.TestCase):
    def test_self_runs_everywhere(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(inspector.main(["self"]), 0)
        self.assertIn(str(os.getpid()), output.getvalue())

    def test_invalid_count(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            inspector.main(["instances", "--count", "9"])


if __name__ == "__main__":
    unittest.main()
