"""array_lab, check_arrays 테스트.

점검기 테스트용 구현(맞는 것과 일부러 틀린 것)은 임시 폴더에만 만든다. 저장소에는 정답 파일을 두지 않는다.
"""

import contextlib
import inspect
import io
import tempfile
import unittest
from pathlib import Path

import numpy as np

import array_lab
import check_arrays   # 불러오면서 공통 점검기 폴더를 sys.path에 넣는다
import exercise_checker as checker

HERE = Path(__file__).resolve().parent

CORRECT_ARRAYS = '''
import numpy as np

def frame_bytes(height, width, channels, dtype_name):
    return height * width * channels * np.dtype(dtype_name).itemsize

def sensor_means(readings):
    return readings.mean(axis=1)

def readings_at_or_above(readings, limit):
    return readings[readings >= limit]

def count_at_or_above(readings, limit):
    return (readings >= limit).sum(axis=1)

def apply_offsets(readings, offsets):
    return readings + offsets[:, np.newaxis]

def normalize_pixels(image):
    return image.astype(np.float32) / 255
'''


def changed(source: str, original: str, replacement: str) -> str:
    assert source.count(original) == 1, original
    return source.replace(original, replacement)


class ArrayLabTest(unittest.TestCase):
    def test_every_snippet_runs_or_raises_an_expected_error(self):
        for number, (_, snippets) in array_lab.SECTIONS.items():
            for snippet in snippets:
                outcome = array_lab.run_snippet(snippet)
                self.assertTrue(outcome.value_text or outcome.is_error, snippet.run.__name__)

    def test_lecture_results(self):
        def value(function):
            return array_lab.run_snippet(array_lab.Snippet(function)).value_text

        self.assertEqual(value(array_lab.shape_of_table), "(2, 3)")
        self.assertEqual(value(array_lab.slice_items), "array([20, 30, 40])")
        self.assertEqual(value(array_lab.list_times_two), "[20, 21, 22, 20, 21, 22]")
        self.assertEqual(value(array_lab.array_times_two), "array([40, 42, 44])")
        self.assertEqual(value(array_lab.mean_along_axis_zero), "array([26., 28., 30.])")
        self.assertEqual(value(array_lab.mean_along_axis_one), "array([24., 32.])")
        self.assertEqual(value(array_lab.apply_mask), "array([31, 38])")
        self.assertEqual(value(array_lab.add_row_to_matrix), "array([[11, 22, 33], [41, 52, 63]])")
        self.assertEqual(value(array_lab.bytes_of_int32), "12")
        self.assertEqual(value(array_lab.bytes_of_frame), "(921600, 3686400)")   # 본문 22절

    def test_surprises_the_lab_is_built_on(self):
        def outcome(function):
            return array_lab.run_snippet(array_lab.Snippet(function))

        self.assertIn("99", outcome(array_lab.slice_shares_memory).value_text)        # 슬라이스는 원본을 공유한다
        self.assertNotIn("99", outcome(array_lab.copy_does_not_share).value_text)
        self.assertIn("<U", outcome(array_lab.text_mixed_in).type_text)              # 글자가 섞이면 모두 글자
        self.assertEqual(outcome(array_lab.mean_with_missing).value_text, "np.float64(nan)")
        self.assertEqual(outcome(array_lab.nanmean_skips_missing).value_text, "24.7")
        self.assertIn("144", outcome(array_lab.uint8_wraps_around).value_text)       # 200 + 200 = 400 → 144
        self.assertIn("[2, 2, 3]", outcome(array_lab.integer_array_drops_decimals).value_text)
        self.assertIn("[71, 82, 93]", outcome(array_lab.square_matrix_trap).value_text)   # 행 방향이 아니다
        for function, error_name in ((array_lab.ragged_rows, "ValueError"), (array_lab.index_out_of_range, "IndexError"),
                                     (array_lab.text_array_plus_number, "TypeError"),
                                     (array_lab.two_conditions_with_and, "ValueError"),
                                     (array_lab.add_wrong_length, "ValueError"),
                                     (array_lab.uint8_out_of_range, "OverflowError")):
            result = outcome(function)
            self.assertTrue(result.is_error, function.__name__)
            self.assertEqual(result.type_text, error_name, function.__name__)

    def test_shown_code_is_the_code_that_runs(self):
        snippet = array_lab.Snippet(array_lab.slice_shares_memory)
        source = inspect.getsource(array_lab.slice_shares_memory)
        self.assertEqual(snippet.body_lines[-1], "? a")
        for line in snippet.body_lines[:-1]:
            self.assertIn(line, source)

    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(array_lab.main(["predict", "--section", "2"]), 0)
        self.assertNotIn("99, 30", output.getvalue())   # predict는 결과를 보여 주지 않는다
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(array_lab.main(["reveal"]), 0)
        self.assertIn("shape (2, 3)", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(array_lab.main(["reveal", "--section", "9"]), 2)


class ArrayComparisonTest(unittest.TestCase):   # 공통 점검기가 배열을 비교하는 방법
    def test_shape_dtype_and_values(self):
        self.assertTrue(checker.same_value(np.array([24.0, 32.0]), np.array([24.0, 32.0])))
        self.assertFalse(checker.same_value(np.array([24, 32]), np.array([24.0, 32.0])))        # dtype
        self.assertFalse(checker.same_value(np.array([[24.0, 32.0]]), np.array([24.0, 32.0])))  # shape
        self.assertFalse(checker.same_value([24.0, 32.0], np.array([24.0, 32.0])))              # list가 아니다
        self.assertTrue(checker.same_value(np.array([np.nan, 1.0]), np.array([np.nan, 1.0])))
        self.assertTrue(checker.same_value(np.array([0.1 + 0.2]), np.array([0.3])))             # 마지막 자리 차이
        self.assertFalse(checker.same_value(np.array([0.3001]), np.array([0.3])))
        self.assertTrue(checker.same_value(np.array([], dtype=np.int64), np.array([], dtype=np.int64)))


class ArrayCheckerTest(unittest.TestCase):
    def report(self, source: str) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "array_exercises.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_arrays.SPECIFICATIONS)

    def statuses(self, report: dict, name: str) -> set:
        return {result.status for result in report[name]}

    def test_correct_implementation_passes(self):
        report = self.report(CORRECT_ARRAYS)
        self.assertTrue(checker.all_passed(report), checker.format_report(report))

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(HERE / "array_exercises.py"), check_arrays.SPECIFICATIONS)
        for name in report:
            self.assertEqual(self.statuses(report, name), {checker.CaseStatus.NOT_WRITTEN}, name)

    def assert_caught(self, original: str, replacement: str, name: str) -> dict:
        report = self.report(changed(CORRECT_ARRAYS, original, replacement))
        self.assertFalse(all(result.status is checker.CaseStatus.PASS for result in report[name]), replacement)
        return report

    def test_numpy_integer_is_explained(self):
        report = self.assert_caught("return height * width * channels * np.dtype(dtype_name).itemsize",
                                    "return np.prod((height, width, channels)) * np.dtype(dtype_name).itemsize",
                                    "frame_bytes")
        self.assertIn("NumPy 자료형이다", checker.format_report(report))

    def test_common_mistakes_are_caught(self):
        self.assert_caught("readings.mean(axis=1)", "readings.mean(axis=0)", "sensor_means")
        self.assert_caught("readings.mean(axis=1)", "readings.mean()", "sensor_means")
        self.assert_caught("readings[readings >= limit]", "readings[readings > limit]", "readings_at_or_above")
        self.assert_caught("readings[readings >= limit]",   # 없을 때 dtype이 바뀐 빈 배열(float64)을 돌려줌
                           "readings[readings >= limit] if (readings >= limit).any() else np.array([])",
                           "readings_at_or_above")
        self.assert_caught("(readings >= limit).sum(axis=1)", "(readings >= limit).sum()", "count_at_or_above")
        self.assert_caught("(readings >= limit).sum(axis=1)", "(readings >= limit).sum(axis=0)", "count_at_or_above")
        self.assert_caught("image.astype(np.float32) / 255", "image / 255", "normalize_pixels")        # float64
        self.assert_caught("image.astype(np.float32) / 255", "(image / 255).astype(np.float32).ravel()", "normalize_pixels")

    def test_offset_direction_and_mutation(self):
        report = self.assert_caught("readings + offsets[:, np.newaxis]", "readings + offsets", "apply_offsets")
        statuses = [result.status for result in report["apply_offsets"]]
        self.assertEqual(statuses[0], checker.CaseStatus.ERROR)   # (2, 3) + (2,): 브로드캐스팅 오류
        self.assertEqual(statuses[1], checker.CaseStatus.FAIL)    # 정사각형: 오류 없이 틀린 값
        in_place = self.assert_caught("    return readings + offsets[:, np.newaxis]",
                                      "    readings += offsets[:, np.newaxis]\n    return readings", "apply_offsets")
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, self.statuses(in_place, "apply_offsets"))

    def test_loops_also_pass_when_types_match(self):   # 반복문으로 써도 결과의 모양과 자료형이 같으면 통과
        loop = changed(CORRECT_ARRAYS, "    return readings.mean(axis=1)",
                       "    return np.array([sum(row) / len(row) for row in readings.tolist()])")
        self.assertEqual(self.statuses(self.report(loop), "sensor_means"), {checker.CaseStatus.PASS})

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(CORRECT_ARRAYS, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_arrays.main(["--file", str(path)]), 0)
                self.assertEqual(check_arrays.main([]), 1)


if __name__ == "__main__":
    unittest.main()
