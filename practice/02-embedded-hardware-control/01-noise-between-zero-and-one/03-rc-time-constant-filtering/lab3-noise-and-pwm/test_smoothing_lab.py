"""Lab 3 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab3-noise-and-pwm -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_smoothing_exercises  # noqa: E402
import smoothing_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402
from rc_model import moving_average, pwm_ripple_volts, pwm_wave, simulate_lowpass  # noqa: E402

CORRECT_SMOOTHING = '''
import math


def _require_samples(samples):
    for sample in samples:
        if not math.isfinite(sample):
            raise ValueError("sample")


def rc_filter_samples(samples, sample_period_seconds, time_constant_seconds):
    _require_samples(samples)
    for value in (sample_period_seconds, time_constant_seconds):
        if not math.isfinite(value) or value <= 0:
            raise ValueError("positive")
    if not samples:
        return []
    alpha = math.exp(-sample_period_seconds / time_constant_seconds)
    filtered = [samples[0]]
    for sample in samples[1:]:
        filtered.append(alpha * filtered[-1] + (1 - alpha) * sample)
    return filtered


def moving_average_samples(samples, window):
    if type(window) is not int or window < 1:
        raise ValueError("window")
    _require_samples(samples)
    averages = []
    for index in range(len(samples)):
        recent = samples[max(0, index - window + 1): index + 1]
        averages.append(sum(recent) / len(recent))
    return averages


def pwm_average_volts(high_volts, duty_ratio):
    if not math.isfinite(high_volts) or not math.isfinite(duty_ratio):
        raise ValueError("not finite")
    if high_volts < 0 or not 0 <= duty_ratio <= 1:
        raise ValueError("range")
    return high_volts * duty_ratio


def loaded_final_volts(input_volts, series_ohms, load_ohms):
    for value in (input_volts, series_ohms, load_ohms):
        if not math.isfinite(value):
            raise ValueError("not finite")
    if series_ohms <= 0 or load_ohms <= 0:
        raise ValueError("positive")
    return input_volts * load_ohms / (series_ohms + load_ohms)
'''

MUTANTS = (
    ("α와 1 - α를 바꾼다", "        filtered.append(alpha * filtered[-1] + (1 - alpha) * sample)",
     "        filtered.append((1 - alpha) * filtered[-1] + alpha * sample)", "rc_filter_samples"),
    ("α = Δt/τ", "    alpha = math.exp(-sample_period_seconds / time_constant_seconds)",
     "    alpha = 1 - sample_period_seconds / time_constant_seconds", "rc_filter_samples"),
    ("첫 값을 0으로", "    filtered = [samples[0]]\n", "    filtered = [0.0]\n", "rc_filter_samples"),
    ("인자를 뒤집는다", "    return filtered\n", "    samples.reverse()\n    return filtered\n", "rc_filter_samples"),
    ("창 하나를 더 넣는다", "        recent = samples[max(0, index - window + 1): index + 1]",
     "        recent = samples[max(0, index - window): index + 1]", "moving_average_samples"),
    ("앞부분을 window로 나눈다", "        averages.append(sum(recent) / len(recent))", "        averages.append(sum(recent) / window)",
     "moving_average_samples"),
    ("bool window를 받는다", "    if type(window) is not int or window < 1:", "    if not isinstance(window, int) or window < 1:",
     "moving_average_samples"),
    ("듀티를 %로 본다", "    return high_volts * duty_ratio", "    return high_volts * duty_ratio / 100", "pwm_average_volts"),
    ("부하를 무시한다", "    return input_volts * load_ohms / (series_ohms + load_ohms)", "    return input_volts", "loaded_final_volts"),
    ("R 쪽 전압을 돌려준다", "    return input_volts * load_ohms / (series_ohms + load_ohms)",
     "    return input_volts * series_ohms / (series_ohms + load_ohms)", "loaded_final_volts"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "smoothing_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_smoothing_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_SMOOTHING)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"rc_filter_samples": (9, 9), "moving_average_samples": (9, 9),
                                  "pwm_average_volts": (8, 8), "loaded_final_volts": (7, 7)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_smoothing_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 4)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_SMOOTHING)
                results = checked(CORRECT_SMOOTHING.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))

    def test_changing_the_argument_is_reported(self) -> None:
        source = CORRECT_SMOOTHING.replace("    return filtered\n", "    samples.reverse()\n    return filtered\n", 1)
        statuses = {result.status for result in checked(source)["rc_filter_samples"]}
        self.assertIn(CaseStatus.ARGUMENT_CHANGED, statuses)


class ModelTest(unittest.TestCase):
    def test_moving_average_and_pwm(self) -> None:
        np.testing.assert_allclose(moving_average(np.array([1.0, 2.0, 3.0, 4.0]), 2), [1.0, 1.5, 2.5, 3.5])
        elapsed = np.arange(0, 0.01, 1e-5)
        self.assertAlmostEqual(float(np.mean(pwm_wave(elapsed, 100.0, 0.3, 3.3))), 0.99, places=2)

    def test_ripple_formula_matches_simulation(self) -> None:
        rate = 200_000.0
        elapsed = np.arange(0, 0.5, 1 / rate)
        output = simulate_lowpass(pwm_wave(elapsed, 100.0, 0.3, 3.3), 1 / rate, 0.033)
        last = output[elapsed >= 0.4]
        self.assertAlmostEqual(float(last.max() - last.min()), pwm_ripple_volts(3.3, 0.3, 100.0, 0.033), places=3)
        self.assertAlmostEqual(float(last.mean()), 0.99, places=2)


class ReportTest(unittest.TestCase):
    def test_pwm_and_load_reports(self) -> None:
        pwm = smoothing_lab.pwm_report(3.3, 30, 100, 3300, 10e-6)
        self.assertEqual(pwm[0], "평균 전압 = 3.3 V × 30% = 0.99 V")
        self.assertEqual(pwm[2], "정상 상태 리플(최고 - 최저) ≈ 209.7 mV (21.2% of 평균)")
        load = smoothing_lab.load_report(3.3, 3300, 10e-6, 10000)
        self.assertEqual(load[1], "부하 10000 Ω: 최종 = 3.3 × 10000 / (3300 + 10000) = 2.481 V")
        self.assertIn("= 24.81 ms", load[2])

    def test_rejects_wrong_inputs(self) -> None:
        for arguments in ((3.3, 0, 100, 3300, 10e-6), (3.3, 100, 100, 3300, 10e-6), (3.3, 30, 0, 3300, 10e-6),
                          (3.3, 30, 100, -1, 10e-6)):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                smoothing_lab.pwm_report(*arguments)
        with self.assertRaises(ValueError):
            smoothing_lab.load_report(3.3, 3300, 10e-6, 0.0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(smoothing_lab.main(["load", "--supply-volts", "3.3", "--ohms", "3300", "--microfarads", "10",
                                                 "--load-ohms", "-5"]), 2)


class FigureTest(unittest.TestCase):
    def test_sensor_noise_matches_theory(self) -> None:
        _, facts = render_figure("sensor-noise", smoothing_lab.FIGURES)
        self.assertEqual(facts[0], "50Hz 잡음 진폭 0.24V → 필터 뒤 약 0.023V (이론 0.023V)")
        self.assertIn("약 29.6ms 늦다", facts[1])

    def test_tradeoff_and_pwm(self) -> None:
        _, facts = render_figure("tradeoff", smoothing_lab.FIGURES)
        self.assertIn("τ 33ms: 50Hz 잡음 9.6% 남음, 95% 응답 98.86ms", facts)
        self.assertIn("τ ≤ 6.676ms이고, 그때 50Hz 잡음은 43%가 남는다", facts[-1])
        figure, pwm_facts = render_figure("pwm-smoothing", smoothing_lab.FIGURES)
        self.assertEqual(pwm_facts[2], "PWM 1000Hz: 리플 약 21mV (평균 0.99V의 2.1%)")
        self.assertLess(figure.axes[0].get_lines()[1].get_ydata()[0], 0.05)   # 커패시터는 0V에서 출발

    def test_load_and_moving_average(self) -> None:
        _, facts = render_figure("loaded-output", smoothing_lab.FIGURES)
        self.assertEqual(facts[0], "부하 10kΩ: 최종 2.48V (무부하 3.3V), τ 24.81ms (무부하 33ms)")
        _, average_facts = render_figure("rc-vs-moving-average", smoothing_lab.FIGURES)
        self.assertTrue(average_facts[0].startswith("RC τ = 33 ms (before the ADC): 남은 흔들림 ±0.023V"))
        self.assertTrue(average_facts[1].startswith("moving average 20 samples = 20 ms: 남은 흔들림 ±0.000V"))


if __name__ == "__main__":
    unittest.main()
