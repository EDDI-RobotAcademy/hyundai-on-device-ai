"""Lab 3 도구 테스트: 점검기, 해상도·RC 계산, 그림·슬라이더 창의 숫자를 확인한다.

실행: python3 -m unittest discover -s lab3-resolution-and-smoothing -v  (차시 폴더에서)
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

import check_filter_exercises  # noqa: E402
import filter_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_FILTER = '''
import math


def duty_from_count(count, bits):
    if type(bits) is not int or not 1 <= bits <= 24:
        raise ValueError("bits")
    if type(count) is not int or not 0 <= count <= 2 ** bits:
        raise ValueError("count")
    return count / 2 ** bits * 100


def largest_resolution_bits(timer_hertz, pwm_hertz):
    for value in (timer_hertz, pwm_hertz):
        if not math.isfinite(value) or value <= 0:
            raise ValueError("hertz")
    ticks = timer_hertz / pwm_hertz
    if ticks < 2:
        raise ValueError("not even one bit")
    bits = 1
    while 2 ** (bits + 1) <= ticks:
        bits += 1
    return bits


def settling_seconds(time_constant_seconds, remaining_percent):
    if not math.isfinite(time_constant_seconds) or time_constant_seconds <= 0:
        raise ValueError("tau")
    if not math.isfinite(remaining_percent) or not 0 < remaining_percent < 100:
        raise ValueError("percent")
    return time_constant_seconds * math.log(100 / remaining_percent)
'''

MUTANTS = (
    ("2^비트 - 1로 나눈다", "    return count / 2 ** bits * 100", "    return count / (2 ** bits - 1) * 100", "duty_from_count"),
    ("bool count를 받는다", "    if type(count) is not int or not 0 <= count <= 2 ** bits:",
     "    if not isinstance(count, int) or not 0 <= count <= 2 ** bits:", "duty_from_count"),
    ("반올림한다", "    while 2 ** (bits + 1) <= ticks:", "    while 2 ** (bits + 0.5) <= ticks:", "largest_resolution_bits"),
    ("딱 맞는 2^B를 빼먹는다", "    while 2 ** (bits + 1) <= ticks:", "    while 2 ** (bits + 1) < ticks:",
     "largest_resolution_bits"),
    ("ln을 빠뜨린다", "    return time_constant_seconds * math.log(100 / remaining_percent)",
     "    return time_constant_seconds * 100 / remaining_percent", "settling_seconds"),
    ("남은 비율을 거꾸로 쓴다", "    return time_constant_seconds * math.log(100 / remaining_percent)",
     "    return time_constant_seconds * math.log(remaining_percent)", "settling_seconds"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "filter_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_filter_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_FILTER)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"duty_from_count": (14, 14), "largest_resolution_bits": (11, 11), "settling_seconds": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_filter_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_FILTER)
                results = checked(CORRECT_FILTER.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class CalculationTest(unittest.TestCase):
    def test_resolution_and_count(self) -> None:
        self.assertEqual([filter_lab.largest_resolution_bits(80e6, value) for value in (1000, 5000, 20000, 1e6)], [16, 13, 11, 6])
        self.assertEqual(filter_lab.largest_resolution_bits(1024e3, 1000), 10)
        self.assertEqual(filter_lab.count_report(64, 8)[0], "8비트: 값 0~255 (256개). 64 / 256 = 25%")
        for call in (lambda: filter_lab.largest_resolution_bits(80e6, 80e6), lambda: filter_lab.count_report(300, 8),
                     lambda: filter_lab.settling_seconds(0.005, 1.0)):
            with self.assertRaises(ValueError):
                call()

    def test_smooth_matches_lecture_section_16(self) -> None:
        lines = filter_lab.smooth_report(1000.0, 35.0, 5.0)
        self.assertEqual(lines[0], "평균(목표) = 0.35 × 3.3 V = 1.155 V")
        self.assertEqual(lines[1], "정상 상태 리플(최고 - 최저) = 150 mV")
        self.assertEqual(lines[3], "듀티비를 바꾼 뒤 남은 차이가 1%가 되기까지 = 4.6τ = 23 ms")

    def test_simulation_agrees_with_ripple_formula(self) -> None:
        elapsed, wave, output = filter_lab.filtered_pwm(1000.0, 0.35, 0.005, 0.060)
        self.assertAlmostEqual(float(output[0]), (1 - math.exp(-0.00001 / 0.005)) * 3.3, places=12)    # 0V에서 한 걸음
        steady = output[elapsed >= 0.057]
        self.assertAlmostEqual(float(np.ptp(steady)), filter_lab.pwm_ripple_volts(3.3, 0.35, 1000.0, 0.005), delta=0.002)
        self.assertAlmostEqual(float(steady.mean()), 1.155, delta=0.005)
        remaining = abs(output[elapsed >= filter_lab.settling_seconds(0.005)][:100].mean() - 1.155) / 1.155
        self.assertLess(remaining, 0.02)


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, steps = render_figure("three-bit-steps", filter_lab.FIGURES)
        self.assertTrue(steps[1].endswith("오차는 최대 반 단계 6.25%"))
        _, resolution = render_figure("frequency-vs-resolution", filter_lab.FIGURES)
        self.assertEqual(resolution[3], "100000 Hz → 최대 9비트 (512단계)")
        _, rc = render_figure("rc-35-percent", filter_lab.FIGURES)
        self.assertEqual(rc[1], "리플 식 150 mV, 시뮬레이션 마지막 3ms의 최고-최저 150 mV")
        _, tradeoff = render_figure("tau-tradeoff", filter_lab.FIGURES)
        self.assertEqual(tradeoff[:3], ["τ 1 ms: 70%에서 리플 681 mV, 바꾼 뒤 1% 안까지 4.6 ms",
                                        "τ 5 ms: 70%에서 리플 139 mV, 바꾼 뒤 1% 안까지 23.0 ms",
                                        "τ 20 ms: 70%에서 리플 35 mV, 바꾼 뒤 1% 안까지 92.1 ms"])
        _, probes = render_figure("pin-vs-after-filter", filter_lab.FIGURES)
        self.assertEqual(probes[1], "핀: 0 V 또는 3.3 V. RC 뒤 마지막 5ms: 1.890 ~ 2.054 V (평균 1.98 V 부근)")


class ExplorerTest(unittest.TestCase):
    def test_bigger_tau_less_ripple_slower(self) -> None:
        explorer = snapshot_explorer(filter_lab.EXPLORE_TITLE, 2, filter_lab.EXPLORE_CONTROLS, filter_lab.redraw_explorer)
        self.assertIn("Ripple     150.0 mV p-p", explorer.readout_lines())
        explorer.sliders["tau-milliseconds"].set_val(20.0)
        lines = explorer.readout_lines()
        self.assertIn("Settled in 60 ms: no (needs more time)", lines)
        self.assertIn("1 % time   92.1 ms", lines)
        explorer.sliders["frequency-hertz"].set_val(5000.0)
        ripple = float(next(line for line in explorer.readout_lines() if line.startswith("Ripple")).split()[1])
        self.assertLess(ripple, 10.0)
        zoom_line = explorer.plot_axes[1].get_lines()[0]
        self.assertGreater(float(zoom_line.get_xdata()[0]), 59.0)      # 확대 창은 마지막 3주기(0.6ms)


if __name__ == "__main__":
    unittest.main()
