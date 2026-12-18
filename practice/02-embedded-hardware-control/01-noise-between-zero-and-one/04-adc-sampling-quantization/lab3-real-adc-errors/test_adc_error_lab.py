"""Lab 3 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab3-real-adc-errors -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import adc_error_lab  # noqa: E402
import check_adc_error_exercises  # noqa: E402
import error_model  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_ADC_ERROR = '''
import math

from error_model import CodeRange


def reading_statistics(codes):
    if not codes or any(type(code) is not int for code in codes):
        raise ValueError("codes")
    mean = sum(codes) / len(codes)
    variance = sum((code - mean) ** 2 for code in codes) / len(codes)
    return (mean, math.sqrt(variance))


def classify_code(code, bits):
    if type(bits) is not int or not 1 <= bits <= 24:
        raise ValueError("bits")
    largest = 2 ** bits - 1
    if type(code) is not int or not 0 <= code <= largest:
        raise ValueError("code")
    if code == 0:
        return CodeRange.AT_ZERO
    if code == largest:
        return CodeRange.AT_FULL_SCALE
    return CodeRange.IN_RANGE


def two_point_calibration(low_code, low_volts, high_code, high_volts):
    if type(low_code) is not int or type(high_code) is not int or low_code < 0:
        raise ValueError("codes")
    if not math.isfinite(low_volts) or not math.isfinite(high_volts):
        raise ValueError("volts")
    if high_code <= low_code or high_volts <= low_volts:
        raise ValueError("order")
    slope = (high_volts - low_volts) / (high_code - low_code)
    return (slope, low_volts - slope * low_code)
'''

MUTANTS = (
    ("N - 1로 나눈다", "    variance = sum((code - mean) ** 2 for code in codes) / len(codes)",
     "    variance = sum((code - mean) ** 2 for code in codes) / max(len(codes) - 1, 1)", "reading_statistics"),
    ("분산을 돌려준다", "    return (mean, math.sqrt(variance))", "    return (mean, variance)", "reading_statistics"),
    ("bool 코드를 받는다", "    if not codes or any(type(code) is not int for code in codes):",
     "    if not codes or any(not isinstance(code, int) for code in codes):", "reading_statistics"),
    ("최대 코드를 2^bits로", "    largest = 2 ** bits - 1", "    largest = 2 ** bits", "classify_code"),
    ("0을 범위 안으로", "    if code == 0:\n        return CodeRange.AT_ZERO", "    if code < 0:\n        return CodeRange.AT_ZERO",
     "classify_code"),
    ("기울기를 뒤집는다", "    slope = (high_volts - low_volts) / (high_code - low_code)",
     "    slope = (high_code - low_code) / (high_volts - low_volts)", "two_point_calibration"),
    ("오프셋을 빠뜨린다", "    return (slope, low_volts - slope * low_code)", "    return (slope, 0.0)", "two_point_calibration"),
    ("순서를 확인하지 않는다", "    if high_code <= low_code or high_volts <= low_volts:\n        raise ValueError(\"order\")\n",
     "    if high_code == low_code:\n        raise ValueError(\"order\")\n", "two_point_calibration"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "adc_error_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_adc_error_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_ADC_ERROR)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"reading_statistics": (8, 8), "classify_code": (10, 10), "two_point_calibration": (9, 9)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_adc_error_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_ADC_ERROR)
                results = checked(CORRECT_ADC_ERROR.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))

    def test_changing_the_argument_is_reported(self) -> None:
        source = CORRECT_ADC_ERROR.replace("    mean = sum(codes) / len(codes)\n", "    codes.sort()\n    mean = sum(codes) / len(codes)\n", 1)
        statuses = {result.status for result in checked(source)["reading_statistics"]}
        self.assertIn(CaseStatus.ARGUMENT_CHANGED, statuses)


class ModelTest(unittest.TestCase):
    def test_example_adc_codes(self) -> None:
        plain = error_model.AdcErrors(0.030, 0.97, 0.020)
        np.testing.assert_array_equal(error_model.imperfect_codes(np.array([0.3, 1.65, 3.0]), plain, 3.3, 12), [406, 2048, 3657])

    def test_noise_needs_generator(self) -> None:
        with self.assertRaises(ValueError):
            error_model.imperfect_codes(np.array([1.0]), error_model.AdcErrors(noise_volts=0.001), 3.3, 12)


class ReportTest(unittest.TestCase):
    def test_calibrate_report(self) -> None:
        lines = adc_error_lab.calibrate_report(406, 0.3, 3657, 3.0, [160, 4095])
        self.assertEqual(lines[0], "보정 직선: 전압 = 0.83051 mV × 코드 -37.19 mV")
        self.assertEqual(lines[2], "코드 160: 보정 전 0.1293 V → 보정 후 0.0957 V")
        self.assertIn("범위 끝 코드", lines[3])

    def test_repeat_report_is_reproducible(self) -> None:
        first = adc_error_lab.repeat_report(1.65)
        self.assertEqual(first, adc_error_lab.repeat_report(1.65))
        self.assertEqual(adc_error_lab.repeat_report(1.0, noise_millivolts=0.0, count=5)[1], "처음 8개: 1241, 1241, 1241, 1241, 1241")

    def test_rejects_wrong_inputs(self) -> None:
        for call in (lambda: adc_error_lab.calibrate_report(300, 2.0, 200, 1.0),
                     lambda: adc_error_lab.calibrate_report(100, 0.1, 200, 0.2, [5000]),
                     lambda: adc_error_lab.repeat_report(1.0, -1.0), lambda: adc_error_lab.repeat_report(1.0, count=0)):
            with self.assertRaises(ValueError):
                call()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(adc_error_lab.main(["repeat", "--volts", "nan"]), 2)


class FigureTest(unittest.TestCase):
    def test_saturation_and_errors(self) -> None:
        _, facts = render_figure("saturation", adc_error_lab.FIGURES)
        self.assertEqual(facts[0], "입력 최대 4.00V, 코드로 되돌린 최대 3.300V")
        self.assertTrue(facts[1].startswith("시간의 28% 동안 코드가 4095에 붙어 있다"))
        _, error_facts = render_figure("error-types", adc_error_lab.FIGURES)
        self.assertEqual(error_facts[1], "gain 0.97: 0.1V에서 -2.9mV, 1.65V에서 -49.5mV, 3.0V에서 -90.3mV")

    def test_calibration_and_averaging(self) -> None:
        _, facts = render_figure("two-point-calibration", adc_error_lab.FIGURES)
        self.assertEqual(facts[0], "기준 0.3V → 코드 406, 3.0V → 코드 3657")
        self.assertEqual(facts[2], "보정 전 최대 오차 64.0mV → 보정 후 14.2mV")
        _, average_facts = render_figure("averaging-limits", adc_error_lab.FIGURES)
        self.assertTrue(average_facts[2].startswith("N=256: 흔들림 0.25mV, 치우침 +10.01mV"))


if __name__ == "__main__":
    unittest.main()
