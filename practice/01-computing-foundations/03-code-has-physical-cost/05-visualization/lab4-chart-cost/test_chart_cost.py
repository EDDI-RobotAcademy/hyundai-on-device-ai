"""chart_cost 테스트. 시간 측정은 장비마다 다르므로 몇 배 수준의 큰 차이와 계산으로 정해지는 값만 확인한다."""

import contextlib
import io
import unittest

import numpy as np

import chart_cost


class CanvasTest(unittest.TestCase):
    def test_buffer_is_width_times_height_times_four(self):
        cost = chart_cost.measure_canvas(100)
        self.assertEqual((cost.width_pixels, cost.height_pixels), (900, 400))   # 9×4인치 × 100dpi
        self.assertEqual(cost.buffer_bytes, 900 * 400 * 4)

    def test_higher_dpi_costs_more_memory_and_file_size(self):
        low, high = chart_cost.measure_canvas(50), chart_cost.measure_canvas(300)
        self.assertEqual(high.buffer_bytes, low.buffer_bytes * 36)   # dpi 6배 → 픽셀 36배
        self.assertGreater(high.png_bytes, low.png_bytes)


class DownsampleTest(unittest.TestCase):
    def test_signal_has_one_spike(self):
        signal = chart_cost.synthetic_signal(10_000)
        self.assertEqual(int(np.sum(signal > 30)), 1)
        self.assertEqual(float(signal.max()), chart_cost.SPIKE_CELSIUS)

    def test_mean_hides_the_spike_but_envelope_keeps_it(self):
        signal = chart_cost.synthetic_signal(100_000)
        edges, means = chart_cost.downsample_mean(signal, 900)
        x_values, envelope = chart_cost.downsample_envelope(signal, 900)
        self.assertEqual(len(means), 900)
        self.assertEqual(len(envelope), 1800)
        self.assertEqual(len(x_values), 1800)
        self.assertLess(float(means.max()), 25.0)
        self.assertEqual(float(envelope.max()), chart_cost.SPIKE_CELSIUS)
        self.assertAlmostEqual(float(means[0]), float(signal[:edges[1]].mean()), places=9)     # 첫 구간
        self.assertAlmostEqual(float(means[-1]), float(signal[edges[-1]:].mean()), places=9)   # 마지막 구간
        lengths = np.diff(np.append(edges, len(signal)))
        self.assertEqual(int(lengths.sum()), len(signal))                                      # 모든 점이 한 구간에
        self.assertLessEqual(int(lengths.max() - lengths.min()), 1)                            # 구간 길이가 고르다

    def test_measure_downsample_reports_three_methods(self):
        results = chart_cost.measure_downsample(100_000, 500)
        self.assertEqual([result.method for result in results], ["every point", "bucket mean", "bucket min/max"])
        self.assertEqual([result.plotted_points for result in results], [100_000, 500, 1000])


class PointsTest(unittest.TestCase):
    def test_more_points_take_longer_to_draw(self):
        few, many = chart_cost.measure_points(1_000), chart_cost.measure_points(1_000_000)
        self.assertGreater(many.draw_seconds, few.draw_seconds * 1.5)
        self.assertAlmostEqual(many.points_per_pixel_column / few.points_per_pixel_column, 1000, places=6)


class CommandTest(unittest.TestCase):
    def run_main(self, arguments: list[str]) -> tuple[int, str]:
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
            code = chart_cost.main(arguments)
        return code, output.getvalue()

    def test_reports(self):
        code, output = self.run_main(["canvas", "--dpi", "100"])
        self.assertEqual(code, 0)
        self.assertIn("900×400", output)
        self.assertIn("Matplotlib", output)
        code, output = self.run_main(["downsample", "--points", "20000", "--buckets", "100"])
        self.assertEqual(code, 0)
        self.assertIn("38.70℃", output)

    def test_bounds(self):
        self.assertEqual(self.run_main(["canvas", "--dpi", "1000"])[0], 2)
        self.assertEqual(self.run_main(["canvas", "--dpi", "50", "60", "70", "80", "90", "100", "110"])[0], 2)
        self.assertEqual(self.run_main(["points", "--sizes", "3000000"])[0], 2)
        self.assertEqual(self.run_main(["downsample", "--buckets", "5"])[0], 2)
        self.assertEqual(self.run_main(["downsample", "--points", "100"])[0], 2)


if __name__ == "__main__":
    unittest.main()
