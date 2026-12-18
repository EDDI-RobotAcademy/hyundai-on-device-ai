"""Lab 1 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab1-sampling-and-aliasing -v  (차시 폴더에서)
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

import adc_model  # noqa: E402
import check_sampling_exercises  # noqa: E402
import sampling_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_SAMPLING = '''
import math


def sample_period_seconds(sample_rate_hertz):
    if not math.isfinite(sample_rate_hertz) or sample_rate_hertz <= 0:
        raise ValueError("rate")
    return 1 / sample_rate_hertz


def cosine_samples(frequency_hertz, sample_rate_hertz, count):
    if not math.isfinite(frequency_hertz) or frequency_hertz < 0:
        raise ValueError("frequency")
    if not math.isfinite(sample_rate_hertz) or sample_rate_hertz <= 0:
        raise ValueError("rate")
    if type(count) is not int or count < 0:
        raise ValueError("count")
    return [math.cos(2 * math.pi * frequency_hertz * index / sample_rate_hertz) for index in range(count)]


def satisfies_nyquist(sample_rate_hertz, max_signal_hertz):
    if not math.isfinite(sample_rate_hertz) or sample_rate_hertz <= 0:
        raise ValueError("rate")
    if not math.isfinite(max_signal_hertz) or max_signal_hertz < 0:
        raise ValueError("signal")
    return sample_rate_hertz > 2 * max_signal_hertz
'''

MUTANTS = (
    ("간격 대신 속도를 돌려준다", "    return 1 / sample_rate_hertz", "    return sample_rate_hertz", "sample_period_seconds"),
    ("2π를 빠뜨린다", "math.cos(2 * math.pi * frequency_hertz * index", "math.cos(frequency_hertz * index", "cosine_samples"),
    ("n을 1부터 센다", "for index in range(count)]", "for index in range(1, count + 1)]", "cosine_samples"),
    ("bool count를 받는다", "    if type(count) is not int or count < 0:", "    if not isinstance(count, int) or count < 0:",
     "cosine_samples"),
    ("두 배와 같아도 충분하다고 본다", "    return sample_rate_hertz > 2 * max_signal_hertz",
     "    return sample_rate_hertz >= 2 * max_signal_hertz", "satisfies_nyquist"),
    ("두 배를 빠뜨린다", "    return sample_rate_hertz > 2 * max_signal_hertz", "    return sample_rate_hertz > max_signal_hertz",
     "satisfies_nyquist"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "sampling_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_sampling_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_SAMPLING)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"sample_period_seconds": (8, 8), "cosine_samples": (12, 12), "satisfies_nyquist": (9, 9)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_sampling_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_SAMPLING)
                results = checked(CORRECT_SAMPLING.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ModelTest(unittest.TestCase):
    def test_lecture_section_22_codes(self) -> None:
        codes = [adc_model.ideal_code(volts, 3.3, 12) for volts in (0.0, 0.825, 1.65, 2.475, 3.3)]
        self.assertEqual(codes, [0, 1024, 2048, 3072, 4095])
        self.assertAlmostEqual(adc_model.lsb_volts(3.3, 12) * 1000, 0.806, places=3)

    def test_saturation_and_midpoint(self) -> None:
        np.testing.assert_array_equal(adc_model.ideal_code(np.array([-0.5, 5.0]), 3.3, 12), [0, 4095])
        self.assertAlmostEqual(adc_model.midpoint_volts(2048, 3.3, 12), 2048.5 * 3.3 / 4096)
        with self.assertRaises(ValueError):
            adc_model.code_count(True)

    def test_successive_approximation_matches_floor(self) -> None:
        for volts in np.linspace(0, 3.3, 97):
            trials = adc_model.successive_approximation(float(volts), 3.3, 12)
            final = max([trial for trial, kept in trials if kept], default=0)
            self.assertEqual(final, adc_model.ideal_code(float(volts), 3.3, 12), volts)
        self.assertEqual([trial for trial, _ in adc_model.successive_approximation(1.65, 3.3, 3)], [4, 6, 5])

    def test_apparent_frequency(self) -> None:
        np.testing.assert_allclose(adc_model.apparent_frequency(np.array([2.0, 8.0, 12.0, 5.0]), 10.0), [2.0, 2.0, 2.0, 5.0])


class ReportTest(unittest.TestCase):
    def test_compare_reproduces_lecture_table(self) -> None:
        lines = sampling_lab.compare_report(2.0, 8.0, 10.0)
        self.assertEqual(lines[:6], ["t=0.0s  2Hz=+1.000  8Hz=+1.000", "t=0.1s  2Hz=+0.309  8Hz=+0.309",
                                     "t=0.2s  2Hz=-0.809  8Hz=-0.809", "t=0.3s  2Hz=-0.809  8Hz=-0.809",
                                     "t=0.4s  2Hz=+0.309  8Hz=+0.309", "t=0.5s  2Hz=+1.000  8Hz=+1.000"])
        self.assertTrue(lines[6].endswith("같다 (구별할 수 없다)"))
        self.assertTrue(sampling_lab.compare_report(2.0, 3.0, 10.0)[6].endswith("다르다"))

    def test_rate_report(self) -> None:
        lines = sampling_lab.rate_report(10.0, 8.0)
        self.assertEqual(lines[0], "Tₛ = 1 / fₛ = 1 / 10 Hz = 0.1 s (100 ms)")
        self.assertEqual(lines[3], "나이퀴스트: fₛ 10 Hz ≤ 2 × 8 Hz = 16 Hz → 부족")
        self.assertEqual(lines[4], "샘플 점에서 보이는 주파수 = 2 Hz")
        self.assertTrue(sampling_lab.rate_report(100.0, 40.0)[3].endswith("→ 충족"))

    def test_rejects_wrong_inputs(self) -> None:
        for call in (lambda: sampling_lab.rate_report(0.0), lambda: sampling_lab.rate_report(10.0, -1.0),
                     lambda: sampling_lab.compare_report(2.0, 8.0, 10.0, 0), lambda: sampling_lab.compare_report(-2.0, 8.0, 10.0)):
            with self.assertRaises(ValueError):
                call()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sampling_lab.main(["rate", "--sample-hertz", "nan"]), 2)


class FigureTest(unittest.TestCase):
    def test_three_views_and_rates(self) -> None:
        _, facts = render_figure("three-views", sampling_lab.FIGURES)
        self.assertEqual(facts[1], "3비트 = 코드 8개, 한 칸 0.4125V. 코드 4, 5, 6, 6, 5, 4, 2, 1, 1, 2")
        _, rate_facts = render_figure("sampling-rates", sampling_lab.FIGURES)
        self.assertEqual(rate_facts[0], "5Hz: 주기당 2.5개, 1초에 5개 저장")

    def test_aliasing_and_folding(self) -> None:
        _, facts = render_figure("aliasing-2-8hz", sampling_lab.FIGURES)
        self.assertTrue(facts[0].startswith("샘플 점 11개에서 두 코사인의 가장 큰 차이"))
        _, folding = render_figure("folding-and-filter", sampling_lab.FIGURES)
        self.assertEqual(folding[1:5], ["10Hz → 샘플에서 10Hz, 진폭 1 → RC 뒤 0.98", "60Hz → 샘플에서 40Hz, 진폭 1 → RC 뒤 0.63",
                                        "90Hz → 샘플에서 10Hz, 진폭 1 → RC 뒤 0.47", "140Hz → 샘플에서 40Hz, 진폭 1 → RC 뒤 0.33"])


if __name__ == "__main__":
    unittest.main()
