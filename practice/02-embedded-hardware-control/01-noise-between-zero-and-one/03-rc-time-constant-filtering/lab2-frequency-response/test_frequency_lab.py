"""Lab 2 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab2-frequency-response -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_frequency_exercises  # noqa: E402
import frequency_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_FREQUENCY = '''
import math


def _require(frequency_hertz, cutoff_hertz):
    if not math.isfinite(frequency_hertz) or not math.isfinite(cutoff_hertz):
        raise ValueError("not finite")
    if frequency_hertz < 0 or cutoff_hertz <= 0:
        raise ValueError("range")


def cutoff_frequency_hertz(resistance_ohms, capacitance_farads):
    if not math.isfinite(resistance_ohms) or not math.isfinite(capacitance_farads):
        raise ValueError("not finite")
    if resistance_ohms <= 0 or capacitance_farads <= 0:
        raise ValueError("positive")
    return 1 / (2 * math.pi * resistance_ohms * capacitance_farads)


def lowpass_amplitude_ratio(frequency_hertz, cutoff_hertz):
    _require(frequency_hertz, cutoff_hertz)
    return 1 / math.sqrt(1 + (frequency_hertz / cutoff_hertz) ** 2)


def highpass_amplitude_ratio(frequency_hertz, cutoff_hertz):
    _require(frequency_hertz, cutoff_hertz)
    ratio = frequency_hertz / cutoff_hertz
    return ratio / math.sqrt(1 + ratio ** 2)


def amplitude_ratio_decibels(amplitude_ratio):
    if not math.isfinite(amplitude_ratio) or amplitude_ratio <= 0:
        raise ValueError("ratio")
    return 20 * math.log10(amplitude_ratio)
'''

MUTANTS = (
    ("2π를 빠뜨린다", "    return 1 / (2 * math.pi * resistance_ohms * capacitance_farads)",
     "    return 1 / (resistance_ohms * capacitance_farads)", "cutoff_frequency_hertz"),
    ("제곱근을 빠뜨린다", "    return 1 / math.sqrt(1 + (frequency_hertz / cutoff_hertz) ** 2)",
     "    return 1 / (1 + (frequency_hertz / cutoff_hertz) ** 2)", "lowpass_amplitude_ratio"),
    ("fc에서 끊는다", "    return 1 / math.sqrt(1 + (frequency_hertz / cutoff_hertz) ** 2)",
     "    return 1.0 if frequency_hertz <= cutoff_hertz else 0.0", "lowpass_amplitude_ratio"),
    ("음수 주파수를 받는다", "    if frequency_hertz < 0 or cutoff_hertz <= 0:", "    if cutoff_hertz <= 0:", "lowpass_amplitude_ratio"),
    ("고역통과를 1 - 저역통과로", "    return ratio / math.sqrt(1 + ratio ** 2)", "    return 1 - 1 / math.sqrt(1 + ratio ** 2)",
     "highpass_amplitude_ratio"),
    ("10 × log10", "    return 20 * math.log10(amplitude_ratio)", "    return 10 * math.log10(amplitude_ratio)",
     "amplitude_ratio_decibels"),
    ("nan을 통과시킨다", "if not math.isfinite(amplitude_ratio) or amplitude_ratio <= 0:", "if amplitude_ratio <= 0:",
     "amplitude_ratio_decibels"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "frequency_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_frequency_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_FREQUENCY)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"cutoff_frequency_hertz": (7, 7), "lowpass_amplitude_ratio": (8, 8),
                                  "highpass_amplitude_ratio": (6, 6), "amplitude_ratio_decibels": (7, 7)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_frequency_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 4)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_FREQUENCY)
                results = checked(CORRECT_FREQUENCY.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ReportTest(unittest.TestCase):
    def test_lecture_table(self) -> None:
        lines = frequency_lab.calc_report(3300, 10e-6, [0.5, 4.82, 50], noise_volts=0.2)
        self.assertEqual(lines[1], "fc = 1 / (2π × RC) = 4.823 Hz")
        self.assertTrue(lines[3].startswith("  0.5 Hz | 99.5% "))
        self.assertTrue(lines[4].startswith("  4.82 Hz | 70.7% (-3.0 dB) | 70.7% (-3.0 dB)"))
        self.assertTrue(lines[5].endswith("| 0.2 V → 0.0192 V"))
        self.assertIn("9.6% (-20.4 dB)", lines[5])

    def test_rejects_wrong_inputs(self) -> None:
        for arguments in ((3300, 10e-6, []), (3300, 10e-6, [-1.0]), (0, 10e-6, [1.0]), (3300, 10e-6, [1.0], 0.0),
                          (3300, 10e-6, [1.0] * (frequency_lab.MAXIMUM_FREQUENCIES + 1))):
            with self.subTest(arguments=arguments[:2]), self.assertRaises(ValueError):
                frequency_lab.calc_report(*arguments)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(frequency_lab.main(["calc", "--ohms", "3300", "--microfarads", "10", "--hertz", "nan"]), 2)


class FigureTest(unittest.TestCase):
    def test_bode_points(self) -> None:
        _, facts = render_figure("bode-lowpass", frequency_lab.FIGURES)
        self.assertEqual(facts[:3], ["0.5Hz: 99.5% (-0.0dB)", "4.823Hz: 70.7% (-3.0dB)", "50Hz: 9.6% (-20.4dB)"])

    def test_three_sines_amplitudes(self) -> None:
        figure, facts = render_figure("three-sines", frequency_lab.FIGURES)
        peaks = [round(max(axes.get_lines()[1].get_ydata()), 3) for axes in figure.axes]
        self.assertEqual(peaks, [0.995, 0.707, 0.096])
        self.assertIn("50Hz 잡음 0.2V → 약 0.019V (본문 10절의 0.019V)", facts)
        # 지연 = 위상 ÷ 각주파수. 느린 신호의 지연은 τ(33ms)에 가깝다
        self.assertEqual(facts[:3], ["0.5Hz: 진폭 99.5%, 출력이 32.88ms 늦다", "4.823Hz: 진폭 70.7%, 출력이 25.92ms 늦다",
                                     "50Hz: 진폭 9.6%, 출력이 4.694ms 늦다"])

    def test_highpass_mirror_and_quiz(self) -> None:
        _, facts = render_figure("lowpass-vs-highpass", frequency_lab.FIGURES)
        self.assertEqual(facts[0], "0Hz: 저역 100.0%, 고역 0.0%")
        _, quiz_facts = render_figure("resistor-moves-cutoff", frequency_lab.FIGURES)
        self.assertEqual(quiz_facts[2], "R 10kΩ: fc 1.592Hz, 50Hz 잡음 3.2% 남음, 95% 응답 299.6ms")


if __name__ == "__main__":
    unittest.main()
