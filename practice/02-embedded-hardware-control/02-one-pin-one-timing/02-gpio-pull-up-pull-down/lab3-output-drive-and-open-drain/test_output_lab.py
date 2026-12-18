"""Lab 3 도구 테스트: 점검기, LED·분압·공유선·출력 충돌 계산, 그림·슬라이더 창·애니메이션의 숫자.

실행: python3 -m unittest discover -s lab3-output-drive-and-open-drain -v  (차시 폴더에서)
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

import check_output_exercises  # noqa: E402
import output_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_OUTPUT = '''
import math


def require_number(*values):
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("finite number")


def led_current_amps(supply_volts, forward_volts, resistance_ohms):
    require_number(supply_volts, forward_volts, resistance_ohms)
    if supply_volts <= 0 or forward_volts <= 0 or resistance_ohms <= 0:
        raise ValueError("range")
    if forward_volts >= supply_volts:
        return 0.0
    return (supply_volts - forward_volts) / resistance_ohms


def divider_output_volts(input_volts, top_ohms, bottom_ohms):
    require_number(input_volts, top_ohms, bottom_ohms)
    if input_volts < 0 or top_ohms <= 0 or bottom_ohms <= 0:
        raise ValueError("range")
    return input_volts * bottom_ohms / (top_ohms + bottom_ohms)


def open_drain_line_level(pulls_low):
    for pulling in pulls_low:
        if not isinstance(pulling, bool):
            raise ValueError("bool")
    return 0 if any(pulls_low) else 1
'''

MUTANTS = (
    ("Vf를 빼지 않는다", "    return (supply_volts - forward_volts) / resistance_ohms", "    return supply_volts / resistance_ohms",
     "led_current_amps"),
    ("음수 전류를 돌려준다", "    if forward_volts >= supply_volts:\n        return 0.0\n", "", "led_current_amps"),
    ("위 저항 비율", "    return input_volts * bottom_ohms / (top_ohms + bottom_ohms)",
     "    return input_volts * top_ohms / (top_ohms + bottom_ohms)", "divider_output_volts"),
    ("wired-OR로 착각", "    return 0 if any(pulls_low) else 1", "    return 0 if pulls_low and all(pulls_low) else 1",
     "open_drain_line_level"),
    ("정수를 받아들인다", "        if not isinstance(pulling, bool):", "        if pulling not in (True, False):",
     "open_drain_line_level"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "output_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_output_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_OUTPUT)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"led_current_amps": (11, 11), "divider_output_volts": (10, 10), "open_drain_line_level": (9, 9)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_output_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_OUTPUT)
                results = checked(CORRECT_OUTPUT.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class CalculationTest(unittest.TestCase):
    def test_lecture_and_assumed_numbers(self) -> None:
        self.assertAlmostEqual(lab.led_current_amps(3.3, 2.0, 330.0) * 1e3, 3.939, places=3)
        self.assertEqual(lab.led_current_amps(3.3, 3.4, 330.0), 0.0)
        self.assertAlmostEqual(lab.divider_output_volts(5.0, 10e3, 15e3), 3.0)
        self.assertAlmostEqual(lab.divider_source_ohms(10e3, 15e3), 6e3)
        self.assertAlmostEqual(lab.bus_rise_seconds(10e3, 100e-12), 1e-6 * math.log(7 / 3))
        self.assertAlmostEqual(lab.contention_amps(30.0), 0.055)
        self.assertEqual(lab.open_drain_level([False, False]), 1)
        self.assertEqual(lab.open_drain_level([True, False]), 0)
        with self.assertRaises(ValueError):
            lab.open_drain_level([1])

    def test_shared_line(self) -> None:
        elapsed = np.array([0.0, 1e-6, 1e-6 + 4.7e-7])     # 1µs에 당기고 있다가 놓는다 → τ(0.47µs) 뒤 63.2%
        line = lab.shared_line_volts(elapsed, np.array([False, True, False]), 4.7e3, 100e-12)
        self.assertEqual(line[0], 3.3)
        self.assertEqual(line[1], 0.0)
        self.assertAlmostEqual(float(line[2]) / 3.3, 1 - math.exp(-1), places=6)
        floating = lab.shared_line_volts(elapsed, np.array([False, True, False]), None, 100e-12)
        self.assertTrue(math.isnan(float(floating[0])))
        self.assertEqual(floating[1], 0.0)

    def test_reports(self) -> None:
        self.assertEqual(lab.led_report([330.0], 2.0, 0.0, 16e-3)[1], "  330 Ω:  3.939 mA (한계 안)")
        self.assertIn("핀 한계 초과", lab.led_report([47.0], 2.0, 0.0, 16e-3)[1])
        self.assertIn("켜지지 않음", lab.led_report([330.0], 3.3, 0.0, 16e-3)[1])
        self.assertIn("τ 60 ns", lab.divider_report(5.0, 10e3, 15e3, 10e-12)[2])
        self.assertIn("3.3V를 넘는다", lab.divider_report(5.0, 10e3, 20e3, 10e-12)[1])
        bus = lab.bus_report([4.7e3], 100e-12)
        self.assertEqual(bus[2], "풀업  4.7 kΩ:  398.2 ns → Standard(1000ns) 만족, Fast(300ns) 초과")
        self.assertIn("55 mA", lab.contention_report(30.0)[1])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["led", "--resistances", "0"]), 2)
            self.assertEqual(lab.main(["divider", "--pin-picofarads", "0"]), 2)
            self.assertEqual(lab.main(["contention", "--driver-ohms", "0"]), 2)


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, led = render_figure("led-current", lab.FIGURES)
        self.assertEqual(led[0], "본문 11절: (3.3 - 2.0) / 330 = 3.939 mA")
        self.assertIn("3.611 mA", led[1])
        _, bus = render_figure("shared-bus", lab.FIGURES)
        self.assertIn("152.5 ns", bus[2])
        _, divider = render_figure("five-volt-input", lab.FIGURES)
        self.assertIn("600 ns", divider[-1])
        _, outputs = render_figure("push-pull-vs-open-drain", lab.FIGURES)
        self.assertIn("398.2 ns", outputs[1])
        _, loads = render_figure("load-needs-driver", lab.FIGURES)
        self.assertEqual(len(loads), 3)


class ExplorerAndAnimationTest(unittest.TestCase):
    def test_explorer_sliders(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Current    3.939 mA", explorer.readout_lines())
        self.assertIn("  Fast     OK (300 ns)", explorer.readout_lines())
        explorer.sliders["led-ohms"].set_val(47.0)
        self.assertIn("  vs 16 mA TOO MUCH (assumed)", explorer.readout_lines())
        explorer.sliders["pull-up-kilohms"].set_val(10.0)
        self.assertIn("  Fast     too slow (300 ns)", explorer.readout_lines())
        explorer.sliders["bus-picofarads"].set_val(200.0)
        self.assertIn("  Standard too slow (1000 ns)", explorer.readout_lines())

    def test_animation_frames(self) -> None:
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_bus_scene)
        self.assertIn("A lets go    B lets go    → logic 1   line 3.30 V", scene.show_frame(0)[0])
        self.assertIn("B pulls LOW   → logic 0   line 0.00 V", scene.show_frame(50)[0])
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(lab.main(["animate"]), 3)
        self.assertIn("animate --save", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
