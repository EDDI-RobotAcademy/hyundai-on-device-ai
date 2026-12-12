"""frame_pipeline 테스트. 영상과 결과 파일은 임시 폴더에만 만든다."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

import frame_pipeline as pipeline

TEMPORARY = tempfile.TemporaryDirectory()
VIDEO_FOLDER = Path(TEMPORARY.name) / "assets"


def setUpModule():
    with contextlib.redirect_stdout(io.StringIO()):
        pipeline.sample_video.make_videos(VIDEO_FOLDER, "mp4v")


def tearDownModule():
    TEMPORARY.cleanup()


def run_main(arguments: list[str]) -> tuple[int, str]:
    with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
        code = pipeline.main(arguments)
    return code, output.getvalue()


class ProcessTest(unittest.TestCase):
    def test_every_frame_is_processed_and_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            code, output = run_main(["process", "--video", str(pipeline.sample_video.video_path("pan", VIDEO_FOLDER)),
                                     "--output", folder])
            self.assertEqual(code, 0)
            self.assertIn("48프레임", output)
            self.assertIn("읽은 프레임: 48 / 48", output)
            names = sorted(path.name for path in Path(folder).iterdir())
            self.assertEqual(names, ["edges.mp4", "frame_edges.png", "frame_gray.png", "frame_original.png"])
            edges = cv2.imdecode(np.fromfile(Path(folder) / "frame_edges.png", dtype=np.uint8), cv2.IMREAD_UNCHANGED)
            self.assertEqual(edges.shape, (360, 640))

    def test_lecture_operations(self):
        _, frames = pipeline.read_frames(pipeline.sample_video.video_path("pan", VIDEO_FOLDER))
        grays, edges, times = pipeline.edge_frames(frames[:3], None)
        gray = cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY)
        self.assertTrue(np.array_equal(edges[0], cv2.Canny(cv2.GaussianBlur(gray, (9, 9), 0), 80, 160)))   # 본문 13절
        self.assertEqual(len(times.canny_ms), 3)
        _, small, _ = pipeline.edge_frames(frames[:1], (320, 180))
        self.assertEqual(small[0].shape, (180, 320))

    def test_broken_writer_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            frames = [np.zeros((36, 64), dtype=np.uint8)] * 4
            self.assertEqual(pipeline.write_gray_video(Path(folder) / "ok.mp4", frames, 12.0), 4)
            mixed = [np.zeros((36, 64), dtype=np.uint8), np.zeros((18, 32), dtype=np.uint8)]
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertLess(pipeline.write_gray_video(Path(folder) / "mixed.mp4", mixed, 12.0), 2)   # 오류 없이 빠진다
            self.assertEqual(pipeline.count_readable_frames(Path(folder) / "none.mp4"), 0)

    def test_bad_inputs_create_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "outputs"
            text_file = Path(folder) / "note.mp4"
            text_file.write_text("not a video", encoding="utf-8")
            for video in (Path(folder) / "none.mp4", text_file):
                self.assertEqual(run_main(["process", "--video", str(video), "--output", str(output)])[0], 2)
            self.assertEqual(run_main(["process", "--resize", "10x10", "--output", str(output)])[0], 2)
            self.assertFalse(output.exists())


class DifferenceTest(unittest.TestCase):
    def summary(self, kind: str, threshold: int = 25):
        return pipeline.summarize_differences(kind, VIDEO_FOLDER, threshold, None)

    def test_camera_motion_changes_pixels_without_moving_objects(self):
        pan = self.summary("pan")
        self.assertGreater(min(pan.changed_fractions), 0.02)
        x1, _, x2, _ = pan.changed_box
        self.assertGreater(x2 - x1, 400)            # 화면 폭 대부분에서 바뀐다

    def test_moving_object_changes_a_small_region(self):
        moving = self.summary("object")
        x1, y1, x2, y2 = moving.changed_box
        top, size = pipeline.sample_video.OBJECT_TOP, pipeline.sample_video.OBJECT_SIZE
        self.assertTrue(top - 5 <= y1 and y2 <= top + size + 5)
        self.assertLess(x2 - x1, 80)
        self.assertLess(max(moving.changed_fractions), 0.01)

    def test_lighting_change_is_one_pair(self):
        lighting = self.summary("lighting")
        self.assertEqual(int(np.argmax(lighting.changed_fractions)), 23)   # 23번 → 24번 프레임
        others = lighting.changed_fractions[:23] + lighting.changed_fractions[24:]
        self.assertGreater(lighting.changed_fractions[23], 0.2)
        self.assertLess(max(others), 0.001)

    def test_threshold_matters(self):
        self.assertGreater(max(self.summary("object", 5).changed_fractions), max(self.summary("object", 25).changed_fractions))
        frames = [np.zeros((4, 4, 3), np.uint8), np.full((4, 4, 3), 30, np.uint8)]
        self.assertEqual(pipeline.frame_differences(frames, 25)[1], [1.0])
        self.assertEqual(pipeline.frame_differences(frames, 30)[1], [0.0])   # 기준보다 '큰' 차이만
        for threshold in (0, 255):
            with self.assertRaises(ValueError):
                pipeline.frame_differences(frames, threshold)
        with self.assertRaises(ValueError):
            pipeline.frame_differences(frames[:1], 25)
        self.assertIsNone(pipeline.changed_box(np.zeros((3, 3), np.uint8)))

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            code, output = run_main(["difference", "--videos", str(VIDEO_FOLDER), "--output", folder])
            self.assertEqual(code, 0)
            self.assertEqual(len(list(Path(folder).glob("difference_*_00_01.png"))), 3)
        self.assertIn("lighting", output)
        self.assertEqual(run_main(["difference", "--videos", str(VIDEO_FOLDER), "--threshold", "0"])[0], 2)
        self.assertEqual(run_main(["difference", "--videos", str(Path(TEMPORARY.name) / "none")])[0], 2)

    def test_mjpg_videos(self):
        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()):
                pipeline.sample_video.make_videos(Path(folder), "MJPG")
            self.assertEqual(run_main(["difference", "--videos", folder, "--output", folder])[0], 2)   # .mp4가 없다
            code, output = run_main(["difference", "--videos", folder, "--codec", "MJPG", "--output", folder])
            self.assertEqual(code, 0)
            self.assertIn("object", output)


if __name__ == "__main__":
    unittest.main()
