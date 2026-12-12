"""interpret_log 테스트: 가상 기록에 심어 둔 사건(결측, 변환 실패, 튄 값, 기록 끊김, 단위, 서서히 오름)이 각 명령에 그대로 드러나는지 확인한다."""

import contextlib
import io
import math
import tempfile
import unittest
from pathlib import Path

import interpret_log as interpret

LOG = None
UNITS = None


def setUpModule():   # 기록 파일은 테스트를 시작할 때 읽는다 (import만으로는 읽지 않는다)
    global LOG, UNITS
    LOG = interpret.load_log()
    UNITS = interpret.load_units()


class GeneratedLogTest(unittest.TestCase):
    def test_committed_file_matches_generator(self):
        self.assertEqual(interpret.DEFAULT_LOG.read_text(encoding="utf-8"), interpret.generated_csv_text())

    def test_original_columns_are_kept(self):
        self.assertEqual(list(LOG.columns[:3]), list(interpret.LOG_COLUMNS))
        self.assertEqual(LOG.loc[36, "raw_temp"], "오류")


class QualityTest(unittest.TestCase):
    def test_counts_per_sensor(self):
        table = interpret.quality_table(LOG)
        self.assertEqual(table.loc["A", ["rows", "numeric", "blank", "unparsed"]].tolist(), [60, 55, 2, 3])
        self.assertEqual(table.loc["B", "rows"], 60 - len(interpret.B_GAP))
        self.assertEqual(table.loc["B", "largest_gap_minutes"], len(interpret.B_GAP) + 1)   # 09:39 → 09:50
        self.assertEqual(table.loc["C", "largest_gap_minutes"], 1)

    def test_unparsed_examples_are_original_rows(self):
        examples = interpret.unparsed_examples(LOG)
        self.assertEqual(examples["raw_temp"].tolist(), ["오류"] * 3)
        self.assertEqual(examples["time"].str[-5:].tolist(), ["09:12", "09:13", "09:37"])


class SummaryTest(unittest.TestCase):
    def test_units_change_the_conclusion(self):
        raw = interpret.summary_table(LOG)
        converted = interpret.summary_table(interpret.to_celsius(LOG, UNITS))
        self.assertEqual(raw.loc["C", "at_or_above_limit"], 60)        # 화씨를 섭씨로 읽으면 전부 확인 대상
        self.assertEqual(converted.loc["C", "at_or_above_limit"], 0)
        self.assertEqual(converted.loc["B", "at_or_above_limit"], 1)   # 73.2 한 번
        self.assertLess(abs(converted.loc["C", "mean"] - converted.loc["A", "mean"]), 0.5)   # 같은 1라인
        self.assertGreater(interpret.overall_summary(LOG).mean, 40)     # 섞은 평균은 어느 센서도 아니다

    def test_mean_and_median_differ_for_different_reasons(self):
        table = interpret.summary_table(interpret.to_celsius(LOG, UNITS))
        self.assertGreater(table.loc["B", "mean"] - table.loc["B", "median"], 0.5)   # 튄 값 하나
        self.assertGreater(table.loc["A", "mean"] - table.loc["A", "median"], 0.5)   # 마지막 15분의 오름

    def test_unknown_sensor_unit_is_rejected(self):
        with self.assertRaises(ValueError):
            interpret.to_celsius(LOG, {"A": "celsius", "B": "celsius"})


class MissingAndOutlierTest(unittest.TestCase):
    def test_fill_zero_pulls_the_mean_down(self):
        table = interpret.missing_policies(LOG)
        self.assertLess(table.loc["A", "fill_zero"], table.loc["A", "skip_missing"] - 1)
        self.assertEqual(table.loc["B", "fill_zero"], table.loc["B", "skip_missing"])   # B는 빈 칸이 없다

    def test_fill_previous_stays_within_one_sensor(self):
        # 기록은 A, B, C가 번갈아 나온다. 센서를 나누지 않고 앞 값으로 채우면 A의 빈 칸에 C의 화씨 값이 들어간다
        table = interpret.missing_policies(LOG)
        self.assertLess(abs(table.loc["A", "fill_previous"] - table.loc["A", "skip_missing"]), 0.5)

    def test_spike_and_its_neighbors(self):
        rows = interpret.outlier_rows(LOG, "B", 10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows.iloc[0]["temp_value"], float(interpret.B_SPIKE_VALUE))
        self.assertLess(abs(rows.iloc[0]["previous"] - 27.2), 0.5)
        self.assertLess(abs(rows.iloc[0]["next"] - 27.2), 0.5)
        mean, median, kept_mean, kept_median = interpret.without_rows(LOG, "B", rows.index)
        self.assertGreater(mean - kept_mean, 0.5)
        self.assertEqual(median, kept_median)
        self.assertEqual(len(interpret.outlier_rows(LOG, "A", 10)), 0)   # 서서히 오른 값은 '튄 값'으로 잡히지 않는다


