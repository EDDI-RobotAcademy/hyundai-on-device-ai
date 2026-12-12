"""permissions 모형 테스트."""

import contextlib
import io
import os
import stat
import tempfile
import unittest

import permissions as model
from permissions import AccessDecision, FileKind, FileNode, Identity, Operation

STUDENT, GUEST, ROOT = model.STUDENT, model.GUEST, model.ROOT


class ConversionTest(unittest.TestCase):
    def test_lecture_numbers(self):
        self.assertEqual(model.format_permission_string(model.parse_octal_mode("755")), "rwxr-xr-x")
        self.assertEqual(model.format_permission_string(model.parse_octal_mode("644")), "rw-r--r--")
        self.assertEqual(model.parse_permission_string("rwxr-xr--"), 0o754)
        self.assertEqual(model.parse_permission_string("-rwxr-xr--"), 0o754)
        self.assertEqual(model.format_permission_string(0o1777), "rwxrwxrwt")
        self.assertEqual(model.format_permission_string(0o1776), "rwxrwxrwT")

    def test_matches_python_stat(self):
        for mode in (0o000, 0o644, 0o755, 0o700, 0o070, 0o1777):
            self.assertEqual(model.format_permission_string(mode), stat.filemode(stat.S_IFDIR | mode)[1:])

    def test_round_trip(self):
        for mode in range(0o1000):
            self.assertEqual(model.parse_permission_string(model.format_permission_string(mode)), mode)

    def test_invalid(self):
        for text in ("999", "75", "77777", "rwx", "abc", "-rwxr-xr-"):
            with self.assertRaises(ValueError):
                (model.parse_octal_mode if text[0].isdigit() else model.parse_permission_string)(text)


class SymbolicModeTest(unittest.TestCase):
    def test_expressions(self):
        self.assertEqual(model.apply_symbolic_mode(0o644, "u+x"), 0o744)
        self.assertEqual(model.apply_symbolic_mode(0o777, "go-w"), 0o755)
        self.assertEqual(model.apply_symbolic_mode(0o777, "a=r"), 0o444)
        self.assertEqual(model.apply_symbolic_mode(0o600, "+x"), 0o711)
        self.assertEqual(model.apply_symbolic_mode(0o640, "u=rwx,g+w,o=r"), 0o764)
        self.assertEqual(model.apply_symbolic_mode(0o1777, "o-w"), 0o1775)  # 특수 비트 보존

    def test_invalid(self):
        for expression in ("", "u+z", "x+r", "u+x,", "u*x"):
            with self.assertRaises(ValueError):
                model.apply_symbolic_mode(0o644, expression)


def node(mode, owner=1000, group=1000, kind=FileKind.REGULAR, name="file"):
    return FileNode(name, kind, mode, owner, group)


class AccessTest(unittest.TestCase):
    def test_single_class_is_chosen(self):
        self.assertFalse(model.check_access(STUDENT, node(0o070), Operation.READ).allowed)   # 소유자는 그룹 비트를 못 쓴다
        self.assertTrue(model.check_access(GUEST, node(0o704, owner=0, group=0), Operation.READ).allowed)
        self.assertFalse(model.check_access(STUDENT, node(0o704, owner=0, group=1000), Operation.READ).allowed)

    def test_directory_x_is_traverse(self):
        list_only = node(0o400, kind=FileKind.DIRECTORY)
        self.assertTrue(model.check_access(STUDENT, list_only, Operation.LIST).allowed)
        self.assertFalse(model.check_access(STUDENT, list_only, Operation.EXECUTE).allowed)
        self.assertIn("탐색", model.check_access(STUDENT, list_only, Operation.EXECUTE).reason)

    def test_path_needs_x_on_every_directory(self):
        notes = node(0o644)
        path = (model.ROOT_DIRECTORY, model.HOME_DIRECTORY, model.STUDENT_HOME)
        self.assertTrue(model.check_path_access(STUDENT, path, notes, Operation.READ).allowed)
        decision = model.check_path_access(GUEST, path, notes, Operation.READ)
        self.assertFalse(decision.allowed)
        self.assertIn("/home/student", decision.reason)  # 파일은 644지만 홈(750)에서 막힌다

    def test_root(self):
        self.assertTrue(model.check_access(ROOT, node(0o000), Operation.READ).allowed)
        self.assertTrue(model.check_access(ROOT, node(0o000), Operation.WRITE).allowed)
        self.assertFalse(model.check_access(ROOT, node(0o644), Operation.EXECUTE).allowed)
        self.assertTrue(model.check_access(ROOT, node(0o100), Operation.EXECUTE).allowed)

    def test_invalid_operations(self):
        with self.assertRaises(ValueError):
            model.check_access(STUDENT, node(0o644), Operation.DELETE)
        with self.assertRaises(ValueError):
            model.check_access(STUDENT, node(0o644), Operation.LIST)


