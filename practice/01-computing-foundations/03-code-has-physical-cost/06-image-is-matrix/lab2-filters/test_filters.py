"""filter_lab, check_filters 테스트.

점검기 테스트용 구현(맞는 것과 일부러 틀린 것)은 임시 폴더에만 만든다. 저장소에는 정답 파일을 두지 않는다.
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

import check_filters   # 불러오면서 공통 점검기 폴더를 sys.path에 넣는다
import exercise_checker as checker
import filter_lab

HERE = Path(__file__).resolve().parent

CORRECT_FILTERS = '''
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

def _windows(gray):
    if gray.ndim != 2 or gray.shape[0] < 3 or gray.shape[1] < 3:
        raise ValueError("3×3 이상의 흑백 배열이어야 한다")
    return sliding_window_view(gray, (3, 3))

def mean_filter_3x3(gray):
    return _windows(gray).astype(np.float64).mean(axis=(2, 3))

def median_filter_3x3(gray):
    return np.median(_windows(gray), axis=(2, 3)).astype(np.uint8)

def horizontal_gradient(gray):
    _windows(gray)
    wide = gray.astype(np.int16)
    return wide[:, 2:] - wide[:, :-2]

def erode_3x3(mask):
    if not np.isin(mask, (0, 255)).all():
        raise ValueError("mask에는 0과 255만 있어야 한다")
    return np.where((_windows(mask) == 255).all(axis=(2, 3)), 255, 0).astype(np.uint8)
'''


def changed(source: str, original: str, replacement: str) -> str:
    assert source.count(original) == 1, original
    return source.replace(original, replacement)


class FilterLabTest(unittest.TestCase):
    def test_lecture_kernel(self):
        text = filter_lab.format_kernel()
        self.assertIn("합 575, 평균 63.89", text)        # 본문 11절
        self.assertIn("cv2.blur 중앙 결과 64", text)
        self.assertIn("cv2.medianBlur 3 중앙 결과 45", text)

    def test_median_removes_salt_but_also_small_details(self):
        results = {result.name: result for result in filter_lab.compare_filters("salt-pepper")}
        none, median, blur = results["none"], results["median 5"], results["blur 3x3 (mean)"]
        self.assertEqual((none.edge_width_pixels, none.dot_center, none.line_level), (0, 255, 0))
        self.assertLess(median.mean_error, none.mean_error / 10)     # 점 잡음은 거의 사라진다
        self.assertEqual(median.edge_width_pixels, 0)                # 큰 경계는 날카롭게 남는다
        self.assertGreater(median.dot_center, 100)                   # 3×3 흰 점은 땅(약 105)이 된다
        self.assertLess(median.dot_center, 115)
        self.assertGreater(median.line_level, 100)                   # 1픽셀 선도 사라진다
        self.assertGreater(blur.edge_width_pixels, 0)                # 평균은 경계를 번지게 한다
        self.assertEqual(blur.dot_center, 255)                       # 3×3 점 가운데의 평균은 그대로

    def test_gaussian_noise_is_reduced_by_every_filter(self):
        results = filter_lab.compare_filters("gaussian")
        original_error = results[0].mean_error
        for result in results[1:]:
            self.assertLess(result.mean_error, original_error, result.name)

    def test_edge_width(self):
        self.assertEqual(filter_lab.edge_width(np.array([0, 0, 100, 100], dtype=np.uint8), 0, 100), 0)
        self.assertEqual(filter_lab.edge_width(np.array([0, 30, 70, 100], dtype=np.uint8), 0, 100), 2)

    def test_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(filter_lab.main(["compare", "--save", folder]), 0)
            self.assertIn("median 5", output.getvalue())
            saved = cv2.imread(str(Path(folder) / "filters-salt-pepper.png"))
            self.assertEqual(saved.shape, (600, 360, 3))   # 120×360 그림 5장
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(filter_lab.main(["kernel"]), 0)
        with self.assertRaises(ValueError):
            filter_lab.gray_scene("snow")


class FilterCheckerTest(unittest.TestCase):
    def report(self, source: str) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "filter_exercises.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_filters.specifications())

    def statuses(self, report: dict, name: str) -> set:
        return {result.status for result in report[name]}

    def test_correct_implementation_passes(self):
        report = self.report(CORRECT_FILTERS)
        self.assertTrue(checker.all_passed(report), checker.format_report(report))

    def test_correct_implementation_matches_opencv_inside_the_border(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "correct_filters.py"
            path.write_text(CORRECT_FILTERS, encoding="utf-8")
            correct = checker.load_exercise_module(path)
        gray = cv2.cvtColor(filter_lab.scene.noisy_scene(), cv2.COLOR_BGR2GRAY)
        self.assertTrue(np.array_equal(correct.median_filter_3x3(gray), cv2.medianBlur(gray, 3)[1:-1, 1:-1]))
        mean = correct.mean_filter_3x3(gray)
        self.assertLessEqual(np.abs(mean - cv2.blur(gray, (3, 3))[1:-1, 1:-1]).max(), 0.5 + 1e-9)   # OpenCV는 반올림
        mask = np.where(gray > 125, 255, 0).astype(np.uint8)
        kernel = np.ones((3, 3), dtype=np.uint8)
        self.assertTrue(np.array_equal(correct.erode_3x3(mask), cv2.erode(mask, kernel)[1:-1, 1:-1]))

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(HERE / "filter_exercises.py"), check_filters.specifications())
        for name in report:
            self.assertEqual(self.statuses(report, name), {checker.CaseStatus.NOT_WRITTEN}, name)

    def assert_caught(self, original: str, replacement: str, name: str) -> set:
        report = self.report(changed(CORRECT_FILTERS, original, replacement))
        statuses = self.statuses(report, name)
        self.assertNotEqual(statuses, {checker.CaseStatus.PASS}, replacement)
        return statuses

    def test_mean_mistakes(self):
        name = "mean_filter_3x3"
        self.assert_caught("_windows(gray).astype(np.float64).mean(axis=(2, 3))",
                           "_windows(gray).sum(axis=(2, 3), dtype=np.uint8) / 9", name)   # uint8로 더해 순환
        self.assert_caught("_windows(gray).astype(np.float64).mean(axis=(2, 3))",
                           "np.round(_windows(gray).mean(axis=(2, 3))).astype(np.uint8)", name)
        self.assert_caught("    return _windows(gray).astype(np.float64).mean(axis=(2, 3))",
                           "    padded = np.pad(gray.astype(np.float64), 1, mode=\"edge\")\n"
                           "    return sliding_window_view(padded, (3, 3)).mean(axis=(2, 3))", name)   # 가장자리를 채워 크기 유지

    def test_median_mistakes(self):
        name = "median_filter_3x3"
        self.assert_caught("np.median(_windows(gray), axis=(2, 3)).astype(np.uint8)",
                           "np.median(_windows(gray), axis=(2, 3))", name)
        self.assert_caught("np.median(_windows(gray), axis=(2, 3)).astype(np.uint8)",
                           "_windows(gray).mean(axis=(2, 3)).astype(np.uint8)", name)

    def test_gradient_mistakes(self):
        name = "horizontal_gradient"
        self.assert_caught("wide = gray.astype(np.int16)", "wide = gray", name)   # uint8로 빼면 순환
        self.assert_caught("wide[:, 2:] - wide[:, :-2]", "wide[:, :-2] - wide[:, 2:]", name)
        self.assert_caught("wide[:, 2:] - wide[:, :-2]", "wide[2:, :] - wide[:-2, :]", name)
        self.assert_caught("    _windows(gray)\n    wide", "    wide", name)

    def test_erode_mistakes(self):
        name = "erode_3x3"
        self.assert_caught("(_windows(mask) == 255).all(axis=(2, 3))", "(_windows(mask) == 255).any(axis=(2, 3))", name)
        self.assert_caught("if not np.isin(mask, (0, 255)).all():", "if False:", name)
        self.assert_caught("np.where((_windows(mask) == 255).all(axis=(2, 3)), 255, 0).astype(np.uint8)",
                           "(_windows(mask) == 255).all(axis=(2, 3))", name)

    def test_changed_argument(self):
        statuses = self.assert_caught("def median_filter_3x3(gray):\n",
                                      "def median_filter_3x3(gray):\n    gray[0, 0] = 0\n", "median_filter_3x3")
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, statuses)

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(CORRECT_FILTERS, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_filters.main(["--file", str(path)]), 0)
                self.assertEqual(check_filters.main([]), 1)


if __name__ == "__main__":
    unittest.main()
