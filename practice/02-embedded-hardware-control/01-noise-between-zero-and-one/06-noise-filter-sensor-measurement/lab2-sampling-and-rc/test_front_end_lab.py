"""Lab 2 도구 테스트: 점검기, 에일리어싱·RC 계산, 그림·슬라이더 창의 숫자를 확인한다.

실행: python3 -m unittest discover -s lab2-sampling-and-rc -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_front_end_exercises  # noqa: E402
import front_end_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_FRONT_END = '''
import math


def require(value, minimum, inclusive):
    if isinstance(value, bool) or not math.isfinite(value):
        raise ValueError("not finite")
    if value < minimum or (not inclusive and value == minimum):
        raise ValueError("out of range")


def alias_frequency_hertz(signal_hertz, sample_hertz):
    require(signal_hertz, 0, True)
    require(sample_hertz, 0, False)
    remainder = math.fmod(signal_hertz, sample_hertz)
    return min(remainder, sample_hertz - remainder)


def rc_cutoff_hertz(resistance_ohms, capacitance_farads):
    require(resistance_ohms, 0, False)
    require(capacitance_farads, 0, False)
    return 1 / (2 * math.pi * resistance_ohms * capacitance_farads)


def rc_gain_ratio(frequency_hertz, cutoff_hertz):
    require(frequency_hertz, 0, True)
    require(cutoff_hertz, 0, False)
    return 1 / math.sqrt(1 + (frequency_hertz / cutoff_hertz) ** 2)
'''

MUTANTS = (
    ("접지 않는다", "    return min(remainder, sample_hertz - remainder)", "    return remainder", "alias_frequency_hertz"),
    ("fs와의 차이만 쓴다", "    return min(remainder, sample_hertz - remainder)", "    return abs(signal_hertz - sample_hertz)",
     "alias_frequency_hertz"),
    ("2π를 빠뜨린다", "    return 1 / (2 * math.pi * resistance_ohms * capacitance_farads)",
     "    return 1 / (resistance_ohms * capacitance_farads)", "rc_cutoff_hertz"),
    ("제곱근을 빠뜨린다", "    return 1 / math.sqrt(1 + (frequency_hertz / cutoff_hertz) ** 2)",
     "    return 1 / (1 + (frequency_hertz / cutoff_hertz) ** 2)", "rc_gain_ratio"),
    ("단순 비례로 줄인다", "    return 1 / math.sqrt(1 + (frequency_hertz / cutoff_hertz) ** 2)",
     "    return min(1.0, cutoff_hertz / frequency_hertz) if frequency_hertz else 1.0", "rc_gain_ratio"),
    ("0 Hz 신호를 거절한다", "    require(signal_hertz, 0, True)", "    require(signal_hertz, 0, False)", "alias_frequency_hertz"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "front_end_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_front_end_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_FRONT_END)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"alias_frequency_hertz": (12, 12), "rc_cutoff_hertz": (8, 8), "rc_gain_ratio": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_front_end_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_FRONT_END)
                results = checked(CORRECT_FRONT_END.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class CalculationTest(unittest.TestCase):
    def test_alias_matches_lecture_section_07(self) -> None:
        self.assertEqual(front_end_lab.alias_frequency_hertz(8, 10), 2.0)
        self.assertAlmostEqual(front_end_lab.alias_frequency_hertz(60.1, 20), 0.1, places=9)
        lines = front_end_lab.alias_report([2, 8, 60, 50], 20)
        self.assertEqual(lines[0], "샘플링 20 Hz: 샘플 간격 50 ms, 나이퀴스트 10 Hz")
        self.assertEqual(lines[1], "2 Hz → 2 Hz 그대로 보인다")
        self.assertIn("0 Hz: 매번 같은 위상에서", lines[3])
        self.assertIn("나이퀴스트 끝", lines[4])
        with self.assertRaises(ValueError):
            front_end_lab.alias_frequency_hertz(8, 0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(front_end_lab.main(["alias", "--signal-hertz", "-1", "--sample-hertz", "10"]), 2)

    def test_rc_matches_lecture_section_08(self) -> None:
        lines = front_end_lab.rc_report(3300, 10e-6)
        self.assertEqual(lines[:2], ["τ = R × C = 3300 Ω × 10 µF = 33 ms", "차단 주파수 fc = 1 / (2πRC) = 4.82 Hz"])
        self.assertEqual(lines[3], "4.823 Hz: 진폭 0.707배 (-3.0 dB)")
        self.assertEqual(front_end_lab.rc_report(3300, 10e-6, [60])[2], "60 Hz: 진폭 0.080배 (-21.9 dB)")

    def test_capture_rc_attenuates_hum_by_its_gain(self) -> None:
        capture = front_end_lab.front_end_capture(60.1, 20.0, 3300, 10e-6, 20.0)
        self.assertEqual(len(capture["sample_time"]), 400)
        raw_error = float(np.ptp(capture["sampled_raw"] - capture["slow_at_samples"]))
        self.assertAlmostEqual(raw_error, 2 * front_end_lab.INTERFERENCE_VOLTS, delta=0.01)    # 진폭 그대로 접혀 들어온다
        filtered_hum = capture["filtered"] - front_end_lab.simulate_lowpass(
            front_end_lab.sensor_and_interference(capture["time"], 60.1)[0], capture["time"][1] - capture["time"][0], 0.033)
        late = capture["time"] > 1.0
        expected = 2 * front_end_lab.INTERFERENCE_VOLTS * float(front_end_lab.lowpass_ratio(60.1, 1 / (2 * math.pi * 0.033)))
        self.assertAlmostEqual(float(np.ptp(filtered_hum[late])), expected, delta=0.005)
        np.testing.assert_allclose(front_end_lab.moving_average_samples(np.array([1.0, 2.0, 3.0, 4.0]), 3), [1.0, 1.5, 2.0, 3.0])


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, alias = render_figure("alias-8hz-at-10hz", front_end_lab.FIGURES)
        self.assertTrue(alias[0].startswith("10Hz로 찍은 cos 8Hz와 cos 2Hz 샘플의 최대 차이"))
        self.assertLess(float(alias[0].split("최대 차이 ")[1].split()[0]), 1e-12)
        _, response = render_figure("rc-frequency-response", front_end_lab.FIGURES)
        self.assertEqual(response[2], "4.82 Hz → 0.707배 (-3.0 dB)")
        _, before = render_figure("rc-before-adc", front_end_lab.FIGURES)
        self.assertEqual(before[1], "샘플과 진짜 전압의 차이(최고-최저): RC 없음 0.599 V, RC 없음 + 이동평균 7개 0.598 V, ADC 앞 RC 0.060 V")
        _, paths = render_figure("two-sensor-paths", front_end_lab.FIGURES)
        self.assertIn("I²C 선의 RC는 측정값 필터가 아니다", paths[1])


class ExplorerTest(unittest.TestCase):
    def make(self, **initial: float):
        return snapshot_explorer(front_end_lab.EXPLORE_TITLE, 2, front_end_lab.EXPLORE_CONTROLS, front_end_lab.redraw_explorer,
                                 initial)

    def test_sampling_and_rc_change_what_the_samples_show(self) -> None:
        explorer = self.make()
        lines = explorer.readout_lines()
        self.assertIn("Seen as    0.10 Hz", lines)
        self.assertIn("  no RC    0.599 V", lines)
        self.assertIn("  RC       0.060 V", lines)
        explorer.sliders["sample-hertz"].set_val(200.0)
        self.assertIn("Seen as    60.10 Hz", explorer.readout_lines())          # 나이퀴스트 100Hz 아래: 그대로 보인다
        explorer.sliders["sample-hertz"].set_val(20.0)
        explorer.sliders["capacitance-microfarads"].set_val(47.0)
        explorer.sliders["resistance-kiloohms"].set_val(20.0)
        heavy = explorer.readout_lines()
        self.assertIn("fc         0.169 Hz", heavy)
        self.assertIn("Signal 0.1 Hz gain 0.861", heavy)                     # 너무 낮은 fc는 진짜 신호도 줄인다
        self.assertEqual(len(explorer.plot_axes[0].get_lines()[1].get_xdata()), 200)

    def test_snapshot_command_and_no_window_without_display(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "explore.png"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(front_end_lab.main(["explore", "--interference-hertz", "47", "--snapshot", str(path)]), 0)
            self.assertTrue(path.stat().st_size > 0)
            self.assertIn("Seen as    7.00 Hz", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(front_end_lab.main(["explore"]), 3)        # Agg 백엔드: 창을 띄울 수 없다고 알린다
        self.assertIn("explore --snapshot", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
