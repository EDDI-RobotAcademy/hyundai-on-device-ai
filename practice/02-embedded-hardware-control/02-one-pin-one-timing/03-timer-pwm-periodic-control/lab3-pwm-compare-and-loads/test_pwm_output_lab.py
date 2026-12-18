"""Lab 3 도구 테스트: 점검기, 본문 13·14·17·22절 숫자, 소프트웨어·하드웨어 PWM, RC 평균, LED 밝기 모델, 그림·창의 숫자.

실행: python3 -m unittest discover -s lab3-pwm-compare-and-loads -v  (차시 폴더에서)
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

import check_pwm_exercises  # noqa: E402
import pwm_output_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_PWM = '''
import math


def is_whole(value, minimum):
    return not isinstance(value, bool) and isinstance(value, int) and value >= minimum


def is_number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def pwm_levels(period_ticks, compare):
    if not (is_whole(period_ticks, 1) and is_whole(compare, 0)) or compare > period_ticks:
        raise ValueError("ticks")
    return [1 if count < compare else 0 for count in range(period_ticks)]


def pwm_frequency_hertz(counter_hertz, period_ticks):
    if not (is_number(counter_hertz) and counter_hertz > 0 and is_whole(period_ticks, 1)):
        raise ValueError("input")
    return counter_hertz / period_ticks


def servo_duty_percent(pulse_ms, period_ms):
    if not (is_number(pulse_ms) and is_number(period_ms)) or period_ms <= 0 or not 0 <= pulse_ms <= period_ms:
        raise ValueError("input")
    return pulse_ms / period_ms * 100
'''

MUTANTS = (
    ("비교값을 포함한다(<=)", "1 if count < compare else 0", "1 if count <= compare else 0", "pwm_levels"),
    ("주기보다 큰 비교값을 받아들인다", "    if not (is_whole(period_ticks, 1) and is_whole(compare, 0)) or compare > period_ticks:",
     "    if not (is_whole(period_ticks, 1) and is_whole(compare, 0)):", "pwm_levels"),
    ("틱 수를 곱한다", "    return counter_hertz / period_ticks", "    return counter_hertz * period_ticks", "pwm_frequency_hertz"),
    ("비율만 돌려준다(%가 아님)", "    return pulse_ms / period_ms * 100", "    return pulse_ms / period_ms", "servo_duty_percent"),
    ("주기보다 긴 펄스를 받아들인다", "not 0 <= pulse_ms <= period_ms", "not 0 <= pulse_ms", "servo_duty_percent"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "pwm_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_pwm_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_PWM)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"pwm_levels": (10, 10), "pwm_frequency_hertz": (10, 10), "servo_duty_percent": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_pwm_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_PWM)
                results = checked(CORRECT_PWM.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class CompareAndStepsTest(unittest.TestCase):
    def test_lecture_section_13(self) -> None:
        self.assertEqual(lab.pwm_levels(8, 3), [1, 1, 1, 0, 0, 0, 0, 0])
        self.assertEqual(lab.duty_ratio(8, 3), 0.375)
        self.assertEqual(lab.duty_ratio(8, 3, lab.CompareRule.UP_TO), 0.5)
        self.assertEqual(lab.duty_ratio(8, 0, lab.CompareRule.UP_TO), 0.125)       # '<=' 규칙은 0%를 못 낸다
        with self.assertRaises(ValueError):
            lab.pwm_levels(8, 9)

    def test_lecture_section_14_and_22(self) -> None:
        self.assertEqual([lab.pwm_frequency_hertz(1e6, count) for count in (100, 256, 1000)], [10000.0, 3906.25, 1000.0])
        self.assertIn("3,906.25 Hz", lab.steps_report(1e6, [256])[1])
        levels = lab.levels_report()
        self.assertIn("duty = 128 → 50.00%, HIGH   500 µs, 이상적 평균 1.650 V", levels[3])

    def test_servo(self) -> None:
        self.assertEqual([lab.servo_duty_percent(pulse, 20e-3) for pulse in lab.LECTURE_SERVO_PULSES], [5.0, 7.5, 10.0])
        report = lab.servo_report([8])
        self.assertIn("한 단계 78.12 µs → 1.0~2.0ms 사이 12.8단계, 약 14.1°씩", report[4])


class WaveformTest(unittest.TestCase):
    def test_hardware_is_exact_and_software_jitters(self) -> None:
        hardware = lab.hardware_pwm_edges(1000.0, 0.25, 100, 1e6)
        self.assertEqual(float(np.ptp(hardware.periods())), 0.0)
        self.assertTrue(np.allclose(hardware.duties(), 0.25))
        software = lab.software_pwm_edges(1000.0, 0.25, 400, np.random.default_rng(3))
        self.assertGreater(float(np.ptp(software.periods())), 500e-6)
        quiet = lab.software_pwm_edges(1000.0, 0.25, 50, np.random.default_rng(3), mean_delay=0.0)
        self.assertLess(float(np.ptp(quiet.periods())), 1e-3)                        # 끼어드는 작업만 남는다
        self.assertEqual(hardware.level_at(np.array([0.0001, 0.0003])).tolist(), [1, 0])
        fast = lab.software_pwm_edges(15000.0, 0.25, 400, np.random.default_rng(3))      # 끼어드는 작업이 주기보다 길다
        self.assertGreater(float(fast.periods().min()), 0.0)                             # 반복문 하나: 에지 순서는 뒤집히지 않는다
        self.assertTrue(np.all(fast.falling >= fast.rising))

    def test_rc_average(self) -> None:
        low, high = lab.filtered_ripple_volts(3.3, 0.5, 1000.0, 10e-3)
        self.assertAlmostEqual((low + high) / 2, 1.65, places=3)
        self.assertAlmostEqual(high - low, 0.0825, places=3)          # V·D(1−D)·T/τ 근사와 같다
        times = np.linspace(0, 0.1, 50001)
        levels = lab.hardware_pwm_edges(1000.0, 0.5, 101, 1e6).level_at(times)
        trace = lab.filtered_trace(times, levels, 3.3, 10e-3)
        self.assertAlmostEqual(float(trace[-5000:].mean()), 1.65, places=1)
        self.assertEqual(lab.filtered_ripple_volts(3.3, 1.0, 1000.0, 1e-3), (3.3, 3.3))
        quarter = lab.hardware_pwm_edges(1000.0, 0.25, 101, 1e6).level_at(times)          # 50%가 아닌 듀티에서 식과 수치 계산이 같은가
        settled = lab.filtered_trace(times, quarter, 3.3, 1e-3)[-5000:]
        low, high = lab.filtered_ripple_volts(3.3, 0.25, 1000.0, 1e-3)
        self.assertAlmostEqual(float(settled.min()), low, places=2)
        self.assertAlmostEqual(float(settled.max()), high, places=2)

    def test_led_model(self) -> None:
        self.assertAlmostEqual(lab.perceived_lightness_percent(0.5), 76.07, places=2)
        self.assertAlmostEqual(lab.perceived_lightness_percent(1.0), 100.0)
        self.assertAlmostEqual(lab.duty_for_lightness(50), 0.1842, places=4)
        for duty in (0.001, 0.2, 0.9):
            self.assertAlmostEqual(lab.duty_for_lightness(lab.perceived_lightness_percent(duty)), duty)

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["compare", "--compare", "9"]), 2)
            self.assertEqual(lab.main(["steps", "--counts", "0"]), 2)
            self.assertEqual(lab.main(["average", "--duty-percent", "150"]), 2)
            self.assertEqual(lab.main(["average", "--tau-ms", "0"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, compare = render_figure("compare-8-ticks", lab.FIGURES)
        self.assertIn("듀티 37.5%", compare[1])
        _, jitter = render_figure("software-vs-hardware-pwm", lab.FIGURES)
        self.assertIn("흔들림 폭 0 ns", jitter[0])
        _, average = render_figure("instant-vs-average", lab.FIGURES)
        self.assertIn("1.609 ~ 1.691 V", average[2])
        _, led = render_figure("led-perceived-brightness", lab.FIGURES)
        self.assertIn("약 76%", led[1])
        render_figure("frequency-vs-steps", lab.FIGURES)
        render_figure("servo-pulses", lab.FIGURES)

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Ticks/period 1000", explorer.readout_lines())
        self.assertIn("Real duty    25.00 %", explorer.readout_lines())
        explorer.sliders["pwm-hertz"].set_val(15000.0)
        self.assertIn("Ticks/period 67", explorer.readout_lines())
        self.assertIn("Real duty    25.37 %", explorer.readout_lines())                # 67틱으로는 25%를 정확히 못 낸다
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_compare_scene)
        self.assertIn("pin HIGH", scene.show_frame(0)[0])
        self.assertIn("counter 3   >= compare 3 → pin LOW", scene.show_frame(12)[0])
        self.assertIn("9/24 ticks =  37.5 %", scene.show_frame(95)[0])
        full = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_compare_scene, {"compare": 8.0})
        self.assertIn("24/24", full.show_frame(95)[0])


if __name__ == "__main__":
    unittest.main()
