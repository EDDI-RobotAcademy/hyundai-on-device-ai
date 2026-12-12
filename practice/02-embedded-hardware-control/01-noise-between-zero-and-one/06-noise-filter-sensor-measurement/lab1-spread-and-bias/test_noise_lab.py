"""Lab 1 도구 테스트: 점검기, 합성 데이터, 통계, 그림·슬라이더 창의 숫자를 확인한다.

실행: python3 -m unittest discover -s lab1-spread-and-bias -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_spread_exercises  # noqa: E402
import noise_lab  # noqa: E402
import sensor_model  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_SPREAD = '''
import math


def numbers(values, minimum):
    if len(values) < minimum:
        raise ValueError("too few")
    for value in values:
        if isinstance(value, bool) or not math.isfinite(value):
            raise ValueError("not a measurement")
    return values


def mean(values):
    numbers(values, 1)
    return sum(values) / len(values)


def sample_standard_deviation(values):
    numbers(values, 2)
    center = mean(values)
    return math.sqrt(sum((value - center) ** 2 for value in values) / (len(values) - 1))


def bias(values, reference):
    if isinstance(reference, bool) or not math.isfinite(reference):
        raise ValueError("reference")
    return mean(values) - reference
'''

MUTANTS = (
    ("정수 나눗셈", "    return sum(values) / len(values)", "    return sum(values) // len(values)", "mean"),
    ("bool을 받는다", "        if isinstance(value, bool) or not math.isfinite(value):", "        if not math.isfinite(value):", "mean"),
    ("N으로 나눈다", "/ (len(values) - 1))", "/ len(values))", "sample_standard_deviation"),
    ("제곱근을 빠뜨린다", "    return math.sqrt(sum((value - center) ** 2 for value in values) / (len(values) - 1))",
     "    return sum((value - center) ** 2 for value in values) / (len(values) - 1)", "sample_standard_deviation"),
    ("값 하나를 받는다", "    numbers(values, 2)", "    numbers(values, 1)", "sample_standard_deviation"),
    ("부호를 거꾸로", "    return mean(values) - reference", "    return reference - mean(values)", "bias"),
    ("정렬해서 원본을 바꾼다", "    numbers(values, 1)\n", "    numbers(values, 1)\n    values.sort()\n", "mean"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "spread_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_spread_exercises.SPECIFICATIONS)


def readout_number(line: str) -> float:
    return float(line.split()[1])


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_SPREAD)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"mean": (10, 10), "sample_standard_deviation": (10, 10), "bias": (9, 9)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_spread_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_SPREAD)
                results = checked(CORRECT_SPREAD.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class SensorModelTest(unittest.TestCase):
    def test_lecture_data_matches_section_20(self) -> None:
        record = sensor_model.lecture_temperature()
        self.assertEqual(len(record.elapsed_seconds), 400)
        self.assertEqual(record.spike_indices, (109, 305))
        stable = record.raw_celsius[sensor_model.stable_mask(record.elapsed_seconds)]
        self.assertEqual(f"{np.std(stable, ddof=1):.3f}", "0.306")
        self.assertEqual(float(record.truth_celsius[200] - record.truth_celsius[199]) > 1.9, True)   # 10.0초부터 +2
        quiet = sensor_model.lecture_temperature(noise_celsius=0.0, spikes=())
        np.testing.assert_array_equal(quiet.raw_celsius, quiet.truth_celsius)
        with self.assertRaises(ValueError):
            sensor_model.lecture_temperature(spikes=((25.0, 1.0),))

    def test_summary_keeps_missing_reference_apart_from_zero_bias(self) -> None:
        summary = sensor_model.summarize([24.9, 25.2, 25.0, 24.8, 25.1])
        self.assertIsNone(summary.bias)
        self.assertAlmostEqual(summary.sample_standard_deviation, math.sqrt(0.025))
        self.assertAlmostEqual(summary.standard_error, math.sqrt(0.025 / 5))
        self.assertAlmostEqual(sensor_model.summarize([25.7, 25.9, 25.8], 25.0).bias, 0.8)
        values = [25.0, 26.0]
        sensor_model.summarize(values)
        self.assertEqual(values, [25.0, 26.0])
        for bad in ([25.0], [25.0, float("nan")], [[25.0, 26.0]]):
            with self.assertRaises(ValueError):
                sensor_model.summarize(bad)
        with self.assertRaises(ValueError):
            sensor_model.summarize([25.0, 26.0], float("inf"))


class CalculationTest(unittest.TestCase):
    def test_stats_matches_lecture_section_06(self) -> None:
        lines = noise_lab.stats_report([24.9, 25.2, 25.0, 24.8, 25.1], 25.0)
        self.assertEqual(lines[1], "평균 = 125 / 5 = 25.000 °C")
        self.assertTrue(lines[2].startswith("표본 표준편차 s = √(0.1 / 4) = 0.158 °C"))
        self.assertEqual(noise_lab.stats_report([25.7, 25.9, 25.8], 25.0)[4], "편향 = 평균 - 기준 = 25.800 - 25 = +0.800 °C")
        self.assertIn("편향은 알 수 없다", noise_lab.stats_report([25.0, 25.2])[-1])

    def test_averaging_shrinks_spread_but_keeps_bias(self) -> None:
        lines = noise_lab.average_report(0.8, 0.33, [1, 1000], 200, 1)
        self.assertIn("(기준과 차이 +0.776)", lines[1])
        self.assertIn("(기준과 차이 +0.799), 평균들의 흩어짐 0.011 °C", lines[2])
        for call in (lambda: noise_lab.average_report(0.8, -1.0, [1], 200, 1),
                     lambda: noise_lab.average_report(0.8, 0.33, [100000], 200, 1),
                     lambda: noise_lab.average_report(0.8, 0.33, [0], 200, 1)):
            with self.assertRaises(ValueError):
                call()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(noise_lab.main(["stats", "--values", "25", "nan"]), 2)

    def test_quantize(self) -> None:
        np.testing.assert_array_equal(noise_lab.quantize(np.array([25.1, 25.13, 24.87]), 0.25), [25.0, 25.25, 24.75])
        np.testing.assert_array_equal(noise_lab.quantize(np.array([25.13]), 0.0), [25.13])


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, measured = render_figure("measured-vs-reference", noise_lab.FIGURES)
        self.assertEqual(measured[1], "합성 데이터 1~4초(실제 온도 거의 일정): 표본 표준편차 0.306 °C")
        _, kinds = render_figure("four-kinds", noise_lab.FIGURES)
        self.assertEqual(kinds[2], "bias +0.8: 평균 25.79, 중앙값 25.79, 표준편차 0.09, 편향 +0.79 °C")
        _, averaging = render_figure("averaging-keeps-bias", noise_lab.FIGURES)
        self.assertEqual(averaging[3], "N = 1000: 평균 25.813 °C")
        _, precision = render_figure("precision-vs-accuracy", noise_lab.FIGURES)
        self.assertEqual(precision[1], "precise, NOT accurate: 표준편차 0.05 °C, 편향 +0.80 °C")


class ExplorerTest(unittest.TestCase):
    def make(self, **initial: float):
        return snapshot_explorer(noise_lab.EXPLORE_TITLE, 2, noise_lab.EXPLORE_CONTROLS, noise_lab.redraw_explorer, initial)

    def test_bias_moves_mean_and_spike_moves_mean_not_median(self) -> None:
        explorer = self.make()
        start = explorer.readout_lines()
        self.assertIn("Bias       -0.021 °C", start)
        explorer.sliders["bias-celsius"].set_val(0.8)
        lines = explorer.readout_lines()
        self.assertIn("Bias       +0.779 °C", lines)
        self.assertEqual(lines[3], start[3])                               # 편향은 퍼짐을 바꾸지 않는다
        explorer.sliders["bias-celsius"].set_val(0.0)
        explorer.sliders["spike-celsius"].set_val(10.0)
        spiked = explorer.readout_lines()
        self.assertLess(abs(readout_number(spiked[2]) - readout_number(start[2])), 0.002)   # 중앙값은 거의 그대로
        self.assertAlmostEqual(readout_number(spiked[1]) - readout_number(start[1]), 10.0 / 400, delta=0.0011)   # 평균은 10/400만큼
        explorer.sliders["spike-celsius"].set_val(0.0)
        explorer.sliders["drift-celsius-per-minute"].set_val(3.0)
        drifted = explorer.readout_lines()
        self.assertIn("Mean 15-20 s 25.856 °C", drifted)
        self.assertEqual(len(explorer.plot_axes[0].get_lines()[0].get_xdata()), 400)

    def test_snapshot_command_and_no_window_without_display(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "explore.png"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(noise_lab.main(["explore", "--bias-celsius", "0.8", "--snapshot", str(path)]), 0)
            self.assertTrue(path.stat().st_size > 0)
            self.assertIn("Bias       +0.779 °C", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(noise_lab.main(["explore"]), 3)        # Agg 백엔드: 창을 띄울 수 없다고 알린다
        self.assertIn("explore --snapshot", errors.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(noise_lab.main(["explore", "--noise-celsius", "5"]), 2)


if __name__ == "__main__":
    unittest.main()
