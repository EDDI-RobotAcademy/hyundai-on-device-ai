"""Lab 4 도구 테스트: 점검기, 부하 계산, 그림·슬라이더 창의 숫자를 확인한다.

실행: python3 -m unittest discover -s lab4-what-the-load-reads -v  (차시 폴더에서)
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

import check_load_exercises  # noqa: E402
import load_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_LOAD = '''
import math


def led_current_amperes(supply_volts, forward_volts, resistance_ohms):
    for value in (supply_volts, forward_volts, resistance_ohms):
        if not math.isfinite(value):
            raise ValueError("not finite")
    if resistance_ohms <= 0:
        raise ValueError("resistance")
    if supply_volts <= forward_volts:
        raise ValueError("no current in this model")
    return (supply_volts - forward_volts) / resistance_ohms


def servo_duty_percent(pulse_seconds, period_seconds):
    if not math.isfinite(period_seconds) or period_seconds <= 0:
        raise ValueError("period")
    if not math.isfinite(pulse_seconds) or not 0 <= pulse_seconds <= period_seconds:
        raise ValueError("pulse")
    return pulse_seconds / period_seconds * 100


def duty_for_temperature(celsius):
    if not math.isfinite(celsius):
        raise ValueError("sensor value missing")
    if celsius < 26.0:
        return 0.0
    if celsius < 30.0:
        return 0.25
    if celsius < 35.0:
        return 0.50
    return 0.80
'''

MUTANTS = (
    ("순방향 전압을 빼지 않는다", "    return (supply_volts - forward_volts) / resistance_ohms",
     "    return supply_volts / resistance_ohms", "led_current_amperes"),
    ("전압이 모자라도 계산한다", "    if supply_volts <= forward_volts:", "    if supply_volts < forward_volts:", "led_current_amperes"),
    ("주기와 펄스를 뒤집는다", "    return pulse_seconds / period_seconds * 100", "    return period_seconds / pulse_seconds * 100",
     "servo_duty_percent"),
    ("펄스가 주기보다 길어도 받는다", "not 0 <= pulse_seconds <= period_seconds", "not 0 <= pulse_seconds", "servo_duty_percent"),
    ("경계를 아래 단계로 둔다", "    if celsius < 26.0:", "    if celsius <= 26.0:", "duty_for_temperature"),
    ("센서 오류를 0%로 숨긴다", "        raise ValueError(\"sensor value missing\")", "        return 0.0", "duty_for_temperature"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "load_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_load_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_LOAD)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"led_current_amperes": (9, 9), "servo_duty_percent": (10, 10), "duty_for_temperature": (11, 11)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_load_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_LOAD)
                results = checked(CORRECT_LOAD.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ReportTest(unittest.TestCase):
    def test_led_and_servo(self) -> None:
        self.assertEqual(load_lab.led_report(3.3, 2.0, 330.0, [50.0])[:2],
                         ["ON 동안 I = (3.3 - 2) / 330 = 3.94 mA, 저항 전력 5.12 mW", "듀티 50%: ON일 때 3.94 mA, 평균 1.97 mA"])
        self.assertEqual(load_lab.servo_report([1.0, 1.5, 2.0])[:3],
                         ["1 ms / 20 ms → 듀티비 5%, 평균 0.165 V, 서보(가정) 0°",
                          "1.5 ms / 20 ms → 듀티비 7.5%, 평균 0.2475 V, 서보(가정) 90°",
                          "2 ms / 20 ms → 듀티비 10%, 평균 0.33 V, 서보(가정) 180°"])
        for call in (lambda: load_lab.led_report(2.0, 2.0, 330.0, [50.0]), lambda: load_lab.servo_report([25.0]),
                     lambda: load_lab.led_report(3.3, 2.0, 330.0, [150.0])):
            with self.assertRaises(ValueError):
                call()

    def test_fan_matches_lecture_section_23(self) -> None:
        self.assertEqual(load_lab.fan_report([24.0, 28.0, 32.0, 38.0]),
                         ["24.0 °C → PWM 0%", "28.0 °C → PWM 25%", "32.0 °C → PWM 50%", "38.0 °C → PWM 80%"])
        self.assertTrue(load_lab.fan_report([float("nan")])[0].startswith("nan °C → 판단하지 않음"))
        self.assertEqual([load_lab.duty_for_temperature(value) for value in (25.99, 26.0, 30.0, 35.0)], [0.0, 0.25, 0.5, 0.8])

    def test_models(self) -> None:
        self.assertAlmostEqual(load_lab.perceived_lightness(1.0), 100.0, places=1)
        self.assertAlmostEqual(load_lab.perceived_lightness(0.5), 76.07, places=2)
        self.assertEqual(load_lab.motor_speed_ratio(0.1), 0.0)
        self.assertAlmostEqual(load_lab.motor_speed_ratio(0.8) / load_lab.motor_speed_ratio(0.4), 3.0)
        self.assertEqual([load_lab.servo_angle_degrees(value) for value in (0.0005, 0.0015, 0.003)], [0.0, 90.0, 180.0])
        rows = load_lab.rolling_shutter_rows(250.0, 0.5, 0.012)
        np.testing.assert_allclose(rows, 0.5, atol=1e-12)          # 노출이 주기의 정수배면 모든 행이 같다
        self.assertAlmostEqual(float(np.ptp(load_lab.rolling_shutter_rows(250.0, 0.5, 0.0005))), 1.0)


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, led = render_figure("led-current-by-duty", load_lab.FIGURES)
        self.assertEqual(led[0], "ON 동안 I ≈ (3.3 - 2.0) / 330 = 3.94 mA (본문 09절의 예시 계산)")
        _, perceived = render_figure("duty-vs-perceived", load_lab.FIGURES)
        self.assertEqual(perceived[1], "'절반 밝기'(L* 50)로 보이려면 듀티비 약 18.4%")
        _, camera = render_figure("camera-banding", load_lab.FIGURES)
        self.assertEqual(camera[:3], ["노출 0.5 ms: 행 밝기 0.00 ~ 1.00", "노출 10 ms: 행 밝기 0.40 ~ 0.60", "노출 12 ms: 행 밝기 0.50 ~ 0.50"])
        _, servo = render_figure("servo-pulses", load_lab.FIGURES)
        self.assertEqual(servo[1], "1.5 ms 펄스: 듀티비 7.5%, 평균 0.247 V, 가정한 서보 각도 90°")
        _, fan = render_figure("temperature-to-duty", load_lab.FIGURES)
        self.assertEqual(fan[3], "38.0 °C → PWM 80%")


class ExplorerTest(unittest.TestCase):
    def test_period_changes_average_not_servo_angle(self) -> None:
        explorer = snapshot_explorer(load_lab.EXPLORE_TITLE, 2, load_lab.EXPLORE_CONTROLS, load_lab.redraw_explorer)
        self.assertEqual(explorer.readout_lines()[2:5], ["Duty       7.50 %", "Average    0.247 V", "Servo      90° (assumed"])
        explorer.sliders["period-milliseconds"].set_val(10.0)
        self.assertEqual(explorer.readout_lines()[2:5], ["Duty       15.00 %", "Average    0.495 V", "Servo      90° (assumed"])
        explorer.sliders["pulse-milliseconds"].set_val(2.5)
        self.assertIn("range: the angle is clipped.", explorer.readout_lines())


if __name__ == "__main__":
    unittest.main()
