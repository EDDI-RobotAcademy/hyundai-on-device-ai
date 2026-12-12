"""chart_lab, check_charts 테스트.

점검기 테스트용 구현(맞는 것과 일부러 틀린 것)은 임시 폴더에만 만든다. 저장소에는 정답 파일을 두지 않는다.
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import numpy as np

import chart_lab
import check_charts
import exercise_checker   # check_charts가 공통 점검기 폴더를 sys.path에 넣는다

HERE = Path(__file__).resolve().parent

CORRECT_CHARTS = '''
import pandas as pd

def draw_temperature_line(axes, record):
    axes.plot(record["timestamp"], record["temp_plot"], marker="o", label="Temperature")
    estimated = record[record["is_interpolated"]]
    axes.plot(estimated["timestamp"], estimated["temp_plot"], linestyle="none", marker="x", markersize=10,
              color="tab:orange", label="Interpolated")
    review = record[record["needs_review"]]
    axes.scatter(review["timestamp"], review["temp_C"], color="red", s=80, zorder=3, label="Review needed")
    axes.set_xlabel("Time")
    axes.set_ylabel("Temperature (C)")
    axes.legend()

def draw_sensor_means(axes, means):
    bars = axes.bar(means.index, means.to_numpy())
    axes.bar_label(bars, fmt="%.2f")
    axes.set_xlabel("Sensor")
    axes.set_ylabel("Mean temperature (C)")

def draw_distribution(axes, values, bins):
    numbers = values.dropna()
    if numbers.empty:
        raise ValueError("숫자가 하나도 없다")
    axes.hist(numbers, bins=bins, edgecolor="black")
    axes.set_xlabel("Temperature (C)")
    axes.set_ylabel("Count")

def draw_sensor_heatmap(axes, table):
    image = axes.imshow(table.to_numpy(), aspect="auto")
    axes.figure.colorbar(image, ax=axes, label="Temperature (C)")
    axes.set_yticks(range(len(table.index)), labels=table.index)
    axes.set_xticks(range(len(table.columns)), labels=table.columns)
    axes.set_xlabel("Time")
    axes.set_ylabel("Sensor")
'''


def changed(source: str, original: str, replacement: str) -> str:
    assert source.count(original) == 1, original
    return source.replace(original, replacement)


class ChartLabTest(unittest.TestCase):
    def facts(self, name: str) -> str:
        _, facts = chart_lab.render_comparison(name)
        return "\n".join(facts)

    def test_every_comparison_draws(self):
        for name in chart_lab.COMPARISONS:
            figure, facts = chart_lab.render_comparison(name)
            self.assertTrue(figure.axes, name)
            self.assertTrue(facts, name)

    def test_lecture_record(self):
        record = chart_lab.lecture_record()   # 본문 20절
        self.assertEqual(len(record), 12)
        self.assertEqual(int(record["temp_C"].isna().sum()), 1)
        self.assertEqual(int(record["needs_review"].sum()), 1)
        self.assertEqual(round(record["temp_C"].mean(), 2), 25.28)
        self.assertEqual(record["temp_C"].median(), 24.0)
        self.assertAlmostEqual(record.loc[2, "temp_plot"], 23.7)

    def test_numbers_printed_with_the_figures(self):
        self.assertIn("0으로 채움 23.18", self.facts("fill-zero"))
        self.assertIn("지움: 평균 23.94, 중앙값 24.00", self.facts("spike"))
        self.assertIn("= 7.5배", self.facts("bar-axis"))
        self.assertIn("bins=3: 개수 [3, 2, 3]", self.facts("bins"))
        self.assertIn("window=3: 최댓값 29.07, 최댓값 시각 10:08", self.facts("rolling"))
        self.assertIn("가장 긴 기록 간격은 10분", self.facts("real-time"))
        self.assertIn("상자 밖 점 [23.4, 38.7]", self.facts("boxplot"))

    def test_figures_show_what_the_numbers_say(self):
        figure, _ = chart_lab.render_comparison("bar-axis")
        full, truncated = figure.axes
        self.assertEqual(full.get_ylim()[0], 0)
        self.assertEqual(truncated.get_ylim()[0], 23.5)
        figure, _ = chart_lab.render_comparison("fill-zero")
        kept, filled = figure.axes
        self.assertEqual(float(np.nanmin(kept.get_lines()[0].get_ydata())), 23.4)   # NaN은 그려지지 않는다
        self.assertEqual(float(np.nanmin(filled.get_lines()[0].get_ydata())), 0.0)

    def test_draw_saves_files(self):
        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(chart_lab.main(["draw", "bar-axis", "spike", "--output", folder]), 0)
            self.assertEqual(sorted(path.name for path in Path(folder).iterdir()), ["bar-axis.png", "spike.png"])
            self.assertIn("7.5배", output.getvalue())

    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(chart_lab.main(["list"]), 0)
        self.assertIn("heatmap", output.getvalue())
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stderr(io.StringIO()):
            output = Path(folder) / "figures"
            self.assertEqual(chart_lab.main(["draw", "pie", "--output", str(output)]), 2)
            self.assertFalse(output.exists())   # 거절한 요청은 폴더도 만들지 않는다


class ChartCheckerTest(unittest.TestCase):
    def report(self, source: str) -> dict:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "chart_exercises.py"
            path.write_text(source, encoding="utf-8")
            return check_charts.check_charts(exercise_checker.load_exercise_module(path), check_charts.specifications())

    def statuses(self, report: dict, name: str) -> set:
        return {result.status for result in report[name]}

    def test_correct_implementation_passes(self):
        report = self.report(CORRECT_CHARTS)
        self.assertTrue(check_charts.all_passed(report), check_charts.format_report(report))

    def test_starter_is_not_written(self):
        report = check_charts.check_charts(exercise_checker.load_exercise_module(HERE / "chart_exercises.py"),
                                           check_charts.specifications())
        for name in report:
            self.assertEqual(self.statuses(report, name), {check_charts.ChartStatus.NOT_WRITTEN}, name)

    def assert_caught(self, original: str, replacement: str, name: str) -> set:
        report = self.report(changed(CORRECT_CHARTS, original, replacement))
        statuses = self.statuses(report, name)
        self.assertNotEqual(statuses, {check_charts.ChartStatus.PASS}, replacement)
        return statuses

    def test_line_chart_mistakes(self):
        name = "draw_temperature_line"
        self.assert_caught('axes.plot(record["timestamp"], record["temp_plot"], marker="o"',
                           'axes.plot(range(len(record)), record["temp_plot"], marker="o"', name)   # 행 번호 가로축
        self.assert_caught('axes.plot(record["timestamp"], record["temp_plot"], marker="o"',
                           'axes.plot(record["timestamp"], record["temp_plot"].fillna(0), marker="o"', name)
        self.assert_caught('axes.plot(record["timestamp"], record["temp_plot"], marker="o"',
                           'axes.plot(record["timestamp"], record["temp_plot"]', name)
        self.assert_caught('linestyle="none", marker="x"', 'linestyle="none", marker="o"', name)
        self.assert_caught('color="red", s=80', "s=80", name)
        self.assert_caught('estimated = record[record["is_interpolated"]]', 'estimated = record[record["temp_C"].isna()]', name)
        self.assert_caught('    axes.legend()\n\ndef draw_sensor_means', "\ndef draw_sensor_means", name)
        self.assert_caught('axes.set_ylabel("Temperature (C)")\n    axes.legend()',
                           'axes.set_ylabel("Temperature")\n    axes.legend()', name)

    def test_drawing_elsewhere_is_explained(self):
        report = self.report(changed(CORRECT_CHARTS, "def draw_sensor_means(axes, means):\n",
                                     "def draw_sensor_means(axes, means):\n"
                                     "    from matplotlib.figure import Figure\n    axes = Figure().subplots()\n"))
        self.assertIn("받은 axes.에 그린다", check_charts.format_report(report))

    def test_bar_chart_mistakes(self):
        name = "draw_sensor_means"
        self.assert_caught('    axes.bar_label(bars, fmt="%.2f")\n',
                           '    axes.bar_label(bars, fmt="%.2f")\n    axes.set_ylim(20, 26)\n', name)   # 축 자르기
        self.assert_caught('fmt="%.2f"', 'fmt="%.1f"', name)
        self.assert_caught("bars = axes.bar(means.index, means.to_numpy())",
                           "bars = axes.bar(means.sort_index().index, means.sort_index().to_numpy())", name)
        self.assert_caught('axes.set_ylabel("Mean temperature (C)")', 'axes.set_ylabel("Mean")', name)
        self.assert_caught("bars = axes.bar(means.index, means.to_numpy())",
                           "bars = axes.bar(range(len(means)), means.to_numpy())", name)   # 눈금이 0, 1, 2

    def test_histogram_mistakes(self):
        name = "draw_distribution"
        self.assert_caught('    if numbers.empty:\n        raise ValueError("숫자가 하나도 없다")\n', "", name)
        self.assert_caught("numbers = values.dropna()", "numbers = values.fillna(0)", name)
        self.assert_caught("bins=bins,", "bins=bins + 1,", name)
        self.assert_caught('axes.set_ylabel("Count")', 'axes.set_ylabel("Frequency")', name)

    def test_heatmap_mistakes(self):
        name = "draw_sensor_heatmap"
        self.assert_caught("axes.imshow(table.to_numpy(), aspect=\"auto\")",
                           "axes.imshow(table.sub(table.min(axis=1), axis=0).to_numpy(), aspect=\"auto\")", name)
        self.assert_caught('aspect="auto")', 'aspect="auto", vmin=20, vmax=40)', name)
        self.assert_caught('    axes.figure.colorbar(image, ax=axes, label="Temperature (C)")\n', "", name)
        self.assert_caught("    axes.set_yticks(range(len(table.index)), labels=table.index)\n", "", name)

    def test_changed_argument(self):
        statuses = self.assert_caught('def draw_sensor_heatmap(axes, table):\n',
                                      'def draw_sensor_heatmap(axes, table):\n    table["note"] = 0\n    table = table.drop(columns="note")\n',
                                      "draw_sensor_heatmap")
        self.assertEqual(statuses, {check_charts.ChartStatus.ARGUMENT_CHANGED})

    def test_command_and_saved_figures(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempt.py"
            path.write_text(CORRECT_CHARTS, encoding="utf-8")
            saved = Path(folder) / "saved"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_charts.main(["--file", str(path), "--save", str(saved)]), 0)
                self.assertEqual(check_charts.main([]), 1)
                self.assertEqual(check_charts.main(["--file", str(Path(folder) / "missing.py")]), 2)
            self.assertEqual(len(list(saved.glob("*.png"))), 9)


if __name__ == "__main__":
    unittest.main()
