"""arm_identity 테스트.

아래 cpuinfo 문자열은 형식 검증용 **합성 입력**이다. 실제 장비의 출력을 옮긴 것이 아니며,
필드와 값의 조합도 특정 장비를 재현하지 않는다.
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import arm_identity

SYNTHETIC_TWO_ARM_PROCESSORS = """\
processor\t: 0
Features\t: fp asimd crc32
CPU implementer\t: 0x41
CPU architecture: 8
CPU part\t: 0xd08

processor\t: 1
Features\t: fp asimd crc32
CPU implementer\t: 0x41
CPU architecture: 8
CPU part\t: 0xd08

Hardware\t: SYNTHETIC-BOARD
Serial\t\t: 00000000synthetic
"""

SYNTHETIC_MIXED_CORES_WITHOUT_BLANK_LINES = """\
processor : 0
Features : fp asimd atomics asimddp
CPU implementer : 0x41
CPU part : 0xd0b
processor : 1
Features : fp asimd atomics
CPU implementer : 0x41
CPU part : 0xd05
"""

SYNTHETIC_X86_PROCESSOR = """\
processor\t: 0
model name\t: Synthetic x86 CPU
flags\t\t: fpu sse2 avx2
"""


def run_main(arguments):
    output_buffer, error_buffer = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(output_buffer), contextlib.redirect_stderr(error_buffer):
        exit_code = arm_identity.main(arguments)
    return exit_code, output_buffer.getvalue(), error_buffer.getvalue()


class ParseCpuinfoTest(unittest.TestCase):
    def test_identifies_core_design_from_part_number(self):
        processors = arm_identity.parse_cpuinfo(SYNTHETIC_TWO_ARM_PROCESSORS)
        self.assertEqual([processor.core_design_name for processor in processors], ["Cortex-A72", "Cortex-A72"])
        self.assertEqual(processors[0].architecture_field, "8")

    def test_board_block_without_processor_is_ignored(self):
        processors = arm_identity.parse_cpuinfo(SYNTHETIC_TWO_ARM_PROCESSORS)
        self.assertEqual(len(processors), 2)

    def test_processors_without_blank_line_are_split(self):
        processors = arm_identity.parse_cpuinfo(SYNTHETIC_MIXED_CORES_WITHOUT_BLANK_LINES)
        self.assertEqual([processor.core_design_name for processor in processors], ["Cortex-A76", "Cortex-A55"])

    def test_unknown_part_is_reported_not_guessed(self):
        processors = arm_identity.parse_cpuinfo("processor : 0\nCPU implementer : 0x41\nCPU part : 0xfff\n")
        self.assertIn("표에 없음", processors[0].core_design_name)
        self.assertIn("0xfff", processors[0].core_design_name)

    def test_x86_model_name_is_used_when_no_part_number(self):
        processors = arm_identity.parse_cpuinfo(SYNTHETIC_X86_PROCESSOR)
        self.assertEqual(processors[0].core_design_name, "Synthetic x86 CPU")
        self.assertIn("avx2", processors[0].features)

    def test_malformed_code_raises(self):
        with self.assertRaises(ValueError):
            arm_identity.parse_cpuinfo("processor : 0\nCPU implementer : 0xzz\nCPU part : 0xd08\n")


class SummaryTest(unittest.TestCase):
    def test_groups_heterogeneous_cores(self):
        identity = arm_identity.summarize_identity(
            arm_identity.parse_cpuinfo(SYNTHETIC_MIXED_CORES_WITHOUT_BLANK_LINES), "aarch64", (), None)
        self.assertEqual([(group.core_design_name, group.processor_numbers) for group in identity.core_groups],
                         [("Cortex-A76", (0,)), ("Cortex-A55", (1,))])

    def test_common_features_are_intersection(self):
        identity = arm_identity.summarize_identity(
            arm_identity.parse_cpuinfo(SYNTHETIC_MIXED_CORES_WITHOUT_BLANK_LINES), "aarch64", (), None)
        self.assertEqual(identity.common_features, frozenset({"fp", "asimd", "atomics"}))

    def test_device_tree_strings(self):
        self.assertEqual(arm_identity.parse_compatible(b"vendor,board\x00vendor,soc\x00"), ("vendor,board", "vendor,soc"))
        self.assertEqual(arm_identity.parse_device_model(b"Synthetic Board Rev 1\x00"), "Synthetic Board Rev 1")

    def test_feature_meaning_lookup(self):
        self.assertIn("ARMv8.1", arm_identity.describe_feature("atomics"))
        self.assertIn("dot product", arm_identity.describe_feature("asimddp"))
        self.assertIn("표에 없음", arm_identity.describe_feature("not_a_feature"))

    def test_comparison_lists_features_unique_to_each_side(self):
        text = arm_identity.format_feature_comparison("a.txt", frozenset({"fp", "crc32"}),
                                                      "b.txt", frozenset({"fp", "atomics"}))
        self.assertIn("공통 (1개): fp", text)
        self.assertIn("a.txt에만 있음 (1개):\n  crc32", text)
        self.assertIn("b.txt에만 있음 (1개):\n  atomics", text)


class CommandLineTest(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.folder = Path(self.temporary_directory.name)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def write_file(self, name, content):
        path = self.folder / name
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def test_show_from_collected_files_without_subcommand(self):
        cpuinfo = self.write_file("cpuinfo.txt", SYNTHETIC_TWO_ARM_PROCESSORS)
        model = self.write_file("model", b"Synthetic Board\x00")
        exit_code, output, _ = run_main(["--cpuinfo", str(cpuinfo), "--device-model", str(model),
                                         "--compatible", str(self.folder / "missing"), "--machine", "aarch64"])
        self.assertEqual(exit_code, 0)
        self.assertIn("Cortex-A72 x 2", output)
        self.assertIn("Synthetic Board", output)
        self.assertIn("aarch64", output)
        self.assertNotIn("synthetic", output.replace("Synthetic", ""))  # Serial 값은 출력하지 않는다

    def test_missing_cpuinfo_fails(self):
        exit_code, _, error = run_main(["show", "--cpuinfo", str(self.folder / "missing.txt")])
        self.assertEqual(exit_code, 1)
        self.assertIn("찾을 수 없다", error)

    def test_oversized_input_is_rejected(self):
        huge = self.write_file("huge.txt", b"x" * (arm_identity.MAX_INPUT_FILE_BYTES + 1))
        exit_code, _, error = run_main(["show", "--cpuinfo", str(huge)])
        self.assertEqual(exit_code, 1)
        self.assertIn("바이트보다 크다", error)

    def test_malformed_cpuinfo_fails_cleanly(self):
        broken = self.write_file("broken.txt", "processor : 0\nCPU implementer : 0xzz\nCPU part : 0x1\n")
        exit_code, _, error = run_main(["show", "--cpuinfo", str(broken)])
        self.assertEqual(exit_code, 1)
        self.assertIn("형식 오류", error)

    def test_compare_command(self):
        first = self.write_file("first.txt", SYNTHETIC_TWO_ARM_PROCESSORS)
        second = self.write_file("second.txt", SYNTHETIC_MIXED_CORES_WITHOUT_BLANK_LINES)
        exit_code, output, _ = run_main(["compare", str(first), str(second)])
        self.assertEqual(exit_code, 0)
        self.assertIn("first.txt에만 있음 (1개):\n  crc32", output)
        self.assertIn("second.txt에만 있음 (1개):\n  atomics", output)


if __name__ == "__main__":
    unittest.main()
