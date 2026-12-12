"""fps_lab, check_timing 테스트. 영상 파일과 점검기 테스트용 구현은 임시 폴더에만 만든다."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import check_timing   # 불러오면서 공통 점검기 폴더를 sys.path에 넣는다
import exercise_checker as checker
import fps_lab

HERE = Path(__file__).resolve().parent
TEMPORARY = tempfile.TemporaryDirectory()
PAN_VIDEO = Path(TEMPORARY.name) / "sample_pan.mp4"

CORRECT_TIMING = '''
def serial_fps_limit(processing_ms):
    if processing_ms <= 0:
        raise ValueError("처리 시간은 0보다 커야 한다")
    return round(1000 / processing_ms, 1)

def measured_fps(finished_ms):
    if len(finished_ms) < 2:
        raise ValueError("시각이 2개 이상 필요하다")
    for before, after in zip(finished_ms, finished_ms[1:]):
        if after <= before:
            raise ValueError("시각은 증가해야 한다")
    return round((len(finished_ms) - 1) * 1000 / (finished_ms[-1] - finished_ms[0]), 1)

def latencies_ms(captured_ms, shown_ms):
    if len(captured_ms) != len(shown_ms):
        raise ValueError("길이가 다르다")
    latencies = []
    for captured, shown in zip(captured_ms, shown_ms):
        if shown < captured:
            raise ValueError("촬영보다 먼저 보였다")
        latencies.append(shown - captured)
    return latencies

def dropped_frames(processed_indices, total_frames):
    for before, after in zip(processed_indices, processed_indices[1:]):
        if after <= before:
            raise ValueError("증가 순서가 아니다")
    if processed_indices and (processed_indices[0] < 0 or processed_indices[-1] >= total_frames):
        raise ValueError("범위 밖")
    processed = set(processed_indices)
    return [index for index in range(total_frames) if index not in processed]
'''


def setUpModule():
    fps_lab.sample_video.write_video(PAN_VIDEO, fps_lab.sample_video.sample_frames("pan")[:12], 12.0, "mp4v")


def tearDownModule():
    TEMPORARY.cleanup()


def changed(source: str, original: str, replacement: str) -> str:
    assert source.count(original) == 1, original
    return source.replace(original, replacement)


def run_main(arguments: list[str]) -> tuple[int, str]:
    with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
        code = fps_lab.main(arguments)
    return code, output.getvalue()


class BudgetTest(unittest.TestCase):
    def test_lecture_question(self):
        text = fps_lab.format_budget(30, 50)
        self.assertIn("33.3 ms마다", text)        # 본문 08절
        self.assertIn("최대 20.0장", text)         # 본문 09, 22절
        self.assertIn("1초마다 10.0장이 남는다", text)
        self.assertIn("쉬는 시간", fps_lab.format_budget(30, 20))


class SimulationTest(unittest.TestCase):
    def test_processing_faster_than_camera(self):
        for policy in fps_lab.POLICIES:
            result = fps_lab.simulate(30, 20, 2, policy, 4)
            self.assertEqual(len(result.processed), 60)
            self.assertEqual(result.dropped, ())
            self.assertTrue(all(abs(frame.latency_ms - 20) < 1e-9 for frame in result.processed))   # 기다리지 않는다

    def test_queue_keeps_every_frame_but_latency_grows(self):
        result = fps_lab.simulate(30, 50, 3, "queue", 4)
        self.assertEqual((result.captured, len(result.processed), result.dropped), (90, 90, ()))
        self.assertAlmostEqual(result.throughput_fps, 20.0)                  # 본문 22절의 20 FPS
        self.assertAlmostEqual(result.last_latency_ms, 90 * 50 - 89 * 1000 / 30)   # 1533 ms
        self.assertEqual(result.max_waiting, 30)
        self.assertAlmostEqual(result.drained_at_ms, 4500)
        latencies = [frame.latency_ms for frame in result.processed]
        self.assertEqual(latencies, sorted(latencies))                     # 점점 과거를 보여 준다
        self.assertEqual([frame.index for frame in result.processed], list(range(90)))

    def test_drop_policies_bound_latency(self):
        for policy in ("drop-new", "drop-oldest"):
            result = fps_lab.simulate(30, 50, 3, policy, 4)
            self.assertAlmostEqual(result.throughput_fps, 20.0, places=5)
            self.assertLessEqual(result.max_waiting, 4)
            self.assertLessEqual(max(frame.latency_ms for frame in result.processed), (4 + 1) * 50 + 1e-9)   # 앞의 4장 + 자기 처리
            self.assertEqual(len(result.processed) + len(result.dropped), result.captured)
        latest = fps_lab.simulate(30, 50, 3, "drop-oldest", 1)
        self.assertLess(max(frame.latency_ms for frame in latest.processed), 50 + 1000 / 30 + 1e-9)

    def test_which_frames_are_dropped(self):
        new = fps_lab.simulate(30, 50, 1, "drop-new", 1)
        oldest = fps_lab.simulate(30, 50, 1, "drop-oldest", 1)
        self.assertEqual(new.dropped[:3], (4, 7, 10))      # 줄이 차 있을 때 도착한 새 프레임을 버린다
        self.assertEqual(oldest.dropped[:3], (3, 6, 9))    # 같은 순간에 기다리던 오래된 프레임을 버린다
        self.assertLess(statistics_median(oldest), statistics_median(new))

    def test_invalid_inputs(self):
        for arguments in ((0, 50, 3, "queue", 4), (30, 0, 3, "queue", 4), (30, 50, 100, "queue", 4),
                          (30, 50, 3, "queue", 0), (30, 50, 3, "lifo", 4), (500, 50, 3, "queue", 4)):
            with self.assertRaises(ValueError, msg=arguments):
                fps_lab.simulate(*arguments)

    def test_report(self):
        code, output = run_main(["simulate", "--seconds", "3"])
        self.assertEqual(code, 0)
        self.assertIn("1533ms", output)
        self.assertIn("26.4MiB", output)     # 30장 × 0.88 MiB
        self.assertEqual(run_main(["simulate", "--width", "8"])[0], 2)


def statistics_median(result) -> float:
    return result.latency_percentile_ms(0.5)


class MeasureTest(unittest.TestCase):
    def test_measure_reads_every_frame(self):
        file_fps, timings, elapsed = fps_lab.measure_video(PAN_VIDEO, None, pace=False)
        self.assertEqual((file_fps, len(timings)), (12.0, 12))
        self.assertTrue(all(timing.read_ms >= 0 and timing.process_ms >= 0 for timing in timings))

    def test_pace_waits_for_the_file_rate(self):
        _, timings, elapsed = fps_lab.measure_video(PAN_VIDEO, (320, 180), pace=True)
        self.assertGreaterEqual(elapsed, 11 / 12)     # 12장을 12 FPS로: 마지막 프레임은 11/12초에 읽는다

    def test_process_frame(self):
        frame = fps_lab.sample_video.sample_frames("pan")[0]
        self.assertEqual(fps_lab.process_frame(frame, None).shape, (360, 640))
        self.assertEqual(fps_lab.process_frame(frame, (320, 180)).shape, (180, 320))

    def test_bad_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            text_file = Path(folder) / "note.mp4"
            text_file.write_text("not a video", encoding="utf-8")
            for path in (Path(folder) / "none.mp4", text_file):
                with self.assertRaises(ValueError):
                    fps_lab.measure_video(path, None, pace=False)
        for text in ("320", "320x", "8x8", "a x b", "320x180x3"):
            with self.assertRaises(ValueError, msg=text):
                fps_lab.parse_size(text)
        self.assertEqual(run_main(["measure", "--video", str(PAN_VIDEO), "--resize", "0x0"])[0], 2)
        code, output = run_main(["measure", "--video", str(PAN_VIDEO)])
        self.assertEqual(code, 0)
        self.assertIn("파일 FPS 12", output)


class TimingCheckerTest(unittest.TestCase):
    def report(self, source: str) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "timing_exercises.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_timing.specifications())

    def test_correct_implementation_passes(self):
        report = self.report(CORRECT_TIMING)
        self.assertTrue(checker.all_passed(report), checker.format_report(report))

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(HERE / "timing_exercises.py"), check_timing.specifications())
        for name, results in report.items():
            self.assertEqual({result.status for result in results}, {checker.CaseStatus.NOT_WRITTEN}, name)

    def assert_caught(self, original: str, replacement: str, name: str) -> None:
        report = self.report(changed(CORRECT_TIMING, original, replacement))
        self.assertNotEqual({result.status for result in report[name]}, {checker.CaseStatus.PASS}, replacement)

    def test_mistakes(self):
        self.assert_caught("return round(1000 / processing_ms, 1)", "return 1000 / processing_ms", "serial_fps_limit")
        self.assert_caught("    if processing_ms <= 0:", "    if processing_ms < 0:", "serial_fps_limit")
        self.assert_caught("round((len(finished_ms) - 1) * 1000", "round(len(finished_ms) * 1000", "measured_fps")
        self.assert_caught("        if after <= before:\n            raise ValueError(\"시각은", "        if after < before:\n            raise ValueError(\"시각은",
                           "measured_fps")
        self.assert_caught('    if len(finished_ms) < 2:\n        raise ValueError("시각이 2개 이상 필요하다")\n', "", "measured_fps")
        self.assert_caught("latencies.append(shown - captured)", "latencies.append(captured - shown)", "latencies_ms")
        self.assert_caught("        if shown < captured:", "        if False:", "latencies_ms")
        self.assert_caught('    if len(captured_ms) != len(shown_ms):\n        raise ValueError("길이가 다르다")\n', "", "latencies_ms")
        self.assert_caught("if processed_indices and (processed_indices[0] < 0 or processed_indices[-1] >= total_frames):",
                           "if processed_indices and processed_indices[-1] > total_frames:", "dropped_frames")
        self.assert_caught("        if after <= before:\n            raise ValueError(\"증가", "        if after < before:\n            raise ValueError(\"증가",
                           "dropped_frames")
        self.assert_caught("for index in range(total_frames) if index not in processed]",
                           "for index in range(1, total_frames) if index not in processed]", "dropped_frames")

    def test_changed_argument(self):
        report = self.report(changed(CORRECT_TIMING, "    processed = set(processed_indices)\n",
                                     "    processed_indices.sort()\n    processed = set(processed_indices)\n"))
        self.assertTrue(checker.all_passed(report))   # 정렬된 입력만 받으므로 sort는 모습을 바꾸지 않는다 (바꾸는 실수는 아래)
        report = self.report(changed(CORRECT_TIMING, "    processed = set(processed_indices)\n",
                                     "    processed = set(processed_indices)\n    processed_indices.clear()\n"))
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, {result.status for result in report["dropped_frames"]})

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(CORRECT_TIMING, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_timing.main(["--file", str(path)]), 0)
                self.assertEqual(check_timing.main([]), 1)


if __name__ == "__main__":
    unittest.main()
