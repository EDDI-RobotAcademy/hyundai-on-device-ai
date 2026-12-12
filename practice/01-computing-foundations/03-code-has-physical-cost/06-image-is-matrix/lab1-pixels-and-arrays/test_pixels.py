"""synthetic_scene, pixel_lab, check_pixels 테스트.

점검기 테스트용 구현(맞는 것과 일부러 틀린 것)은 임시 폴더에만 만든다. 저장소에는 정답 파일을 두지 않는다.
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

import check_pixels   # 불러오면서 공통 점검기 폴더를 sys.path에 넣는다
import exercise_checker as checker
import pixel_lab
import synthetic_scene as scene

HERE = Path(__file__).resolve().parent

CORRECT_PIXELS = '''
import numpy as np

def crop_region(image, x, y, width, height):
    if width < 1 or height < 1 or x < 0 or y < 0 or x + width > image.shape[1] or y + height > image.shape[0]:
        raise ValueError("영역이 이미지 밖이다")
    return image[y:y + height, x:x + width].copy()

def swap_red_blue(image):
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("(높이, 너비, 3) 배열이어야 한다")
    return image[:, :, ::-1].copy()

def brighten(image, amount):
    if image.dtype != np.uint8:
        raise ValueError("uint8 배열이어야 한다")
    return np.clip(image.astype(np.int16) + amount, 0, 255).astype(np.uint8)

def bright_mask(gray, threshold):
    if gray.ndim != 2:
        raise ValueError("흑백(2차원) 배열이어야 한다")
    if not 0 <= threshold <= 255:
        raise ValueError("threshold는 0~255")
    return np.where(gray > threshold, 255, 0).astype(np.uint8)
'''


def changed(source: str, original: str, replacement: str) -> str:
    assert source.count(original) == 1, original
    return source.replace(original, replacement)


class SceneTest(unittest.TestCase):
    def test_scene_layout(self):
        image = scene.clean_scene()
        self.assertEqual((image.shape, image.dtype), ((500, 741, 3), np.uint8))   # 본문 03절의 사진과 같은 크기
        self.assertEqual(image[250, 450].tolist(), list(scene.BODY_BGR))
        self.assertEqual(image[190, 140].tolist(), list(scene.SIGN_BGR))
        self.assertEqual(image[421, 101].tolist(), [255, 255, 255])
        self.assertEqual(image[scene.LINE_Y, 100].tolist(), [0, 0, 0])
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        self.assertLessEqual(abs(int(gray[250, 450]) - int(gray[190, 140])), 1)   # 색은 다르지만 밝기는 같다

    def test_noise_is_repeatable(self):
        self.assertTrue(np.array_equal(scene.noisy_scene(), scene.noisy_scene()))
        self.assertFalse(np.array_equal(scene.noisy_scene(), scene.clean_scene()))
        with self.assertRaises(ValueError):
            scene.noisy_scene(-1)

    def test_salt_and_pepper(self):
        clean = scene.clean_scene()
        noisy = scene.add_salt_and_pepper(clean, 0.05)
        changed_pixels = (noisy != clean).any(axis=2)
        self.assertAlmostEqual(float(changed_pixels.mean()), 0.05, delta=0.01)
        self.assertTrue(set(np.unique(noisy[changed_pixels])) <= {0, 255})
        self.assertTrue(np.array_equal(clean, scene.clean_scene()))   # 원본은 그대로
        gray = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY)
        self.assertEqual(scene.add_salt_and_pepper(gray, 0.05).shape, gray.shape)
        with self.assertRaises(ValueError):
            scene.add_salt_and_pepper(clean, 0.6)

    def test_other_sizes(self):
        self.assertEqual(scene.clean_scene(640, 480).shape, (480, 640, 3))


class PixelLabTest(unittest.TestCase):
    def outcome(self, function):
        return pixel_lab.run_snippet(pixel_lab.Snippet(function))

    def test_every_snippet_runs_or_raises_an_expected_error(self):
        for _, snippets in pixel_lab.SECTIONS.values():
            for snippet in snippets:
                outcome = pixel_lab.run_snippet(snippet)
                self.assertTrue(outcome.value_text or outcome.is_error, snippet.run.__name__)

    def test_lecture_results(self):
        self.assertEqual(self.outcome(pixel_lab.image_shape).value_text, "(500, 741, 3)")       # 본문 03절
        self.assertEqual(self.outcome(pixel_lab.image_dtype).value_text, "'uint8'")
        self.assertEqual(self.outcome(pixel_lab.roi_shape).value_text, "(315, 400, 3)")         # 본문 05절
        self.assertEqual(self.outcome(pixel_lab.lecture_resize).value_text, "(250, 370, 3)")    # 본문 06절
        self.assertEqual(self.outcome(pixel_lab.gray_shape).value_text, "(500, 741)")           # 본문 07절
        self.assertEqual(self.outcome(pixel_lab.numpy_wraps).value_text, "[[4]]")               # 본문 09절
        self.assertEqual(self.outcome(pixel_lab.opencv_saturates).value_text, "[[255]]")
        self.assertEqual(self.outcome(pixel_lab.full_hd_pixels).value_text, "(2073600, 6220800)")   # 본문 02절

    def test_surprises_the_lab_is_built_on(self):
        self.assertEqual(self.outcome(pixel_lab.x_and_y_swapped).type_name, "IndexError")
        self.assertEqual(self.outcome(pixel_lab.roi_shares_memory).value_text, "[0, 0, 0]")
        self.assertEqual(self.outcome(pixel_lab.roi_copy).value_text, "[40, 40, 200]")
        self.assertEqual(self.outcome(pixel_lab.reversed_channels).value_text, "([200, 40, 40], True)")
        self.assertEqual(self.outcome(pixel_lab.gray_of_pure_colors).value_text, "[[76, 150, 29]]")
        self.assertEqual(self.outcome(pixel_lab.red_and_green_in_gray).value_text, "(88, 88)")
        self.assertEqual(self.outcome(pixel_lab.resize_argument_order).value_text, "(370, 250, 3)")
        self.assertEqual(self.outcome(pixel_lab.numpy_subtract_wraps).value_text, "[[251]]")
        self.assertEqual(self.outcome(pixel_lab.python_int_to_uint8_array).value_text, "[[4]]")
        self.assertEqual(self.outcome(pixel_lab.histogram_has_no_position).value_text, "(True, False)")
        self.assertEqual(self.outcome(pixel_lab.threshold_is_strict).value_text, "[[0, 0, 255]]")
        dot_before, dot_after = pixel_lab.small_dot_after_resize()
        self.assertEqual(dot_before, 255)
        self.assertLess(dot_after, 255)   # 작은 점은 줄이면 흐려진다
        line_before, line_after = pixel_lab.thin_line_after_resize()
        self.assertEqual(line_before, 0)
        self.assertGreater(line_after, 0)

    def test_histogram_counts_every_pixel(self):
        text = self.outcome(pixel_lab.histogram_total).value_text
        self.assertEqual(text, "(370500, 370500)")

    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(pixel_lab.main(["predict", "--section", "6"]), 0)
        self.assertNotIn("[[4]]", output.getvalue())   # predict는 결과를 보여 주지 않는다
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(pixel_lab.main(["reveal", "--section", "6"]), 0)
        self.assertIn("[[4]]", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(pixel_lab.main(["reveal", "--section", "8"]), 2)
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(pixel_lab.main(["save", "--output", folder]), 0)
            saved = cv2.imread(str(Path(folder) / "scene_clean.png"))
            self.assertTrue(np.array_equal(saved, scene.clean_scene()))   # PNG는 값을 그대로 남긴다


class PixelCheckerTest(unittest.TestCase):
    def report(self, source: str) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pixel_exercises.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_pixels.specifications())

    def statuses(self, report: dict, name: str) -> set:
        return {result.status for result in report[name]}

    def test_correct_implementation_passes(self):
        report = self.report(CORRECT_PIXELS)
        self.assertTrue(checker.all_passed(report), checker.format_report(report))

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(HERE / "pixel_exercises.py"), check_pixels.specifications())
        for name in report:
            self.assertEqual(self.statuses(report, name), {checker.CaseStatus.NOT_WRITTEN}, name)

    def assert_caught(self, original: str, replacement: str, name: str) -> set:
        report = self.report(changed(CORRECT_PIXELS, original, replacement))
        statuses = self.statuses(report, name)
        self.assertNotEqual(statuses, {checker.CaseStatus.PASS}, replacement)
        return statuses

    def test_crop_mistakes(self):
        name = "crop_region"
        self.assert_caught("image[y:y + height, x:x + width]", "image[x:x + width, y:y + height]", name)   # x, y 순서
        self.assert_caught("x + width > image.shape[1] or y + height > image.shape[0]",
                           "x + width > image.shape[0] or y + height > image.shape[1]", name)
        self.assert_caught(" or x < 0 or y < 0", "", name)
        self.assert_caught("if width < 1 or height < 1 or ", "if ", name)

    def test_swap_mistakes(self):
        name = "swap_red_blue"
        self.assert_caught("return image[:, :, ::-1].copy()", "return image[:, :, [2, 1, 0]][:, :, [2, 1, 0]]", name)
        self.assert_caught("if image.ndim != 3 or image.shape[2] != 3:", "if image.ndim != 3:", name)
        statuses = self.assert_caught("    return image[:, :, ::-1].copy()",
                                      "    image[:, :, [0, 2]] = image[:, :, [2, 0]]\n    return image.copy()", name)
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, statuses)   # 받은 배열을 바꿨다

    def test_brighten_mistakes(self):
        name = "brighten"
        self.assert_caught("np.clip(image.astype(np.int16) + amount, 0, 255).astype(np.uint8)",
                           "image + np.uint8(amount % 256)", name)   # 순환
        self.assert_caught("np.clip(image.astype(np.int16) + amount, 0, 255).astype(np.uint8)",
                           "np.clip(image.astype(np.int16) + amount, 0, 255)", name)   # dtype
        self.assert_caught('    if image.dtype != np.uint8:\n        raise ValueError("uint8 배열이어야 한다")\n', "", name)

    def test_mask_mistakes(self):
        name = "bright_mask"
        self.assert_caught("gray > threshold", "gray >= threshold", name)
        self.assert_caught("np.where(gray > threshold, 255, 0).astype(np.uint8)", "gray > threshold", name)
        self.assert_caught("np.where(gray > threshold, 255, 0).astype(np.uint8)", "np.where(gray > threshold, 255, 0)", name)
        self.assert_caught('    if gray.ndim != 2:\n        raise ValueError("흑백(2차원) 배열이어야 한다")\n', "", name)
        self.assert_caught("if not 0 <= threshold <= 255:", "if False:", name)

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(CORRECT_PIXELS, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_pixels.main(["--file", str(path)]), 0)
                self.assertEqual(check_pixels.main([]), 1)


if __name__ == "__main__":
    unittest.main()
