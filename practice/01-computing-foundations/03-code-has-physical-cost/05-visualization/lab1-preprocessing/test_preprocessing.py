"""preprocess_lab, check_preprocessing 테스트.

점검기 테스트용 구현(맞는 것과 일부러 틀린 것)은 임시 폴더에만 만든다. 저장소에는 정답 파일을 두지 않는다.
"""

import contextlib
import inspect
import io
import tempfile
import unittest
from pathlib import Path

import check_preprocessing   # 불러오면서 공통 점검기 폴더를 sys.path에 넣는다
import exercise_checker as checker
import preprocess_lab

HERE = Path(__file__).resolve().parent

CORRECT_PREPROCESSING = '''
import pandas as pd

def fill_short_gaps(values, max_gap):
    if max_gap < 1:
        raise ValueError("max_gap은 1 이상이어야 한다")
    missing = values.isna()
    gap_length = missing.groupby((~missing).cumsum()).transform("sum")
    filled = values.interpolate(limit_area="inside")
    return filled.where(~missing | (gap_length <= max_gap))

def preprocessing_record(raw, review_above, max_gap):
    temp_c = pd.to_numeric(raw["temp_raw"], errors="coerce")
    temp_plot = fill_short_gaps(temp_c, max_gap)
    return raw.assign(temp_C=temp_c, temp_plot=temp_plot,
                      is_interpolated=temp_c.isna() & temp_plot.notna(),
                      needs_review=temp_c > review_above)

def summary_numbers(values):
    def rounded(number):
        return round(float(number), 2)
    return {"rows": len(values), "count": int(values.count()), "mean": rounded(values.mean()),
            "median": rounded(values.median()), "min": rounded(values.min()), "max": rounded(values.max())}

def timing_problems(timestamps, interval_minutes):
    if interval_minutes <= 0:
        raise ValueError("interval_minutes는 0보다 커야 한다")
    minutes = timestamps.diff().dt.total_seconds() / 60
    return {"duplicate": timestamps.index[timestamps.duplicated()].tolist(),
            "backwards": timestamps.index[minutes < 0].tolist(),
            "gap": timestamps.index[minutes > interval_minutes].tolist()}
'''


def changed(source: str, original: str, replacement: str) -> str:
    assert source.count(original) == 1, original
    return source.replace(original, replacement)


