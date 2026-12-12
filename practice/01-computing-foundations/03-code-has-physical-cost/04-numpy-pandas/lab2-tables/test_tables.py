"""table_lab, check_tables 테스트.

점검기 테스트용 구현(맞는 것과 일부러 틀린 것)은 임시 폴더에만 만든다. 저장소에는 정답 파일을 두지 않는다.
"""

import contextlib
import inspect
import io
import tempfile
import unittest
from pathlib import Path

import pandas as pd

import check_tables   # 불러오면서 공통 점검기 폴더를 sys.path에 넣는다
import exercise_checker as checker
import table_lab

HERE = Path(__file__).resolve().parent

CORRECT_TABLES = '''
import pandas as pd

def parse_temperatures(raw):
    return pd.to_numeric(raw, errors="coerce")

def unparsed_records(log):
    parsed = parse_temperatures(log["raw_temp"])
    return log.loc[log["raw_temp"].notna() & parsed.isna(), ["time", "sensor", "raw_temp"]]

def sensor_summary(log):
    grouped = log.assign(temp_c=parse_temperatures(log["raw_temp"])).groupby("sensor")["temp_c"]
    table = grouped.agg(["size", "count", "mean", "median"]).rename(columns={"size": "rows"})
    return table.round({"mean": 2, "median": 2})

def rows_to_check(log, limit):
    checked = log.assign(temp_c=parse_temperatures(log["raw_temp"]))
    return checked.loc[checked["temp_c"] >= limit, ["time", "sensor", "temp_c"]]
'''


def changed(source: str, original: str, replacement: str) -> str:
    assert source.count(original) == 1, original
    return source.replace(original, replacement)