class DeleteTest(unittest.TestCase):
    def test_parent_directory_decides(self):
        read_only_file = node(0o444)
        writable_parent = node(0o755, kind=FileKind.DIRECTORY, name="mine")
        self.assertTrue(model.check_delete(STUDENT, writable_parent, read_only_file).allowed)  # 파일은 444여도 삭제 가능
        locked_parent = node(0o555, kind=FileKind.DIRECTORY, name="locked")
        self.assertFalse(model.check_delete(STUDENT, locked_parent, node(0o666)).allowed)

    def test_sticky_bit(self):
        temporary = model.TEMPORARY_DIRECTORY
        guest_file = node(0o666, owner=1001, group=1001)
        self.assertFalse(model.check_delete(STUDENT, temporary, guest_file).allowed)
        self.assertTrue(model.check_delete(GUEST, temporary, guest_file).allowed)
        self.assertTrue(model.check_delete(ROOT, temporary, guest_file).allowed)
        no_sticky = node(0o777, owner=0, group=0, kind=FileKind.DIRECTORY, name="shared")
        self.assertTrue(model.check_delete(STUDENT, no_sticky, guest_file).allowed)


class ScenarioTest(unittest.TestCase):
    def test_expected_decisions(self):
        decisions = [decision.allowed for _, decision in model.run_scenarios()]
        self.assertEqual(decisions, [True, False, False, True, True, False, False, False, True, False, False, True,
                                     False])


@unittest.skipUnless(hasattr(os, "geteuid") and os.geteuid() != 0, "POSIX 일반 사용자 계정에서만 실제 커널과 비교한다")
class RealKernelTest(unittest.TestCase):
    """모형의 판단이 실제 커널과 같은지, 이 사용자가 소유한 임시 파일로만 확인한다."""

    def test_model_matches_kernel_for_owner(self):
        me = Identity("me", os.geteuid(), frozenset(os.getgroups()) | {os.getegid()})
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "probe")
            with open(path, "w") as probe:
                probe.write("x")
            for mode in (0o000, 0o400, 0o200, 0o600, 0o070, 0o700):
                os.chmod(path, mode)
                status = os.stat(path)
                modeled = FileNode("probe", FileKind.REGULAR, stat.S_IMODE(status.st_mode), status.st_uid, status.st_gid)
                for operation, flag in ((Operation.READ, os.R_OK), (Operation.WRITE, os.W_OK)):
                    self.assertEqual(model.check_access(me, modeled, operation).allowed, os.access(path, flag),
                                     f"{mode:03o} {operation}")
            os.chmod(path, 0o600)


class CommandLineTest(unittest.TestCase):
    def test_commands(self):
        for arguments, marker in ((["convert", "755"], "rwxr-xr-x"), (["convert", "rw-r--r--"], "644"),
                                  (["convert", "--", "-rwxr-xr--"], "754"), (["chmod", "644", "u+x"], "744"),
                                  (["scenarios"], "sticky")):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(model.main(arguments), 0, arguments)
            self.assertIn(marker, output.getvalue())

    def test_errors(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(model.main(["convert", "999"]), 1)
            self.assertEqual(model.main(["chmod", "644", "u+q"]), 1)


if __name__ == "__main__":
    unittest.main()
