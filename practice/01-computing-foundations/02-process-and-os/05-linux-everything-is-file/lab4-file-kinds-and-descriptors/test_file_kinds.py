"""file_kinds 테스트. 실제 파일은 임시 폴더에만 만든다."""

import contextlib
import io
import os
import stat
import tempfile
import unittest
from pathlib import Path

import file_kinds as kinds


class ClassifyTest(unittest.TestCase):
    def test_all_kinds(self):
        cases = {stat.S_IFREG: "일반 파일", stat.S_IFDIR: "디렉터리", stat.S_IFLNK: "심볼릭 링크",
                 stat.S_IFCHR: "문자 장치", stat.S_IFBLK: "블록 장치", stat.S_IFIFO: "FIFO(파이프)",
                 stat.S_IFSOCK: "소켓"}
        for file_type, name in cases.items():
            self.assertEqual(kinds.classify_mode(file_type | 0o644), name)
        self.assertEqual(kinds.classify_mode(0o644), "알 수 없음")


def description(size_bytes, readable_bytes):
    return kinds.FileDescription("/x", "일반 파일", "-r--r--r--", "root", "root", size_bytes, 1, 1, None,
                                 readable_bytes, "")


class VirtualHintTest(unittest.TestCase):
    def test_hint(self):
        self.assertTrue(kinds.is_virtual_file_hint(description(0, 1500)))     # /proc/meminfo 형태
        self.assertTrue(kinds.is_virtual_file_hint(description(4096, 5)))     # /sys 속성 파일 형태
        self.assertFalse(kinds.is_virtual_file_hint(description(18, 18)))     # 보통 파일
        self.assertFalse(kinds.is_virtual_file_hint(description(0, None)))    # 못 읽음
        self.assertFalse(kinds.is_virtual_file_hint(description(10**9, kinds.MAX_READ_BYTES)))  # 큰 파일 일부만


class DescribeTest(unittest.TestCase):
    def test_regular_file_and_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.txt"
            path.write_bytes(b"Linux is running!\n")
            regular = kinds.describe_path(str(path))
            directory = kinds.describe_path(folder)
        self.assertEqual((regular.kind, regular.size_bytes, regular.readable_bytes), ("일반 파일", 18, 18))
        self.assertTrue(regular.mode_text.startswith("-"))
        self.assertEqual(directory.kind, "디렉터리")
        self.assertIsNone(directory.readable_bytes)
        self.assertIn("18 바이트", kinds.format_description(regular))

    def test_symbolic_link_is_not_followed(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "notes.txt"
            target.write_text("x")
            link = Path(folder) / "shortcut.txt"
            try:
                link.symlink_to("notes.txt")
            except OSError:
                self.skipTest("이 환경에서는 심볼릭 링크를 만들 권한이 없다")
            target.unlink()  # 대상이 사라져도 링크 자체는 설명된다
            described = kinds.describe_path(str(link))
        self.assertEqual((described.kind, described.link_target), ("심볼릭 링크", "notes.txt"))

    def test_missing_path(self):
        with self.assertRaises(OSError):
            kinds.describe_path("/definitely/not/here")

    @unittest.skipUnless(Path("/proc/meminfo").exists(), "Linux /proc 필요")
    def test_process_filesystem_entry_is_virtual(self):
        described = kinds.describe_path("/proc/meminfo")
        self.assertEqual(described.size_bytes, 0)
        self.assertGreater(described.readable_bytes, 0)
        self.assertTrue(kinds.is_virtual_file_hint(described))

    @unittest.skipUnless(Path("/dev/null").exists() and os.name == "posix", "POSIX /dev 필요")
    def test_device_file_is_not_read(self):
        described = kinds.describe_path("/dev/null")
        self.assertEqual(described.kind, "문자 장치")
        self.assertIsNone(described.readable_bytes)


class DescriptorTest(unittest.TestCase):
    def test_lowest_free_number_is_reused(self):
        with tempfile.TemporaryDirectory() as folder:
            observation = kinds.observe_descriptors(Path(folder))
        self.assertGreaterEqual(observation.first_descriptor, 3)
        self.assertNotEqual(observation.first_descriptor, observation.second_descriptor)
        self.assertEqual(observation.reopened_descriptor, observation.first_descriptor)
        if observation.open_descriptors is not None:
            self.assertTrue(observation.open_descriptors[observation.first_descriptor].endswith("first.txt"))

    def test_no_descriptor_leak(self):
        with tempfile.TemporaryDirectory() as folder:
            first = kinds.observe_descriptors(Path(folder))
            second = kinds.observe_descriptors(Path(folder))
        self.assertEqual(first.first_descriptor, second.first_descriptor)


class DeviceTest(unittest.TestCase):
    def test_reports_without_opening(self):
        with tempfile.TemporaryDirectory() as folder:
            fake_device = Path(folder) / "video0"
            fake_device.write_text("")
            devices = kinds.inspect_devices((os.path.join(folder, "video*"),))
        self.assertEqual(len(devices), 1)
        self.assertTrue(devices[0].can_read)
        self.assertIn("video0", kinds.format_devices(devices))

    def test_none_found(self):
        self.assertIn("찾은 장치 파일이 없다", kinds.format_devices([]))
        self.assertEqual(kinds.inspect_devices(("/definitely/not/here*",)), [])


class CommandLineTest(unittest.TestCase):
    def test_commands(self):
        for arguments in (["inspect"], ["fds"], ["devices"]):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(kinds.main(arguments), 0, arguments)
            self.assertTrue(output.getvalue())

    def test_explicit_missing_path_fails(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(kinds.main(["inspect", "/definitely/not/here"]), 1)


if __name__ == "__main__":
    unittest.main()