class TableLabTest(unittest.TestCase):
    def outcome(self, function):
        return table_lab.run_snippet(table_lab.Snippet(function))

    def test_every_snippet_runs_or_raises_an_expected_error(self):
        for _, snippets in table_lab.SECTIONS.values():
            for snippet in snippets:
                outcome = table_lab.run_snippet(snippet)
                self.assertTrue(outcome.value_text or outcome.is_error, snippet.run.__name__)

    def test_lecture_results(self):
        self.assertEqual(self.outcome(table_lab.csv_values).value_text, "['24.1', nan, '오류', '27.0']")   # 본문 13절
        self.assertEqual(self.outcome(table_lab.iloc_by_position).value_text, "np.int64(24)")             # 본문 14절
        self.assertEqual(self.outcome(table_lab.loc_with_condition).value_text,
                         "{'sensor': ['A', 'B'], 'temp_c': [35, 43]}")
        self.assertEqual(self.outcome(table_lab.mean_skips_missing).value_text, "np.float64(24.7)")       # 본문 15절
        self.assertEqual(self.outcome(table_lab.mean_after_fill_zero).value_text, "np.float64(16.47)")
        self.assertEqual(self.outcome(table_lab.mean_per_sensor).value_text, "{'A': 25.0, 'B': 32.0}")    # 본문 17절
        self.assertEqual(self.outcome(table_lab.rolling_mean).value_text,
                         "[nan, nan, 23.0, 29.67, 30.0, 29.67, 23.0]")                                    # 본문 18절
        self.assertEqual(self.outcome(table_lab.mean_and_median).value_text,
                         "(np.float64(38.675), np.float64(27.25))")                                     # 본문 19절

    def test_surprises_the_lab_is_built_on(self):
        self.assertEqual(self.outcome(table_lab.csv_column_is_text).value_text, "False")
        self.assertEqual(self.outcome(table_lab.csv_mean_of_text).type_name, "TypeError")
        self.assertEqual(self.outcome(table_lab.csv_missing_count).value_text, "1")   # "오류"는 결측으로 세지 않는다
        self.assertEqual(self.outcome(table_lab.loc_after_filter).value_text, "np.int64(35)")    # 레이블 1
        self.assertEqual(self.outcome(table_lab.iloc_after_filter).value_text, "np.int64(43)")   # 위치 1
        self.assertEqual(self.outcome(table_lab.loc_missing_label).type_name, "KeyError")
        self.assertEqual(self.outcome(table_lab.raise_on_text).type_name, "ValueError")
        self.assertEqual(self.outcome(table_lab.coerce_to_numbers).value_text, "[24.1, nan, 25.3]")   # 0이 아니라 nan
        self.assertEqual(self.outcome(table_lab.missing_is_not_high).value_text, "[False, False, True]")
        self.assertEqual(self.outcome(table_lab.size_versus_count).value_text, "({'A': 2, 'B': 1}, {'A': 1, 'B': 1})")
        self.assertEqual(self.outcome(table_lab.unequal_groups).value_text, "(np.float64(25.0), np.float64(30.0))")

    def test_shown_code_is_the_code_that_runs(self):
        snippet = table_lab.Snippet(table_lab.loc_after_filter)
        source = inspect.getsource(table_lab.loc_after_filter)
        self.assertEqual(snippet.body_lines[-1], '? hot.loc[1, "temp_c"]')
        for line in snippet.body_lines[:-1]:
            self.assertIn(line, source)

    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(table_lab.main(["predict", "--section", "4"]), 0)
        self.assertNotIn("16.47", output.getvalue())   # predict는 결과를 보여 주지 않는다
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(table_lab.main(["reveal"]), 0)
        self.assertIn("16.47", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(table_lab.main(["reveal", "--section", "0"]), 2)


class TableComparisonTest(unittest.TestCase):   # 공통 점검기가 표를 비교하는 방법
    def test_index_columns_dtype_and_values(self):
        table = pd.DataFrame({"temp_c": [24.0, 73.2]}, index=[2, 5])
        self.assertTrue(checker.same_value(table.copy(), table))
        self.assertFalse(checker.same_value(table.reset_index(drop=True), table))                  # 인덱스
        self.assertFalse(checker.same_value(table.rename(columns={"temp_c": "temp"}), table))      # 열 이름
        self.assertFalse(checker.same_value(table.astype("float32"), table))                       # 자료형
        self.assertFalse(checker.same_value(table["temp_c"], table))                                # Series가 아니다
        self.assertTrue(checker.same_value(pd.Series([1.0, float("nan")]), pd.Series([1.0, float("nan")])))
        self.assertFalse(checker.same_value(pd.Series([1.0, 0.0]), pd.Series([1.0, float("nan")])))


class TableCheckerTest(unittest.TestCase):
    def report(self, source: str) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "table_exercises.py"
            path.write_text(source, encoding="utf-8")
            return checker.check_module(checker.load_exercise_module(path), check_tables.specifications())

    def statuses(self, report: dict, name: str) -> set:
        return {result.status for result in report[name]}

    def test_correct_implementation_passes(self):
        report = self.report(CORRECT_TABLES)
        self.assertTrue(checker.all_passed(report), checker.format_report(report))

    def test_starter_is_not_written(self):
        report = checker.check_module(checker.load_exercise_module(HERE / "table_exercises.py"), check_tables.specifications())
        for name in report:
            self.assertEqual(self.statuses(report, name), {checker.CaseStatus.NOT_WRITTEN}, name)

    def assert_caught(self, original: str, replacement: str, name: str) -> set:
        report = self.report(changed(CORRECT_TABLES, original, replacement))
        statuses = self.statuses(report, name)
        self.assertNotEqual(statuses, {checker.CaseStatus.PASS}, replacement)
        return statuses

    def test_missing_values_are_kept_missing(self):
        self.assert_caught('pd.to_numeric(raw, errors="coerce")', 'pd.to_numeric(raw, errors="coerce").fillna(0)',
                           "parse_temperatures")
        self.assertIn(checker.CaseStatus.ERROR,
                      self.assert_caught('pd.to_numeric(raw, errors="coerce")', "pd.to_numeric(raw)", "parse_temperatures"))

    def test_unparsed_records_keep_the_original_rows(self):
        self.assert_caught('log["raw_temp"].notna() & parsed.isna()', "parsed.isna()", "unparsed_records")   # 빈 칸 포함
        self.assert_caught('["time", "sensor", "raw_temp"]]\n', '["time", "sensor", "raw_temp"]].reset_index(drop=True)\n',
                           "unparsed_records")

    def test_summary_mistakes(self):
        self.assert_caught('.rename(columns={"size": "rows"})', "", "sensor_summary")
        self.assert_caught('["size", "count", "mean", "median"]', '["size", "size", "mean", "median"]', "sensor_summary")
        self.assert_caught('    return table.round({"mean": 2, "median": 2})', "    return table", "sensor_summary")
        self.assert_caught('temp_c=parse_temperatures(log["raw_temp"])).groupby',
                           'temp_c=parse_temperatures(log["raw_temp"]).fillna(0)).groupby', "sensor_summary")
        self.assert_caught('["size", "count", "mean", "median"]', '["size", "count", "median", "mean"]', "sensor_summary")

    def test_rows_to_check_mistakes(self):
        self.assert_caught('checked["temp_c"] >= limit', 'checked["temp_c"] > limit', "rows_to_check")
        self.assert_caught('["time", "sensor", "temp_c"]]', '["time", "sensor", "raw_temp"]]', "rows_to_check")
        changed_argument = self.assert_caught(
            '    checked = log.assign(temp_c=parse_temperatures(log["raw_temp"]))',
            '    log["temp_c"] = parse_temperatures(log["raw_temp"])\n    checked = log', "rows_to_check")
        self.assertIn(checker.CaseStatus.ARGUMENT_CHANGED, changed_argument)   # 받은 표에 열을 더했다

    def test_command(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(CORRECT_TABLES, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_tables.main(["--file", str(path)]), 0)
                self.assertEqual(check_tables.main([]), 1)


if __name__ == "__main__":
    unittest.main()
