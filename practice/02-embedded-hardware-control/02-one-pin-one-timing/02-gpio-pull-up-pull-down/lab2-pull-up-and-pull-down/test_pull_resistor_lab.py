"""Lab 2 도구 테스트: 점검기, 버튼 회로 계산, 저항값 비교, 그림·슬라이더 창·애니메이션의 숫자.

실행: python3 -m unittest discover -s lab2-pull-up-and-pull-down -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_pull_exercises  # noqa: E402
import pull_resistor_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402
from gpio_model import PullMode, pin_volts, pressed_current_amps, rise_time_seconds  # noqa: E402

CORRECT_PULL = '''
import math


def require_number(*values):
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("finite number")


def pull_current_amps(supply_volts, resistance_ohms):
    require_number(supply_volts, resistance_ohms)
    if supply_volts < 0 or resistance_ohms <= 0:
        raise ValueError("range")
    return supply_volts / resistance_ohms


def rise_time_seconds(resistance_ohms, capacitance_farads, supply_volts, threshold_volts):
    require_number(resistance_ohms, capacitance_farads, supply_volts, threshold_volts)
    if resistance_ohms <= 0 or capacitance_farads <= 0 or supply_volts <= 0:
        raise ValueError("range")
    if not 0 < threshold_volts < supply_volts:
        raise ValueError("threshold")
    return resistance_ohms * capacitance_farads * math.log(supply_volts / (supply_volts - threshold_volts))


def button_pressed(level, active_low):
    if type(level) is not int or level not in (0, 1):
        raise ValueError("level 0 or 1")
    if type(active_low) is not bool:
        raise ValueError("active_low bool")
    return level == 0 if active_low else level == 1
'''

MUTANTS = (
    ("V × R", "    return supply_volts / resistance_ohms", "    return supply_volts * resistance_ohms", "pull_current_amps"),
    ("저항 0을 받아들인다", "    if supply_volts < 0 or resistance_ohms <= 0:", "    if supply_volts < 0 or resistance_ohms < 0:",
     "pull_current_amps"),
    ("ln을 빠뜨린다", "    return resistance_ohms * capacitance_farads * math.log(supply_volts / (supply_volts - threshold_volts))",
     "    return resistance_ohms * capacitance_farads", "rise_time_seconds"),
    ("문턱/전원 비율을 쓴다",
     "    return resistance_ohms * capacitance_farads * math.log(supply_volts / (supply_volts - threshold_volts))",
     "    return resistance_ohms * capacitance_farads * math.log(supply_volts / threshold_volts)", "rise_time_seconds"),
    ("극성을 무시한다", "    return level == 0 if active_low else level == 1", "    return level == 0", "button_pressed"),
    ("bool level을 받아들인다", "    if type(level) is not int or level not in (0, 1):", "    if level not in (0, 1):",
     "button_pressed"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "pull_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_pull_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_PULL)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"pull_current_amps": (11, 11), "rise_time_seconds": (10, 10), "button_pressed": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_pull_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_PULL)
                results = checked(CORRECT_PULL.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class CircuitTest(unittest.TestCase):
    def test_lecture_numbers(self) -> None:
        self.assertAlmostEqual(pressed_current_amps(PullMode.UP, 10e3), 0.00033)
        self.assertEqual(pressed_current_amps(PullMode.NONE, 10e3), 0.0)
        self.assertEqual(pin_volts(PullMode.UP, False, 10e3), 3.3)
        self.assertEqual(pin_volts(PullMode.UP, True, 10e3), 0.0)
        self.assertEqual(pin_volts(PullMode.DOWN, True, 10e3), 3.3)
        self.assertIsNone(pin_volts(PullMode.NONE, False, 10e3))
        self.assertAlmostEqual(pin_volts(PullMode.UP, False, 1e6, 1e-6), 2.3)
        self.assertEqual(pin_volts(PullMode.UP, False, 10e6, 1e-6), 0.0)
        self.assertAlmostEqual(rise_time_seconds(10e3, 50e-12, 2.0) * 1e9, 465.8, places=1)
        with self.assertRaises(ValueError):
            rise_time_seconds(10e3, 50e-12, 3.3)

    def test_meaning(self) -> None:
        self.assertTrue(lab.is_pressed(PullMode.UP, 0))
        self.assertFalse(lab.is_pressed(PullMode.DOWN, 0))
        self.assertTrue(lab.is_pressed(PullMode.NONE, 0))
        self.assertIsNone(lab.is_pressed(PullMode.UP, None))
        with self.assertRaises(ValueError):
            lab.driven_pin_volts(PullMode.NONE, False, 10e3)

    def test_reports(self) -> None:
        up = lab.button_report(PullMode.UP, 10e3, 0.0)
        self.assertEqual(up[2], "  누름  : 핀 0 V → LOW (0) → pressed, 저항 전류 330 µA")
        self.assertIn("이론상 33 A", up[4])
        floating = lab.button_report(PullMode.NONE, 10e3, 0.0)
        self.assertIn("정해지지 않음 (플로팅)", floating[1])
        self.assertIn("→ pressed", floating[2])
        choose = lab.choose_report([10e3, 1e6, 10e6], 50e-12, 1e-6)
        self.assertIn("뗀 뒤 HIGH까지  468.1 ns", choose[1])     # 누설 1µA: 3.29V를 향해 충전
        self.assertIn("뗀 상태   2.3 V", choose[2])
        self.assertIn("뗀 뒤 HIGH까지  101.8 µs", choose[2])     # 50µs × ln(2.3 / 0.3)
        self.assertIn("도달 못함", choose[3])
        self.assertIn("465.8 ns", lab.choose_report([10e3], 50e-12, 0.0)[1])
        self.assertAlmostEqual(lab.recovery_seconds(PullMode.DOWN, 10e3, 50e-12, 0.0), 10e3 * 50e-12 * math.log(3.3 / 0.8))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["button", "--resistance-ohms", "0"]), 2)
            self.assertEqual(lab.main(["choose", "--capacitance-picofarads", "0"]), 2)
            with self.assertRaises(SystemExit):
                lab.main(["button", "--pull", "sideways"])


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, circuits = render_figure("pull-up-pull-down", lab.FIGURES)
        self.assertEqual(len(circuits), 6)
        _, current = render_figure("pressed-current", lab.FIGURES)
        self.assertEqual(current[2], "10 kΩ: 330 µA")
        _, tradeoff = render_figure("resistor-tradeoff", lab.FIGURES)
        self.assertIn("1 MΩ", tradeoff[3])
        _, internal = render_figure("internal-vs-external", lab.FIGURES)
        self.assertEqual(internal[3], "50 kΩ: τ = 2.5 µs, VIH까지 2.329 µs")
        _, meaning = render_figure("active-low-meaning", lab.FIGURES)
        self.assertIn("Active-Low", meaning[0])


class ExplorerAndAnimationTest(unittest.TestCase):
    def test_explorer_sliders(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("  current  330 µA", explorer.readout_lines())
        self.assertIn("  after    465.8 ns", explorer.readout_lines())
        explorer.sliders["pull"].set_val(2.0)
        self.assertIn("Pull       down (Active-High)", explorer.readout_lines())
        explorer.sliders["pull"].set_val(1.0)
        explorer.sliders["resistance-exponent"].set_val(7.0)
        explorer.sliders["leakage-microamps"].set_val(1.0)
        self.assertIn("  after    never (leakage)", explorer.readout_lines())
        self.assertIn("  meaning  pressed", explorer.readout_lines())

    def test_press_release_trace(self) -> None:
        elapsed = np.array([0.0, 1.0, 2.0, 2.0 + 5e-7])
        trace = lab.press_release_trace(PullMode.UP, 10e3, 50e-12, 0.0, elapsed, 0.5, 2.0)
        self.assertEqual(list(trace[:3]), [3.3, 0.0, 0.0])
        self.assertAlmostEqual(float(trace[3]), 3.3 * (1 - np.exp(-1)))

    def test_animation_frames(self) -> None:
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_button_scene)
        self.assertIn("button released   GPIO17 3.3 V → reads 1   is_pressed False", scene.show_frame(0)[0])
        self.assertIn("button PRESSED    GPIO17 0.0 V → reads 0   is_pressed True   resistor current 330 µA", scene.show_frame(40)[0])
        down = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_button_scene, {"pull": 2.0})
        self.assertIn("GPIO17 3.3 V → reads 1   is_pressed True", down.show_frame(40)[0])
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(lab.main(["animate"]), 3)
        self.assertIn("animate --save", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
