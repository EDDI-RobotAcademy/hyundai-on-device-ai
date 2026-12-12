"""interrupt_counters, file_read_paths 테스트. /proc 내용은 합성 텍스트(실제 장비 출력 아님)다."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

import file_read_paths as reads
import interrupt_counters as counters

SYNTHETIC_BEFORE = """           CPU0       CPU1       CPU2       CPU3
 11:      12345        678          0          0     GICv2  30 Level     arch_timer
 25:        100          0          0          0     GICv2 158 Level     mmc1, mmc0
IPI0:       123        456        789         10       Rescheduling interrupts
Err:          0
"""
SYNTHETIC_AFTER = """           CPU0       CPU1       CPU2       CPU3
 11:      12845        778          0          0     GICv2  30 Level     arch_timer
 25:        400          0          0          0     GICv2 158 Level     mmc1, mmc0
 30:          5          0          0          0     GICv2  65 Level     fe00b880.mailbox
IPI0:       123        456        789         10       Rescheduling interrupts
Err:          0
"""


class InterruptParseTest(unittest.TestCase):
    def test_parse_lines(self):
        cpu_names, lines = counters.parse_interrupts(SYNTHETIC_BEFORE)
        self.assertEqual(cpu_names, ("CPU0", "CPU1", "CPU2", "CPU3"))
        self.assertEqual(lines["11"].per_cpu_counts, (12345, 678, 0, 0))
        self.assertTrue(lines["11"].description.endswith("arch_timer"))
        self.assertEqual(lines["IPI0"].total, 123 + 456 + 789 + 10)
        self.assertEqual(lines["Err"].per_cpu_counts, (0, 0, 0, 0))
        self.assertEqual(lines["Err"].description, "")

    def test_deltas_sorted_and_new_lines(self):
        _, before = counters.parse_interrupts(SYNTHETIC_BEFORE)
        _, after = counters.parse_interrupts(SYNTHETIC_AFTER)
        deltas = counters.compute_deltas(before, after)
        self.assertEqual([delta.label for delta in deltas], ["11", "25", "30"])
        self.assertEqual(deltas[0].total, 600)
        self.assertEqual(deltas[0].per_cpu_deltas, (500, 100, 0, 0))
        self.assertEqual(deltas[2].total, 5)  # 새로 생긴 줄은 이전 0

    def test_counter_never_negative(self):
        _, before = counters.parse_interrupts(SYNTHETIC_AFTER)
        _, after = counters.parse_interrupts(SYNTHETIC_BEFORE)
        self.assertEqual(counters.compute_deltas(before, after), [])

    def test_per_cpu_decrease_is_clamped(self):
        # CPU가 꺼졌다 켜지는 등으로 한 CPU의 값이 줄어들 수 있다. 줄어든 칸은 0으로 본다
        _, before = counters.parse_interrupts("CPU0 CPU1\n 5: 100 50 timer\n")
        _, after = counters.parse_interrupts("CPU0 CPU1\n 5: 110 40 timer\n")
        self.assertEqual(counters.compute_deltas(before, after)[0].per_cpu_deltas, (10, 0))

    def test_invalid_header(self):
        for text in ("", "not a header\n 1: 2 3\n"):
            with self.assertRaises(ValueError):
                counters.parse_interrupts(text)

    def test_missing_file_is_none(self):
        self.assertIsNone(counters.read_interrupts(Path("/definitely/not/here")))

    def test_format(self):
        cpu_names, before = counters.parse_interrupts(SYNTHETIC_BEFORE)
        _, after = counters.parse_interrupts(SYNTHETIC_AFTER)
        text = counters.format_deltas(cpu_names, counters.compute_deltas(before, after), 2.0, 2)
        self.assertIn("상위 2줄 / 전체 3줄", text)
        self.assertIn("전체 합계 905회", text)


class IoStatsTest(unittest.TestCase):
    def test_parse(self):
        stats = reads.parse_io_stats("rchar: 100\nwchar: 5\nsyscr: 3\nsyscw: 1\nread_bytes: 4096\nwrite_bytes: 0\n")
        self.assertEqual(stats, reads.IoStats(100, 3, 4096))

    def test_missing_or_bad(self):
        self.assertIsNone(reads.parse_io_stats("rchar: 1\n"))
        self.assertIsNone(reads.parse_io_stats("rchar: x\nsyscr: 1\nread_bytes: 0\n"))


class FilesystemTypeTest(unittest.TestCase):
    MOUNTS = ("/dev/root / ext4 rw 0 0\n"
              "tmpfs /tmp tmpfs rw 0 0\n"
              "/dev/mmcblk0p1 /boot/firmware vfat rw 0 0\n")

    @unittest.skipIf(os.name == "nt", "경로 비교는 POSIX 경로 기준")
    def test_longest_mount_wins(self):
        self.assertEqual(reads.find_filesystem_type(Path("/tmp/lab"), self.MOUNTS), "tmpfs")
        self.assertEqual(reads.find_filesystem_type(Path("/home/user"), self.MOUNTS), "ext4")
        self.assertEqual(reads.find_filesystem_type(Path("/boot/firmware"), self.MOUNTS), "vfat")
        self.assertEqual(reads.find_filesystem_type(Path("/tmpdata"), self.MOUNTS), "ext4")

    def test_empty_mounts(self):
        self.assertIsNone(reads.find_filesystem_type(Path("."), ""))


class FileReadTest(unittest.TestCase):
    def test_create_read_twice_same_content(self):
        with tempfile.TemporaryDirectory() as folder:
            path = reads.create_test_file(Path(folder), 3 * 1024 * 1024 + 123, 1024 * 1024)
            self.assertEqual(path.stat().st_size, 3 * 1024 * 1024 + 123)
            first = reads.read_whole_file(path, 1024 * 1024, "first")
            dropped = reads.drop_file_cache(path)
            second = reads.read_whole_file(path, 1024 * 1024, "second")
            self.assertEqual(dropped, hasattr(os, "posix_fadvise"))
            path.unlink()
        self.assertEqual(first.bytes_read, 3 * 1024 * 1024 + 123)
        self.assertEqual(first.digest, second.digest)
        self.assertEqual(first.read_calls, 5)  # 1 MiB × 3 + 나머지 1 + EOF 확인 1

    @unittest.skipUnless(reads.IO_STATS_PATH.exists(), "Linux /proc/self/io 필요")
    def test_io_stats_count_returned_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = reads.create_test_file(Path(folder), 2 * 1024 * 1024, 1024 * 1024)
            read_pass = reads.read_whole_file(path, 1024 * 1024, "warm")
            path.unlink()
        self.assertIsNotNone(read_pass.io_delta)
        self.assertGreaterEqual(read_pass.io_delta.returned_bytes, 2 * 1024 * 1024)

    def test_main_small_run_cleans_up(self):
        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(reads.main(["--size-mib", "8", "--chunk-kib", "256", "--directory", folder]), 0)
            self.assertEqual(list(Path(folder).iterdir()), [])
        self.assertIn("warm", output.getvalue())

    def test_invalid_arguments(self):
        for arguments in (["--size-mib", "7"], ["--size-mib", "513"], ["--chunk-kib", "2"], ["--chunk-kib", "x"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                reads.main(arguments)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(reads.main(["--directory", "/definitely/not/here"]), 1)


if __name__ == "__main__":
    unittest.main()
