"""Lab 4 도구 테스트: 점검기, 바운스·디바운스 모델, 헤더 핀, 본문 16절 가상 실행, 부팅 중 핀 상태, 그림·창의 숫자.

실행: python3 -m unittest discover -s lab4-bounce-pins-and-boot -v  (차시 폴더에서)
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

import button_exercises  # noqa: E402
import button_system_lab as lab  # noqa: E402
import check_button_exercises  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402
from gpio_model import PullMode  # noqa: E402

CORRECT_BUTTON = '''
from button_exercises import HEADER_PIN_NAMES


def require_levels(levels):
    for level in levels:
        if isinstance(level, bool) or level not in (0, 1):
            raise ValueError("0 or 1")


def count_changes(levels):
    require_levels(levels)
    return sum(1 for index in range(1, len(levels)) if levels[index] != levels[index - 1])


def debounce_levels(levels, stable_samples):
    require_levels(levels)
    if isinstance(stable_samples, bool) or not isinstance(stable_samples, int) or stable_samples < 1:
        raise ValueError("stable_samples")
    if not levels:
        return []
    output = levels[0]
    run = 0
    debounced = []
    for level in levels:
        if level == output:
            run = 0
        else:
            run += 1
            if run >= stable_samples:
                output = level
                run = 0
        debounced.append(output)
    return debounced


def physical_pin_for(bcm_number):
    if isinstance(bcm_number, bool) or not isinstance(bcm_number, int):
        raise ValueError("int")
    for physical, name in HEADER_PIN_NAMES.items():
        if name == f"GPIO{bcm_number}":
            return physical
    raise ValueError("not on the header")
'''

MUTANTS = (
    ("0→1만 센다", "if levels[index] != levels[index - 1])", "if levels[index] > levels[index - 1])", "count_changes"),
    ("연속이 끊겨도 이어서 센다", "        if level == output:\n            run = 0\n        else:", "        if level == output:\n            pass\n        else:",
     "debounce_levels"),
    ("한 번 덜 기다린다", "            if run >= stable_samples:", "            if run >= stable_samples - 1:", "debounce_levels"),
    ("물리 번호 = BCM 번호", "            return physical\n    raise", "            return bcm_number\n    raise", "physical_pin_for"),
    ("문자열·bool을 int()로 바꿔 받아들인다", "        raise ValueError(\"int\")", "        bcm_number = int(bcm_number)",
     "physical_pin_for"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "button_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_button_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_BUTTON)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"count_changes": (9, 9), "debounce_levels": (10, 10), "physical_pin_for": (9, 9)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_button_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_BUTTON)
                results = checked(CORRECT_BUTTON.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))

    def test_exercise_header_matches_tool_header(self) -> None:
        self.assertEqual(button_exercises.HEADER_PIN_NAMES, lab.HEADER_PIN_NAMES)


class HeaderTest(unittest.TestCase):
    def test_lecture_pins(self) -> None:
        self.assertEqual(lab.physical_pin_for(17), 11)
        self.assertEqual(lab.physical_pin_for(27), 13)
        self.assertEqual(lab.pin_name(17), "3V3")
        self.assertEqual(sum(name.startswith("GPIO") for name in lab.HEADER_PIN_NAMES.values()), 28)
        self.assertEqual(len(lab.HEADER_PIN_NAMES), 40)
        for bad in (28, True):
            with self.assertRaises(ValueError):
                lab.physical_pin_for(bad)
        self.assertIn("전원 단락", lab.header_report([], [17])[0])


class BounceTest(unittest.TestCase):
    def test_bounced_signal_settles_to_new_value(self) -> None:
        for seed in range(20):
            signal = lab.bounced_signal((0.1, 0.26), 0.02, np.random.default_rng(seed), 0.4)
            self.assertEqual(int(signal.levels_at(np.array([0.05]))[0]), 1)
            self.assertEqual(int(signal.levels_at(np.array([0.2]))[0]), 0)       # 누름 뒤 바운스가 끝나면 0
            self.assertEqual(signal.final_level(), 1)
            self.assertTrue(np.all(signal.change_times <= 0.26 + 0.02))

    def test_methods_on_lecture_default(self) -> None:
        signal = lab.bounced_signal((0.1, 0.26), 0.005, np.random.default_rng(7), 0.4)
        events = lab.method_events(signal, 0.02, 0.01, 0.03)
        self.assertEqual([len(found) for found in events.values()], [16, 2, 2, 2])
        stable = events["stable 10 ms"]
        self.assertEqual([event.level for event in stable], [0, 1])
        self.assertAlmostEqual(stable[0].time_seconds - 0.1, 0.015, places=9)

    def test_clean_contact_and_long_bounce(self) -> None:
        clean = lab.bounced_signal((0.1, 0.26), 0.0, np.random.default_rng(1), 0.4)
        self.assertEqual(len(lab.raw_events(clean)), 2)
        rates = lab.monte_carlo(0.04, 0.02, 0.01, 0.03, trials=50)
        self.assertEqual(rates["raw"][0], 1.0)
        self.assertGreater(rates["lockout"][1], 0.0)        # 40ms 바운스 > 30ms 무시: 마지막 값을 놓치는 경우가 생긴다
        self.assertEqual(rates["stable"][1], 0.0)

    def test_virtual_run(self) -> None:
        lecture = lab.virtual_button_led(True, 0.03, 0.025)
        self.assertEqual(len(lecture.led_on_times), 2)
        self.assertFalse(lecture.led_is_on(1.19))
        self.assertTrue(lecture.led_is_on(0.3))
        no_debounce = lab.virtual_button_led(True, None, 0.025)
        self.assertGreater(len(no_debounce.led_on_times), 2)
        wrong = lab.virtual_button_led(False, 0.03, 0.025)
        self.assertEqual(wrong.events, [])
        self.assertIn("pull_up=False", lab.virtual_run_report(False, 0.03, 0.025)[2])


class BootTest(unittest.TestCase):
    def test_default_pin_volts(self) -> None:
        self.assertEqual(lab.default_pin_volts(PullMode.UP, None), 3.3)
        self.assertAlmostEqual(lab.default_pin_volts(PullMode.UP, 10e3), 0.55)
        self.assertEqual(lab.default_pin_volts(PullMode.NONE, 10e3), 0.0)
        self.assertIsNone(lab.default_pin_volts(PullMode.NONE, None))
        self.assertIn("모터가 켜진다", lab.boot_report(PullMode.UP, None)[2])
        self.assertIn("550 mV", lab.boot_report(PullMode.UP, 10e3)[2])
        self.assertIn("정해지지 않는다", lab.boot_report(PullMode.NONE, None)[2])
        trace = lab.boot_trace(np.array([1.0, 4.0, 6.0]), PullMode.UP, None)
        self.assertEqual(trace.tolist(), [3.3, 0.0, 3.3])

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["header", "--bcm", "28"]), 2)
            self.assertEqual(lab.main(["bounce", "--sample-ms", "0"]), 2)
            self.assertEqual(lab.main(["boot", "--external-pull-down-ohms", "-1"]), 2)
            with self.assertRaises(SystemExit):
                lab.main(["boot", "--internal-pull", "sideways"])


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, bounce = render_figure("contact-bounce", lab.FIGURES)
        self.assertIn("사건 16번", bounce[1])
        _, header = render_figure("header-map", lab.FIGURES)
        self.assertEqual(header[0], "BCM GPIO17 → 물리 11번")
        _, virtual = render_figure("virtual-button-led", lab.FIGURES)
        self.assertIn("LED가 켜진 횟수 2번", virtual[0])
        _, boot = render_figure("boot-glitch", lab.FIGURES)
        self.assertIn("550 mV", boot[3])

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("  raw     16", explorer.readout_lines())
        self.assertIn("  stable   2", explorer.readout_lines())
        explorer.sliders["bounce-ms"].set_val(0.0)
        self.assertIn("  raw      2", explorer.readout_lines())
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_virtual_pi_scene)
        self.assertIn("LED off", scene.show_frame(0)[0])
        self.assertIn("finger DOWN", scene.show_frame(30)[0])
        self.assertIn("LED ON", scene.show_frame(30)[0])
        self.assertIn("accepted  4", scene.show_frame(119)[0])


if __name__ == "__main__":
    unittest.main()
