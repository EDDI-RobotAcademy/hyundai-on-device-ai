"""Lab 3 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab3-led-and-power -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_led_exercises  # noqa: E402
import led_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_LED = '''
import math

DIGIT_COLORS = ("black", "brown", "red", "orange", "yellow", "green", "blue", "violet", "grey", "white")
FRACTION_MULTIPLIERS = {"gold": 0.1, "silver": 0.01}
TOLERANCE_PERCENT = {"brown": 1.0, "red": 2.0, "green": 0.5, "blue": 0.25, "violet": 0.1, "grey": 0.05,
                     "gold": 5.0, "silver": 10.0}


def _finite(*values):
    for value in values:
        if not math.isfinite(value):
            raise ValueError("not finite")


def led_current_amperes(supply_volts, forward_volts, resistance_ohms):
    _finite(supply_volts, forward_volts, resistance_ohms)
    if resistance_ohms <= 0 or forward_volts <= 0:
        raise ValueError("model")
    if supply_volts <= forward_volts:
        return 0.0
    return (supply_volts - forward_volts) / resistance_ohms


def minimum_series_resistance_ohms(supply_volts, forward_volts, maximum_current_amperes):
    _finite(supply_volts, forward_volts, maximum_current_amperes)
    if maximum_current_amperes <= 0 or forward_volts <= 0 or supply_volts <= forward_volts:
        raise ValueError("model")
    return (supply_volts - forward_volts) / maximum_current_amperes


def resistor_power_watts(current_amperes, resistance_ohms):
    _finite(current_amperes, resistance_ohms)
    if resistance_ohms <= 0:
        raise ValueError("resistance")
    return current_amperes ** 2 * resistance_ohms


def decode_four_bands(colors):
    if len(colors) != 4:
        raise ValueError("four bands")
    first, second, multiplier, tolerance = colors
    if first not in DIGIT_COLORS or second not in DIGIT_COLORS:
        raise ValueError("digit")
    if multiplier in DIGIT_COLORS:
        scale = 10 ** DIGIT_COLORS.index(multiplier)
    elif multiplier in FRACTION_MULTIPLIERS:
        scale = FRACTION_MULTIPLIERS[multiplier]
    else:
        raise ValueError("multiplier")
    if tolerance not in TOLERANCE_PERCENT:
        raise ValueError("tolerance")
    return (float((DIGIT_COLORS.index(first) * 10 + DIGIT_COLORS.index(second)) * scale), TOLERANCE_PERCENT[tolerance])
'''

MUTANTS = (
    ("Vf를 빼먹는다", "    return (supply_volts - forward_volts) / resistance_ohms",
     "    return supply_volts / resistance_ohms", "led_current_amperes"),
    ("전원이 낮으면 음수 전류", "    if supply_volts <= forward_volts:\n        return 0.0\n", "", "led_current_amperes"),
    ("0Ω을 받는다", "    if resistance_ohms <= 0 or forward_volts <= 0:", "    if resistance_ohms < 0 or forward_volts <= 0:",
     "led_current_amperes"),
    ("전압이 모자라도 저항을 돌려준다", " or supply_volts <= forward_volts:", ":", "minimum_series_resistance_ohms"),
    ("P = I × R", "    return current_amperes ** 2 * resistance_ohms", "    return current_amperes * resistance_ohms",
     "resistor_power_watts"),
    ("음수 전류의 전력이 음수", "    return current_amperes ** 2 * resistance_ohms",
     "    return current_amperes * abs(current_amperes) * resistance_ohms", "resistor_power_watts"),
    ("셋째 띠를 숫자로 읽는다", "(DIGIT_COLORS.index(first) * 10 + DIGIT_COLORS.index(second)) * scale",
     "(DIGIT_COLORS.index(first) * 100 + DIGIT_COLORS.index(second) * 10 + int(scale > 1))", "decode_four_bands"),
    ("gold·silver 배수를 모른다", '    elif multiplier in FRACTION_MULTIPLIERS:\n        scale = FRACTION_MULTIPLIERS[multiplier]\n',
     "", "decode_four_bands"),
    ("5개 띠를 받는다", '    if len(colors) != 4:\n        raise ValueError("four bands")\n'
     "    first, second, multiplier, tolerance = colors\n",
     "    first, second, multiplier, tolerance = colors[:4]\n", "decode_four_bands"),
    ("허용오차 gold를 10%로", '"gold": 5.0, "silver": 10.0}', '"gold": 10.0, "silver": 10.0}', "decode_four_bands"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "led_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_led_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        counts = {name: (passed_count(results), len(results)) for name, results in checked(CORRECT_LED).items()}
        self.assertEqual(counts, {"led_current_amperes": (9, 9), "minimum_series_resistance_ohms": (8, 8),
                                  "resistor_power_watts": (6, 6), "decode_four_bands": (13, 13)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_led_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 4)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_LED)
                results = checked(CORRECT_LED.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))

    def test_changing_the_band_list_is_reported(self) -> None:
        source = CORRECT_LED.replace("    first, second, multiplier, tolerance = colors\n",
                                     "    first, second, multiplier, tolerance = colors\n    colors.reverse()\n", 1)
        statuses = {result.status for result in checked(source)["decode_four_bands"]}
        self.assertIn(CaseStatus.ARGUMENT_CHANGED, statuses)


class ModelTest(unittest.TestCase):
    def test_encode_is_the_inverse_of_the_lecture_reading(self) -> None:
        self.assertEqual(led_lab.encode_four_bands(330.0, 5.0), ("orange", "orange", "brown", "gold"))
        self.assertEqual(led_lab.encode_four_bands(3.3, 10.0), ("orange", "orange", "gold", "silver"))
        self.assertEqual(led_lab.encode_four_bands(0.1, 2.0), ("brown", "black", "silver", "red"))
        self.assertEqual(led_lab.encode_four_bands(4700.0, 1.0), ("yellow", "violet", "red", "brown"))
        for resistance, tolerance in ((4710.0, 5.0), (330.0, 3.0), (0.0, 5.0), (float("nan"), 5.0), (1234.0, 5.0)):
            with self.subTest(resistance=resistance, tolerance=tolerance):
                with self.assertRaises(ValueError):
                    led_lab.encode_four_bands(resistance, tolerance)

    def test_next_e12(self) -> None:
        self.assertEqual([led_lab.next_e12_at_or_above(value) for value in (260.0, 270.0, 95.0, 820.1, 0.5)],
                         [270.0, 270.0, 100.0, 1000.0, 0.56])

    def test_led_report(self) -> None:
        lines = led_lab.led_report(3.3, 2.0, 470.0, None)
        self.assertIn("2. 전류 = 1.3 ÷ 470 = 0.002766 A = 2.766 mA", lines)
        self.assertTrue(any("7.021 mA — 2.54배" in line for line in lines))
        self.assertIn("2. 남는 전압이 없다 → 이 모델에서 전류 0, LED가 켜지지 않는다", led_lab.led_report(2.0, 2.0, 470.0, None))
        target = led_lab.led_report(3.3, 2.0, None, 5.0)
        self.assertIn("2. 최소 저항 = 1.3 ÷ 0.005 = 260 Ω", target)
        self.assertIn("3. 그 이상인 가장 가까운 E12 표준값 = 270 Ω → 전류 4.815 mA", target)
        for arguments in ((3.3, 2.0, 0.0, None), (3.3, 0.0, 470.0, None), (2.0, 2.0, None, 5.0), (3.3, 2.0, None, 0.0),
                          (float("inf"), 2.0, 470.0, None)):
            with self.subTest(arguments):
                with self.assertRaises(ValueError):
                    led_lab.led_report(*arguments)

    def test_main_band_command(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "figures"
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(led_lab.main(["bands", "--ohms", "4710", "--output", str(output)]), 2)
                self.assertFalse(output.exists())
                self.assertEqual(led_lab.main(["bands", "--ohms", "4700", "--output", str(output)]), 0)
            self.assertTrue((output / "bands.png").is_file())
            self.assertIn("색 띠: yellow - violet - red - gold", printed.getvalue())


class FigureTest(unittest.TestCase):
    def test_led_vs_resistor(self) -> None:
        _, facts = render_figure("led-vs-resistor", led_lab.FIGURES)
        self.assertEqual(facts[0], "470Ω: Vf 1.8/2.0/2.2V 가정이면 3.19 / 2.77 / 2.34mA")
        self.assertEqual(facts[1], "Vf를 빼먹은 계산 7.02mA는 2.54배 크다")

    def test_led_vs_supply_is_zero_below_forward_voltage(self) -> None:
        figure, _ = render_figure("led-vs-supply", led_lab.FIGURES)
        led_line = figure.axes[0].get_lines()[1]
        below = led_line.get_ydata()[led_line.get_xdata() <= led_lab.LECTURE_FORWARD_VOLTS]
        self.assertTrue((below == 0).all())
        self.assertAlmostEqual(led_line.get_ydata()[-1], 3.0 / 470 * 1000)

    def test_no_resistor_and_power_map(self) -> None:
        _, facts = render_figure("no-resistor", led_lab.FIGURES)
        self.assertTrue(facts[0].startswith("1000Ω 1.3mA, 470Ω 2.766mA"))
        self.assertTrue(facts[0].endswith("1Ω 1300mA"))
        _, facts = render_figure("power-map", led_lab.FIGURES)
        self.assertEqual(facts[:3], ["3.3 V / 330 Ω: 33mW (13.2% of 0.25W)",
                                     "LED resistor 1.3 V / 470 Ω: 3.6mW (1.4% of 0.25W)",
                                     "5 V / 100 Ω: 250mW (100.0% of 0.25W)"])

    def test_color_bands(self) -> None:
        figure, facts = render_figure("color-bands", led_lab.FIGURES)
        self.assertIn("orange-orange-brown-gold = 330 Ω ±5% → 313.5~346.5 Ω", facts)
        self.assertIn("brown-black-orange-gold = 10000 Ω ±5% → 9500~10500 Ω", facts)
        band_colors = [patch.get_facecolor() for patch in figure.axes[0].patches[1:5]]
        self.assertEqual(len(band_colors), 4)


if __name__ == "__main__":
    unittest.main()
