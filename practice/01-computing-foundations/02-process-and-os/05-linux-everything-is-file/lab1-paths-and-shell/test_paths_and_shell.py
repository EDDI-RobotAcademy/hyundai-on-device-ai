"""paths_and_shell 테스트."""

import contextlib
import io
import os
import tempfile
import unittest

import paths_and_shell as paths

CWD, HOME = "/home/student/course", "/home/student"


def resolve(path):
    return paths.resolve_path(path, CWD, HOME).absolute_path


class ResolveTest(unittest.TestCase):
    def test_lecture_notation(self):
        self.assertEqual(resolve("notes.txt"), "/home/student/course/notes.txt")
        self.assertEqual(resolve("./run.sh"), "/home/student/course/run.sh")
        self.assertEqual(resolve(".."), "/home/student")
        self.assertEqual(resolve("~"), "/home/student")
        self.assertEqual(resolve("~/course/notes.txt"), "/home/student/course/notes.txt")
        self.assertEqual(resolve("/etc"), "/etc")

    def test_absolute_ignores_current_directory(self):
        self.assertEqual(paths.resolve_path("/etc", "/tmp", HOME).absolute_path, "/etc")
        self.assertEqual(paths.resolve_path("etc", "/tmp", HOME).absolute_path, "/tmp/etc")

    def test_root_parent_and_repeated_slashes(self):
        self.assertEqual(resolve("../../../.."), "/")
        self.assertEqual(resolve("/.."), "/")
        self.assertEqual(resolve("a//b/"), "/home/student/course/a/b")
        self.assertEqual(resolve("."), CWD)

    def test_tilde_only_at_start(self):
        self.assertEqual(resolve("a/~"), "/home/student/course/a/~")  # 중간의 ~는 그냥 이름
        with self.assertRaises(ValueError):
            resolve("~other/file")

    def test_steps(self):
        resolution = paths.resolve_path("~/../x", CWD, HOME)
        self.assertEqual([step.component for step in resolution.steps], ["~", "..", "x"])
        self.assertEqual(resolution.steps[1].directory_after, "/home")

    def test_invalid(self):
        for path, current, home in (("", CWD, HOME), ("a", "relative", HOME), ("a", CWD, "home"),
                                    ("a\0b", CWD, HOME), ("a" * 5000, CWD, HOME)):
            with self.assertRaises(ValueError):
                paths.resolve_path(path, current, home)


class ChildDirectoryTest(unittest.TestCase):
    def test_child_chdir_does_not_change_parent(self):
        with tempfile.TemporaryDirectory() as target:
            before, child_view, after = paths.run_child_chdir(target)
            self.assertEqual(os.path.realpath(child_view), os.path.realpath(target))
        self.assertEqual(before, after)
        self.assertNotEqual(os.path.realpath(before), os.path.realpath(child_view))


class CommandLineTest(unittest.TestCase):
    def test_commands(self):
        for arguments, marker in ((["lecture"], "/home/student/course/run.sh"),
                                  (["resolve", "../x"], "결과: /home/student/x"),
                                  (["child-chdir"], "같다")):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(paths.main(arguments), 0)
            self.assertIn(marker, output.getvalue())

    def test_errors(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(paths.main(["resolve", "x", "--cwd", "relative"]), 1)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            paths.main(["resolve"])


if __name__ == "__main__":
    unittest.main()