class RollingTest(unittest.TestCase):
    def test_gap_makes_observation_and_minute_windows_differ(self):
        table = interpret.rolling_table(LOG, "B", 3)
        after_gap = table[table["time"].str.endswith("09:50")].iloc[0]
        self.assertEqual(after_gap["minutes_since_previous"], 11)
        self.assertEqual(after_gap["by_minutes"], after_gap["temp_value"])    # 최근 3분에는 자기 하나뿐
        self.assertNotEqual(after_gap["by_observations"], after_gap["by_minutes"])

    def test_blank_spreads_through_observation_window(self):
        table = interpret.rolling_table(LOG, "A", 3)
        clock = table["time"].str[-5:]
        for minute in ("09:51", "09:52", "09:53"):
            self.assertTrue(math.isnan(table.loc[clock == minute, "by_observations"].iloc[0]), minute)
        self.assertFalse(math.isnan(table.loc[clock == "09:52", "by_minutes"].iloc[0]))

    def test_rise_at_the_end(self):
        table = interpret.rolling_table(LOG, "A", 5)
        self.assertGreater(table["by_minutes"].iloc[-1] - table["by_minutes"].iloc[40], 5)


class CommandTest(unittest.TestCase):
    def run_command(self, *arguments):
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as errors:
            code = interpret.main(list(arguments))
        return code, output.getvalue(), errors.getvalue()

    def test_commands(self):
        self.assertIn("'오류'", self.run_command("quality")[1])
        self.assertIn("섭씨로 맞춘 뒤", self.run_command("summary", "--celsius")[1])
        self.assertIn("0으로 채움", self.run_command("missing")[1])
        self.assertIn("73.2", self.run_command("outlier", "--sensor", "B")[1])
        self.assertIn("기록 끊김", self.run_command("rolling", "--sensor", "B", "--start", "09:45", "--end", "09:55")[1])

    def test_generate_writes_the_same_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "log.csv"
            self.assertEqual(self.run_command("generate", "--output", str(target))[0], 0)
            self.assertEqual(target.read_text(encoding="utf-8"), interpret.DEFAULT_LOG.read_text(encoding="utf-8"))

    def test_bad_inputs(self):
        self.assertEqual(self.run_command("outlier", "--sensor", "Z")[0], 2)
        self.assertEqual(self.run_command("outlier", "--sensor", "B", "--distance", "0")[0], 2)
        self.assertEqual(self.run_command("rolling", "--sensor", "A", "--window", "1")[0], 2)
        self.assertEqual(self.run_command("rolling", "--sensor", "A", "--window", "31")[0], 2)
        with tempfile.TemporaryDirectory() as folder:
            missing_column = Path(folder) / "log.csv"
            missing_column.write_text("time,sensor\n2026-03-02 09:00,A\n", encoding="utf-8")
            code, _, errors = self.run_command("--log", str(missing_column), "quality")
            self.assertEqual(code, 2)
            self.assertIn("raw_temp", errors)
            bad_time = Path(folder) / "time.csv"
            bad_time.write_text("time,sensor,raw_temp\n09:00,A,24.1\n", encoding="utf-8")
            self.assertEqual(self.run_command("--log", str(bad_time), "quality")[0], 2)
            bad_unit = Path(folder) / "sensors.csv"
            bad_unit.write_text("sensor,location,unit\nA,line-1,kelvin\n", encoding="utf-8")
            self.assertEqual(self.run_command("--sensors", str(bad_unit), "summary", "--celsius")[0], 2)
            self.assertEqual(self.run_command("--log", str(Path(folder) / "none.csv"), "quality")[0], 2)


if __name__ == "__main__":
    unittest.main()
