"""Lab 3 도구 테스트: 점검기, 세 필터, 본문 20절 재현, 그림·슬라이더 창의 숫자를 확인한다.

실행: python3 -m unittest discover -s lab3-three-filters -v  (차시 폴더에서)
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
sys.path.insert(1, str(HERE.parent / "lab1-spread-and-bias"))     # digital_filters가 sensor_model을 쓴다

import check_smoothing_exercises  # noqa: E402
import digital_filters  # noqa: E402
import smoothing_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_SMOOTHING = '''
import math


def checked_values(values):
    for value in values:
        if isinstance(value, bool) or not math.isfinite(value):
            raise ValueError("value")
    return values


def checked_window(window):
    if type(window) is not int or window < 1:
        raise ValueError("window")


def moving_average(values, window):
    checked_window(window)
    checked_values(values)
    result = []
    for index in range(len(values)):
        recent = values[max(0, index - window + 1):index + 1]
        result.append(sum(recent) / len(recent))
    return result


def moving_median(values, window):
    checked_window(window)
    checked_values(values)
    result = []
    for index in range(len(values)):
        recent = sorted(values[max(0, index - window + 1):index + 1])
        middle = len(recent) // 2
        if len(recent) % 2:
            result.append(float(recent[middle]))
        else:
            result.append((recent[middle - 1] + recent[middle]) / 2)
    return result


def exponential_moving_average(values, alpha):
    if isinstance(alpha, bool) or not math.isfinite(alpha) or not 0 < alpha <= 1:
        raise ValueError("alpha")
    checked_values(values)
    result = []
    for value in values:
        result.append(float(value) if not result else alpha * value + (1 - alpha) * result[-1])
    return result
'''

MUTANTS = (
    ("앞부분을 window로 나눈다", "        result.append(sum(recent) / len(recent))", "        result.append(sum(recent) / window)",
     "moving_average"),
    ("미래 값을 쓴다 (가운데 정렬)", "        recent = values[max(0, index - window + 1):index + 1]",
     "        recent = values[max(0, index - window // 2):index + window // 2 + 1]", "moving_average"),
    ("짝수 개에서 한쪽만", "            result.append((recent[middle - 1] + recent[middle]) / 2)",
     "            result.append(float(recent[middle]))", "moving_median"),
    ("정렬하지 않는다", "        recent = sorted(values[max(0, index - window + 1):index + 1])",
     "        recent = values[max(0, index - window + 1):index + 1]", "moving_median"),
    ("원본을 정렬한다", "        recent = sorted(values[max(0, index - window + 1):index + 1])",
     "        values.sort()\n        recent = values[max(0, index - window + 1):index + 1]", "moving_median"),
    ("α를 거꾸로", "alpha * value + (1 - alpha) * result[-1]", "(1 - alpha) * value + alpha * result[-1]",
     "exponential_moving_average"),
    ("첫 출력을 0에서 시작", "        result.append(float(value) if not result else alpha * value + (1 - alpha) * result[-1])",
     "        result.append(alpha * value + (1 - alpha) * (result[-1] if result else 0.0))", "exponential_moving_average"),
    ("α 0을 받는다", "not 0 < alpha <= 1", "not 0 <= alpha <= 1", "exponential_moving_average"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "smoothing_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_smoothing_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_SMOOTHING)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"moving_average": (10, 10), "moving_median": (10, 10), "exponential_moving_average": (11, 11)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_smoothing_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_SMOOTHING)
                results = checked(CORRECT_SMOOTHING.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class FilterTest(unittest.TestCase):
    def test_filters_are_causal_and_match_a_plain_loop(self) -> None:
        values = np.array([24.0, 25.0, 26.0, 30.0, 25.0])
        np.testing.assert_allclose(digital_filters.moving_average(values, 3), [24.0, 24.5, 25.0, 27.0, 27.0])
        np.testing.assert_allclose(digital_filters.moving_median(values, 3), [24.0, 24.5, 25.0, 26.0, 26.0])
        np.testing.assert_allclose(digital_filters.exponential_moving_average(values, 0.5), [24.0, 24.5, 25.25, 27.625, 26.3125])
        changed = values.copy()
        changed[-1] = 99.0                                                 # 마지막 값을 바꿔도 앞의 출력은 그대로
        for function, setting in ((digital_filters.moving_average, 3), (digital_filters.moving_median, 3),
                                  (digital_filters.exponential_moving_average, 0.5)):
            np.testing.assert_array_equal(function(changed, setting)[:-1], function(values, setting)[:-1])
        np.testing.assert_array_equal(values, [24.0, 25.0, 26.0, 30.0, 25.0])
        for call in (lambda: digital_filters.moving_average(values, 0), lambda: digital_filters.moving_median(values, True),
                     lambda: digital_filters.exponential_moving_average(values, 0.0)):
            with self.assertRaises(ValueError):
                call()

    def test_reaction_none_is_not_zero(self) -> None:
        elapsed = np.arange(0, 20, 0.05)
        self.assertIsNone(digital_filters.reaction_seconds(elapsed, np.full(len(elapsed), 25.0)))
        self.assertEqual(digital_filters.reaction_seconds(elapsed, np.full(len(elapsed), 27.0)), 0.0)
        self.assertAlmostEqual(digital_filters.window_span_seconds(15, 20), 0.70)


class LectureTest(unittest.TestCase):
    def test_compare_reproduces_lecture_section_20(self) -> None:
        lines = smoothing_lab.compare_report()
        self.assertEqual(lines[1:5], ["원본 | 표준편차 0.306°C | 반응 0.00s", "이동평균 7개 | 표준편차 0.105°C | 반응 0.20s",
                                      "중앙값 5개 | 표준편차 0.145°C | 반응 0.10s", "EMA 0.2 | 표준편차 0.091°C | 반응 0.20s"])
        self.assertEqual(lines[5], "5.45초 튐(+3.8°C) 주변 0.5초에서 기준과의 최대 차이(°C): 원본 3.66, 이동평균 7개 0.62, "
                                   "중앙값 5개 0.45, EMA 0.2 0.79")
        self.assertEqual(lines[6], "보관해야 하는 값의 수: 이동평균 7개 → 7개, 중앙값 5개 → 5개, EMA 0.2 → 1개")   # EMA는 이전 출력 하나

    def test_window_and_spike_match_sections_09_and_10(self) -> None:
        self.assertEqual(smoothing_lab.window_report([3, 15])[1:3], ["최근 3개: 첫 샘플과 마지막 샘플 사이 0.10초",
                                                                     "최근 15개: 첫 샘플과 마지막 샘플 사이 0.70초"])
        self.assertEqual(smoothing_lab.spike_report([25.0, 25.2, 47.0])[1], "평균 32.4, 중앙값 25.2")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(smoothing_lab.main(["compare", "--alpha", "0"]), 2)
            self.assertEqual(smoothing_lab.main(["window", "--counts", "0"]), 2)


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, median = render_figure("median-vs-spike", smoothing_lab.FIGURES)
        self.assertEqual(median[3:5], ["진짜 0.1초 사건(+4°C)이 출력에 남긴 높이: 이동평균 5개 +1.60 °C",
                                       "진짜 0.1초 사건(+4°C)이 출력에 남긴 높이: 중앙값 5개 +0.01 °C"])
        _, step = render_figure("step-delay", smoothing_lab.FIGURES)
        self.assertEqual(step[0], "이동평균 7개: 26.0°C까지 0.15초, 26.8°C(90%)까지 0.30초")
        self.assertEqual(step[4], "EMA 0.1: 26.0°C까지 0.30초, 26.8°C(90%)까지 1.05초")
        _, ema = render_figure("ema-010-vs-065", smoothing_lab.FIGURES)
        self.assertEqual(ema[:2], ["EMA 0.1: 표준편차 0.050°C, 반응 0.30s", "EMA 0.65: 표준편차 0.217°C, 반응 0.00s"])
        points = smoothing_lab.tradeoff_points()
        for curve in points.values():
            reactions, spreads = zip(*curve)
            self.assertLess(spreads[-1], spreads[0])                       # 더 강하게 거를수록 덜 흔들리고
            self.assertGreater(reactions[-1], reactions[0])                # 더 늦다


class ExplorerTest(unittest.TestCase):
    def test_longer_window_smoother_and_slower(self) -> None:
        explorer = snapshot_explorer(smoothing_lab.EXPLORE_TITLE, 2, smoothing_lab.EXPLORE_CONTROLS, smoothing_lab.redraw_explorer)
        self.assertIn("MA 7         0.105   0.20    0.62", explorer.readout_lines())
        explorer.sliders["window"].set_val(15)
        self.assertIn("MA 15        0.064   0.35    0.36", explorer.readout_lines())
        explorer.sliders["noise-celsius"].set_val(0.0)
        lines = explorer.readout_lines()
        self.assertIn("Raw          0.032   0.00    3.80", lines)               # 잡음 0: 튐 +3.8만 남는다
        self.assertIn("Median 5     0.029   0.10    0.01", lines)               # 중앙값은 그 튐을 지운다
        self.assertEqual(len(explorer.plot_axes[0].get_lines()), 5)

    def test_snapshot_command_and_no_window_without_display(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "explore.png"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(smoothing_lab.main(["explore", "--alpha", "0.65", "--snapshot", str(path)]), 0)
            self.assertTrue(path.stat().st_size > 0)
            self.assertIn("EMA 0.65     0.217   0.00", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(smoothing_lab.main(["explore"]), 3)        # Agg 백엔드: 창을 띄울 수 없다고 알린다
        self.assertIn("explore --snapshot", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
