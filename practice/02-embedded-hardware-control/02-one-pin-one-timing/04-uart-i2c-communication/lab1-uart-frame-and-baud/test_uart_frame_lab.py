"""Lab 1 도구 테스트: 점검기, 본문 05·06절 숫자, 프레임 형식, 수신기 모델(Baud 불일치), 그림·창의 숫자.

실행: python3 -m unittest discover -s lab1-uart-frame-and-baud -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_uart_exercises  # noqa: E402
import uart_frame_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_UART = '''
def require_bit_list(bits):
    for bit in bits:
        if isinstance(bit, bool) or bit not in (0, 1):
            raise ValueError("bit")


def frame_bits_8n1(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
        raise ValueError("byte")
    return [0] + [(value >> index) & 1 for index in range(8)] + [1]


def decode_frame_8n1(bits):
    if len(bits) != 10:
        raise ValueError("length")
    require_bit_list(bits)
    if bits[0] != 0:
        raise ValueError("start")
    if bits[9] != 1:
        raise ValueError("stop")
    return sum(bit << index for index, bit in enumerate(bits[1:9]))


def bytes_per_second(baud, bits_per_frame):
    if isinstance(baud, bool) or not isinstance(baud, (int, float)) or not baud > 0:
        raise ValueError("baud")
    if isinstance(bits_per_frame, bool) or not isinstance(bits_per_frame, int) or bits_per_frame < 3:
        raise ValueError("bits")
    return baud / bits_per_frame
'''

MUTANTS = (
    ("MSB부터 보낸다", "[(value >> index) & 1 for index in range(8)]", "[(value >> (7 - index)) & 1 for index in range(8)]",
     "frame_bits_8n1"),
    ("정지 비트를 빠뜨린다", "for index in range(8)] + [1]", "for index in range(8)]", "frame_bits_8n1"),
    ("시작 비트를 1로", "    return [0] + [", "    return [1] + [", "frame_bits_8n1"),
    ("정지 비트를 확인하지 않는다", "    if bits[9] != 1:\n        raise ValueError(\"stop\")\n", "", "decode_frame_8n1"),
    ("데이터를 MSB부터 읽는다", "sum(bit << index for index, bit in enumerate(bits[1:9]))",
     "sum(bit << (7 - index) for index, bit in enumerate(bits[1:9]))", "decode_frame_8n1"),
    ("8비트로 나눈다", "return baud / bits_per_frame", "return baud / 8", "bytes_per_second"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "uart_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_uart_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_UART)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"frame_bits_8n1": (10, 10), "decode_frame_8n1": (10, 10), "bytes_per_second": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_uart_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_UART)
                results = checked(CORRECT_UART.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class FrameTest(unittest.TestCase):
    def test_letter_a_and_formats(self) -> None:
        self.assertEqual(lab.frame_bits(0x41), [0, 1, 0, 0, 0, 0, 0, 1, 0, 1])          # 본문 05절
        self.assertEqual(lab.parse_format("8N1").bits_per_frame(), 10)
        self.assertEqual(lab.parse_format("8E2").bits_per_frame(), 12)
        self.assertEqual(lab.frame_bits(0x4B, lab.parse_format("7E1")), [0, 1, 1, 0, 1, 0, 0, 1, 0, 1])   # 1이 4개 → 짝수 패리티 0
        self.assertEqual(lab.frame_bits(0x4B, lab.parse_format("7O1"))[-2], 1)
        for bad in ("8X1", "81", "9N1", "8N3"):
            with self.assertRaises(ValueError):
                lab.parse_format(bad)
        with self.assertRaises(ValueError):
            lab.frame_bits(128, lab.parse_format("7N1"))

    def test_section_06_numbers(self) -> None:
        self.assertAlmostEqual(lab.bit_time(9600) * 1e6, 104.1667, places=3)
        self.assertAlmostEqual(lab.bit_time(115200) * 1e6, 8.6806, places=3)
        self.assertEqual(lab.bytes_per_second(9600), 960.0)
        self.assertEqual(lab.bytes_per_second(115200), 11520.0)
        self.assertAlmostEqual(lab.frame_time(9600) * 1e3, 1.0417, places=4)                     # 8N1 = 10비트
        self.assertAlmostEqual(lab.frame_time(9600, lab.parse_format("8E2")) * 1e3, 1.25, places=6)  # 12비트
        self.assertIn("최대 약 11,520 Byte/s", lab.baud_report([115200], lab.EIGHT_N_ONE, "OK\n")[1])


class ReceiverTest(unittest.TestCase):
    def test_same_baud_receives_every_byte(self) -> None:
        payload = bytes(range(256))
        frames = lab.receive(lab.transmit(payload, 9600), 9600)
        self.assertEqual(bytes(frame.value for frame in frames), payload)
        self.assertFalse(any(frame.framing_error for frame in frames))
        parity = lab.parse_format("8E1")
        self.assertFalse(any(frame.parity_error for frame in lab.receive(lab.transmit(payload, 9600, parity), 9600, parity)))

    def test_mismatch_garbles_and_flags_stop_bit(self) -> None:
        signal = lab.transmit(b"A", 9600)
        self.assertEqual(lab.receive(signal, 9600 * 1.04)[0].value, 0x41)
        wrong = lab.receive(signal, 9600 * 1.10)[0]
        self.assertEqual(wrong.value, 0x81)
        self.assertTrue(wrong.framing_error)
        lines = lab.mismatch_lines("Hello", 9600, [9600, 10560])
        self.assertIn("'Hello', 정지 비트 오류 0 → 같음", lines[1])
        self.assertIn("정지 비트 오류 5 → 다름", lines[2])

    def test_tolerance_limits_follow_frame_length(self) -> None:
        self.assertEqual(lab.tolerance_limits(lab.EIGHT_N_ONE), (-4.3, 5.5))
        longer = lab.tolerance_limits(lab.parse_format("8E2"))
        self.assertLess(longer[1], 5.5)              # 프레임이 길면 허용 범위가 좁아진다
        self.assertGreater(longer[0], -4.3)
        self.assertLess(lab.correct_fraction(-10.0), 0.05)

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["frame", "--text", "한"]), 2)
            self.assertEqual(lab.main(["frame", "--format", "8Q1"]), 2)
            self.assertEqual(lab.main(["baud", "--baud", "0"]), 2)
            self.assertEqual(lab.main(["mismatch", "--receive-baud", "-1"]), 2)
            self.assertEqual(lab.main(["mismatch", "--text", ""]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, frame = render_figure("uart-frame-letter-a", lab.FIGURES)
        self.assertIn("데이터(LSB부터) 1 0 0 0 0 0 1 0", frame[1])
        _, sampling = render_figure("receiver-sampling", lab.FIGURES)
        self.assertIn("read 0x41", sampling[1])
        self.assertIn("read 0x81", sampling[2])
        for name in ("serial-vs-parallel", "baud-rate-comparison"):
            render_figure(name, lab.FIGURES)

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Got     0x41 'A'", explorer.readout_lines())
        explorer.sliders["mismatch-percent"].set_val(10.0)
        lines = explorer.readout_lines()
        self.assertIn("Got     0x81 '\\x81'", lines)
        self.assertIn("Stop    ERROR", lines)
        explorer.sliders["mismatch-percent"].set_val(0.0)
        explorer.sliders["parity"].set_val(1.0)
        self.assertIn("Parity  OK", explorer.readout_lines())
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_frame_scene)
        self.assertIn("receiver has read 0/10 bits", scene.show_frame(0)[0])
        self.assertIn("10000010 → 0x41 'A', stop OK", scene.show_frame(lab.ANIMATION_FRAMES - 1)[0])


if __name__ == "__main__":
    unittest.main()
