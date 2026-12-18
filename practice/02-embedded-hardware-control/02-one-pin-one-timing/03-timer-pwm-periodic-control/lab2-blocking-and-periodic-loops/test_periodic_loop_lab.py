"""Lab 2 도구 테스트: 점검기, delay() vs 비차단, millis() 순환, 놓친 주기 처리, 여러 주기와 마감, 그림·창의 숫자.

실행: python3 -m unittest discover -s lab2-blocking-and-periodic-loops -v  (차시 폴더에서)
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

import check_loop_exercises  # noqa: E402
import periodic_loop_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_LOOP = '''
MILLIS_LIMIT = 2 ** 32


def is_whole(value, minimum):
    return not isinstance(value, bool) and isinstance(value, int) and value >= minimum


def elapsed_ms(now_ms, previous_ms):
    for value in (now_ms, previous_ms):
        if not is_whole(value, 0) or value >= MILLIS_LIMIT:
            raise ValueError("32-bit value")
    return (now_ms - previous_ms) % MILLIS_LIMIT


def require_checks(check_times_ms, period_ms):
    if not is_whole(period_ms, 1):
        raise ValueError("period")
    for index, moment in enumerate(check_times_ms):
        if not is_whole(moment, 0):
            raise ValueError("time")
        if index and moment < check_times_ms[index - 1]:
            raise ValueError("ascending")


def run_times_reset_to_now(check_times_ms, period_ms):
    require_checks(check_times_ms, period_ms)
    previous = 0
    runs = []
    for now in check_times_ms:
        if now - previous >= period_ms:
            runs.append(now)
            previous = now
    return runs


def run_times_add_period(check_times_ms, period_ms):
    require_checks(check_times_ms, period_ms)
    previous = 0
    runs = []
    for now in check_times_ms:
        if now - previous >= period_ms:
            runs.append(now)
            previous += period_ms
    return runs
'''

MUTANTS = (
    ("순환을 처리하지 않는다", "    return (now_ms - previous_ms) % MILLIS_LIMIT", "    return now_ms - previous_ms", "elapsed_ms"),
    ("32비트 범위를 검사하지 않는다", "if not is_whole(value, 0) or value >= MILLIS_LIMIT:", "if not is_whole(value, 0):", "elapsed_ms"),
    ("previous += period로 바꿔 버렸다", "            previous = now\n", "            previous += period_ms\n", "run_times_reset_to_now"),
    ("초과(>)로 비교한다", "        if now - previous >= period_ms:\n            runs.append(now)\n            previous = now",
     "        if now - previous > period_ms:\n            runs.append(now)\n            previous = now", "run_times_reset_to_now"),
    ("previous = now로 바꿔 버렸다", "            previous += period_ms\n", "            previous = now\n", "run_times_add_period"),
    ("순서를 검사하지 않는다", "        if index and moment < check_times_ms[index - 1]:", "        if False:", "run_times_add_period"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "loop_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_loop_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_LOOP)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"elapsed_ms": (10, 10), "run_times_reset_to_now": (10, 10), "run_times_add_period": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_loop_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_LOOP)
                results = checked(CORRECT_LOOP.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class BlockingTest(unittest.TestCase):
    def test_delay_loop_reads_once_and_answers_late(self) -> None:
        blocking = lab.blocking_loop(2_500_000)
        self.assertEqual(blocking.sensor_reads_us, [2_000_000])
        self.assertEqual(blocking.button_seen_us(300_000), 2_000_200)
        self.assertTrue(blocking.led_on_at(500_000))
        self.assertFalse(blocking.led_on_at(1_500_000))
        nonblocking = lab.nonblocking_loop(2_500_000)
        self.assertEqual(len(nonblocking.sensor_reads_us), 249)
        self.assertLessEqual(nonblocking.button_seen_us(300_000) - 300_000, lab.ASSUMED_LOOP_US + lab.ASSUMED_SENSOR_READ_US)
        self.assertIn("버튼 1700.2ms 뒤 확인", lab.blocking_report(300_000)[1])


class WrapTest(unittest.TestCase):
    def test_wrapped_elapsed(self) -> None:
        self.assertEqual(lab.wrapped_elapsed(100, 2 ** 32 - 100, 32), 200)
        self.assertEqual(lab.wrapped_elapsed(10, 65530, 16), 16)
        with self.assertRaises(ValueError):
            lab.wrapped_elapsed(2 ** 16, 0, 16)

    def test_sum_overflow_bursts_and_subtraction_holds(self) -> None:
        start, end = lab.wrap_window(16, 500)
        correct = lab.toggle_times(start, end, 500, 16, lab.DueCheck.ELAPSED)
        self.assertEqual(set(int(gap) for gap in (correct[index + 1] - correct[index] for index in range(len(correct) - 1))), {500})
        naive = lab.toggle_times(start, end, 500, 16, lab.DueCheck.DEADLINE_SUM)
        self.assertEqual(len(correct), 7)
        self.assertEqual(len(naive), 42)
        self.assertEqual(lab.longest_burst(naive, 2), 36)
        self.assertIn("49.71일", lab.wrap_report(32, 500)[0])
        with self.assertRaises(ValueError):
            lab.toggle_times(0, 10, 70_000, 16, lab.DueCheck.ELAPSED)


class PolicyTest(unittest.TestCase):
    def test_three_policies_after_a_stall(self) -> None:
        runs = {policy: lab.periodic_runs(policy, 10_000, lab.ASSUMED_LOOP_US, 1000, 35_000) for policy in lab.MissedPeriodPolicy}
        reset, add, skip = (runs[policy] for policy in lab.MissedPeriodPolicy)
        self.assertEqual([len(run.run_times_us) for run in (reset, add, skip)], [46, 49, 46])
        self.assertEqual(lab.longest_burst(add.run_times_us, 5000), 5)
        self.assertEqual(skip.skipped(), 3)
        self.assertEqual(reset.skipped(), 0)
        self.assertGreater(reset.grid_offsets_us()[-1], 35_000)
        self.assertLess(abs(add.grid_offsets_us()[-1]), 1000)
        self.assertLess(abs(skip.grid_offsets_us()[-1]), 1000)

    def test_without_stall_previous_now_still_drifts(self) -> None:
        reset = lab.periodic_runs(lab.MissedPeriodPolicy.RESET_TO_NOW, 10_000, lab.ASSUMED_LOOP_US, 1000, 0)
        add = lab.periodic_runs(lab.MissedPeriodPolicy.ADD_PERIOD, 10_000, lab.ASSUMED_LOOP_US, 1000, 0)
        self.assertEqual(reset.grid_offsets_us()[-1], 4950)          # 실행마다 약 0.1ms씩 늦은 것이 49번 쌓였다
        self.assertLessEqual(add.grid_offsets_us()[-1], 350)


class ScheduleTest(unittest.TestCase):
    def test_lecture_tasks_fit(self) -> None:
        jobs = lab.cooperative_schedule(lab.LECTURE_TASKS, 200_000)
        self.assertAlmostEqual(lab.utilization(lab.LECTURE_TASKS), 0.43)
        self.assertEqual([lab.deadline_misses(task, jobs, 200_000) for task in lab.LECTURE_TASKS], [0, 0, 0])
        self.assertEqual(max(job.start_lateness_us() for job in jobs if job.task == "communication"), 5000)

    def test_overload_starves_and_grows(self) -> None:
        tasks = lab.tasks_with_sensor_work(12_000)
        jobs = lab.cooperative_schedule(tasks, 200_000)
        sensor = [job for job in jobs if job.task == "sensor"]
        self.assertEqual([job.start_lateness_us() for job in sensor[:4]], [0, 2000, 4000, 6000])
        self.assertEqual([lab.deadline_misses(task, jobs, 200_000) for task in tasks], [20, 10, 4])
        self.assertIn("한 번도 실행되지 못했다", lab.schedule_report(tasks)[2])

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["policy", "--period-ms", "0"]), 2)
            self.assertEqual(lab.main(["wrap", "--bits", "8", "--period-ms", "500"]), 2)
            self.assertEqual(lab.main(["schedule", "--sensor-work-ms", "-1"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, blocking = render_figure("blocking-vs-nonblocking", lab.FIGURES)
        self.assertIn("센서 읽기 1번", blocking[1])
        _, wrap = render_figure("millis-wraparound", lab.FIGURES)
        self.assertIn("연달아 36번", wrap[2])
        _, policies = render_figure("missed-period-policies", lab.FIGURES)
        self.assertIn("연달아 실행 최대 5번", policies[1])
        _, overload = render_figure("period-vs-execution", lab.FIGURES)
        self.assertIn("143%", overload[0])

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("  burst 5", explorer.readout_lines())
        explorer.sliders["stall-ms"].set_val(0.0)
        self.assertNotIn("  burst 5", explorer.readout_lines())
        self.assertIn("  runs  49  skipped 0", explorer.readout_lines())
        self.assertEqual(explorer.readout_lines()[5], "  last offset +5.0 ms")          # previous = now: 멈춤 없이도 밀린다
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_two_boards_scene)
        self.assertIn("button not pressed", scene.show_frame(0)[0])
        middle = scene.show_frame(40)[0]               # 약 0.81초: 비차단은 이미 확인, delay 방식은 기다리는 중
        self.assertIn("delay(1000): reads   0, button WAITING", middle)
        self.assertIn("seen after", middle.split("|")[1])
        self.assertIn("delay(1000): reads   1", scene.show_frame(124)[0])


if __name__ == "__main__":
    unittest.main()
