"""Lab 4 도구 테스트: 점검기, 드리프트·마감·tick·전력 계산, 주기 작업 시뮬레이션, 그림·슬라이더 창, 주기 루프 측정기(가짜 시계).

실행: python3 -m unittest discover -s lab4-jitter-drift-deadline -v  (차시 폴더에서)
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

import check_timing_exercises  # noqa: E402
import periodic_loop_probe as probe  # noqa: E402
import timing_quality_lab as lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_TIMING = '''
import math


def require_finite(value):
    if isinstance(value, bool) or not math.isfinite(value):
        raise ValueError("finite number")


def drift_seconds(error_ppm, elapsed_seconds):
    require_finite(error_ppm)
    require_finite(elapsed_seconds)
    if elapsed_seconds < 0:
        raise ValueError("negative time")
    return elapsed_seconds * error_ppm / 1_000_000


def deadline_slack_seconds(budget_seconds, step_seconds):
    require_finite(budget_seconds)
    if budget_seconds <= 0 or not step_seconds:
        raise ValueError("bad budget or steps")
    for step in step_seconds:
        require_finite(step)
        if step < 0:
            raise ValueError("negative step")
    return budget_seconds - math.fsum(step_seconds)


def interval_spread_seconds(timestamps_seconds):
    if len(timestamps_seconds) < 3:
        raise ValueError("need 3 timestamps")
    for value in timestamps_seconds:
        require_finite(value)
    intervals = [later - earlier for earlier, later in zip(timestamps_seconds, timestamps_seconds[1:])]
    if min(intervals) <= 0:
        raise ValueError("not increasing")
    return (sum(intervals) / len(intervals), max(intervals) - min(intervals))
'''

MUTANTS = (
    ("천분율로 나눈다", "    return elapsed_seconds * error_ppm / 1_000_000", "    return elapsed_seconds * error_ppm / 1_000",
     "drift_seconds"),
    ("부호를 버린다", "    return elapsed_seconds * error_ppm / 1_000_000", "    return elapsed_seconds * abs(error_ppm) / 1_000_000",
     "drift_seconds"),
    ("최대 단계만 뺀다", "    return budget_seconds - math.fsum(step_seconds)", "    return budget_seconds - max(step_seconds)",
     "deadline_slack_seconds"),
    ("초과를 0으로 숨긴다", "    return budget_seconds - math.fsum(step_seconds)",
     "    return max(0.0, budget_seconds - math.fsum(step_seconds))", "deadline_slack_seconds"),
    ("전체 기간을 개수로 나눈다", "    return (sum(intervals) / len(intervals), max(intervals) - min(intervals))",
     "    return ((timestamps_seconds[-1] - timestamps_seconds[0]) / len(timestamps_seconds), max(intervals) - min(intervals))",
     "interval_spread_seconds"),
    ("같은 시각을 받아들인다", "    if min(intervals) <= 0:", "    if min(intervals) < 0:", "interval_spread_seconds"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "timing_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_timing_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class FakeClock:
    """sleep을 요청하면 그만큼 + 정해진 늦음만큼 시간이 간다. 시각을 읽을 때마다 1µs가 간다(바쁜 대기가 끝나게)."""

    def __init__(self, oversleep_nanoseconds: int) -> None:
        self.now = 0
        self.oversleep = oversleep_nanoseconds

    def read(self) -> int:
        self.now += 1_000
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += round(seconds * 1e9) + self.oversleep

    def loop_clock(self) -> probe.LoopClock:
        return probe.LoopClock(self.read, self.sleep)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_TIMING)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"drift_seconds": (10, 10), "deadline_slack_seconds": (10, 10), "interval_spread_seconds": (9, 9)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_timing_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_TIMING)
                results = checked(CORRECT_TIMING.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class CalculationTest(unittest.TestCase):
    def test_lecture_numbers(self) -> None:
        self.assertEqual(lab.drift_report([20], 86400)[0], "+20 ppm, 86400초: +1.728초 (10ms 주기 하나에서는 +0.2µs)")
        self.assertEqual(lab.deadline_report(10, [2, 1, 1, 1])[0], "처리 2 + 1 + 1 + 1 = 5 ms, 기한 10 ms: 남는 시간 5 ms")
        self.assertIn("마감 2 ms 초과", lab.deadline_report(10, [2, 1, 1, 1, 7])[0])
        self.assertEqual(lab.sampling_report([100])[0], "100 Hz: 이상적 측정 간격 10 ms")
        with self.assertRaises(ValueError):
            lab.deadline_slack_seconds(0.01, [])

    def test_tick_model(self) -> None:
        self.assertEqual(lab.tick_delay(100, 15).ticks, 1)
        self.assertEqual(lab.tick_delay(100, 5).ticks, 0)
        self.assertEqual(lab.tick_delay(1000, 15).ticks, 15)
        lines = lab.tick_report(100, [5, 15, 100])
        self.assertIn("0 tick: 지연이 생기지 않는다", lines[1])
        self.assertEqual(lines[2], "15 ms → 1 tick: 실제 대기 약 거의 0 ~ 10 ms (+ 스케줄링 지연)")
        self.assertEqual(lines[3], "100 ms → 10 tick: 실제 대기 약 90 ms ~ 100 ms (+ 스케줄링 지연)")

    def test_power_ratio(self) -> None:
        self.assertIn("= 0.333", lab.power_report(240, 80, None, None)[0])
        self.assertIn("0.81 = 0.27", lab.power_report(240, 80, 1.0, 0.9)[1])
        with self.assertRaises(ValueError):
            lab.power_report(240, 80, 1.0, None)

    def test_periodic_simulation(self) -> None:
        clean = lab.simulate_periodic_task(0.010, 0.0, 0.005, 0.0, 0.0)
        np.testing.assert_allclose(clean.start_intervals, 0.010)
        self.assertEqual(clean.overruns, 0)
        late = lab.simulate_periodic_task(0.010, 0.0, 0.005, 0.007, 0.0, cycles=12, extra_wait_every=4)
        self.assertEqual(late.overruns, 3)
        fast = lab.simulate_periodic_task(0.010, 0.0, 0.005, 0.0, 100.0)
        self.assertAlmostEqual(float(np.mean(fast.start_intervals)), 0.010 * (1 - 100e-6), places=12)


class FigureAndExplorerTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, drift = render_figure("drift-per-day", lab.FIGURES)
        self.assertEqual(drift[0], "20 ppm: 1시간 0.072초, 하루 1.728초")
        _, busy = render_figure("busy-wait-vs-timer", lab.FIGURES)
        self.assertIn("80MHz → 3.00 ms, 160MHz → 1.50 ms, 240MHz → 1.00 ms", busy[0])
        _, deadline = render_figure("deadline-budget", lab.FIGURES)
        self.assertEqual(deadline[2], "12주기 중 마감 초과 3번, 가장 늦은 끝 12.02 ms (이벤트 기준)")
        _, stamps = render_figure("timestamps-matter", lab.FIGURES)
        self.assertIn("4.1° 차이", stamps[1])
        _, tick = render_figure("tick-delay", lab.FIGURES)
        self.assertTrue(tick[1].startswith("tick 100 Hz, 15 ms → 1 tick"))

    def test_explorer_sliders(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Overruns   0", explorer.readout_lines())
        self.assertIn("  per day  +1.728 s", explorer.readout_lines())
        explorer.sliders["processing-milliseconds"].set_val(6.0)
        explorer.sliders["extra-milliseconds"].set_val(6.0)
        explorer.sliders["jitter-microseconds"].set_val(1000.0)
        self.assertIn("Overruns   8", explorer.readout_lines())
        explorer.sliders["clock-ppm"].set_val(-100.0)
        self.assertIn("Timer      10.00100 ms", explorer.readout_lines())


class ProbeTest(unittest.TestCase):
    def test_relative_sleep_drifts_and_absolute_does_not(self) -> None:
        clock = FakeClock(oversleep_nanoseconds=300_000)                      # 깨어날 때마다 0.3ms 늦는 가짜 시계
        relative = probe.run_loop(probe.LoopMethod.RELATIVE, 0.010, 50, 0.002, clock.loop_clock())
        absolute = probe.run_loop(probe.LoopMethod.ABSOLUTE, 0.010, 50, 0.002, FakeClock(300_000).loop_clock())
        busy = probe.run_loop(probe.LoopMethod.BUSY, 0.010, 50, 0.002, FakeClock(300_000).loop_clock())
        self.assertGreater(relative.lateness_growth_nanoseconds, 2_000_000)      # 일 2ms + 늦음 0.3ms가 매번 쌓인다
        self.assertLess(abs(absolute.lateness_growth_nanoseconds), 10_000)
        self.assertLess(abs(busy.lateness_growth_nanoseconds), 10_000)
        self.assertLess(float(np.max(busy.lateness)), 20_000)
        self.assertIn("쌓인다 (드리프트)", probe.summary_lines(relative)[3])
        self.assertIn("쌓이지 않는다", probe.summary_lines(absolute)[3])
        self.assertEqual(relative.overruns, 0)
        overrun = probe.run_loop(probe.LoopMethod.ABSOLUTE, 0.010, 20, 0.011, FakeClock(0).loop_clock())
        self.assertEqual(overrun.overruns, 20)

    def test_outputs_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            csv_path = Path(folder) / "loop.csv"
            plot_path = Path(folder) / "loop.png"
            with contextlib.redirect_stdout(io.StringIO()) as output:
                code = probe.main(["loop", "--cycles", "20", "--csv", str(csv_path), "--plot", str(plot_path)],
                                  FakeClock(100_000).loop_clock())
            self.assertEqual(code, 0)
            self.assertEqual(len(csv_path.read_text(encoding="utf-8").splitlines()), 1 + 3 * 20)
            self.assertTrue(plot_path.stat().st_size > 0)
            self.assertIn("[busy] 20주기", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(probe.main(["loop", "--cycles", "5"]), 2)
            self.assertEqual(probe.main(["loop", "--cycles", "5000", "--period-ms", "100"]), 2)     # 너무 오래 걸린다
            self.assertEqual(probe.main(["sleep", "--repeats", "0"]), 2)
        elapsed = probe.sleep_probe(100, 3, FakeClock(150_000).loop_clock())
        self.assertIn("평균 151 µs", probe.sleep_lines(100, elapsed)[1])


if __name__ == "__main__":
    unittest.main()
