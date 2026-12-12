"""memory_report 테스트. /proc·cgroup 내용은 합성 텍스트(실제 장비 출력 아님)다."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import memory_report as report  # Lab 2 폴더를 sys.path에 넣으므로 먼저 import한다
from memory_report import demand_paging

KIB = 1024
SYNTHETIC_MEMINFO = """MemTotal:        3884000 kB
MemFree:          150000 kB
MemAvailable:    2900000 kB
Buffers:           60000 kB
Cached:          2500000 kB
SwapCached:            0 kB
Shmem:             20000 kB
SReclaimable:      90000 kB
SwapTotal:        102396 kB
SwapFree:         102396 kB
"""


class SystemReportTest(unittest.TestCase):
    def test_free_versus_available(self):
        meminfo = demand_paging.parse_kibibyte_fields(SYNTHETIC_MEMINFO, report.MEMINFO_KEYS)
        text = report.format_system_report(meminfo, None)
        self.assertIn("146.5 MiB", text)               # free
        self.assertIn("2,832.0 MiB", text)             # available
        self.assertIn("2,685.5 MiB", text)             # available − free
        self.assertIn("2,587.9 MiB", text)             # Buffers + Cached + SReclaimable = 2,650,000 kB
        self.assertIn("100.0 MiB / 0.0 MiB", text)     # 스왑 전체 / 사용
        self.assertIn(report.NOT_REPORTED, text)       # cgroup 없음

    def test_cgroup_limit_smaller_than_available(self):
        meminfo = demand_paging.parse_kibibyte_fields(SYNTHETIC_MEMINFO, report.MEMINFO_KEYS)
        cgroup = report.CgroupMemory("/app.slice/camera", 512 * 1024 * KIB, 300 * 1024 * KIB)
        self.assertIn("OOM이 날 수 있다", report.format_system_report(meminfo, cgroup))
        unlimited = report.CgroupMemory("/user.slice", None, 300 * 1024 * KIB)
        self.assertNotIn("OOM", report.format_system_report(meminfo, unlimited))


class CgroupTest(unittest.TestCase):
    def test_parse_path(self):
        self.assertEqual(report.parse_cgroup_v2_path("0::/user.slice/user-1000.slice/session-3.scope\n"),
                         "/user.slice/user-1000.slice/session-3.scope")
        self.assertIsNone(report.parse_cgroup_v2_path("12:memory:/user.slice\n4:cpu,cpuacct:/\n"))  # v1만

    def test_parse_limit(self):
        self.assertIsNone(report.parse_cgroup_limit("max\n"))
        self.assertEqual(report.parse_cgroup_limit("536870912\n"), 536870912)
        with self.assertRaises(ValueError):
            report.parse_cgroup_limit("-1")

    def test_nearest_limit_from_parents(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            leaf = root / "app.slice" / "camera.service"
            leaf.mkdir(parents=True)
            (root / "app.slice" / "memory.max").write_text("1073741824\n")
            (leaf / "memory.max").write_text("max\n")
            (leaf / "memory.current").write_text("1048576\n")
            with mock.patch.object(demand_paging, "read_kernel_report",
                                   side_effect=lambda path: "0::/app.slice/camera.service\n"
                                   if path.name == "cgroup" else _read_or_none(path)):
                cgroup = report.read_cgroup_memory(root)
        self.assertEqual(cgroup.limit_bytes, 1073741824)  # 자기 그룹은 max, 위쪽 그룹이 1 GiB
        self.assertEqual(cgroup.current_bytes, 1048576)

    def test_path_outside_root_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(demand_paging, "read_kernel_report", return_value="0::/../../etc\n"):
                self.assertIsNone(report.read_cgroup_memory(Path(folder)))


def _read_or_none(path: Path):
    try:
        return path.read_text()
    except OSError:
        return None


class ProcessReportTest(unittest.TestCase):
    def test_format(self):
        status = {"VmSize": 400 * 1024 * KIB, "VmRSS": 40 * 1024 * KIB, "RssAnon": 30 * 1024 * KIB}
        text = report.format_process_report(123, status, 25 * 1024 * KIB)
        self.assertIn("VSZ는 RSS의 10.0배", text)
        self.assertIn("25.0 MiB", text)
        self.assertEqual(report.parse_pss_bytes("Rss:  2048 kB\nPss:  1024 kB\n"), 1024 * KIB)

    def test_own_process(self):
        self.assertIn(f"PID {os.getpid()}", report.run_process_report(os.getpid()))


class PipelineTest(unittest.TestCase):
    def test_expected_bytes(self):
        shape = report.PipelineShape(640, 480, queue_length=4, preprocessing_copies=2)
        self.assertEqual(shape.frame_bytes, 921600)
        self.assertEqual(shape.expected_bytes, 4 * 3 * 921600)

    def test_resident_increase_close_to_expected(self):
        shape = report.PipelineShape(640, 480, queue_length=8, preprocessing_copies=2)
        measurement = report.measure_pipeline(shape)
        self.assertGreater(measurement.resident_increase_bytes, shape.expected_bytes * 0.7)
        self.assertLess(measurement.resident_increase_bytes, shape.expected_bytes * 1.5)

    def test_budget(self):
        report.check_pipeline_budget(100, None)
        with self.assertRaises(ValueError):
            report.check_pipeline_budget(report.MAX_PIPELINE_BYTES + 1, None)
        with self.assertRaises(ValueError):
            report.check_pipeline_budget(600, 1000)


class CommandLineTest(unittest.TestCase):
    def test_commands(self):
        for arguments in (["system"], ["process"], ["pipeline", "--queue-lengths", "1,2", "--copies", "1"]):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(report.main(arguments), 0, arguments)
            self.assertTrue(output.getvalue())

    def test_budget_refusal(self):
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(report.main(["pipeline", "--width", "4096", "--height", "4096",
                                          "--queue-lengths", "256", "--copies", "8"]), 1)
        self.assertIn("허용", errors.getvalue())

    def test_invalid_arguments(self):
        for arguments in (["pipeline", "--queue-lengths", "0"], ["pipeline", "--queue-lengths", ""],
                          ["pipeline", "--copies", "9"], ["pipeline", "--width", "8"], ["process", "x"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                report.main(arguments)


if __name__ == "__main__":
    unittest.main()
