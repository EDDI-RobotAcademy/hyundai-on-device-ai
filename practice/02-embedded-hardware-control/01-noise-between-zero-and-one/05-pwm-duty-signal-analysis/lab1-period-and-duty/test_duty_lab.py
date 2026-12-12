"""Lab 1 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림·슬라이더 창의 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab1-period-and-duty -v  (차시 폴더에서)
슬라이더 창은 화면 없이(Agg) 만들어 슬라이더 값을 바꿔 본다. 실제 창은 띄우지 않는다.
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

matplotlib.use("Agg")       # 테스트 중에는 어떤 경우에도 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_duty_exercises  # noqa: E402
import duty_lab  # noqa: E402
import explorer_tool  # noqa: E402
import pwm_model  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_DUTY = '''
import math


def period_seconds(frequency_hertz):
    if not math.isfinite(frequency_hertz) or frequency_hertz <= 0:
        raise ValueError("frequency")
    return 1 / frequency_hertz


def duty_percent(on_seconds, period_seconds):
    if not math.isfinite(period_seconds) or period_seconds <= 0:
        raise ValueError("period")
    if not math.isfinite(on_seconds) or not 0 <= on_seconds <= period_seconds:
        raise ValueError("on")
    return on_seconds / period_seconds * 100


def on_off_seconds(frequency_hertz, duty_percent):
    if not math.isfinite(duty_percent) or not 0 <= duty_percent <= 100:
        raise ValueError("duty")
    period = period_seconds(frequency_hertz)
    on = period * duty_percent / 100
    return on, period - on


def average_volts(duty_percent, high_volts, low_volts):
    if not math.isfinite(duty_percent) or not 0 <= duty_percent <= 100:
        raise ValueError("duty")
    if not (math.isfinite(high_volts) and math.isfinite(low_volts)) or high_volts <= low_volts:
        raise ValueError("volts")
    ratio = duty_percent / 100
    return ratio * high_volts + (1 - ratio) * low_volts
'''

MUTANTS = (
    ("주기 대신 주파수를 돌려준다", "    return 1 / frequency_hertz", "    return frequency_hertz", "period_seconds"),
    ("100을 곱하지 않는다", "    return on_seconds / period_seconds * 100", "    return on_seconds / period_seconds", "duty_percent"),
    ("ON이 주기보다 길어도 받는다", "not 0 <= on_seconds <= period_seconds", "not 0 <= on_seconds", "duty_percent"),
    ("OFF 자리에 주기를 돌려준다", "    return on, period - on", "    return on, period", "on_off_seconds"),
    ("퍼센트를 비율로 바꾸지 않는다", "    on = period * duty_percent / 100", "    on = period * duty_percent", "on_off_seconds"),
    ("LOW 전압을 빠뜨린다", "    return ratio * high_volts + (1 - ratio) * low_volts", "    return ratio * high_volts",
     "average_volts"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "duty_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_duty_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_DUTY)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"period_seconds": (9, 9), "duty_percent": (10, 10), "on_off_seconds": (12, 12),
                                  "average_volts": (13, 13)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_duty_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 4)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_DUTY)
                results = checked(CORRECT_DUTY.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ModelTest(unittest.TestCase):
    def test_lecture_numbers(self) -> None:
        self.assertEqual(pwm_model.period_seconds(1000.0), 0.001)
        on, off = pwm_model.on_off_seconds(2000.0, 0.8)
        self.assertAlmostEqual(on, 0.0004)
        self.assertAlmostEqual(off, 0.0001)
        np.testing.assert_allclose(pwm_model.average_volts(np.array([0, 0.25, 0.5, 0.75, 1.0])),
                                   [0.0, 0.825, 1.65, 2.475, 3.3])
        self.assertAlmostEqual(pwm_model.average_volts(0.5, 5.0, 1.0), 3.0)

    def test_wave_is_only_high_or_low(self) -> None:
        elapsed = np.arange(4000) / 1e6          # 4 ms, 1 µs 간격
        wave = pwm_model.pwm_wave(elapsed, 1000.0, 0.25)
        self.assertEqual(set(np.unique(wave)), {0.0, 3.3})
        self.assertAlmostEqual(float(wave.mean()), 0.825)
        for call in (lambda: pwm_model.on_off_seconds(1000.0, 25.0), lambda: pwm_model.period_seconds(0.0),
                     lambda: pwm_model.average_volts(1.5)):
            with self.assertRaises(ValueError):
                call()


class ReportTest(unittest.TestCase):
    def test_calculate_follows_lecture_order(self) -> None:
        lines = duty_lab.calculate_report(2000.0, 80.0)
        self.assertEqual(lines[:4], ["① 주기 T = 1 / 2000 Hz = 0.5 ms", "② ON 시간 = 0.5 ms × 80% = 0.4 ms",
                                     "③ OFF 시간 = 0.5 - 0.4 = 0.1 ms", "④ 이상적 평균 = 0.8 × 3.3 V + 0.2 × 0 V = 2.64 V"])
        self.assertEqual(duty_lab.calculate_report(1000.0, 100.0)[4], "에지가 없다: 계속 HIGH (본문 05절의 극단 상태)")

    def test_simulate_matches_lecture_section_20(self) -> None:
        lines = duty_lab.simulate_report()
        self.assertEqual(lines[:3], ["주기: 1.00 ms", "ON 시간: 0.25 ms", "이상적 평균: 0.825 V"])
        self.assertEqual(lines[3], "배열: 4001점 중 HIGH 1001점 (25.02%), 배열 평균 0.8256 V, 4주기")

    def test_rejects_wrong_inputs(self) -> None:
        for call in (lambda: duty_lab.calculate_report(1000.0, 120.0), lambda: duty_lab.calculate_report(0.0, 50.0),
                     lambda: duty_lab.calculate_report(1000.0, 50.0, 0.0, 3.3), lambda: duty_lab.simulate_report(milliseconds=0)):
            with self.assertRaises(ValueError):
                call()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(duty_lab.main(["calculate", "--hertz", "1000", "--duty", "nan"]), 2)


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, timeline = render_figure("duty-25-timeline", duty_lab.FIGURES)
        self.assertEqual(timeline[1], "T_ON = 0.25 ms, T_OFF = 0.75 ms, T = T_ON + T_OFF")
        _, five = render_figure("five-duties", duty_lab.FIGURES)
        self.assertTrue(five[0].endswith("계속 LOW (본문 05절의 극단 상태)"))
        self.assertTrue(five[2].startswith("50%: 한 주기 1 ms 중 HIGH 0.5 ms, 평균 1.650 V"))
        _, frequencies = render_figure("same-duty-two-frequencies", duty_lab.FIGURES)
        self.assertEqual(frequencies[:2], ["250Hz 50%: 주기 4 ms, HIGH 2 ms, 8 ms 동안 2번 반복",
                                           "1000Hz 50%: 주기 1 ms, HIGH 0.5 ms, 8 ms 동안 8번 반복"])
        _, average = render_figure("average-is-not-instant", duty_lab.FIGURES)
        self.assertEqual(average[1], "50% 파형이 머문 시간: 0 V 50%, 1.65 V 0%, 3.3 V 50%")


class ExplorerTest(unittest.TestCase):
    def make(self, **initial: float) -> explorer_tool.Explorer:
        return explorer_tool.snapshot_explorer(duty_lab.EXPLORE_TITLE, 2, duty_lab.EXPLORE_CONTROLS,
                                               duty_lab.redraw_explorer, initial)

    def test_sliders_change_the_numbers(self) -> None:
        explorer = self.make()
        self.assertIn("Average    0.825 V", explorer.readout_lines())
        explorer.sliders["frequency-hertz"].set_val(500.0)
        explorer.sliders["duty-percent"].set_val(60.0)
        lines = explorer.readout_lines()
        self.assertEqual(lines[:6], ["Frequency  500 Hz", "Period T   2.000 ms", "ON time    1.200 ms", "OFF time   0.800 ms",
                                     "Duty       60 %", "Average    1.980 V"])
        line = explorer.plot_axes[0].get_lines()[0]
        self.assertAlmostEqual(float(np.mean(line.get_ydata())), 1.98, places=2)   # 그림 속 파형도 바뀌었다
        explorer.sliders["duty-percent"].set_val(100.0)
        self.assertEqual(explorer.readout_lines()[-1], "Rising edges: none (flat line)")

    def test_initial_values_are_checked(self) -> None:
        with self.assertRaises(ValueError):
            self.make(**{"duty-percent": 150.0})
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(duty_lab.main(["explore", "--frequency-hertz", "5"]), 2)

    def test_snapshot_command_and_no_window_without_display(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "explore.png"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(duty_lab.main(["explore", "--duty-percent", "35", "--snapshot", str(path)]), 0)
            self.assertTrue(path.stat().st_size > 0)
            self.assertIn("Average    1.155 V", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(duty_lab.main(["explore"]), 3)        # Agg 백엔드: 창을 띄울 수 없다고 알린다
        self.assertIn("explore --snapshot", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
