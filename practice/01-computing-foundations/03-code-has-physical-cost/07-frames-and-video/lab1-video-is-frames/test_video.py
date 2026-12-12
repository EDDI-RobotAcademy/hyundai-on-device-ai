"""sample_video, fake_capture, video_lab, check_video 테스트.

영상 파일은 임시 폴더에만 만든다. 점검기 테스트용 구현(맞는 것과 일부러 틀린 것)도 임시 폴더에만 만든다.
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

import check_video   # 불러오면서 공통 점검기 폴더를 sys.path에 넣는다
import exercise_checker as checker
import sample_video
import video_lab
from fake_capture import FakeCapture, numbered_frames

HERE = Path(__file__).resolve().parent
TEMPORARY = tempfile.TemporaryDirectory()
VIDEO_FOLDER = Path(TEMPORARY.name) / "assets"

CORRECT_VIDEO = '''
def frame_interval_ms(fps):
    if fps <= 0:
        raise ValueError("fps는 0보다 커야 한다")
    return round(1000 / fps, 3)

def raw_rate_mib_per_second(width, height, fps):
    if width <= 0 or height <= 0 or fps <= 0:
        raise ValueError("모두 0보다 커야 한다")
    return round(width * height * 3 * fps / (1024 * 1024), 1)

def count_frames(capture, max_frames):
    try:
        if max_frames < 1:
            raise ValueError("max_frames는 1 이상")
        if not capture.isOpened():
            raise ValueError("입력이 열리지 않았다")
        count = 0
        while count < max_frames:
            ok, frame = capture.read()
            if not ok:
                break
            if frame is None:
                raise RuntimeError("ok인데 프레임이 없다")
            count += 1
        return count
    finally:
        capture.release()

def keep_every_nth(capture, step, max_kept):
    try:
        if step < 1 or max_kept < 1:
            raise ValueError("step, max_kept는 1 이상")
        if not capture.isOpened():
            raise ValueError("입력이 열리지 않았다")
        kept = []
        index = 0
        while len(kept) < max_kept:
            ok, frame = capture.read()
            if not ok:
                break
            if index % step == 0:
                kept.append(frame)
            index += 1
        return kept
    finally:
        capture.release()
'''


def setUpModule():
    with contextlib.redirect_stdout(io.StringIO()):
        sample_video.make_videos(VIDEO_FOLDER, "mp4v")


def tearDownModule():
    TEMPORARY.cleanup()


def changed(source: str, original: str, replacement: str) -> str:
    assert source.count(original) == 1, original
    return source.replace(original, replacement)


class SampleVideoTest(unittest.TestCase):
    def test_videos_match_the_lecture_format(self):
        for kind in sample_video.KINDS:
            capture = cv2.VideoCapture(str(sample_video.video_path(kind, VIDEO_FOLDER)))
            self.assertTrue(capture.isOpened(), kind)
            self.assertEqual(capture.get(cv2.CAP_PROP_FPS), 12.0)
            self.assertEqual(capture.get(cv2.CAP_PROP_FRAME_COUNT), 48.0)
            ok, frame = capture.read()
            capture.release()
            self.assertTrue(ok)
            self.assertEqual((frame.shape, frame.dtype), ((360, 640, 3), np.uint8))   # 본문 03절

    def test_what_changes_between_frames(self):
        pan = sample_video.clean_frames("pan")
        self.assertTrue(np.array_equal(pan[1][:, :-10], pan[0][:, 10:]))   # 카메라가 10픽셀 움직였을 뿐이다
        moving = sample_video.clean_frames("object")
        changed_pixels = np.any(moving[1] != moving[0], axis=2)
        rows, columns = np.nonzero(changed_pixels)
        self.assertLessEqual(rows.max(), sample_video.OBJECT_TOP + sample_video.OBJECT_SIZE)   # 상자 근처만 바뀐다
        lighting = sample_video.clean_frames("lighting")
        self.assertTrue(np.array_equal(lighting[0], lighting[23]))
        self.assertLess(lighting[24].mean(), lighting[23].mean() * 0.8)
        noisy = sample_video.sample_frames("lighting")
        self.assertFalse(np.array_equal(noisy[0], noisy[1]))   # 센서 잡음: 같은 장면도 값은 다르다
        self.assertTrue(np.array_equal(noisy[5], sample_video.sample_frames("lighting")[5]))   # 시드 고정

    def test_write_video_refuses_frames_the_writer_would_skip(self):
        frame = np.zeros((36, 64, 3), dtype=np.uint8)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "v.mp4"
            for frames in ([frame, np.zeros((18, 32, 3), np.uint8)], [frame, np.zeros((36, 64), np.uint8)],
                           [frame, frame.astype(np.float32)], []):
                with self.assertRaises(ValueError):
                    sample_video.write_video(path, frames, 12.0, "mp4v")
            with self.assertRaises(ValueError):
                sample_video.write_video(path, [frame], 12.0, "H264")
            self.assertEqual(sample_video.write_video(Path(folder) / "v.avi", [frame] * 3, 12.0, "MJPG"), 3)

    def test_require_video_and_command(self):
        with self.assertRaises(ValueError):
            sample_video.require_video(VIDEO_FOLDER / "none.mp4")
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(sample_video.main(["--output", folder, "--codec", "MJPG"]), 0)
            self.assertTrue((Path(folder) / "sample_pan.avi").is_file())
        self.assertIn("33,177,600", output.getvalue())
        with self.assertRaises(ValueError):
            sample_video.clean_frames("rain")


class FakeCaptureTest(unittest.TestCase):
    def test_behaves_like_video_capture(self):
        capture = FakeCapture(numbered_frames(3))
        self.assertTrue(capture.isOpened())
        self.assertEqual([int(capture.read()[1][0, 0, 0]) for _ in range(3)], [0, 1, 2])
        self.assertEqual(capture.read(), (False, None))     # 파일 끝 (본문 06절)
        capture.release()
        self.assertFalse(capture.isOpened())
        self.assertEqual(FakeCapture(numbered_frames(3), opened=False).read(), (False, None))
        broken = FakeCapture(numbered_frames(5), disconnected_at=1)
        self.assertTrue(broken.read()[0])
        self.assertEqual(broken.read(), (False, None))
        empty = FakeCapture(numbered_frames(5), empty_at=0)
        self.assertEqual(empty.read(), (True, None))
        first = FakeCapture(numbered_frames(2))
        frame = first.read()[1]
        frame[:] = 99
        self.assertEqual(int(first.frames[0].max()), 0)   # 읽은 프레임을 바꿔도 원본은 그대로

    def test_real_video_capture_gives_the_same_answers(self):
        """가짜 입력이 실제 cv2.VideoCapture와 같은 모양으로 답하는지 (파일 끝, 해제 뒤, 열리지 않음)."""
        real = cv2.VideoCapture(str(sample_video.video_path("pan", VIDEO_FOLDER)))
        while real.read()[0]:
            pass
        self.assertEqual(real.read(), (False, None))
        real.release()
        self.assertEqual(real.read(), (False, None))
        self.assertFalse(real.isOpened())
        self.assertEqual(cv2.VideoCapture(str(VIDEO_FOLDER / "none.mp4")).read(), (False, None))


class VideoLabTest(unittest.TestCase):
    def setUp(self):
        self.output = tempfile.TemporaryDirectory()
        patches = (mock.patch.object(video_lab, "PAN_VIDEO", sample_video.video_path("pan", VIDEO_FOLDER)),
                   mock.patch.object(video_lab, "OUTPUT", Path(self.output.name) / "outputs"))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.output.cleanup)

    def value(self, function) -> str:
        with contextlib.redirect_stderr(io.StringIO()):
            return video_lab.run_snippet(video_lab.Snippet(function)).value_text

    def test_every_snippet_runs(self):
        with contextlib.redirect_stderr(io.StringIO()):
            for _, snippets in video_lab.SECTIONS.values():
                for snippet in snippets:
                    outcome = video_lab.run_snippet(snippet)
                    self.assertFalse(outcome.is_error, snippet.run.__name__)

    def test_lecture_results(self):
        self.assertEqual(self.value(video_lab.first_frame_type), "'ndarray'")         # 본문 03절
        self.assertEqual(self.value(video_lab.first_frame_shape), "(360, 640, 3)")
        self.assertEqual(self.value(video_lab.first_frame_dtype), "'uint8'")
        self.assertEqual(self.value(video_lab.count_until_end), "48")                 # 본문 07절
        self.assertEqual(self.value(video_lab.file_fps), "12.0")                      # 본문 08절
        self.assertEqual(self.value(video_lab.theoretical_duration_seconds), "4.0")
        self.assertEqual(self.value(video_lab.ideal_interval_ms), "83.3")             # 본문 02절
        self.assertEqual(self.value(video_lab.thirty_fps_interval_ms), "33.3")

    def test_surprises(self):
        self.assertEqual(self.value(video_lab.no_time_axis), "3")
        self.assertEqual(self.value(video_lab.stacked_frames_shape), "(48, 360, 640, 3)")
        self.assertEqual(self.value(video_lab.frame_count_property), "48.0")          # float로 온다
        self.assertEqual(self.value(video_lab.missing_file_read), "(False, None)")
        self.assertEqual(self.value(video_lab.read_after_release), "(False, None, False)")
        self.assertEqual(self.value(video_lab.position_after_first_read), "1.0")
        self.assertEqual(self.value(video_lab.timestamp_of_frame_11), "916.7")
        self.assertEqual(self.value(video_lab.keep_reference_without_copy), "0")
        maximum, mean = video_lab.codec_changes_pixels()
        self.assertGreater(maximum, 0)   # 코덱은 값을 바꾼다
        self.assertLess(mean, 10)
        self.assertEqual(self.value(video_lab.same_frame_read_twice), "True")
        size, raw = video_lab.file_size_vs_arrays()
        self.assertLess(size * 50, raw)

    def test_writer_traps(self):
        self.assertEqual(self.value(video_lab.writer_is_opened), "True")
        self.assertEqual(self.value(video_lab.wrong_frame_size), "False")        # 오류 없이 깨진 파일
        self.assertEqual(self.value(video_lab.width_and_height_swapped), "False")
        self.assertEqual(self.value(video_lab.gray_frames_into_color_writer), "False")
        self.assertEqual(self.value(video_lab.gray_writer_with_is_color_false), "10.0")

    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(video_lab.main(["predict", "--section", "3"]), 0)
        self.assertNotIn("12.0", output.getvalue().split("? ")[-1])
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(video_lab.main(["reveal", "--section", "3"]), 0)
        self.assertIn("→ 12.0", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(video_lab.main(["reveal", "--section", "9"]), 2)
            with mock.patch.object(video_lab, "PAN_VIDEO", VIDEO_FOLDER / "none.mp4"):
                self.assertEqual(video_lab.main(["reveal", "--section", "1"]), 2)   # 영상을 먼저 만들라고 알린다


class VideoCheckerTest(unittest.TestCase):
    def report(self, source: str) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "video_exercises.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_video.specifications())

    def statuses(self, report: dict, name: str) -> set:
        return {result.status for result in report[name]}

    def test_correct_implementation_passes(self):
        report = self.report(CORRECT_VIDEO)
        self.assertTrue(checker.all_passed(report), checker.format_report(report))

    def test_correct_implementation_reads_the_real_video(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "correct.py"
            path.write_text(CORRECT_VIDEO, encoding="utf-8")
            correct = checker.load_exercise_module(path)
        capture = cv2.VideoCapture(str(sample_video.video_path("pan", VIDEO_FOLDER)))
        self.assertEqual(correct.count_frames(capture, 1000), 48)
        self.assertFalse(capture.isOpened())   # release됨
        kept = correct.keep_every_nth(cv2.VideoCapture(str(sample_video.video_path("pan", VIDEO_FOLDER))), 12, 10)
        self.assertEqual(len(kept), 4)

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(HERE / "video_exercises.py"), check_video.specifications())
        for name in report:
            self.assertEqual(self.statuses(report, name), {checker.CaseStatus.NOT_WRITTEN}, name)

    def assert_caught(self, original: str, replacement: str, name: str) -> set:
        report = self.report(changed(CORRECT_VIDEO, original, replacement))
        statuses = self.statuses(report, name)
        self.assertNotEqual(statuses, {checker.CaseStatus.PASS}, replacement)
        return statuses

    def test_rate_mistakes(self):
        self.assert_caught("return round(1000 / fps, 3)", "return round(1 / fps, 3)", "frame_interval_ms")
        self.assert_caught('    if fps <= 0:\n        raise ValueError("fps는 0보다 커야 한다")\n', "", "frame_interval_ms")
        self.assert_caught("(1024 * 1024), 1)", "(1000 * 1000), 1)", "raw_rate_mib_per_second")
        self.assert_caught("width * height * 3 * fps", "width * height * fps", "raw_rate_mib_per_second")

    def test_count_mistakes(self):
        name = "count_frames"
        statuses = self.assert_caught("        return count\n    finally:\n        capture.release()\n\ndef keep",
                                      "        return count\n    finally:\n        pass\n\ndef keep", name)
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, statuses)   # release를 잊음
        self.assert_caught("        while count < max_frames:\n            ok, frame = capture.read()\n            if not ok:\n                break\n",
                           "        while True:\n            ok, frame = capture.read()\n            if not ok or count >= max_frames:\n                break\n",
                           name)   # 하나를 더 읽고 버림
        self.assert_caught('            if frame is None:\n                raise RuntimeError("ok인데 프레임이 없다")\n', "", name)
        self.assert_caught('        if not capture.isOpened():\n            raise ValueError("입력이 열리지 않았다")\n        count = 0',
                           "        count = 0", name)
        self.assert_caught("        if max_frames < 1:", "        if max_frames < 0:", name)

    def test_every_nth_mistakes(self):
        name = "keep_every_nth"
        self.assert_caught("            index += 1\n        return kept", "            index += 1\n        return kept[1:]", name)
        self.assert_caught("            if index % step == 0:", "            if (index + 1) % step == 0:", name)
        self.assert_caught("        while len(kept) < max_kept:", "        while True:", name)
        self.assert_caught("        return kept\n    finally:\n        capture.release()", "        return kept\n    finally:\n        pass", name)
        self.assert_caught("        if step < 1 or max_kept < 1:", "        if step < 1:", name)

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(CORRECT_VIDEO, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_video.main(["--file", str(path)]), 0)
                self.assertEqual(check_video.main([]), 1)


if __name__ == "__main__":
    unittest.main()
