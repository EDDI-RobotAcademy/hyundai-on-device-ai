"""Lab 1 도구 테스트: 점검기, 논리 레벨·결합 잡음 계산, 떠 있는 핀 시뮬레이션, 그림·슬라이더 창·애니메이션의 숫자.

실행: python3 -m unittest discover -s lab1-input-levels-and-floating -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_level_exercises  # noqa: E402
import gpio_model  # noqa: E402
import input_lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402
from gpio_model import PinCondition, PullMode  # noqa: E402

CORRECT_LEVEL = '''
import math


def require_finite(*values):
    for value in values:
        if isinstance(value, bool) or not math.isfinite(value):
            raise ValueError("finite number")


def logic_level(volts, input_low_maximum, input_high_minimum):
    require_finite(volts, input_low_maximum, input_high_minimum)
    if not input_low_maximum < input_high_minimum:
        raise ValueError("VIL < VIH")
    if volts <= input_low_maximum:
        return 0
    if volts >= input_high_minimum:
        return 1
    return None


def coupled_amplitude_volts(source_peak_volts, coupling_farads, node_farads):
    require_finite(source_peak_volts, coupling_farads, node_farads)
    if source_peak_volts < 0 or coupling_farads < 0 or node_farads <= 0:
        raise ValueError("range")
    return source_peak_volts * coupling_farads / (coupling_farads + node_farads)


def noise_margins_volts(output_high_minimum, output_low_maximum, input_high_minimum, input_low_maximum):
    require_finite(output_high_minimum, output_low_maximum, input_high_minimum, input_low_maximum)
    if not output_low_maximum < output_high_minimum or not input_low_maximum < input_high_minimum:
        raise ValueError("order")
    return (output_high_minimum - input_high_minimum, input_low_maximum - output_low_maximum)
'''

MUTANTS = (
    ("경계를 보장되지 않음으로 본다", "    if volts <= input_low_maximum:", "    if volts < input_low_maximum:", "logic_level"),
    ("가운데를 0으로 뭉갠다", "    return None\n", "    return 0\n", "logic_level"),
    ("Cc / C로 나눈다", "    return source_peak_volts * coupling_farads / (coupling_farads + node_farads)",
     "    return source_peak_volts * coupling_farads / node_farads", "coupled_amplitude_volts"),
    ("음의 여유를 0으로 숨긴다",
     "    return (output_high_minimum - input_high_minimum, input_low_maximum - output_low_maximum)",
     "    return (max(0.0, output_high_minimum - input_high_minimum), input_low_maximum - output_low_maximum)",
     "noise_margins_volts"),
    ("여유 순서를 바꾼다",
     "    return (output_high_minimum - input_high_minimum, input_low_maximum - output_low_maximum)",
     "    return (input_low_maximum - output_low_maximum, output_high_minimum - input_high_minimum)",
     "noise_margins_volts"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "level_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_level_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_LEVEL)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"logic_level": (11, 11), "coupled_amplitude_volts": (10, 10), "noise_margins_volts": (9, 9)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_level_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_LEVEL)
                results = checked(CORRECT_LEVEL.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ModelTest(unittest.TestCase):
    def test_logic_levels(self) -> None:
        self.assertEqual([gpio_model.logic_level(volts) for volts in (0.0, 0.8, 1.65, 2.0, 3.3)], [0, 0, None, 1, 1])
        self.assertEqual(gpio_model.level_text(None), "보장되지 않음")
        with self.assertRaises(ValueError):
            gpio_model.logic_level(1.0, 2.0, 0.8)
        with self.assertRaises(ValueError):
            gpio_model.logic_level(True)

    def test_coupling_numbers(self) -> None:
        self.assertAlmostEqual(gpio_model.coupled_ripple_volts(None), gpio_model.MAINS_PEAK_VOLTS * 0.1 / 10.1)
        self.assertAlmostEqual(gpio_model.coupled_ripple_volts(10e3) * 1e6, 117.3, places=1)
        self.assertLess(gpio_model.coupled_ripple_volts(10e3), gpio_model.coupled_ripple_volts(1e6))
        self.assertEqual(gpio_model.coupled_ripple_volts(10e3, coupling_farads=0.0), 0.0)
        with self.assertRaises(ValueError):
            gpio_model.coupled_ripple_volts(0.0)

    def test_pin_trace_stays_between_rails(self) -> None:
        elapsed = np.linspace(0, 0.05, 500)
        floating = gpio_model.pin_voltage_trace(elapsed, PinCondition(PullMode.NONE))
        self.assertAlmostEqual(float(floating.min()), 0.0)
        self.assertAlmostEqual(float(floating.max()), 3.3)
        pulled = gpio_model.pin_voltage_trace(elapsed, PinCondition(PullMode.UP))
        self.assertGreater(float(pulled.min()), 3.29)
        with self.assertRaises(ValueError):
            PullMode.from_slider(3.0)

    def test_reads_in_band_are_random_but_reproducible(self) -> None:
        first = input_lab.simulated_reads(PinCondition(PullMode.NONE), 0.8, 2.0)
        second = input_lab.simulated_reads(PinCondition(PullMode.NONE), 0.8, 2.0)
        np.testing.assert_array_equal(first[2], second[2])
        self.assertGreater(int(np.count_nonzero(first[3])), 0)
        self.assertEqual(input_lab.false_presses(np.array([1, 0, 0, 1, 0])), 2)


class ReportTest(unittest.TestCase):
    def test_reports(self) -> None:
        lines = input_lab.level_report([1.65, 2.5], 0.8, 2.0)
        self.assertEqual(lines[1], " 1.65 V: 보장되지 않음")
        self.assertEqual(lines[2], "  2.5 V: HIGH (1)")
        coupling = input_lab.coupling_report([10e3, 1e9], 0.1e-12, 10e-12)
        self.assertIn("3.08 V → 레일에서 레일까지", coupling[1])
        self.assertIn("117.3 µV", coupling[2])
        self.assertIn("잘못 읽힐 수 있다", coupling[3])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(input_lab.main(["level", "--volts", "1", "--vil", "2", "--vih", "1"]), 2)
            self.assertEqual(input_lab.main(["coupling", "--node-picofarads", "0"]), 2)


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, floating = render_figure("floating-vs-pulled", input_lab.FIGURES)
        self.assertIn("50번 읽어 0이 25번, 1이 25번, 값이 바뀐 횟수 5", floating[0])
        self.assertIn("0이 0번, 1이 50번, 값이 바뀐 횟수 0", floating[1])
        _, ripple = render_figure("ripple-vs-resistance", input_lab.FIGURES)
        self.assertIn("약 127 MΩ", ripple[-1])
        _, levels = render_figure("logic-levels", input_lab.FIGURES)
        self.assertEqual(levels[4], " 1.65 V: 보장되지 않음")
        _, paths = render_figure("input-vs-output", input_lab.FIGURES)
        self.assertEqual(len(paths), 3)


class ExplorerAndAnimationTest(unittest.TestCase):
    def test_explorer_sliders(self) -> None:
        explorer = snapshot_explorer(input_lab.EXPLORE_TITLE, 2, input_lab.EXPLORE_CONTROLS, input_lab.redraw_explorer)
        self.assertIn("Ripple     3.08 V peak", explorer.readout_lines())
        self.assertIn("Changes    5", explorer.readout_lines())
        explorer.sliders["pull"].set_val(1.0)
        self.assertIn("Changes    0", explorer.readout_lines())
        self.assertIn("  ones     50", explorer.readout_lines())
        explorer.sliders["resistance-exponent"].set_val(9.0)
        explorer.sliders["coupling-picofarads"].set_val(1.0)
        self.assertNotIn("Changes    0", explorer.readout_lines())

    def test_animation_counts_false_presses(self) -> None:
        scene = snapshot_scene(input_lab.ANIMATION_TITLE, input_lab.ANIMATION_CONTROLS, input_lab.build_floating_scene)
        last = scene.show_frame(scene.frame_count - 1)
        self.assertIn("false 'presses'   3", last[1])
        self.assertIn("false 'presses'   0", last[2])
        with self.assertRaises(ValueError):
            scene.show_frame(scene.frame_count)
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(input_lab.main(["animate"]), 3)
        self.assertIn("animate --save", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
