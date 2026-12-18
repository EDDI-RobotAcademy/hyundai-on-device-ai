"""Lab 4 도구 테스트: 점검기, 본문 09·10·23·25절 숫자, 가상 로직 애널라이저, 센서 읽기, 지연, 센서 장애, 그림·창의 숫자.

실행: python3 -m unittest discover -s lab4-measuring-timing-and-pipeline -v  (차시 폴더에서)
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

import check_measurement_exercises  # noqa: E402
import timing_measurement_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_MEASUREMENT = '''
import math


def require_times(times, minimum_count):
    if len(times) < minimum_count:
        raise ValueError("too few")
    for moment in times:
        if isinstance(moment, bool) or not isinstance(moment, (int, float)) or not math.isfinite(moment):
            raise ValueError("number")


def error_summary(target_ms, observed_ms):
    if len(target_ms) != len(observed_ms):
        raise ValueError("length")
    require_times(target_ms, 1)
    require_times(observed_ms, 1)
    errors = [abs(observed - target) for target, observed in zip(target_ms, observed_ms)]
    return (max(errors), sum(errors) / len(errors))


def intervals(times_ms):
    require_times(times_ms, 2)
    return [later - earlier for earlier, later in zip(times_ms, times_ms[1:])]


def frequency_from_edges(rising_edges_seconds):
    gaps = intervals(rising_edges_seconds)
    if min(gaps) <= 0:
        raise ValueError("order")
    return (len(rising_edges_seconds) - 1) / (rising_edges_seconds[-1] - rising_edges_seconds[0])
'''

MUTANTS = (
    ("절댓값 없이 평균", "errors = [abs(observed - target)", "errors = [(observed - target)", "error_summary"),
    ("합계를 돌려준다", "sum(errors) / len(errors))", "sum(errors))", "error_summary"),
    ("간격 대신 시각", "    return [later - earlier for earlier, later in zip(times_ms, times_ms[1:])]",
     "    return list(times_ms[1:])", "intervals"),
    ("주기를 돌려준다", "    return (len(rising_edges_seconds) - 1) / (rising_edges_seconds[-1] - rising_edges_seconds[0])",
     "    return (rising_edges_seconds[-1] - rising_edges_seconds[0]) / (len(rising_edges_seconds) - 1)", "frequency_from_edges"),
    ("에지 수로 나눈다", "(len(rising_edges_seconds) - 1) /", "len(rising_edges_seconds) /", "frequency_from_edges"),
    ("순서를 확인하지 않는다", "    if min(gaps) <= 0:\n        raise ValueError(\"order\")\n", "", "frequency_from_edges"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "measurement_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_measurement_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_MEASUREMENT)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"error_summary": (10, 10), "intervals": (10, 10), "frequency_from_edges": (10, 10)})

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


class ErrorsTest(unittest.TestCase):
    def test_lecture_numbers(self) -> None:
        self.assertEqual(lab.section_25_lines(), ["최대 절대 시각 오차: 0.90 ms", "평균 절대 시각 오차: 0.375 ms"])
        report = lab.errors_report()
        self.assertIn("최대 0.7 ms, 평균 0.325 ms", report[6])
        self.assertIn("10회 뒤 4 ms, 100회 뒤 40 ms", report[7])
        with self.assertRaises(ValueError):
            lab.error_summary([0, 10], [0])

    def test_decomposition_recovers_known_parts(self) -> None:
        events = np.arange(30)
        targets = events * 10.0
        parts = lab.decompose(targets.tolist(), (targets + 0.3 + 0.02 * events).tolist())
        self.assertAlmostEqual(parts.offset, 0.3)
        self.assertAlmostEqual(parts.extra_per_period, 0.02)
        self.assertLess(float(np.abs(parts.residuals).max()), 1e-9)
        self.assertAlmostEqual(parts.interval_spread(), 0.0)


class AnalyzerTest(unittest.TestCase):
    def test_section_23(self) -> None:
        fine = lab.measure_capture(lab.capture_pwm(1.02e-3, 0.25, 1e6, 40))
        self.assertAlmostEqual(fine.frequency(), 980.392, places=1)
        self.assertAlmostEqual(fine.mean_duty(), 0.25, places=3)
        coarse = lab.measure_capture(lab.capture_pwm(1.02e-3, 0.25, 20e3, 40))
        self.assertAlmostEqual(float(coarse.periods.min()), 1.0e-3, places=9)       # 50µs 칸에 맞춰 보인다
        self.assertAlmostEqual(float(coarse.periods.max()), 1.05e-3, places=9)
        self.assertIsNone(lab.measure_capture(lab.Capture(np.arange(3.0), np.zeros(3, dtype=int))))   # 에지 없음 → 아직 잴 수 없음
        with self.assertRaises(ValueError):
            lab.capture_pwm(1e-3, 1.0, 1e6, 4)


class SensorAndPipelineTest(unittest.TestCase):
    def test_staleness(self) -> None:
        slow = lab.read_pattern(10e-3, 12e-3, 100)
        self.assertEqual((slow.repeated_reads(), slow.missed_samples()), (16, 0))
        fast = lab.read_pattern(10e-3, 5e-3, 100)
        self.assertEqual((fast.repeated_reads(), fast.missed_samples()), (0, 100))
        same = lab.read_pattern(10e-3, 10e-3, 100)
        self.assertEqual((same.repeated_reads(), same.missed_samples()), (0, 0))

    def test_pipeline(self) -> None:
        delay = lab.pipeline_delay(0.0123, 0.004, 0.0071)
        self.assertAlmostEqual(delay.sample_wait, 1.7e-3)
        self.assertAlmostEqual(delay.read_wait, 3.1e-3)
        self.assertAlmostEqual(delay.work, 1.5e-3)
        self.assertAlmostEqual(delay.pwm_wait, 0.4e-3)
        totals = [item.total() for item in lab.pipeline_delays(500)]
        self.assertGreaterEqual(min(totals), 1.5e-3)
        self.assertLessEqual(max(totals), 10e-3 + 10e-3 + 1.5e-3 + 1e-3)

    def test_fault(self) -> None:
        held = lab.fault_run(None)
        self.assertIsNone(held.safe_from)
        self.assertLess(held.duties[-1], 0.6)
        guarded = lab.fault_run(30e-3)
        self.assertAlmostEqual(guarded.safe_from, 0.33)
        self.assertEqual(guarded.duties[-1], lab.SAFE_DUTY)
        self.assertTrue(np.all(guarded.duties[guarded.read_times < 0.3] == held.duties[held.read_times < 0.3]))

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["analyzer", "--duty-percent", "100"]), 2)
            self.assertEqual(lab.main(["staleness", "--sensor-period-ms", "0"]), 2)
            self.assertEqual(lab.main(["pipeline", "--trials", "0"]), 2)
            self.assertEqual(lab.main(["fault", "--timeout-ms", "-1"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, analyzer = render_figure("logic-analyzer", lab.FIGURES)
        self.assertIn("980.4 Hz", analyzer[1])
        self.assertIn("979.9 Hz", analyzer[2])
        _, errors = render_figure("offset-drift-jitter", lab.FIGURES)
        self.assertEqual(errors[:2], lab.section_25_lines())
        _, fault = render_figure("sensor-fault-timeout", lab.FIGURES)
        self.assertIn("0.33초부터", fault[1])
        for name in ("jitter-and-drift-examples", "sensor-staleness", "sensor-to-pwm-latency"):
            render_figure(name, lab.FIGURES)

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        explorer.sliders["jitter-ms"].set_val(0.0)
        explorer.sliders["drift-us"].set_val(100.0)
        lines = explorer.readout_lines()
        self.assertIn("  offset  +0.200 ms", lines)
        self.assertIn("  drift   +100 us/event", lines)
        self.assertIn("drift alone is 100 ms", lines)
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_analyzer_scene)
        self.assertIn("waiting for two rising edges", scene.show_frame(0)[0])
        self.assertIn("1020.0 us →  980.4 Hz", scene.show_frame(lab.ANIMATION_FRAMES - 1)[0])
        exact = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_analyzer_scene, {"actual-period-us": 1000.0})
        self.assertIn("1000.0 Hz, duty  25.0 %", exact.show_frame(lab.ANIMATION_FRAMES - 1)[0])


if __name__ == "__main__":
    unittest.main()
