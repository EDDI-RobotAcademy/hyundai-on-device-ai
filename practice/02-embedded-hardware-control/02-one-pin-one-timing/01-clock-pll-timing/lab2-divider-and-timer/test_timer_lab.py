"""Lab 2 도구 테스트: 점검기, 본문 20절 재현, 클록 도메인·카운트 규칙, 그림·슬라이더 창·애니메이션의 숫자.

실행: python3 -m unittest discover -s lab2-divider-and-timer -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_timer_exercises  # noqa: E402
import timer_lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_TIMER = '''
import math


def require_positive(value):
    if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
        raise ValueError("positive finite number")


def require_whole(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("whole number >= 1")


def divided_hertz(input_hertz, divisor):
    require_positive(input_hertz)
    require_whole(divisor)
    return input_hertz / divisor


def alarm_period_seconds(source_hertz, prescaler, alarm_counts):
    require_whole(alarm_counts)
    return alarm_counts / divided_hertz(source_hertz, prescaler)


def alarm_counts_for(source_hertz, prescaler, period_seconds):
    require_positive(period_seconds)
    counts = round(period_seconds * divided_hertz(source_hertz, prescaler))
    if counts < 1:
        raise ValueError("shorter than one count")
    return counts
'''

MUTANTS = (
    ("분주를 곱한다", "    return input_hertz / divisor", "    return input_hertz * divisor", "divided_hertz"),
    ("카운트 하나를 더 센다", "    return alarm_counts / divided_hertz(source_hertz, prescaler)",
     "    return (alarm_counts + 1) / divided_hertz(source_hertz, prescaler)", "alarm_period_seconds"),
    ("분주를 빠뜨린다", "    return alarm_counts / divided_hertz(source_hertz, prescaler)",
     "    return alarm_counts / source_hertz", "alarm_period_seconds"),
    ("내림을 쓴다", "    counts = round(period_seconds * divided_hertz(source_hertz, prescaler))",
     "    counts = int(period_seconds * divided_hertz(source_hertz, prescaler))", "alarm_counts_for"),
    ("0카운트를 허용한다", "    if counts < 1:", "    if counts < 0:", "alarm_counts_for"),
    ("실수 카운트를 돌려준다", "    return counts\n", "    return float(counts)\n", "alarm_counts_for"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "timer_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_timer_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_TIMER)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"divided_hertz": (10, 10), "alarm_period_seconds": (11, 11), "alarm_counts_for": (11, 11)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_timer_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_TIMER)
                results = checked(CORRECT_TIMER.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class CalculationTest(unittest.TestCase):
    def test_lecture_section_20_output(self) -> None:
        lines = timer_lab.timer_report(240e6, 80e6, 80, 1000)
        self.assertEqual(lines[:4], ["CPU 1주기: 4.17 ns", "Timer 주파수: 1,000,000 Hz", "Timer 1카운트: 1.0 us", "Alarm 간격: 1.0 ms"])
        self.assertIn("카운트 3000 → 실제 3 ms (3배)", lines[6])
        self.assertEqual(lines[8], "  0부터 세어 값 999에서 알람·0으로 리로드 → 1000틱 = 1 ms")
        self.assertEqual(lines[9], "  값 1000에서 알람 뒤 0으로 리로드 → 1001틱 = 1.001 ms (하루 86.4초 차이)")

    def test_divider_and_design(self) -> None:
        self.assertEqual(timer_lab.divide_report(8e6, [2])[0], "8 MHz ÷ 2 = 4 MHz (한 주기 125 ns → 250 ns)")
        watch = timer_lab.design_report(32768, 1, 1e-3)
        self.assertEqual(watch[0], "1카운트 30.52 µs, 원하는 간격 1 ms → 가장 가까운 카운트 33")
        self.assertEqual(watch[1], "실제 간격 1.007 ms, 오차 +0.708% (+7080 ppm)")
        self.assertIn("정확히 나누어떨어진다", timer_lab.design_report(80e6, 80, 1e-3)[2])
        with self.assertRaises(ValueError):
            timer_lab.alarm_counts_for(80e6, 80, 4e-7)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(timer_lab.main(["timer", "--prescaler", "0"]), 2)
            self.assertEqual(timer_lab.main(["design", "--source-hertz", "80e6", "--prescaler", "80", "--period-seconds", "0"]), 2)

    def test_counter_wraps_at_alarm(self) -> None:
        import numpy as np
        values = timer_lab.counter_values(np.array([0.0, 999e-6, 1000e-6, 1500e-6]), 1e-6, 1000)
        np.testing.assert_array_equal(values, [0, 999, 0, 500])


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, counts = render_figure("timer-counts-to-1ms", timer_lab.FIGURES)
        self.assertEqual(counts[3], "Alarm 간격: 1.0 ms")
        _, wrong = render_figure("wrong-clock-domain", timer_lab.FIGURES)
        self.assertEqual(wrong[1], "CPU 240MHz로 계산: 3000카운트 → 실제 3 ms (3배 늦음)")
        _, inexact = render_figure("inexact-period", timer_lab.FIGURES)
        self.assertIn("33카운트 = 1.007 ms (+0.708%)", inexact[0])
        self.assertIn("7.08 ms 늦다", inexact[1])
        _, rule = render_figure("off-by-one", timer_lab.FIGURES)
        self.assertIn("하루면 86.4초", rule[1])
        _, divider = render_figure("divider-waveforms", timer_lab.FIGURES)
        self.assertEqual(divider[3], "1 MHz ÷ 1000 = 1 kHz (한 주기 1 µs → 1 ms)")


class ExplorerTest(unittest.TestCase):
    def test_sliders_change_alarm(self) -> None:
        explorer = snapshot_explorer(timer_lab.EXPLORE_TITLE, 2, timer_lab.EXPLORE_CONTROLS, timer_lab.redraw_explorer)
        self.assertIn("  3000 counts", explorer.readout_lines())
        self.assertIn("Alarm      1 ms", explorer.readout_lines())
        explorer.sliders["cpu-megahertz"].set_val(80.0)
        self.assertIn("  1000 counts", explorer.readout_lines())           # CPU와 타이머 입력이 같으면 맞아떨어진다
        explorer.sliders["source-megahertz"].set_val(7.0)
        lines = explorer.readout_lines()
        self.assertIn("Timer clk  87.5 kHz", lines)
        self.assertIn("Counts     88", lines)                             # 87.5 → 88
        self.assertIn("Error      +5714 ppm", lines)
        self.assertIn("Alarm      11.43 ms", lines)

    def test_snapshot_command(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "explore.png"
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(timer_lab.main(["explore", "--prescaler", "8", "--snapshot", str(path)]), 0)
            self.assertTrue(path.stat().st_size > 0)
            self.assertIn("Alarm      100 µs", output.getvalue())


class AnimationTest(unittest.TestCase):
    def test_led_toggles_at_each_alarm(self) -> None:
        scene = snapshot_scene(timer_lab.ANIMATION_TITLE, timer_lab.ANIMATION_CONTROLS, timer_lab.build_timer_scene)
        self.assertIn("counter value   616   alarms 1", scene.show_frame(40)[0])
        lamp = scene.figure.axes[2].patches[0]
        self.assertEqual(matplotlib.colors.to_hex(lamp.get_facecolor()), matplotlib.colors.to_hex("gold"))
        scene.show_frame(60)                                               # 2.42 ms: 알람 2번 → 꺼짐
        self.assertEqual(matplotlib.colors.to_hex(lamp.get_facecolor()), "#ffffff")
        last = scene.show_frame(scene.frame_count - 1)[0]
        self.assertIn("alarms 4", last)
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(timer_lab.main(["animate"]), 3)
        self.assertIn("animate --save", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
