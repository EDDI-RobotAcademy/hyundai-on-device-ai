"""Lab 2 도구 테스트: 점검기, 합성 캡처와 측정, 그림·슬라이더 창의 숫자를 확인한다.

실행: python3 -m unittest discover -s lab2-reading-the-signal -v  (차시 폴더에서)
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

import capture_model  # noqa: E402
import check_signal_exercises  # noqa: E402
import signal_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_SIGNAL = '''
import math


def logic_levels(volts, threshold_volts):
    if not math.isfinite(threshold_volts) or not all(math.isfinite(value) for value in volts):
        raise ValueError("not finite")
    return [value >= threshold_volts for value in volts]


def rising_edges(levels):
    if any(type(level) is not bool for level in levels):
        raise ValueError("bool")
    return [index for index in range(1, len(levels)) if not levels[index - 1] and levels[index]]


def measure_pwm(levels, sample_hertz):
    if not math.isfinite(sample_hertz) or sample_hertz <= 0:
        raise ValueError("rate")
    edges = rising_edges(levels)
    if len(edges) < 2:
        raise ValueError("not enough edges")
    span = edges[-1] - edges[0]
    frequency = (len(edges) - 1) * sample_hertz / span
    duty = sum(levels[edges[0]:edges[-1]]) / span * 100
    return frequency, duty
'''

MUTANTS = (
    ("문턱과 같으면 LOW로 본다", "    return [value >= threshold_volts for value in volts]",
     "    return [value > threshold_volts for value in volts]", "logic_levels"),
    ("망가진 샘플을 받는다", "not math.isfinite(threshold_volts) or not all(math.isfinite(value) for value in volts)",
     "not math.isfinite(threshold_volts)", "logic_levels"),
    ("0번 샘플도 에지로 센다", "for index in range(1, len(levels)) if not levels[index - 1] and levels[index]]",
     "for index in range(len(levels)) if not levels[index - 1] and levels[index]]", "rising_edges"),
    ("하강 에지를 센다", "if not levels[index - 1] and levels[index]]", "if levels[index - 1] and not levels[index]]",
     "rising_edges"),
    ("에지 하나로도 잰다", "    if len(edges) < 2:", "    if len(edges) < 1:", "measure_pwm"),
    ("캡처 전체로 듀티비를 잰다", "    duty = sum(levels[edges[0]:edges[-1]]) / span * 100",
     "    duty = sum(levels) / len(levels) * 100", "measure_pwm"),
    ("주기 개수 대신 에지 개수로 나눈다", "    frequency = (len(edges) - 1) * sample_hertz / span",
     "    frequency = len(edges) * sample_hertz / span", "measure_pwm"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "signal_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_signal_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_SIGNAL)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"logic_levels": (8, 8), "rising_edges": (8, 8), "measure_pwm": (8, 8)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_signal_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_SIGNAL)
                results = checked(CORRECT_SIGNAL.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))

    def test_changing_the_argument_is_reported(self) -> None:
        source = CORRECT_SIGNAL.replace("    return [value >= threshold_volts for value in volts]",
                                        "    volts.reverse()\n    volts.reverse()\n    volts.append(0.0)\n"
                                        "    return [value >= threshold_volts for value in volts[:-1]]", 1)
        results = checked(source)["logic_levels"]
        self.assertEqual(results[0].status, CaseStatus.ARGUMENT_CHANGED)


class CaptureModelTest(unittest.TestCase):
    def test_ideal_capture_measures_exactly(self) -> None:
        _, volts = capture_model.synthetic_capture(500.0, 0.6, 0.020, 1e6)
        self.assertEqual(set(np.unique(volts)), {0.0, 3.3})
        measurement = capture_model.measure_pwm(capture_model.logic_levels(volts, 1.65), 1e6)
        self.assertEqual(measurement.frequency_hertz, 500.0)
        self.assertEqual(measurement.duty_ratio, 0.6)
        self.assertEqual(measurement.rising_edge_count, 9)
        _, partial = capture_model.synthetic_capture(500.0, 0.6, 0.0215, 1e6)     # 끝에 덜 찍힌 주기가 있어도
        partial_measurement = capture_model.measure_pwm(capture_model.logic_levels(partial, 1.65), 1e6)
        self.assertEqual(partial_measurement.duty_ratio, 0.6)                      # 완전한 주기만 쓴다
        with self.assertRaises(capture_model.NotEnoughEdges):
            capture_model.measure_pwm(np.array([False, True, True, False]), 1e6)    # 상승 에지 하나

    def test_rise_time_is_ten_to_ninety_percent(self) -> None:
        _, falling_and_rising = capture_model.synthetic_capture(100.0, 0.5, 0.012, 1e6,
                                                                capture_model.Imperfections(rise_seconds=100e-6))
        segment = falling_and_rising[10000:11000]     # 10ms에서 다시 오른다
        ten, ninety = np.argmax(segment >= 0.33), np.argmax(segment >= 2.97)
        self.assertAlmostEqual((ninety - ten) / 1e6 * 1e6, 100.0, delta=2.0)

    def test_jitter_moves_both_edges(self) -> None:
        rises, falls = capture_model.edge_times(1000.0, 0.5, 0.1, 20e-6, np.random.default_rng(5))
        grid = np.arange(len(rises)) * 0.001
        for edges, offset in ((rises, 0.0), (falls, 0.0005)):
            shift = edges - grid - offset
            self.assertGreater(float(np.std(shift)), 10e-6)       # 상승·하강 에지가 각자 흔들린다 (σ 20µs 가정)
        self.assertTrue(np.all(falls >= rises))
        ideal_rises, ideal_falls = capture_model.edge_times(1000.0, 0.5, 0.1, 0.0, None)
        np.testing.assert_allclose(ideal_falls - ideal_rises, 0.0005)

    def test_noise_needs_a_generator_and_measure_needs_edges(self) -> None:
        with self.assertRaises(ValueError):
            capture_model.synthetic_capture(1000.0, 0.5, 0.01, 1e6, capture_model.Imperfections(noise_volts=0.1))
        with self.assertRaises(capture_model.NotEnoughEdges):
            capture_model.measure_pwm(np.ones(100, dtype=bool), 1e6)
        with self.assertRaises(ValueError):
            capture_model.Imperfections(jitter_seconds=-1.0)

    def test_hysteresis_removes_extra_edges(self) -> None:
        volts = np.array([0.0, 1.6, 1.7, 1.6, 1.7, 2.2, 1.6, 1.3, 1.7, 0.5, 2.5])
        self.assertEqual(len(capture_model.rising_edge_indices(capture_model.logic_levels(volts, 1.65))), 4)
        self.assertEqual(len(capture_model.rising_edge_indices(capture_model.hysteresis_levels(volts, 1.2, 2.1))), 2)


class ReportTest(unittest.TestCase):
    def test_read_lecture_examples(self) -> None:
        self.assertEqual(signal_lab.read_report(2.0, 1.2)[:2], ["주파수 = 1 / 2 ms = 500 Hz", "듀티비 = 1.2 / 2 × 100 = 60%"])
        self.assertTrue(signal_lab.read_report(2.0, 1.2)[3].endswith("= 1.98 V"))
        for call in (lambda: signal_lab.read_report(2.0, 3.0), lambda: signal_lab.read_report(0.0, 0.0)):
            with self.assertRaises(ValueError):
                call()

    def test_measure_report(self) -> None:
        lines = signal_lab.measure_report(500.0, 60.0)
        self.assertEqual(lines[3], "측정: 500 Hz, 듀티비 60.0% (상승 에지 9개)")
        noisy = signal_lab.measure_report(1000.0, 30.0, imperfections=capture_model.Imperfections(100e-6, 0.15, 0.0))
        self.assertTrue(noisy[-1].startswith("→ 상승 에지가 예상(약 19개)보다 많다"))
        self.assertEqual(signal_lab.measure_report(1000.0, 100.0)[-1],
                         "측정 불가: 상승 에지가 0개뿐이라 주기를 잴 수 없다 (0%·100%이거나 캡처가 짧다)")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(signal_lab.main(["measure", "--hertz", "1000", "--duty", "30", "--capture-ms", "5000"]), 2)
            self.assertEqual(signal_lab.main(["measure", "--hertz", "1000", "--duty", "130"]), 2)


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, scope = render_figure("scope-1khz-30", signal_lab.FIGURES)
        self.assertTrue(scope[1].endswith("1000 Hz, 듀티비 30.0%"))
        _, instruments = render_figure("three-instruments", signal_lab.FIGURES)
        self.assertTrue(instruments[0].endswith("시간 평균 1.65 V") and instruments[1].endswith("시간 평균 1.65 V"))
        self.assertIn("로직 분석기 100 Hz", instruments[1])
        _, noise = render_figure("noise-and-threshold", signal_lab.FIGURES)
        self.assertTrue(noise[0].endswith("문턱 두 개: 3개"))
        _, timing = render_figure("software-vs-hardware-timing", signal_lab.FIGURES)
        self.assertIn("범위 1000 ~ 1000 µs", timing[0])
        self.assertIn("범위 934 ~ 1069 µs", timing[1])


class ExplorerTest(unittest.TestCase):
    def test_sliders_break_and_fix_the_measurement(self) -> None:
        explorer = snapshot_explorer(signal_lab.EXPLORE_TITLE, 2, signal_lab.EXPLORE_CONTROLS, signal_lab.redraw_explorer)
        lines = explorer.readout_lines()
        self.assertEqual(lines[1], "Mean V:   0.990 V (ideal 0.990)")
        self.assertEqual(lines[3:6], ["Edges:    4 (true: 4)", "Measured: 1000 Hz", "          30.0 %"])
        explorer.sliders["rise-microseconds"].set_val(150.0)
        explorer.sliders["noise-millivolts"].set_val(200.0)
        self.assertEqual(explorer.readout_lines()[-1], "the threshold more than once.")
        explorer.sliders["threshold-volts"].set_val(3.1)
        explorer.sliders["noise-millivolts"].set_val(0.0)
        explorer.sliders["rise-microseconds"].set_val(300.0)     # 느린 에지가 3.1V에 닿지 못한다
        self.assertEqual(explorer.readout_lines()[-2], "Measured: not possible")


if __name__ == "__main__":
    unittest.main()
