"""camera_log 테스트. 실습 폴더는 임시 폴더에 만들어 점검한다 (사용자 홈은 건드리지 않는다)."""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import camera_log as log

SCRIPT = Path(__file__).resolve().parent / "camera_log.py"


class GenerateTest(unittest.TestCase):
    def test_deterministic_and_well_formed(self):
        lines = log.generate_log_lines(300, seed=4)
        self.assertEqual(lines, log.generate_log_lines(300, seed=4))
        self.assertTrue(all(log.line_level(line) in log.LEVELS for line in lines))
        self.assertGreater(log.count_level(lines, "ERROR"), 0)
        self.assertEqual(sum(log.count_level(lines, level) for level in log.LEVELS), 300)

    def test_invalid(self):
        for count in (0, log.MAX_LINES + 1):
            with self.assertRaises(ValueError):
                log.generate_log_lines(count, seed=1)
        with self.assertRaises(ValueError):
            log.count_level(["x" * (log.MAX_LINE_BYTES + 1)], "ERROR")


class StreamTest(unittest.TestCase):
    """실제 프로세스를 띄워 stdout과 stderr가 다른 통로인지 확인한다."""

    def test_stdout_and_stderr_are_separate(self):
        completed = subprocess.run([sys.executable, str(SCRIPT), "emit", "--lines", "50"], capture_output=True,
                                   text=True, check=True, env=dict(os.environ, PYTHONUTF8="1"))
        stdout_lines = completed.stdout.splitlines()
        self.assertEqual(len(stdout_lines), 50)
        self.assertTrue(all(log.line_level(line) for line in stdout_lines))
        self.assertTrue(completed.stderr.startswith("emitted 50 lines"))

    def test_pipe_into_count(self):
        producer = subprocess.Popen([sys.executable, str(SCRIPT), "emit", "--lines", "500", "--seed", "9"],
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        consumer = subprocess.run([sys.executable, str(SCRIPT), "count", "--level", "WARN"], stdin=producer.stdout,
                                  capture_output=True, text=True, check=True)
        producer.stdout.close()
        self.assertEqual(producer.wait(timeout=30), 0)
        self.assertEqual(int(consumer.stdout), log.count_level(log.generate_log_lines(500, 9), "WARN"))


def build_complete_demo(directory: Path) -> None:
    (directory / "notes.txt").write_text(log.NOTES_CONTENT, newline="\n")
    (directory / "backup.txt").write_text(log.NOTES_CONTENT, newline="\n")
    (directory / "result.txt").write_text(log.RESULT_CONTENT, newline="\n")
    lines = log.generate_log_lines(100, seed=2)
    (directory / "app.log").write_text("\n".join(lines) + "\n", newline="\n")
    (directory / "errors.txt").write_text("\n".join(line for line in lines if log.line_level(line) == "ERROR") + "\n",
                                          newline="\n")
    (directory / "emit-summary.txt").write_text("emitted 100 lines\n", newline="\n")


def can_create_symlink(directory: Path) -> bool:
    try:
        (directory / "probe-link").symlink_to("notes.txt")
    except OSError:
        return False
    (directory / "probe-link").unlink()
    return True


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.directory = Path(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def states(self):
        return {item.name: item.state for item in log.check_demo_directory(self.directory)}

    def test_empty_directory_is_not_yet(self):
        states = self.states()
        self.assertEqual(states["notes.txt"], log.CheckState.NOT_YET)
        self.assertEqual(states["shortcut.txt"], log.CheckState.NOT_YET)

    def test_complete_except_link(self):
        build_complete_demo(self.directory)
        states = self.states()
        for name in ("notes.txt", "backup.txt", "notes_copy.txt 없음", "result.txt", "app.log", "errors.txt",
                     "emit-summary.txt"):
            self.assertEqual(states[name], log.CheckState.PASS, name)

    def test_common_mistakes_fail(self):
        build_complete_demo(self.directory)
        (self.directory / "notes_copy.txt").write_text(log.NOTES_CONTENT)  # cp만 하고 mv를 안 함
        (self.directory / "result.txt").write_text("second line\n", newline="\n")  # >>대신 >
        with (self.directory / "app.log").open("a", newline="\n") as app_log:
            app_log.write("emitted 100 lines\n")  # 2>&1로 요약까지 저장
        (self.directory / "shortcut.txt").write_text(log.NOTES_CONTENT)  # 링크가 아닌 복사본
        states = self.states()
        for name in ("notes_copy.txt 없음", "result.txt", "app.log", "shortcut.txt"):
            self.assertEqual(states[name], log.CheckState.FAIL, name)

    def test_symbolic_link(self):
        build_complete_demo(self.directory)
        if not can_create_symlink(self.directory):
            self.skipTest("이 환경에서는 심볼릭 링크를 만들 권한이 없다")
        (self.directory / "shortcut.txt").symlink_to("notes.txt")
        self.assertTrue(all(item.state is log.CheckState.PASS for item in log.check_demo_directory(self.directory)))

    def test_command_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(log.main(["check", "--directory", str(self.directory)]), 2)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(log.main(["check", "--directory", str(self.directory / "missing")]), 1)


class CommandLineTest(unittest.TestCase):
    def test_count_from_given_stdin(self):
        lines = log.generate_log_lines(40, seed=3)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(log.main(["count"], stdin=io.StringIO("\n".join(lines) + "\n")), 0)
        self.assertEqual(int(output.getvalue()), log.count_level(lines, "ERROR"))

    def test_invalid_arguments(self):
        for arguments in (["emit", "--lines", "0"], ["count", "--level", "DEBUG"], ["nothing"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                log.main(arguments)


if __name__ == "__main__":
    unittest.main()
