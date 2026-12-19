"""Lab 1 도구 테스트: 점검기, 모드 규칙, 시프트 레지스터 맞바꿈, 모드가 같을 때·다를 때 읽은 값, 전송 시간, 그림·창.

실행: python3 -m unittest discover -s lab1-spi-signals-and-modes -v  (차시 폴더에서)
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

import check_mode_exercises  # noqa: E402
import spi_mode_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_MODE = '''
def require_mode(mode):
    if isinstance(mode, bool) or not isinstance(mode, int) or not 0 <= mode <= 3:
        raise ValueError("mode 0..3")


def mode_settings(mode):
    require_mode(mode)
    return (mode >> 1, mode & 1)


def sample_edge(mode):
    clock_polarity, clock_phase = mode_settings(mode)
    return "rising" if clock_polarity == clock_phase else "falling"


def wire_time_microseconds(clock_hertz, byte_count):
    if isinstance(clock_hertz, bool) or not isinstance(clock_hertz, (int, float)) or not clock_hertz > 0:
        raise ValueError("clock")
    if isinstance(byte_count, bool) or not isinstance(byte_count, int) or byte_count < 1:
        raise ValueError("bytes")
    return byte_count * 8 / clock_hertz * 1_000_000
'''

MUTANTS = (
    ("CPOL과 CPHA 자리를 바꾼다", "return (mode >> 1, mode & 1)", "return (mode & 1, mode >> 1)", "mode_settings"),
    ("모드 4를 받아 준다", "not 0 <= mode <= 3", "not 0 <= mode <= 4", "mode_settings"),
    ("CPHA만 본다", 'return "rising" if clock_polarity == clock_phase else "falling"',
     'return "rising" if clock_phase == 0 else "falling"', "sample_edge"),
    ("CPOL만 본다", 'return "rising" if clock_polarity == clock_phase else "falling"',
     'return "rising" if clock_polarity == 0 else "falling"', "sample_edge"),
    ("바이트를 비트로 바꾸지 않는다", "return byte_count * 8 / clock_hertz * 1_000_000", "return byte_count / clock_hertz * 1_000_000",
     "wire_time_microseconds"),
    ("초 단위로 돌려준다", "return byte_count * 8 / clock_hertz * 1_000_000", "return byte_count * 8 / clock_hertz",
     "wire_time_microseconds"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "mode_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_mode_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_MODE)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"mode_settings": (10, 10), "sample_edge": (10, 10), "wire_time_microseconds": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_mode_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_MODE)
                results = checked(CORRECT_MODE.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ModeTest(unittest.TestCase):
    def test_section_06_table(self) -> None:
        table = [(mode.clock_polarity, mode.clock_phase, mode.sample_edge()) for mode in lab.MODES]
        self.assertEqual(table, [(0, 0, lab.Edge.RISING), (0, 1, lab.Edge.FALLING), (1, 0, lab.Edge.FALLING), (1, 1, lab.Edge.RISING)])
        self.assertEqual(lab.edge_directions(lab.MODES[2], 1), [lab.Edge.FALLING, lab.Edge.RISING])
        for bad in (4, -1, True, 1.0):
            with self.assertRaises(ValueError):
                lab.SpiMode(bad)

    def test_shift_registers_swap_after_eight_clocks(self) -> None:
        steps = lab.shift_register_steps(0b10101100, 0x69)
        self.assertEqual(len(steps), 9)
        self.assertEqual(steps[0], (0xAC, 0x69))
        self.assertEqual(steps[1], (0b01011000, 0b11010011))
        self.assertEqual(steps[-1], (0x69, 0xAC))

    def test_same_mode_receives_every_byte_cleanly(self) -> None:
        for mode in lab.MODES:
            for value in range(256):
                result = lab.exchange(value, 255 - value, mode, mode)
                self.assertEqual((result.peripheral_received.value(), result.controller_received.value()), (value, 255 - value))
                self.assertEqual(result.peripheral_received.boundary_reads() + result.controller_received.boundary_reads(), 0)

    def test_mismatch_shifts_or_reads_at_the_edge(self) -> None:
        shifted = lab.exchange(0xAC, 0x69, lab.MODES[3], lab.MODES[0])
        self.assertEqual(shifted.controller_received.bits_text(), "1101001?")       # 한 비트씩 밀림 (본문 22절 사례 C)
        self.assertIs(shifted.controller_verdict(), lab.Verdict.WRONG)
        self.assertIs(shifted.peripheral_verdict(), lab.Verdict.CORRECT)
        late = lab.exchange(0xAC, 0x69, lab.MODES[0], lab.MODES[1])
        self.assertEqual(late.controller_received.bits_text(), "?0110100")
        self.assertIs(late.peripheral_verdict(), lab.Verdict.BOUNDARY)
        racing = lab.exchange(0xAC, 0x69, lab.MODES[0], lab.MODES[2])
        self.assertEqual(racing.controller_received.value(), 0x69)
        self.assertIs(racing.controller_verdict(), lab.Verdict.BOUNDARY)
        self.assertEqual(lab.drive_line([1, 0], lab.MODES[1], lab.edge_directions(lab.MODES[1], 2))[0], None)  # CPHA 1: 첫 에지 전에는 없음

    def test_wire_time(self) -> None:
        self.assertAlmostEqual(lab.wire_time(1e6, 3), 24e-6)
        self.assertAlmostEqual(lab.wire_time(500e3, 3), 48e-6)
        self.assertIn("24 µs", lab.wire_time_report([1e6], [3])[1])

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["exchange", "--send", "0x100"]), 2)
            self.assertEqual(lab.main(["mismatch", "--reply", "abc"]), 2)
            self.assertEqual(lab.main(["wire-time", "--bytes", "0"]), 2)
            self.assertEqual(lab.main(["wire-time", "--clock-hertz", "0"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, waveform = render_figure("mode0-waveform", lab.FIGURES)
        self.assertIn("10101100", waveform[0])
        _, matrix = render_figure("mode-mismatch-matrix", lab.FIGURES)
        self.assertIn("1101001?", matrix[1])
        for name in ("spi-four-signals", "full-duplex-exchange", "four-modes", "wire-time-vs-clock"):
            render_figure(name, lab.FIGURES)

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Controller got 0x69", explorer.readout_lines())
        explorer.sliders["controller-mode"].set_val(3.0)
        lines = explorer.readout_lines()
        self.assertIn("Controller got ??", lines)
        self.assertIn("Peripheral got 0xAC", lines)
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_exchange_scene)
        self.assertIn("0/8 bits", scene.show_frame(0)[0])
        self.assertIn("controller 0x69, peripheral 0xAC", scene.show_frame(lab.ANIMATION_FRAMES - 1)[0])
        mode_three = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_exchange_scene, {"mode": 3.0})
        self.assertIn("the two bytes swapped", mode_three.show_frame(lab.ANIMATION_FRAMES - 1)[0])


if __name__ == "__main__":
    unittest.main()
