"""image_cost 테스트. 시간 값 자체는 장비마다 다르므로 크기 비교를 하지 않는다."""

import contextlib
import io
import unittest

import cv2

import image_cost as cost


def run_main(arguments: list[str]) -> tuple[int, str]:
    with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
        code = cost.main(arguments)
    return code, output.getvalue()


class MemoryTest(unittest.TestCase):
    def test_lecture_table(self):
        text = cost.format_memory()
        self.assertIn("640x480      0.88", text)    # 본문 19절
        self.assertIn("1280x720      2.64", text)
        self.assertIn("1920x1080      5.93", text)
        self.assertIn("6,220,800", text)

    def test_encoded_size_depends_on_content(self):
        image = cost.scene_at(cost.Resolution(320, 240))
        self.assertLess(cost.encoded_bytes(image, ".png"), image.nbytes)
        self.assertLess(cost.encoded_bytes(image, ".jpg", (cv2.IMWRITE_JPEG_QUALITY, 90)), cost.encoded_bytes(image, ".png"))


class TimingTest(unittest.TestCase):
    def test_parse_sizes(self):
        self.assertEqual(cost.parse_sizes("640x480, 1280X720"), [cost.Resolution(640, 480), cost.Resolution(1280, 720)])
        for text in ("640*480", "640x", "x480", "-640x480", "8x8", "4000x100", ",".join(["64x64"] * 7), "640x480x3"):
            with self.assertRaises(ValueError, msg=text):
                cost.parse_sizes(text)

    def test_scene_at_size(self):
        self.assertEqual(cost.scene_at(cost.Resolution(320, 200)).shape, (200, 320, 3))
        self.assertEqual(cost.scene_at(cost.Resolution(741, 500)).shape, (500, 741, 3))

    def test_every_step_is_timed(self):
        resolutions = [cost.Resolution(64, 48), cost.Resolution(128, 96)]
        timings = cost.time_steps(resolutions, 2)
        self.assertEqual(len(timings), len(resolutions) * len(cost.STEPS))
        self.assertTrue(all(timing.milliseconds >= 0 for timing in timings))
        self.assertAlmostEqual(cost.StepTiming(cost.Resolution(1000, 1000), "x", 1.0).nanoseconds_per_pixel, 1.0)

    def test_threads_are_restored(self):
        before = cv2.getNumThreads()
        code, output = run_main(["timing", "--sizes", "64x48,128x96", "--repeats", "2", "--threads", "1"])
        self.assertEqual(code, 0)
        self.assertIn("스레드 1", output)
        self.assertIn("픽셀 4.00배", output)
        self.assertEqual(cv2.getNumThreads(), before)

    def test_bad_options(self):
        self.assertEqual(run_main(["timing", "--repeats", "0"])[0], 2)
        self.assertEqual(run_main(["timing", "--sizes", "64x48", "--repeats", "201"])[0], 2)   # 실행 시간의 상한
        self.assertEqual(run_main(["timing", "--threads", "0"])[0], 2)
        self.assertEqual(run_main(["timing", "--sizes", "big"])[0], 2)
        self.assertEqual(run_main(["memory"])[0], 0)


if __name__ == "__main__":
    unittest.main()
