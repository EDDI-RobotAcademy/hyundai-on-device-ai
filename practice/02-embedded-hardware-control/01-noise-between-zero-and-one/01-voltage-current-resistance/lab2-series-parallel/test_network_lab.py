"""Lab 2 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab2-series-parallel -v  (차시 폴더에서)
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

import check_network_exercises  # noqa: E402
import network_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_NETWORK = '''
import math


def _validated(resistances_ohms):
    if not resistances_ohms:
        raise ValueError("empty")
    for resistance in resistances_ohms:
        if not math.isfinite(resistance) or resistance <= 0:
            raise ValueError("resistance")


def _supply(supply_volts):
    if not math.isfinite(supply_volts):
        raise ValueError("supply")


def series_resistance_ohms(resistances_ohms):
    _validated(resistances_ohms)
    return sum(resistances_ohms)


def parallel_resistance_ohms(resistances_ohms):
    _validated(resistances_ohms)
    return 1 / sum(1 / resistance for resistance in resistances_ohms)


def series_voltage_drops_volts(supply_volts, resistances_ohms):
    _supply(supply_volts)
    current = supply_volts / series_resistance_ohms(resistances_ohms)
    return [current * resistance for resistance in resistances_ohms]


def parallel_branch_currents_amperes(supply_volts, resistances_ohms):
    _supply(supply_volts)
    _validated(resistances_ohms)
    return [supply_volts / resistance for resistance in resistances_ohms]
'''

MUTANTS = (
    ("빈 목록을 0으로", '        raise ValueError("empty")', "        return 0.0", "series_resistance_ohms"),
    ("0Ω을 받는다", "resistance <= 0:", "resistance < 0:", "parallel_resistance_ohms"),
    ("병렬을 평균으로", "    return 1 / sum(1 / resistance for resistance in resistances_ohms)",
     "    return sum(resistances_ohms) / len(resistances_ohms)", "parallel_resistance_ohms"),
    ("전압을 똑같이 나눈다", "    return [current * resistance for resistance in resistances_ohms]",
     "    return [supply_volts / len(resistances_ohms) for resistance in resistances_ohms]", "series_voltage_drops_volts"),
    ("전원 nan을 받는다", "def series_voltage_drops_volts(supply_volts, resistances_ohms):\n    _supply(supply_volts)\n",
     "def series_voltage_drops_volts(supply_volts, resistances_ohms):\n", "series_voltage_drops_volts"),
    ("가지 전류를 mA로", "    return [supply_volts / resistance for resistance in resistances_ohms]",
     "    return [supply_volts / resistance * 1000 for resistance in resistances_ohms]", "parallel_branch_currents_amperes"),
    ("가지 전류를 합성 저항으로", "    return [supply_volts / resistance for resistance in resistances_ohms]",
     "    return [supply_volts / parallel_resistance_ohms(resistances_ohms) for resistance in resistances_ohms]",
     "parallel_branch_currents_amperes"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "network_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_network_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_NETWORK)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"series_resistance_ohms": (7, 7), "parallel_resistance_ohms": (7, 7),
                                  "series_voltage_drops_volts": (8, 8), "parallel_branch_currents_amperes": (6, 6)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_network_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 4)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_NETWORK)
                results = checked(CORRECT_NETWORK.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))

    def test_sorting_the_argument_is_reported_as_changed(self) -> None:
        source = CORRECT_NETWORK.replace("    _validated(resistances_ohms)\n    return sum(resistances_ohms)",
                                         "    _validated(resistances_ohms)\n    resistances_ohms.sort(reverse=True)\n"
                                         "    return sum(resistances_ohms)", 1)
        statuses = {result.status for result in checked(source)["series_resistance_ohms"]}
        self.assertIn(CaseStatus.ARGUMENT_CHANGED, statuses)


class ReportTest(unittest.TestCase):
    def test_lecture_series_numbers(self) -> None:
        lines = network_lab.series_report(3.3, [220, 330])
        self.assertIn("합성 저항 = 220 + 330 = 550 Ω", lines)
        self.assertIn("R1 220 Ω의 전압 = 0.006 × 220 = 1.32 V (40.0%)", lines)
        self.assertIn("R2 330 Ω의 전압 = 0.006 × 330 = 1.98 V (60.0%)", lines)
        self.assertIn("전압의 합 = 1.32 + 1.98 = 3.3 V (전원 3.3 V와 같다)", lines)
        self.assertIn("R1 220 Ω의 전압 = 0 V", network_lab.series_report(0.0, [220, 330]))

    def test_lecture_parallel_numbers(self) -> None:
        lines = network_lab.parallel_report(3.3, [1000, 1000])
        self.assertIn("합성 저항 = 1 ÷ (1/1000 + 1/1000) = 500 Ω (가장 작은 저항 1000 Ω보다 작다)", lines)
        self.assertIn("전원 전류 = 가지 전류의 합 = 6.6 mA = 3.3 ÷ 500 (모든 가지에 같은 3.3 V)", lines)

    def test_rejects_wrong_inputs(self) -> None:
        for supply, resistances in ((3.3, []), (3.3, [220, 0]), (3.3, [220, float("inf")]), (float("nan"), [220]),
                                    (3.3, [1.0] * (network_lab.MAXIMUM_RESISTOR_COUNT + 1))):
            for report in (network_lab.series_report, network_lab.parallel_report):
                with self.subTest(report=report.__name__, supply=supply, count=len(resistances)):
                    with self.assertRaises(ValueError):
                        report(supply, resistances)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(network_lab.main(["calc", "series", "220", "-1", "--volts", "3.3"]), 2)


class FigureTest(unittest.TestCase):
    def test_series_ladder_potentials(self) -> None:
        figure, facts = render_figure("series-ladder", network_lab.FIGURES)
        potentials = [round(value, 3) for value in figure.axes[0].get_lines()[0].get_ydata()]
        self.assertEqual(potentials, [3.3, 3.3, 1.98, 1.98, 0.0, 0.0])
        self.assertEqual([round(patch.get_height(), 3) for patch in figure.axes[1].patches], [6.0, 6.0, 6.0])
        self.assertEqual(facts[0], "전류 6.0mA, R1 양단 1.32V, R2 양단 1.98V, 합 3.30V")

    def test_drop_share_sums_to_supply(self) -> None:
        figure, facts = render_figure("drop-share", network_lab.FIGURES)
        widths = [patch.get_width() for patch in figure.axes[0].patches]
        self.assertAlmostEqual(sum(widths), 3.3 * len(network_lab.DROP_SHARE_NETWORKS))
        self.assertEqual(facts[1], "1000Ω 1.650V + 1000Ω 1.650V = 3.3V (전류 1.650mA)")

    def test_parallel_supply_current(self) -> None:
        _, facts = render_figure("parallel-branches", network_lab.FIGURES)
        self.assertEqual(facts[0], "1000Ω || 1000Ω: 가지 3.3mA, 3.3mA → 전원 6.6mA")
        self.assertEqual(facts[1], "330Ω || 1000Ω: 가지 10.0mA, 3.3mA → 전원 13.3mA")

    def test_add_resistors(self) -> None:
        figure, facts = render_figure("add-resistors", network_lab.FIGURES)
        series_line, parallel_line = figure.axes[1].get_lines()
        self.assertAlmostEqual(parallel_line.get_ydata()[-1], 19.8)
        self.assertAlmostEqual(series_line.get_ydata()[-1], 0.55)
        self.assertIn("6개: 직렬 6000Ω → 0.55mA, 병렬 166.7Ω → 19.8mA", facts)


if __name__ == "__main__":
    unittest.main()
