"""Lab 4-A 도구 테스트: 점검기, compare, 측정 그림.

실행: python3 -m unittest discover -s lab4-measure-and-breadboard -v  (차시 폴더에서)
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

import check_measurement_exercises  # noqa: E402
import measurement_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_MEASUREMENT = '''
import math

from meter_model import Connection, MeterVerdict, Quantity

CORRECT_CONNECTION = {Quantity.VOLTAGE: Connection.PARALLEL, Quantity.CURRENT: Connection.SERIES,
                      Quantity.RESISTANCE: Connection.PARALLEL}


def resistance_range_ohms(nominal_ohms, tolerance_percent):
    if not (math.isfinite(nominal_ohms) and math.isfinite(tolerance_percent)):
        raise ValueError("not finite")
    if nominal_ohms <= 0 or not 0 <= tolerance_percent < 100:
        raise ValueError("range")
    return (nominal_ohms * (1 - tolerance_percent / 100), nominal_ohms * (1 + tolerance_percent / 100))


def current_range_amperes(supply_volts, nominal_ohms, tolerance_percent):
    if not math.isfinite(supply_volts) or supply_volts < 0:
        raise ValueError("supply")
    low_ohms, high_ohms = resistance_range_ohms(nominal_ohms, tolerance_percent)
    return (supply_volts / high_ohms, supply_volts / low_ohms)


def judge_meter_setup(quantity, connection, circuit_is_powered):
    if quantity is Quantity.RESISTANCE and circuit_is_powered:
        return MeterVerdict.DO_NOT_MEASURE_POWERED
    if quantity is Quantity.CURRENT and connection is Connection.PARALLEL:
        return MeterVerdict.SHORT_CIRCUIT_RISK
    if CORRECT_CONNECTION[quantity] is not connection:
        return MeterVerdict.MISLEADING_READING
    if quantity is not Quantity.RESISTANCE and not circuit_is_powered:
        return MeterVerdict.MISLEADING_READING
    return MeterVerdict.SAFE_TO_MEASURE
'''

MUTANTS = (
    ("100% 허용오차를 받는다", "not 0 <= tolerance_percent < 100", "not 0 <= tolerance_percent <= 100", "resistance_range_ohms"),
    ("범위 순서가 거꾸로", "    return (supply_volts / high_ohms, supply_volts / low_ohms)",
     "    return (supply_volts / low_ohms, supply_volts / high_ohms)", "current_range_amperes"),
    ("음수 전압을 받는다", " or supply_volts < 0:", ":", "current_range_amperes"),
    ("전원이 꺼져도 안전하다고 본다", "    if quantity is not Quantity.RESISTANCE and not circuit_is_powered:\n"
     "        return MeterVerdict.MISLEADING_READING\n", "", "judge_meter_setup"),
    ("꺼진 회로의 병렬 전류계는 괜찮다고 본다",
     "    if quantity is Quantity.CURRENT and connection is Connection.PARALLEL:",
     "    if quantity is Quantity.CURRENT and connection is Connection.PARALLEL and circuit_is_powered:", "judge_meter_setup"),
    ("직렬 저항 측정은 통전 중에도 괜찮다고 본다",
     "    if quantity is Quantity.RESISTANCE and circuit_is_powered:",
     "    if quantity is Quantity.RESISTANCE and circuit_is_powered and connection is Connection.PARALLEL:", "judge_meter_setup"),
    ("전압을 직렬로 재도 된다고 본다", "Quantity.VOLTAGE: Connection.PARALLEL,", "Quantity.VOLTAGE: Connection.SERIES,",
     "judge_meter_setup"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "measurement_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_measurement_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        counts = {name: (passed_count(results), len(results)) for name, results in checked(CORRECT_MEASUREMENT).items()}
        self.assertEqual(counts, {"resistance_range_ohms": (8, 8), "current_range_amperes": (7, 7),
                                  "judge_meter_setup": (12, 12)})

    def test_all_twelve_meter_setups_are_listed_once(self) -> None:
        setups = {(quantity, connection, powered) for quantity, connection, powered, _, _ in check_measurement_exercises.METER_RULES}
        self.assertEqual(len(setups), 12)

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_measurement_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_MEASUREMENT)
                results = checked(CORRECT_MEASUREMENT.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class CompareTest(unittest.TestCase):
    def test_inside_and_outside_the_tolerance_range(self) -> None:
        inside = measurement_lab.compare_report(3.3, 330, 5, 9.7)
        self.assertIn("허용오차 ±5%만으로 설명되는 범위: 9.524 ~ 10.53 mA", inside)
        self.assertTrue(inside[-1].startswith("판단: 범위 안이다"))
        outside = measurement_lab.compare_report(3.3, 330, 5, 8.9)
        self.assertIn("측정값: 8.9 mA (계산값과 -11.0%)", outside)
        self.assertEqual(len(outside), 4 + len(measurement_lab.MISMATCH_CHECKS))
        just_above = measurement_lab.compare_report(3.3, 330, 5, 10.53)   # 상한 10.526mA를 조금 넘는다
        self.assertTrue(just_above[3].startswith("판단: 범위 밖이다"))
        self.assertTrue(measurement_lab.compare_report(3.3, 330, 5, 10.52)[3].startswith("판단: 범위 안이다"))

    def test_rejects_wrong_inputs(self) -> None:
        for arguments in ((3.3, 0, 5, 10), (3.3, 330, 100, 10), (-1, 330, 5, 10), (3.3, 330, 5, float("nan"))):
            with self.subTest(arguments):
                with self.assertRaises(ValueError):
                    measurement_lab.compare_report(*arguments)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(measurement_lab.main(["compare", "--volts", "3.3", "--nominal-ohms", "0",
                                                   "--tolerance-percent", "5", "--measured-milliamperes", "10"]), 2)


class FigureTest(unittest.TestCase):
    def test_tolerance_spread_stays_inside_the_range(self) -> None:
        figure, facts = render_figure("tolerance-spread", measurement_lab.FIGURES)
        self.assertTrue(facts[0].startswith("±5%: 계산 범위 9.524~10.526mA"))
        counts = [patch.get_height() for patch in figure.axes[0].containers[0].patches]   # 히스토그램 막대
        self.assertEqual(sum(counts), measurement_lab.SYNTHETIC_RESISTOR_COUNT)
        values = measurement_lab.synthetic_resistors_ohms(330, 5)
        self.assertTrue(((values >= 313.5) & (values <= 346.5)).all())

    def test_supply_sag_numbers(self) -> None:
        _, facts = render_figure("supply-sag", measurement_lab.FIGURES)
        self.assertEqual(facts[0], "내부 저항 0Ω: 330Ω 부하 → 단자 3.300V, 10.00mA / 10Ω 부하 → 단자 3.30V")
        self.assertEqual(facts[2], "내부 저항 5Ω: 330Ω 부하 → 단자 3.251V, 9.85mA / 10Ω 부하 → 단자 2.20V")

    def test_meter_connections_has_six_panels(self) -> None:
        figure, _ = render_figure("meter-connections", measurement_lab.FIGURES)
        titles = [axes.get_title() for axes in figure.axes]
        self.assertEqual(len(titles), 6)
        self.assertIn("Ammeter across the supply:\nSHORT CIRCUIT RISK", titles)


if __name__ == "__main__":
    unittest.main()
