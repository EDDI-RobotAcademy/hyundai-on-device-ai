"""Lab 4 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 판정·그림 숫자를 확인한다.

실행: python3 -m unittest discover -s lab4-real-versus-ideal -v  (차시 폴더에서)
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

import check_reading_exercises  # noqa: E402
import reading_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402
from reading_model import SUSPECTED_CAUSES, ReadingVerdict  # noqa: E402

CORRECT_READING = '''
import math

from reading_model import NEAR_RAIL_FRACTION, ReadingVerdict


def divider_output_range_volts(input_volts, top_ohms, bottom_ohms, tolerance_percent):
    for value in (input_volts, top_ohms, bottom_ohms, tolerance_percent):
        if not math.isfinite(value):
            raise ValueError("not finite")
    if input_volts < 0 or top_ohms <= 0 or bottom_ohms <= 0 or not 0 <= tolerance_percent < 100:
        raise ValueError("range")
    low = 1 - tolerance_percent / 100
    high = 1 + tolerance_percent / 100
    minimum = input_volts * bottom_ohms * low / (top_ohms * high + bottom_ohms * low)
    maximum = input_volts * bottom_ohms * high / (top_ohms * low + bottom_ohms * high)
    return (minimum, maximum)


def classify_divider_reading(measured_volts, input_volts, top_ohms, bottom_ohms, tolerance_percent):
    if not math.isfinite(measured_volts) or measured_volts < 0:
        raise ValueError("measured")
    if input_volts <= 0:
        raise ValueError("input")
    minimum, maximum = divider_output_range_volts(input_volts, top_ohms, bottom_ohms, tolerance_percent)
    if minimum <= measured_volts <= maximum:
        return ReadingVerdict.WITHIN_TOLERANCE
    if measured_volts <= input_volts * NEAR_RAIL_FRACTION:
        return ReadingVerdict.NEAR_ZERO
    if measured_volts >= input_volts * (1 - NEAR_RAIL_FRACTION):
        return ReadingVerdict.NEAR_SUPPLY
    if measured_volts < minimum:
        return ReadingVerdict.LOWER_THAN_EXPECTED
    return ReadingVerdict.HIGHER_THAN_EXPECTED


def elements_over_rating(element_values, rating_watts):
    if not math.isfinite(rating_watts) or rating_watts <= 0:
        raise ValueError("rating")
    over = []
    for label, (volts, amperes) in element_values.items():
        if not math.isfinite(volts) or not math.isfinite(amperes):
            raise ValueError("value")
        if abs(volts * amperes) > rating_watts:
            over.append(label)
    return sorted(over)
'''

MUTANTS = (
    ("위아래를 같은 방향으로 흔든다", "    minimum = input_volts * bottom_ohms * low / (top_ohms * high + bottom_ohms * low)",
     "    minimum = input_volts * bottom_ohms * low / (top_ohms * low + bottom_ohms * low)", "divider_output_range_volts"),
    ("100%를 받는다", "not 0 <= tolerance_percent < 100:", "not 0 <= tolerance_percent <= 100:", "divider_output_range_volts"),
    ("범위보다 레일 판정이 먼저", "    if minimum <= measured_volts <= maximum:\n        return ReadingVerdict.WITHIN_TOLERANCE\n"
     "    if measured_volts <= input_volts * NEAR_RAIL_FRACTION:\n        return ReadingVerdict.NEAR_ZERO\n",
     "    if measured_volts <= input_volts * NEAR_RAIL_FRACTION:\n        return ReadingVerdict.NEAR_ZERO\n"
     "    if minimum <= measured_volts <= maximum:\n        return ReadingVerdict.WITHIN_TOLERANCE\n", "classify_divider_reading"),
    ("경계를 제외한다", "    if minimum <= measured_volts <= maximum:", "    if minimum < measured_volts < maximum:",
     "classify_divider_reading"),
    ("음수 측정값을 받는다", "or measured_volts < 0:", ":", "classify_divider_reading"),
    ("정격과 같으면 넘는다", "        if abs(volts * amperes) > rating_watts:", "        if abs(volts * amperes) >= rating_watts:",
     "elements_over_rating"),
    ("부호를 그대로 쓴다", "        if abs(volts * amperes) > rating_watts:", "        if volts * amperes > rating_watts:",
     "elements_over_rating"),
    ("이름순으로 정렬하지 않는다", "    return sorted(over)", "    return over", "elements_over_rating"),
    ("인자를 지운다", "    return sorted(over)", "    element_values.clear()\n    return sorted(over)", "elements_over_rating"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "reading_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_reading_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_READING)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"divider_output_range_volts": (10, 10), "classify_divider_reading": (14, 14),
                                  "elements_over_rating": (7, 7)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_reading_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_READING)
                results = checked(CORRECT_READING.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))

    def test_clearing_the_argument_is_reported_as_changed(self) -> None:
        source = CORRECT_READING.replace("    return sorted(over)", "    element_values.clear()\n    return sorted(over)", 1)
        statuses = {result.status for result in checked(source)["elements_over_rating"]}
        self.assertIn(CaseStatus.ARGUMENT_CHANGED, statuses)


class DiagnoseTest(unittest.TestCase):
    def test_lecture_loaded_divider(self) -> None:
        lines = reading_lab.diagnose_report(1.10, 3.3, 10000, 10000)
        self.assertEqual(lines[1], "허용오차 ±5% 범위: 1.5675 ~ 1.7325 V")
        self.assertEqual(lines[3], "판정: lower_than_expected")
        self.assertIn("  - 출력에 부하가 연결되어 아래쪽 저항과 병렬이 되었다 (부하 효과)", lines)

    def test_every_verdict_has_causes(self) -> None:
        self.assertEqual(set(SUSPECTED_CAUSES), set(ReadingVerdict))
        self.assertTrue(all(SUSPECTED_CAUSES.values()))

    def test_rejects_wrong_inputs(self) -> None:
        for arguments in ((-1.0, 3.3, 10000, 10000), (float("nan"), 3.3, 10000, 10000), (1.0, 0.0, 10000, 10000),
                          (1.0, 3.3, 0.0, 10000), (1.0, 3.3, 10000, 10000, 100.0)):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                reading_lab.diagnose_report(*arguments)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(reading_lab.main(["diagnose", "--measured-volts", "-1", "--input-volts", "3.3",
                                               "--top-ohms", "1000", "--bottom-ohms", "1000"]), 2)


class FigureTest(unittest.TestCase):
    def test_synthetic_resistors_stay_inside_worst_case(self) -> None:
        figure, facts = render_figure("tolerance-spread", reading_lab.FIGURES)
        self.assertTrue(facts[0].endswith("(모두 범위 안: True)"))
        self.assertTrue(facts[1].endswith("(모두 범위 안: True)"))
        self.assertIn("최악 범위 0.9846 ~ 1.1282V", facts[0])
        histogram_count = sum(patch.get_height() for patch in figure.axes[0].containers[0].patches)
        self.assertEqual(histogram_count, reading_lab.SYNTHETIC_COUNT)

    def test_meter_loading_numbers(self) -> None:
        _, facts = render_figure("meter-loading", reading_lab.FIGURES)
        self.assertEqual(facts[0], "측정기 10MΩ, 10k/10k 분압: 1.6492V 표시 (0.05% 낮게)")
        self.assertEqual(facts[3], "측정기 1MΩ, 1000k/1000k 분압: 1.1000V 표시 (33.33% 낮게)")

    def test_symptom_ladder_verdicts(self) -> None:
        _, facts = render_figure("symptom-ladder", reading_lab.FIGURES)
        self.assertEqual(facts[:7], ["as designed: 1.055V → within_tolerance", "10 MΩ meter attached: 1.055V → within_tolerance",
                                     "10 kΩ load on output: 0.799V → lower_than_expected",
                                     "resistors swapped: 2.245V → higher_than_expected",
                                     "top read as 1 kΩ (band slip): 2.721V → higher_than_expected",
                                     "bottom not reaching GND: 3.300V → near_supply", "top in a different row: 0.000V → near_zero"])

    def test_power_check_matches_lecture(self) -> None:
        figure, facts = render_figure("power-check", reading_lab.FIGURES)
        self.assertIn("parallel R1: 25 mW", facts)
        self.assertTrue(all(patch.get_height() < reading_lab.RATING_WATTS * 1000 for patch in figure.axes[0].patches))


if __name__ == "__main__":
    unittest.main()
