"""scheduling_simulator 테스트. 작업 목록은 본문의 가상 사례와 합성 예다."""

import contextlib
import io
import unittest

import scheduling_simulator as simulator

LECTURE = simulator.parse_jobs(simulator.LECTURE_JOBS)


def outcome_of(schedule, name):
    return next(outcome for outcome in schedule.outcomes if outcome.name == name)


def segment_spans(schedule):
    return [(segment.label, segment.start_us // 1000, segment.end_us // 1000) for segment in schedule.segments]


class LectureExampleTest(unittest.TestCase):
    def test_fcfs_matches_lecture(self):
        schedule = simulator.simulate_fcfs(LECTURE)
        self.assertEqual(segment_spans(schedule), [("A", 0, 5), ("B", 5, 8), ("C", 8, 9)])
        self.assertEqual(outcome_of(schedule, "C").response_us, 8000)
        self.assertEqual(schedule.switch_count, 0)

    def test_round_robin_matches_lecture_table(self):
        schedule = simulator.simulate_round_robin(LECTURE, 2000)
        self.assertEqual(segment_spans(schedule),
                         [("A", 0, 2), ("B", 2, 4), ("C", 4, 5), ("A", 5, 7), ("B", 7, 8), ("A", 8, 9)])
        self.assertEqual(outcome_of(schedule, "C").response_us, 4000)
        self.assertEqual([outcome_of(schedule, name).completion_us for name in "ABC"], [9000, 8000, 5000])

    def test_metric_definitions(self):
        outcome = outcome_of(simulator.simulate_round_robin(LECTURE, 2000), "A")
        self.assertEqual(outcome.turnaround_us, 9000)
        self.assertEqual(outcome.waiting_us, 4000)  # 9 - 5
        self.assertEqual(outcome.response_us, 0)


class SwitchCostTest(unittest.TestCase):
    def test_switch_cost_only_between_different_jobs(self):
        schedule = simulator.simulate_round_robin(LECTURE, 2000, switch_cost_us=100)
        self.assertEqual(schedule.switch_count, 5)  # A→B→C→A→B→A
        self.assertEqual(schedule.makespan_us, 9000 + 5 * 100)
        self.assertNotEqual(schedule.segments[0].label, simulator.SWITCH_LABEL)

    def test_single_job_never_switches(self):
        schedule = simulator.simulate_round_robin(simulator.parse_jobs("A:0:10"), 1000, switch_cost_us=500)
        self.assertEqual(schedule.switch_count, 0)
        self.assertEqual(len(schedule.segments), 1)  # 같은 작업의 연속 할당량은 한 구간
        self.assertEqual(schedule.makespan_us, 10000)

    def test_smaller_quantum_more_switches(self):
        counts = [simulator.simulate_round_robin(LECTURE, quantum, 100).switch_count for quantum in (500, 1000, 2000, 8000)]
        self.assertEqual(counts, sorted(counts, reverse=True))
        self.assertGreater(counts[0], counts[-1])

    def test_large_quantum_equals_fcfs(self):
        fcfs = simulator.simulate_fcfs(LECTURE, 100)
        round_robin = simulator.simulate_round_robin(LECTURE, 100_000, 100)
        self.assertEqual(segment_spans(fcfs), segment_spans(round_robin))


class ArrivalTest(unittest.TestCase):
    def test_idle_until_first_arrival(self):
        schedule = simulator.simulate_fcfs(simulator.parse_jobs("A:3:1"))
        self.assertEqual(schedule.segments[0].label, simulator.IDLE_LABEL)
        self.assertEqual(outcome_of(schedule, "A").response_us, 0)

    def test_arrival_during_slice_queues_before_preempted_job(self):
        # A가 0~2 실행하는 동안 B가 1에 도착 → B가 먼저, 그다음 A
        schedule = simulator.simulate_round_robin(simulator.parse_jobs("A:0:4,B:1:2"), 2000)
        self.assertEqual(segment_spans(schedule), [("A", 0, 2), ("B", 2, 4), ("A", 4, 6)])

    def test_convoy_effect(self):
        jobs = simulator.parse_jobs("Long:0:100,Short:1:1")
        self.assertEqual(outcome_of(simulator.simulate_fcfs(jobs), "Short").response_us, 99_000)
        self.assertEqual(outcome_of(simulator.simulate_round_robin(jobs, 4000), "Short").response_us, 3000)

    def test_completion_order_independent_of_input_order_for_fcfs(self):
        schedule = simulator.simulate_fcfs(simulator.parse_jobs("B:2:1,A:0:1"))
        self.assertEqual([segment.label for segment in schedule.segments if segment.label != "idle"], ["A", "B"])


class ParseTest(unittest.TestCase):
    def test_valid(self):
        jobs = simulator.parse_jobs("A:0:0.5, B:1.5:2")
        self.assertEqual(jobs[0].burst_us, 500)
        self.assertEqual(jobs[1].arrival_us, 1500)

    def test_invalid(self):
        for text in ("A:0", "A:0:0", "A:-1:1", "A:0:x", "A:0:1,A:1:1", "bad name:0:1", "A:0:0.0001",
                     ",".join(f"J{i}:0:1" for i in range(simulator.MAX_JOBS + 1))):
            with self.assertRaises(ValueError, msg=text):
                simulator.parse_jobs(text)

    def test_invalid_quantum(self):
        with self.assertRaises(ValueError):
            simulator.simulate_round_robin(LECTURE, 0)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            simulator.main(["compare", "--quantum", "0"])


class OutputTest(unittest.TestCase):
    def test_format_milliseconds(self):
        self.assertEqual(simulator.format_milliseconds(2000), "2")
        self.assertEqual(simulator.format_milliseconds(4333.333), "4.333")

    def test_lecture_command(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(simulator.main(["lecture"]), 0)
        self.assertIn("FCFS 8 ms, RR 4 ms", output.getvalue())

    def test_gantt_marks_switches(self):
        gantt = simulator.format_gantt(simulator.simulate_round_robin(LECTURE, 2000, 500), width=60)
        self.assertIn("|", gantt)
        self.assertTrue(gantt.startswith("[A"))


if __name__ == "__main__":
    unittest.main()
