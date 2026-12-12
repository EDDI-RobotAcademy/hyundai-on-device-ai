"""Lab 2 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab2-voltage-divider -v  (차시 폴더에서)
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

import check_divider_exercises  # noqa: E402
import divider_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import number_text, render_figure  # noqa: E402

CORRECT_DIVIDER = '''
import math


def _require(**values):
    for value in values.values():
        if not math.isfinite(value):
            raise ValueError("not finite")


def _require_resistances(*resistances):
    for resistance in resistances:
        if not math.isfinite(resistance) or resistance <= 0:
            raise ValueError("resistance")


def divider_output_volts(input_volts, top_ohms, bottom_ohms):
    _require(input_volts=input_volts)
    _require_resistances(top_ohms, bottom_ohms)
    return input_volts * bottom_ohms / (top_ohms + bottom_ohms)


def loaded_output_volts(input_volts, top_ohms, bottom_ohms, load_ohms):
    _require_resistances(top_ohms, bottom_ohms, load_ohms)
    combined = 1 / (1 / bottom_ohms + 1 / load_ohms)
    return divider_output_volts(input_volts, top_ohms, combined)


def bottom_resistor_for_output_ohms(input_volts, top_ohms, target_output_volts):
    _require(input_volts=input_volts, target_output_volts=target_output_volts)
    _require_resistances(top_ohms)
    if input_volts <= 0 or not 0 < target_output_volts < input_volts:
        raise ValueError("target")
    return top_ohms * target_output_volts / (input_volts - target_output_volts)
'''

MUTANTS = (
    ("위쪽 저항을 분자로", "    return input_volts * bottom_ohms / (top_ohms + bottom_ohms)",
     "    return input_volts * top_ohms / (top_ohms + bottom_ohms)", "divider_output_volts"),
    ("0Ω을 받는다", "resistance <= 0:", "resistance < 0:", "divider_output_volts"),
    ("부하를 무시한다", "    return divider_output_volts(input_volts, top_ohms, combined)",
     "    return divider_output_volts(input_volts, top_ohms, bottom_ohms)", "loaded_output_volts"),
    ("부하를 직렬로 더한다", "    combined = 1 / (1 / bottom_ohms + 1 / load_ohms)",
     "    combined = bottom_ohms + load_ohms", "loaded_output_volts"),
    ("부하를 위쪽과 병렬로", "    return divider_output_volts(input_volts, top_ohms, combined)",
     "    return divider_output_volts(input_volts, 1 / (1 / top_ohms + 1 / load_ohms), bottom_ohms)", "loaded_output_volts"),
    ("목표 범위를 확인하지 않는다", '        raise ValueError("target")', "        pass", "bottom_resistor_for_output_ohms"),
    ("Vin - Vout 대신 Vin", "    return top_ohms * target_output_volts / (input_volts - target_output_volts)",
     "    return top_ohms * target_output_volts / input_volts", "bottom_resistor_for_output_ohms"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "divider_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_divider_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_DIVIDER)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"divider_output_volts": (11, 11), "loaded_output_volts": (8, 8),
                                  "bottom_resistor_for_output_ohms": (9, 9)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_divider_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_DIVIDER)
                results = checked(CORRECT_DIVIDER.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ReportTest(unittest.TestCase):
    def test_lecture_divider_and_load(self) -> None:
        lines = divider_lab.divider_report(3.3, 10000, 10000, [10000])
        self.assertEqual(lines[1], "2. 분압 전류 = 3.3 ÷ 20000 = 0.165 mA (부하가 없어도 늘 흐른다)")
        self.assertEqual(lines[2], "3. Vout = 3.3 × 10000 / 20000 = 1.65 V (GND 기준, 비율 50.0%)")
        self.assertEqual(lines[3], "   부하 10000 Ω: R₂ ∥ 부하 = 5000 Ω → Vout 1.1 V (처짐 33.33%, 부하 전류 0.11 mA)")

    def test_design_uses_nearest_standard_values(self) -> None:
        lines = divider_lab.design_report(5.0, 10000, 3.3)
        self.assertEqual(lines[0], "R₂ = R₁ × Vout / (Vin - Vout) = 10000 × 3.3 / 1.7 = 19411.8 Ω")
        self.assertEqual(lines[1:], ["  E12 18000 Ω → Vout 3.214 V (목표와 -0.086 V)",
                                     "  E12 22000 Ω → Vout 3.438 V (목표와 +0.138 V)"])
        self.assertEqual(divider_lab.nearest_e12_pair(10000.0), (10000.0, 10000.0))
        self.assertEqual(divider_lab.nearest_e12_pair(95.0), (82.0, 100.0))

    def test_rejects_wrong_inputs(self) -> None:
        for arguments in ((3.3, 0, 1000), (3.3, 1000, 1000, [0]), (float("nan"), 1000, 1000)):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                divider_lab.divider_report(*arguments)
        for target in (0.0, 5.0, 6.0, float("nan")):
            with self.subTest(target=target), self.assertRaises(ValueError):
                divider_lab.design_report(5.0, 10000, target)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(divider_lab.main(["design", "--input-volts", "3.3", "--top-ohms", "1000",
                                               "--target-volts", "3.3"]), 2)

    def test_large_numbers_are_not_in_exponent_form(self) -> None:
        self.assertEqual(number_text(10_000_000.0), "10000000")
        self.assertEqual(number_text(19411.76), "19411.8")


class FigureTest(unittest.TestCase):
    def test_bottom_sweep_matches_lecture_table(self) -> None:
        _, facts = render_figure("bottom-sweep", divider_lab.FIGURES)
        self.assertEqual(facts[:5], ["R₂ 1kΩ → Vout 0.30V", "R₂ 4.7kΩ → Vout 1.06V", "R₂ 10kΩ → Vout 1.65V",
                                     "R₂ 22kΩ → Vout 2.27V", "R₂ 47kΩ → Vout 2.72V"])

    def test_swap_and_loading(self) -> None:
        _, swap_facts = render_figure("swap-position", divider_lab.FIGURES)
        self.assertEqual(swap_facts[:2], ["위 10kΩ, 아래 4.7kΩ → Vout 1.06V", "위 4.7kΩ, 아래 10kΩ → Vout 2.24V"])
        figure, load_facts = render_figure("loading-curve", divider_lab.FIGURES)
        self.assertIn("부하 10000Ω → Vout 1.100V (33.33% 처짐)", load_facts)
        curve = figure.axes[0].get_lines()[0].get_ydata()
        self.assertTrue(all(later >= earlier for earlier, later in zip(curve, curve[1:])))   # 부하 저항이 클수록 덜 처진다
        self.assertLess(max(curve), 1.65)

    def test_same_ratio_different_loading(self) -> None:
        _, facts = render_figure("ratio-not-values", divider_lab.FIGURES)
        self.assertEqual(facts[:3], ["1k / 1k: 분압 전류 1.65mA, 부하 없음 1.65V, 10kΩ 부하 1.571V",
                                     "10k / 10k: 분압 전류 0.165mA, 부하 없음 1.65V, 10kΩ 부하 1.100V",
                                     "100k / 100k: 분압 전류 0.0165mA, 부하 없음 1.65V, 10kΩ 부하 0.275V"])


if __name__ == "__main__":
    unittest.main()