class PreprocessLabTest(unittest.TestCase):
    def outcome(self, function):
        return preprocess_lab.run_snippet(preprocess_lab.Snippet(function))

    def test_every_snippet_runs_or_raises_an_expected_error(self):
        for _, snippets in preprocess_lab.SECTIONS.values():
            for snippet in snippets:
                outcome = preprocess_lab.run_snippet(snippet)
                self.assertTrue(outcome.value_text or outcome.is_error, snippet.run.__name__)

    def test_lecture_results(self):
        self.assertEqual(self.outcome(preprocess_lab.coerce_to_numbers).value_text, "[23.4, 23.6, nan, 23.8]")   # 본문 07절
        self.assertEqual(self.outcome(preprocess_lab.fill_zero_list).value_text, "[23.4, 23.6, 0.0, 23.8]")      # 본문 08절
        self.assertEqual(self.outcome(preprocess_lab.lecture_interpolate).value_text, "[23.4, 23.6, 23.7, 23.8]")  # 본문 09절
        self.assertEqual(self.outcome(preprocess_lab.lecture_mean_and_median).value_text,
                         "(np.float64(25.28), np.float64(24.0))")                                                 # 본문 14, 20절
        self.assertEqual(self.outcome(preprocess_lab.lecture_rolling).value_text, "[23.0, 23.5, 23.0, 23.67, 23.67]")  # 본문 17절
        self.assertEqual(self.outcome(preprocess_lab.lecture_bins).value_text, "[2, 2, 2, 2]")                     # 본문 13절

    def test_surprises_the_lab_is_built_on(self):
        self.assertEqual(self.outcome(preprocess_lab.text_error_is_not_missing).value_text, "0")
        self.assertEqual(self.outcome(preprocess_lab.numbers_without_coerce).type_name, "ValueError")
        self.assertEqual(self.outcome(preprocess_lab.minimum_after_fill_zero).value_text,
                         "(np.float64(23.4), np.float64(0.0))")
        self.assertEqual(self.outcome(preprocess_lab.limit_on_a_longer_gap).value_text, "[23.0, 23.33, nan, 24.0]")
        self.assertEqual(self.outcome(preprocess_lab.interpolate_at_the_end).value_text, "[nan, 23.0, 23.5, 24.0, 24.0]")
        self.assertEqual(self.outcome(preprocess_lab.interpolate_by_position).value_text, "[23.0, 24.0, 25.0, 25.0]")
        self.assertEqual(self.outcome(preprocess_lab.interpolate_by_time).value_text, "[23.0, 23.22, 25.0, 25.0]")
        self.assertEqual(self.outcome(preprocess_lab.minutes_between_records).value_text, "[nan, 1.0, 0.0, 3.0, -1.0]")
        self.assertEqual(self.outcome(preprocess_lab.numpy_max_with_missing).value_text,
                         "(np.float64(38.7), np.float64(nan))")
        self.assertEqual(self.outcome(preprocess_lab.spike_after_rolling).value_text, "(np.float64(38.7), np.float64(28.9))")
        self.assertEqual(self.outcome(preprocess_lab.where_the_peak_moves).value_text, "(3, [3, 4, 5])")
        self.assertEqual(self.outcome(preprocess_lab.centered_rolling_peak).value_text, "[2, 3, 4]")
        self.assertEqual(self.outcome(preprocess_lab.whole_degree_bins).value_text, "[1, 4, 3]")
        self.assertEqual(self.outcome(preprocess_lab.histogram_with_missing).type_name, "ValueError")

    def test_shown_code_is_the_code_that_runs(self):
        snippet = preprocess_lab.Snippet(preprocess_lab.limit_on_a_longer_gap)
        source = inspect.getsource(preprocess_lab.limit_on_a_longer_gap)
        self.assertEqual(snippet.body_lines[-1], '? s.interpolate(limit=1, limit_area="inside").round(2).tolist()')
        for line in snippet.body_lines[:-1]:
            self.assertIn(line, source)

    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(preprocess_lab.main(["predict", "--section", "3"]), 0)
        self.assertNotIn("23.33", output.getvalue())   # predict는 결과를 보여 주지 않는다
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(preprocess_lab.main(["reveal"]), 0)
        self.assertIn("23.33", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(preprocess_lab.main(["reveal", "--section", "8"]), 2)


class PreprocessCheckerTest(unittest.TestCase):
    def report(self, source: str) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "preprocess_exercises.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_preprocessing.specifications())

    def statuses(self, report: dict, name: str) -> set:
        return {result.status for result in report[name]}

    def test_correct_implementation_passes(self):
        report = self.report(CORRECT_PREPROCESSING)
        self.assertTrue(checker.all_passed(report), checker.format_report(report))

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(HERE / "preprocess_exercises.py"),
                                      check_preprocessing.specifications())
        for name in report:
            self.assertEqual(self.statuses(report, name), {checker.CaseStatus.NOT_WRITTEN}, name)

    def assert_caught(self, original: str, replacement: str, name: str) -> set:
        report = self.report(changed(CORRECT_PREPROCESSING, original, replacement))
        statuses = self.statuses(report, name)
        self.assertNotEqual(statuses, {checker.CaseStatus.PASS}, replacement)
        return statuses

    def test_gap_filling_mistakes(self):
        self.assert_caught("    return filled.where(~missing | (gap_length <= max_gap))",
                           '    return values.interpolate(limit=max_gap, limit_area="inside")', "fill_short_gaps")
        self.assert_caught('values.interpolate(limit_area="inside")', "values.interpolate()", "fill_short_gaps")
        self.assert_caught("(gap_length <= max_gap)", "(gap_length < max_gap)", "fill_short_gaps")
        self.assert_caught("    return filled.where(~missing | (gap_length <= max_gap))",
                           "    return filled.where(~missing | (gap_length <= max_gap)).reset_index(drop=True)",
                           "fill_short_gaps")
        self.assert_caught('    if max_gap < 1:\n        raise ValueError("max_gap은 1 이상이어야 한다")\n', "",
                           "fill_short_gaps")
        changed_argument = self.assert_caught('    filled = values.interpolate(limit_area="inside")',
                                              '    filled = values\n    filled.interpolate(limit_area="inside", inplace=True)',
                                              "fill_short_gaps")
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, changed_argument)

    def test_record_mistakes(self):
        self.assert_caught('pd.to_numeric(raw["temp_raw"], errors="coerce")',
                           'pd.to_numeric(raw["temp_raw"], errors="coerce").fillna(0)', "preprocessing_record")
        self.assert_caught("needs_review=temp_c > review_above", "needs_review=temp_c >= review_above", "preprocessing_record")
        self.assert_caught("needs_review=temp_c > review_above", "needs_review=temp_plot > review_above",
                           "preprocessing_record")
        self.assert_caught("is_interpolated=temp_c.isna() & temp_plot.notna()", "is_interpolated=temp_c.isna()",
                           "preprocessing_record")
        self.assert_caught("temp_plot = fill_short_gaps(temp_c, max_gap)", "temp_plot = temp_c.interpolate()",
                           "preprocessing_record")
        changed_argument = self.assert_caught(
            "    return raw.assign(temp_C=temp_c, temp_plot=temp_plot,",
            '    raw["temp_C"] = temp_c\n    return raw.assign(temp_C=temp_c, temp_plot=temp_plot,', "preprocessing_record")
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, changed_argument)

    def test_summary_mistakes(self):
        statuses = self.assert_caught("return round(float(number), 2)", "return round(number, 2)", "summary_numbers")
        self.assertEqual(statuses, {checker.CaseStatus.FAIL})   # np.float64는 float가 아니다
        self.assert_caught('"count": int(values.count())', '"count": len(values)', "summary_numbers")
        self.assert_caught('"mean": rounded(values.mean())', '"mean": rounded(values.fillna(0).mean())', "summary_numbers")

    def test_timing_mistakes(self):
        self.assert_caught('"gap": timestamps.index[minutes > interval_minutes].tolist()',
                           '"gap": [int(position) for position in (minutes > interval_minutes).to_numpy().nonzero()[0]]',
                           "timing_problems")
        self.assert_caught("minutes > interval_minutes]", "minutes >= interval_minutes]", "timing_problems")
        self.assert_caught("timestamps.duplicated()", 'timestamps.duplicated(keep=False)', "timing_problems")
        self.assert_caught("minutes < 0]", "minutes <= 0]", "timing_problems")

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(CORRECT_PREPROCESSING, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_preprocessing.main(["--file", str(path)]), 0)
                self.assertEqual(check_preprocessing.main([]), 1)


if __name__ == "__main__":
    unittest.main()
