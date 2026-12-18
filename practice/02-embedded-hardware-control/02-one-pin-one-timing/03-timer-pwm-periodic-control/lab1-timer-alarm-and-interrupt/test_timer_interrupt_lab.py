"""Lab 1 도구 테스트: 점검기, 본문 24절 숫자, 자동 재시작, 인터럽트 지연·놓친 알람, 그림·창의 숫자.

실행: python3 -m unittest discover -s lab1-timer-alarm-and-interrupt -v  (차시 폴더에서)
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

import check_timer_exercises  # noqa: E402
import timer_interrupt_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_TIMER = '''
import math


def is_number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def is_whole(value, minimum):
    return not isinstance(value, bool) and isinstance(value, int) and value >= minimum


def ticks_for_period(source_hertz, prescaler, period_seconds):
    if not (is_number(source_hertz) and source_hertz > 0 and is_number(period_seconds) and period_seconds > 0):
        raise ValueError("positive numbers")
    if not is_whole(prescaler, 1):
        raise ValueError("prescaler")
    ticks = source_hertz / prescaler * period_seconds
    nearest = round(ticks)
    if nearest < 1 or abs(ticks - nearest) > 1e-9 * max(1.0, ticks):
        raise ValueError("not a whole number of ticks")
    return nearest


def counter_after(elapsed_ticks, reload_ticks):
    if not (is_whole(elapsed_ticks, 0) and is_whole(reload_ticks, 1)):
        raise ValueError("whole ticks")
    return elapsed_ticks % reload_ticks


def isr_start_times(alarm_times_us, isr_duration_us):
    if not is_number(isr_duration_us) or isr_duration_us < 0:
        raise ValueError("duration")
    for index, alarm in enumerate(alarm_times_us):
        if not is_number(alarm) or alarm < 0:
            raise ValueError("alarm time")
        if index and alarm < alarm_times_us[index - 1]:
            raise ValueError("ascending")
    starts = []
    previous_end = 0
    for alarm in alarm_times_us:
        start = max(alarm, previous_end) if starts else alarm
        starts.append(float(start))
        previous_end = start + isr_duration_us
    return starts
'''

MUTANTS = (
    ("분주를 곱한다", "ticks = source_hertz / prescaler * period_seconds", "ticks = source_hertz * prescaler * period_seconds",
     "ticks_for_period"),
    ("1.5틱을 반올림해 받아들인다", "        raise ValueError(\"not a whole number of ticks\")", "        pass", "ticks_for_period"),
    ("재시작 없이 계속 센다", "    return elapsed_ticks % reload_ticks", "    return elapsed_ticks", "counter_after"),
    ("앞 ISR을 기다리지 않는다", "start = max(alarm, previous_end) if starts else alarm", "start = alarm", "isr_start_times"),
    ("ISR 길이를 더하지 않는다", "previous_end = start + isr_duration_us", "previous_end = start", "isr_start_times"),
    ("순서를 검사하지 않는다", "        if index and alarm < alarm_times_us[index - 1]:", "        if False:", "isr_start_times"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "timer_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_timer_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_TIMER)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"ticks_for_period": (11, 11), "counter_after": (10, 10), "isr_start_times": (10, 10)})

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


class TimerTest(unittest.TestCase):
    def test_lecture_section_24_output(self) -> None:
        self.assertEqual(lab.section_24_lines(80e6, 80, 0.01),
                         ["timer clock: 1,000,000 Hz", "tick period: 1.0 us", "10ms count: 10,000 ticks"])

    def test_ticks_and_reload(self) -> None:
        self.assertEqual([lab.ticks_for_period(80e6, 80, period) for period in lab.LECTURE_TABLE_PERIODS], [100, 1000, 10000, 100000])
        with self.assertRaises(ValueError):
            lab.ticks_for_period(80e6, 80, 1.5e-6)
        self.assertEqual([lab.counter_after(ticks, 1000) for ticks in (0, 999, 1000, 2500)], [0, 999, 0, 500])
        self.assertEqual(lab.fitting_prescaler(80e6, 0.1, 16), 125)
        self.assertIsNone(lab.fitting_prescaler(80e6, 1000.0, 4))
        report = lab.timer_report(80e6, 80, 0.01)
        self.assertIn("100,000틱 — 들어가지 않는다. 분주를 125로 키우면 64,000틱", report[8])


class InterruptTest(unittest.TestCase):
    def test_run_until_pauses_in_windows(self) -> None:
        windows = ((1.0, 2.0), (3.0, 4.0))
        self.assertEqual(lab.run_until(0.0, 0.5, windows), 0.5)
        self.assertEqual(lab.run_until(0.5, 1.0, windows), 2.5)            # 1.0~2.0에 멈춘다
        self.assertEqual(lab.run_until(1.5, 0.0, windows), 2.0)            # 구간 안에서는 시작조차 못 한다
        self.assertEqual(lab.run_until(0.5, 2.0, windows), 4.5)            # 두 구간을 건너뛴다

    def test_short_isr_without_other_work_is_on_time(self) -> None:
        run = lab.simulate_interrupts(1e-3, 10, 20e-6, 2e-6, 0.0, 3.7e-3)
        self.assertTrue(np.allclose(run.latencies(), 2e-6))
        self.assertFalse(np.any(run.lost()))
        shares = run.time_shares()
        self.assertAlmostEqual(shares[lab.CpuState.TIMER_ISR], 10 * 20e-6 / 10e-3)

    def test_other_work_delays_and_long_isr_loses_alarms(self) -> None:
        delayed = lab.simulate_interrupts(1e-3, 50, 20e-6, 2e-6, 400e-6, 3.7e-3)
        self.assertAlmostEqual(float(delayed.latencies().max()), 402e-6, places=9)
        self.assertFalse(np.any(delayed.lost()))
        long_isr = lab.simulate_interrupts(1e-3, 50, 1.2e-3, 2e-6, 0.0, 3.7e-3)
        self.assertEqual(int(np.count_nonzero(long_isr.lost())), 8)
        self.assertLess(long_isr.time_shares()[lab.CpuState.MAIN], 0.01)
        self.assertTrue(math.isnan(long_isr.isr_starts[np.argmax(long_isr.lost())]))
        with self.assertRaises(ValueError):
            lab.busy_windows(1.0, 4e-3, 3.7e-3)

    def test_state_and_flag(self) -> None:
        run = lab.simulate_interrupts(1e-3, 3, 20e-6, 2e-6, 400e-6, 3.7e-3)
        self.assertIs(run.state_at(0.9e-3), lab.CpuState.OTHER)
        self.assertTrue(run.flag_pending_at(1.1e-3))                      # 1ms 알람이 다른 작업(0.8~1.2ms) 뒤로 밀렸다
        self.assertIs(run.state_at(1.21e-3), lab.CpuState.TIMER_ISR)
        self.assertIs(run.state_at(1.5e-3), lab.CpuState.MAIN)

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["timer", "--prescaler", "0"]), 2)
            self.assertEqual(lab.main(["isr", "--other-busy-us", "5000"]), 2)
            self.assertEqual(lab.main(["isr", "--isr-us", "-1"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, pipeline = render_figure("timer-pipeline", lab.FIGURES)
        self.assertEqual(pipeline[2], "10ms count: 10,000 ticks")
        _, latency = render_figure("interrupt-latency", lab.FIGURES)
        self.assertIn("최대 402 µs", latency[0])
        _, long_isr = render_figure("long-isr", lab.FIGURES)
        self.assertIn("알람 16% 사라짐", long_isr[0])
        self.assertIn("일반 코드 CPU 50.0%", long_isr[1])

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Alarm every 1 ms", explorer.readout_lines())
        self.assertIn("Lost alarms 0 / 50", explorer.readout_lines())
        explorer.sliders["isr-us"].set_val(1200.0)
        self.assertIn("Lost alarms 12 / 50", explorer.readout_lines())     # 다른 작업(11%)까지 겹쳐 8번보다 많다
        explorer.sliders["other-busy-us"].set_val(0.0)
        explorer.sliders["isr-us"].set_val(20.0)
        explorer.sliders["prescaler"].set_val(160.0)
        self.assertIn("Alarm every 2 ms", explorer.readout_lines())
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_timer_scene)
        self.assertIn("alarms 0", scene.show_frame(0)[0])
        self.assertIn("ISR runs 5", scene.show_frame(124)[0])
        self.assertIn("lost 0", scene.show_frame(124)[0])
        long_scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_timer_scene, {"isr-us": 1500.0})
        self.assertIn("timer ISR", long_scene.show_frame(100)[0])


if __name__ == "__main__":
    unittest.main()
