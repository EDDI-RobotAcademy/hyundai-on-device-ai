"""plot_factory_log 테스트. 기록은 모듈 3 · 4차시 Lab 3의 factory_log.csv를 읽는다 (import할 때가 아니라 테스트를 시작할 때)."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import plot_factory_log as plots

AS_RECORDED = None
CONVERTED = None


def setUpModule():
    global AS_RECORDED, CONVERTED
    AS_RECORDED = plots.prepared_log(plots.interpret_log.DEFAULT_LOG, plots.interpret_log.DEFAULT_SENSORS, celsius=False)
    CONVERTED = plots.prepared_log(plots.interpret_log.DEFAULT_LOG, plots.interpret_log.DEFAULT_SENSORS, celsius=True)


def facts(name: str, celsius: bool, sensor: str | None = None, window: int = 5) -> str:
    request = plots.ChartRequest(sensor or plots.CHARTS[name].default_sensor, window, celsius)
    figure, lines = plots.render_chart(name, CONVERTED if celsius else AS_RECORDED, request)
    assert figure.axes
    return "\n".join(lines)


class FactoryChartTest(unittest.TestCase):
    def test_units_must_match_before_one_axis(self):
        self.assertIn("C: 75.2~89.6", facts("timeline", celsius=False))   # 화씨 그대로
        self.assertIn("C: 24.0~32.0", facts("timeline", celsius=True))

    def test_gap_is_visible_only_on_a_minute_grid(self):
        text = facts("gaps", celsius=False)
        self.assertIn("B: 50행, 기대한 분 60개, 기록이 없는 분 10개 (09:40~09:49)", text)
        self.assertIn("가장 긴 기록 간격 11분", text)

    def test_sensor_table_has_every_minute(self):
        table = plots.sensor_table(CONVERTED)
        self.assertEqual(table.shape, (3, 60))
        self.assertEqual(table.isna().sum(axis=1).to_dict(), {"A": 5, "B": 10, "C": 0})

    def test_boxplot_outside_points_are_not_all_errors(self):
        text = facts("distribution", celsius=True)
        self.assertIn("A: 중앙값 24.40, 사분위수 24.30~24.60, 상자 밖 점 13개 (25.6~31.5)", text)   # 서서히 오른 마지막 구간
        self.assertIn("B: 중앙값 27.20, 사분위수 27.00~27.40, 상자 밖 점 1개 (73.2~73.2)", text)

    def test_box_rule_uses_one_and_a_half_spreads(self):
        values = plots.pd.Series([10.0, 11.0, 12.0, 13.0, 14.0, 20.0])   # 사분위수 11.25~13.75, 범위 2.5
        self.assertEqual(plots.points_outside_box(values).tolist(), [20.0])   # 13.75 + 1.5 × 2.5 = 17.5 < 20
        self.assertEqual(plots.points_outside_box(values[values < 20]).tolist(), [])

    def test_one_spike_sets_the_color_range(self):
        self.assertIn("색 범위 24.0~73.2", facts("heatmap", celsius=True))
        self.assertIn("색 범위 24.0~89.6", facts("heatmap", celsius=False))

    def test_rolling_and_relation(self):
        self.assertIn("기록 24.6 → 31.5, 이동평균 24.44 → 30.74", facts("rolling", celsius=True))
        self.assertIn("쌍 55개, 상관계수 0.99", facts("relation", celsius=True))

    def test_bad_requests_are_refused(self):
        with self.assertRaises(ValueError):
            facts("gaps", celsius=False, sensor="D")
        with self.assertRaises(ValueError):
            facts("rolling", celsius=True, window=31)

    def test_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(plots.main(["all", "--output", folder]), 0)
            names = sorted(path.name for path in Path(folder).iterdir())
            self.assertEqual(names, ["distribution.png", "gaps-celsius.png", "heatmap-celsius.png", "relation.png",
                                     "rolling.png", "timeline-celsius.png"])
            self.assertIn("B: 50행", output.getvalue())   # all에서도 gaps는 B
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(plots.main(["rolling", "--sensor", "D", "--output", folder]), 2)
                refused = Path(folder) / "refused"
                self.assertEqual(plots.main(["gaps", "--sensor", "D", "--output", str(refused)]), 2)
                self.assertFalse(refused.exists())   # 거절한 요청은 폴더도 만들지 않는다
                self.assertEqual(plots.main(["timeline", "--log", str(Path(folder) / "none.csv"), "--output", folder]), 2)


if __name__ == "__main__":
    unittest.main()
