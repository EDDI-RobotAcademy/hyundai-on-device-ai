"""stream_cost, camera_probe 테스트.

실제 카메라는 열지 않는다. camera_probe는 Lab 1의 FakeCapture와 가짜 시계로 검증한다.
"""

import contextlib
import io
import itertools
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

import camera_probe as probe_tool
import stream_cost

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab1-video-is-frames"))
from fake_capture import FakeCapture, numbered_frames  # noqa: E402


def ticking_clock(step_s: float, start_s: float = 10.0):
    """부를 때마다 step_s초씩 늘어나는 시계."""
    counter = itertools.count()
    return lambda: start_s + next(counter) * step_s


def run_main(module, arguments: list[str], **keywords) -> tuple[int, str, str]:
    with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as errors:
        code = module.main(arguments, **keywords)
    return code, output.getvalue(), errors.getvalue()


class MemoryTest(unittest.TestCase):
    def test_lecture_table(self):
        text = stream_cost.format_memory(30, 4)
        for value in ("0.88 MiB", "26.4 MiB/s", "2.64 MiB", "79.1 MiB/s", "5.93 MiB", "178.0 MiB/s"):   # 본문 11절
            self.assertIn(value, text)
        self.assertEqual(stream_cost.frame_bytes(640, 480), 921_600)
        for arguments in ((0, 4), (30, 0), (500, 4)):
            with self.assertRaises(ValueError):
                stream_cost.format_memory(*arguments)


class BudgetTest(unittest.TestCase):
    def test_budget_rows(self):
        budgets = stream_cost.measure_budgets([(64, 36), (128, 72)], 30, 2)
        self.assertEqual([(budget.width, budget.height) for budget in budgets], [(64, 36), (128, 72)])
        self.assertAlmostEqual(budgets[0].interval_ms, 1000 / 30)
        example = stream_cost.FrameBudget(640, 480, 50.0, 1000 / 30)
        self.assertAlmostEqual(example.share_of_interval, 1.5)     # 본문 22절: 간격보다 길다
        self.assertAlmostEqual(example.serial_fps_limit, 20.0)

    def test_threads_restored_and_inputs_checked(self):
        before = cv2.getNumThreads()
        code, output, _ = run_main(stream_cost, ["budget", "--sizes", "64x36", "--repeats", "2", "--threads", "1"])
        self.assertEqual(code, 0)
        self.assertIn("스레드 1", output)
        self.assertEqual(cv2.getNumThreads(), before)
        for arguments in (["budget", "--sizes", "64"], ["budget", "--sizes", "8x8"], ["budget", "--repeats", "0"],
                          ["budget", "--repeats", "201", "--sizes", "64x36"], ["budget", "--threads", "0"],
                          ["budget", "--sizes", ",".join(["64x36"] * 7)], ["memory", "--buffer", "0"]):
            self.assertEqual(run_main(stream_cost, arguments)[0], 2, arguments)


class ProbeTest(unittest.TestCase):
    def test_measures_intervals_and_releases(self):
        camera = FakeCapture(numbered_frames(10, 48, 64))
        result = probe_tool.probe(camera, 5, clock=ticking_clock(0.040), reported_fps=30.0)
        self.assertTrue(camera.released)
        self.assertEqual((result.successful_reads, result.shape, result.dtype), (5, (48, 64, 3), "uint8"))
        self.assertTrue(all(abs(interval - 40.0) < 1e-6 for interval in result.intervals_ms))
        self.assertAlmostEqual(result.measured_fps, 25.0)    # 장치는 30이라 했지만 실제로는 25
        self.assertEqual(probe_tool.diagnosis(result), ["문제 없음 (이번 측정에서)"])

    def test_failures_are_told_apart(self):
        closed = FakeCapture(numbered_frames(3), opened=False)
        result = probe_tool.probe(closed, 5)
        self.assertFalse(result.opened)
        self.assertTrue(closed.released)
        self.assertIn("isOpened() == False", probe_tool.diagnosis(result)[0])
        broken = probe_tool.probe(FakeCapture(numbered_frames(10), disconnected_at=3), 6, clock=ticking_clock(0.03))
        self.assertEqual((broken.successful_reads, broken.failed_reads), (3, 3))
        self.assertIn("read() 실패 3번", probe_tool.diagnosis(broken)[0])
        empty = probe_tool.probe(FakeCapture(numbered_frames(5), empty_at=1), 4, clock=ticking_clock(0.03))
        self.assertEqual(empty.empty_frames, 1)
        self.assertTrue(any("빈 프레임" in note for note in probe_tool.diagnosis(empty)))

    def test_shape_problems(self):
        frames = numbered_frames(2, 4, 4) + (np.zeros((8, 8, 3), np.uint8),)
        changing = probe_tool.probe(FakeCapture(frames), 3, clock=ticking_clock(0.03))
        self.assertTrue(changing.changing_shape)
        four_channels = probe_tool.probe(FakeCapture([np.zeros((4, 4, 4), np.uint8)] * 3), 3, clock=ticking_clock(0.03))
        self.assertTrue(any("채널이 3개가 아니다" in note for note in probe_tool.diagnosis(four_channels)))

    def test_frame_limit(self):
        camera = FakeCapture(numbered_frames(3))
        with self.assertRaises(ValueError):
            probe_tool.probe(camera, 1)
        self.assertTrue(camera.released)

    def test_command_with_fake_camera(self):
        opened = []

        def fake_opener(source, index, width, height):
            opened.append((source, index, width, height))
            return FakeCapture(numbered_frames(5, 48, 64)), 30.0

        code, output, _ = run_main(probe_tool, ["--source", "usb", "--frames", "4"], opener=fake_opener)
        self.assertEqual(code, 0)
        self.assertEqual(opened, [("usb", 0, 640, 480)])
        self.assertIn("성공 4, 실패 0", output)
        self.assertIn("장치가 보고한 FPS: 30", output)
        code, output, _ = run_main(probe_tool, ["--source", "usb"],
                                   opener=lambda *arguments: (FakeCapture((), opened=False), 0.0))
        self.assertEqual(code, 3)
        self.assertIn("열림: False", output)
        for arguments in (["--source", "usb", "--index", "10"], ["--source", "usb", "--frames", "1000"],
                          ["--source", "usb", "--width", "8"]):
            self.assertEqual(run_main(probe_tool, arguments, opener=fake_opener)[0], 2, arguments)
        self.assertEqual(len(opened), 1)    # 잘못된 옵션이면 카메라를 열지 않는다

    def test_camera_library_missing_is_reported(self):
        def unavailable(*arguments):
            raise probe_tool.CameraUnavailable("picamera2를 불러오지 못했다")

        code, _, errors = run_main(probe_tool, ["--source", "picamera2"], opener=unavailable)
        self.assertEqual(code, 3)
        self.assertIn("카메라 오류", errors)

    def test_picamera2_absent_on_this_host(self):
        """이 PC에는 picamera2가 없다: 장치를 건드리기 전에 CameraUnavailable로 끝나야 한다."""
        try:
            import picamera2  # noqa: F401
        except ImportError:
            with self.assertRaises(probe_tool.CameraUnavailable) as context:
                probe_tool.Picamera2Camera(640, 480)
            self.assertIsInstance(context.exception.__cause__, ImportError)
        else:
            self.skipTest("picamera2가 설치된 장비: 실제 카메라를 열 수 있으므로 이 테스트는 건너뛴다")


if __name__ == "__main__":
    unittest.main()
