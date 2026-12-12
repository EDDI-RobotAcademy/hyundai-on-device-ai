"""Lab 4 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab4-sampling-and-design -v  (차시 폴더에서)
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

import check_sampling_exercises  # noqa: E402
import sampling_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from design_model import FilterVerdict  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_SAMPLING = '''
import math

from design_model import FilterVerdict


def alias_frequency_hertz(signal_hertz, sample_rate_hertz):
    if not math.isfinite(signal_hertz) or not math.isfinite(sample_rate_hertz):
        raise ValueError("not finite")
    if signal_hertz < 0 or sample_rate_hertz <= 0:
        raise ValueError("range")
    return abs(signal_hertz - sample_rate_hertz * round(signal_hertz / sample_rate_hertz))


def time_constant_window_seconds(deadline_seconds, settle_fraction, noise_hertz, max_noise_ratio):
    for value in (deadline_seconds, settle_fraction, noise_hertz, max_noise_ratio):
        if not math.isfinite(value):
            raise ValueError("not finite")
    if deadline_seconds <= 0 or noise_hertz <= 0:
        raise ValueError("positive")
    if not 0 < settle_fraction < 1 or not 0 < max_noise_ratio < 1:
        raise ValueError("ratio")
    minimum = math.sqrt(1 / max_noise_ratio ** 2 - 1) / (2 * math.pi * noise_hertz)
    maximum = deadline_seconds / -math.log(1 - settle_fraction)
    return (minimum, maximum)


def judge_filter_design(time_constant_seconds, deadline_seconds, settle_fraction, noise_hertz, max_noise_ratio):
    if not math.isfinite(time_constant_seconds) or time_constant_seconds <= 0:
        raise ValueError("tau")
    minimum, maximum = time_constant_window_seconds(deadline_seconds, settle_fraction, noise_hertz, max_noise_ratio)
    quiet_enough = time_constant_seconds >= minimum
    fast_enough = time_constant_seconds <= maximum
    if quiet_enough and fast_enough:
        return FilterVerdict.MEETS_BOTH
    if quiet_enough:
        return FilterVerdict.TOO_SLOW
    if fast_enough:
        return FilterVerdict.TOO_LITTLE_NOISE_REDUCTION
    return FilterVerdict.NEITHER
'''

MUTANTS = (
    ("나머지만 쓴다", "    return abs(signal_hertz - sample_rate_hertz * round(signal_hertz / sample_rate_hertz))",
     "    return signal_hertz % sample_rate_hertz", "alias_frequency_hertz"),
    ("접지 않는다", "    return abs(signal_hertz - sample_rate_hertz * round(signal_hertz / sample_rate_hertz))",
     "    return abs(signal_hertz - sample_rate_hertz * math.floor(signal_hertz / sample_rate_hertz))", "alias_frequency_hertz"),
    ("2π를 빠뜨린다", "    minimum = math.sqrt(1 / max_noise_ratio ** 2 - 1) / (2 * math.pi * noise_hertz)",
     "    minimum = math.sqrt(1 / max_noise_ratio ** 2 - 1) / noise_hertz", "time_constant_window_seconds"),
    ("마감을 3τ로 고정", "    maximum = deadline_seconds / -math.log(1 - settle_fraction)", "    maximum = deadline_seconds / 3",
     "time_constant_window_seconds"),
    ("비율 범위를 확인하지 않는다", "    if not 0 < settle_fraction < 1 or not 0 < max_noise_ratio < 1:\n        raise ValueError(\"ratio\")\n",
     "", "time_constant_window_seconds"),
    ("느림과 잡음을 바꾼다", "        return FilterVerdict.TOO_SLOW\n    if fast_enough:\n        return FilterVerdict.TOO_LITTLE_NOISE_REDUCTION",
     "        return FilterVerdict.TOO_LITTLE_NOISE_REDUCTION\n    if fast_enough:\n        return FilterVerdict.TOO_SLOW",
     "judge_filter_design"),
    ("NEITHER를 빠뜨린다", "    return FilterVerdict.NEITHER", "    return FilterVerdict.TOO_SLOW", "judge_filter_design"),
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
        self.assertEqual(counts, {"alias_frequency_hertz": (11, 11), "time_constant_window_seconds": (9, 9),
                                  "judge_filter_design": (10, 10)})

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


class ReportTest(unittest.TestCase):
    def test_alias_report(self) -> None:
        lines = sampling_lab.alias_report(9.0, 10.0)
        self.assertEqual(lines[1], "9 Hz 신호가 샘플 점에서는 1 Hz로 보인다")
        self.assertTrue(lines[2].startswith("→ 에일리어싱"))
        self.assertTrue(sampling_lab.alias_report(3.0, 10.0)[2].startswith("→ 나이퀴스트 주파수 이하"))

    def test_design_reports(self) -> None:
        monitor = sampling_lab.design_report(1000, 95, 50, 10, microfarads=10)
        self.assertEqual(monitor[2], "가능한 τ 범위: 31.67 ~ 333.8 ms")
        self.assertEqual(monitor[3], "C = 10 µF이면 R = 3167.14 ~ 33380.8 Ω")
        self.assertEqual(monitor[-1], "본문의 3.3kΩ·10µF (τ 33ms): meets_both")
        protection = sampling_lab.design_report(20, 95, 50, 10)
        self.assertTrue(protection[2].startswith("판정: 두 조건을 함께 만족하는 1차 RC의 τ가 없다"))
        self.assertEqual(protection[-1], "본문의 3.3kΩ·10µF (τ 33ms): too_slow")

    def test_verdicts(self) -> None:
        self.assertIs(sampling_lab.verdict_of(0.02, 0.0317, 0.0067), FilterVerdict.NEITHER)
        self.assertIs(sampling_lab.verdict_of(0.005, 0.0317, 0.0067), FilterVerdict.TOO_LITTLE_NOISE_REDUCTION)

    def test_rejects_wrong_inputs(self) -> None:
        for arguments in ((0, 95, 50, 10), (20, 100, 50, 10), (20, 95, 0, 10), (20, 95, 50, 100)):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                sampling_lab.design_report(*arguments)
        with self.assertRaises(ValueError):
            sampling_lab.alias_report(-1.0, 10.0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sampling_lab.main(["alias", "--signal-hertz", "9", "--sample-hertz", "0"]), 2)


class FigureTest(unittest.TestCase):
    def test_aliasing_and_map(self) -> None:
        _, facts = render_figure("aliasing-9hz", sampling_lab.FIGURES)
        self.assertEqual(facts[:2], ["9Hz를 10Hz로 샘플링: 1Hz로 보인다", "9Hz를 100Hz로 샘플링: 9Hz로 보인다"])
        _, map_facts = render_figure("alias-map", sampling_lab.FIGURES)
        self.assertEqual(map_facts[:5], ["3Hz → 3Hz", "9Hz → 1Hz", "11Hz → 1Hz", "19Hz → 1Hz", "21Hz → 1Hz"])

    def test_anti_aliasing_order_matters(self) -> None:
        _, facts = render_figure("anti-aliasing", sampling_lab.FIGURES)
        self.assertTrue(facts[0].startswith("RC 없이 샘플링: ±0.240V"))
        self.assertTrue(facts[1].startswith("샘플 뒤 이동평균(10개 = 0.2초): ±0.225V"))
        self.assertTrue(facts[2].startswith("ADC 앞 RC: ±0.024V"))

    def test_design_window(self) -> None:
        _, facts = render_figure("design-window", sampling_lab.FIGURES)
        self.assertEqual(facts[:2], ["temperature monitor: 95 % within 1 s: 가능한 τ 31.67 ~ 333.8ms, τ 33ms 판정 meets_both",
                                     "protection: 95 % within 20 ms: 가능한 τ 없음, τ 33ms 판정 too_slow"])


if __name__ == "__main__":
    unittest.main()
