"""Lab 1 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab1-time-constant -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_time_constant_exercises  # noqa: E402
import rc_model  # noqa: E402
import rc_step_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_TIME_CONSTANT = '''
import math


def _require_finite(*values):
    for value in values:
        if not math.isfinite(value):
            raise ValueError("not finite")


def time_constant_seconds(resistance_ohms, capacitance_farads):
    _require_finite(resistance_ohms, capacitance_farads)
    if resistance_ohms <= 0 or capacitance_farads <= 0:
        raise ValueError("positive")
    return resistance_ohms * capacitance_farads


def capacitor_volts(final_volts, initial_volts, time_constant_seconds, elapsed_seconds):
    _require_finite(final_volts, initial_volts, time_constant_seconds, elapsed_seconds)
    if time_constant_seconds <= 0 or elapsed_seconds < 0:
        raise ValueError("range")
    return final_volts + (initial_volts - final_volts) * math.exp(-elapsed_seconds / time_constant_seconds)


def time_to_reach_fraction_seconds(time_constant_seconds, fraction):
    _require_finite(time_constant_seconds, fraction)
    if time_constant_seconds <= 0 or not 0 <= fraction < 1:
        raise ValueError("range")
    return -time_constant_seconds * math.log(1 - fraction)
'''

MUTANTS = (
    ("R ÷ C", "    return resistance_ohms * capacitance_farads", "    return resistance_ohms / capacitance_farads",
     "time_constant_seconds"),
    ("1τ에 최종값", "math.exp(-elapsed_seconds / time_constant_seconds)", "(0.0 if elapsed_seconds >= time_constant_seconds else 1.0)",
     "capacitor_volts"),
    ("출발 전압 무시", "    return final_volts + (initial_volts - final_volts) * math.exp",
     "    return final_volts - final_volts * math.exp", "capacitor_volts"),
    ("음수 시간을 받는다", "time_constant_seconds <= 0 or elapsed_seconds < 0:", "time_constant_seconds <= 0:", "capacitor_volts"),
    ("ln(fraction)", "    return -time_constant_seconds * math.log(1 - fraction)",
     "    return -time_constant_seconds * math.log(fraction)", "time_to_reach_fraction_seconds"),
    ("95%를 3τ로 고정", "    return -time_constant_seconds * math.log(1 - fraction)",
     "    return 3 * time_constant_seconds * fraction / 0.95", "time_to_reach_fraction_seconds"),
    ("음수 비율을 받는다", "not 0 <= fraction < 1:", "fraction >= 1:", "time_to_reach_fraction_seconds"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "time_constant_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_time_constant_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_TIME_CONSTANT)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"time_constant_seconds": (8, 8), "capacitor_volts": (11, 11),
                                  "time_to_reach_fraction_seconds": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_time_constant_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_TIME_CONSTANT)
                results = checked(CORRECT_TIME_CONSTANT.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ModelTest(unittest.TestCase):
    def test_lecture_numbers(self) -> None:
        self.assertAlmostEqual(rc_model.time_constant_seconds(3300, 10e-6), 0.033)
        self.assertAlmostEqual(rc_model.cutoff_hertz(3300, 10e-6), 4.8229, places=4)
        self.assertAlmostEqual(float(rc_model.step_toward(3.3, 0.0, 0.033, 0.033)), 3.3 * (1 - math.exp(-1)))
        with self.assertRaises(ValueError):
            rc_model.time_constant_seconds(0, 10e-6)

    def test_highpass_is_input_minus_lowpass_after_step(self) -> None:
        elapsed = np.linspace(0, 0.2, 50)
        lowpass = rc_model.step_toward(3.3, 0.0, 0.033, elapsed)
        np.testing.assert_allclose(rc_model.highpass_step(3.3, 0.033, elapsed), 3.3 - lowpass)

    def test_simulation_matches_exact_step(self) -> None:
        period = 1e-4
        samples = np.full(2000, 3.3)
        samples[0] = 0.0
        simulated = rc_model.simulate_lowpass(samples, period, 0.033)
        exact = rc_model.step_toward(3.3, 0.0, 0.033, np.arange(2000) * period)
        np.testing.assert_allclose(simulated, exact, atol=1e-12)


class ReportTest(unittest.TestCase):
    def test_lecture_table(self) -> None:
        lines = rc_step_lab.calc_report(3300, 10e-6)
        self.assertEqual(lines[0], "τ = R × C = 3300 Ω × 10 µF = 0.033 s = 33 ms")
        self.assertEqual(lines[2:6], ["  1τ = 33 ms → 2.09 V (63.2%)", "  2τ = 66 ms → 2.85 V (86.5%)",
                                      "  3τ = 99 ms → 3.14 V (95.0%)", "  5τ = 165 ms → 3.28 V (99.3%)"])
        self.assertEqual(lines[-1], "(Lab 2 미리 보기) 차단 주파수 fc = 1 / (2πRC) = 4.823 Hz")

    def test_rejects_wrong_inputs(self) -> None:
        for arguments in ((0, 10e-6), (3300, -1e-6), (3300, 10e-6, 0.0), (float("nan"), 10e-6)):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                rc_step_lab.calc_report(*arguments)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rc_step_lab.main(["calc", "--ohms", "3300", "--microfarads", "0"]), 2)


class FigureTest(unittest.TestCase):
    def test_step_response_facts(self) -> None:
        _, facts = render_figure("step-response", rc_step_lab.FIGURES)
        self.assertEqual(facts[:4], ["1τ (33ms): 2.09V (63.2%)", "2τ (66ms): 2.85V (86.5%)",
                                     "3τ (99ms): 3.14V (95.0%)", "5τ (165ms): 3.28V (99.3%)"])

    def test_comparison_against_deadline(self) -> None:
        _, facts = render_figure("rc-comparison", rc_step_lab.FIGURES)
        self.assertEqual(facts[2], "τ 100ms: 95% 도달 299.6ms, 20ms 시점 0.60V (18%)")

    def test_square_wave_and_highpass(self) -> None:
        _, facts = render_figure("charge-discharge", rc_step_lab.FIGURES)
        self.assertEqual(facts[2], "τ 100ms: 세 번째 주기 출력 0.87 ~ 2.41V")
        _, high_facts = render_figure("highpass-step", rc_step_lab.FIGURES)
        self.assertEqual(high_facts[0], "고역통과: 켜진 순간 +3.3V로 뛰고 1τ 뒤 1.21V, 200ms 뒤 거의 0V")

    def test_why_not_instant(self) -> None:
        figure, facts = render_figure("why-not-instant", rc_step_lab.FIGURES)
        current = figure.axes[1].get_lines()[0].get_ydata()
        self.assertAlmostEqual(current[0], 1.0)
        self.assertTrue(all(later < earlier for earlier, later in zip(current, current[1:])))
        self.assertIn("0.3679 mA (36.8%)", facts[1])


if __name__ == "__main__":
    unittest.main()
