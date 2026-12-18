"""Lab 4 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab4-code-to-measurement -v  (차시 폴더에서)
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

import check_measurement_exercises  # noqa: E402
import measurement_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_MEASUREMENT = '''
import math


def _require_count(value, minimum):
    if type(value) is not int or value < minimum:
        raise ValueError("count")


def _require_positive(value):
    if not math.isfinite(value) or value <= 0:
        raise ValueError("positive")


def volts_to_celsius(volts, zero_celsius_volts, volts_per_celsius):
    if not math.isfinite(volts) or not math.isfinite(zero_celsius_volts):
        raise ValueError("volts")
    _require_positive(volts_per_celsius)
    return (volts - zero_celsius_volts) / volts_per_celsius


def raw_bits_per_second(channels, sample_rate_hertz, bits_per_sample):
    _require_count(channels, 1)
    _require_count(bits_per_sample, 1)
    _require_positive(sample_rate_hertz)
    return channels * sample_rate_hertz * bits_per_sample


def stored_bytes(channels, sample_rate_hertz, seconds, bytes_per_sample, timestamp_bytes):
    _require_count(channels, 1)
    _require_count(bytes_per_sample, 1)
    _require_count(timestamp_bytes, 0)
    _require_positive(sample_rate_hertz)
    _require_positive(seconds)
    return sample_rate_hertz * seconds * (channels * bytes_per_sample + timestamp_bytes)
'''

MUTANTS = (
    ("0°C 전압을 빼지 않는다", "    return (volts - zero_celsius_volts) / volts_per_celsius", "    return volts / volts_per_celsius",
     "volts_to_celsius"),
    ("기울기를 곱한다", "    return (volts - zero_celsius_volts) / volts_per_celsius",
     "    return (volts - zero_celsius_volts) * volts_per_celsius", "volts_to_celsius"),
    ("바이트로 돌려준다", "    return channels * sample_rate_hertz * bits_per_sample",
     "    return channels * sample_rate_hertz * bits_per_sample / 8", "raw_bits_per_second"),
    ("채널을 빠뜨린다", "    return channels * sample_rate_hertz * bits_per_sample", "    return sample_rate_hertz * bits_per_sample",
     "raw_bits_per_second"),
    ("타임스탬프를 채널마다", "(channels * bytes_per_sample + timestamp_bytes)", "channels * (bytes_per_sample + timestamp_bytes)",
     "stored_bytes"),
    ("타임스탬프를 무시한다", "(channels * bytes_per_sample + timestamp_bytes)", "(channels * bytes_per_sample)", "stored_bytes"),
    ("bool 채널을 받는다", "    if type(value) is not int or value < minimum:", "    if not isinstance(value, int) or value < minimum:",
     "raw_bits_per_second"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "measurement_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_measurement_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_MEASUREMENT)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"volts_to_celsius": (9, 9), "raw_bits_per_second": (10, 10), "stored_bytes": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_measurement_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_MEASUREMENT)
                results = checked(CORRECT_MEASUREMENT.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ReportTest(unittest.TestCase):
    def test_temperature_report(self) -> None:
        lines = measurement_lab.temperature_report(930)
        self.assertEqual(lines[1], "② 전압 ≈ (930 + 0.5) × 0.8057 mV = 0.7497 V")
        self.assertEqual(lines[2], "③ 온도 = (0.7497 - 0.5) / 0.01 = 24.97 °C")
        self.assertEqual(lines[3], "1 LSB = 0.806 mV = 0.081 °C")
        self.assertIn("범위 끝 코드", measurement_lab.temperature_report(4095)[4])

    def test_budget_report(self) -> None:
        lines = measurement_lab.budget_report(1, 1000.0, 12)
        self.assertEqual(lines[0], "원시: 1채널 × 1000 샘플/s × 12비트 = 12000 bit/s = 1500 B/s")
        self.assertEqual(lines[1], "저장: 1000 × (1 × 2 B + 타임스탬프 0 B) = 2000 B/s (원시의 1.33배)")
        self.assertEqual(measurement_lab.budget_report(1, 1000.0, 12, timestamp_bytes=8)[2], "1초 동안 10000 B, 하루 864.0 MB")
        # 타임스탬프는 시각마다 하나: 4채널이면 4 × 2 B + 8 B = 16 B
        self.assertEqual(measurement_lab.budget_report(4, 1000.0, 12, timestamp_bytes=8)[1],
                         "저장: 1000 × (4 × 2 B + 타임스탬프 8 B) = 16000 B/s (원시의 2.67배)")

    def test_rejects_wrong_inputs(self) -> None:
        for call in (lambda: measurement_lab.temperature_report(4096), lambda: measurement_lab.temperature_report(10, volts_per_celsius=0.0),
                     lambda: measurement_lab.budget_report(0, 1000.0, 12), lambda: measurement_lab.budget_report(1, 1000.0, 12, storage_bytes=1)):
            with self.assertRaises(ValueError):
                call()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(measurement_lab.main(["budget", "--channels", "1", "--sample-hertz", "-1", "--bits", "12"]), 2)


class FigureTest(unittest.TestCase):
    def test_temperature_and_mismatch(self) -> None:
        _, facts = render_figure("temperature-chain", measurement_lab.FIGURES)
        self.assertEqual(facts[:4], ["8비트: 1 LSB = 1.289°C", "10비트: 1 LSB = 0.322°C", "12비트: 1 LSB = 0.081°C",
                                     "25°C → 0.75V → 12비트 코드 930 → 0.7497V → 24.97°C"])
        figure, mismatch = render_figure("reference-mismatch", measurement_lab.FIGURES)
        self.assertEqual(mismatch[1], "실제 25°C → 코드 1024 → 3.3V로 계산하면 32.5°C (+7.5°C)")
        right_line, wrong_line = figure.axes[0].get_lines()[:2]
        self.assertLess(max(abs(right_line.get_ydata())), 0.1)               # 실제 범위로 계산하면 양자화 오차만 남는다
        self.assertAlmostEqual(float(wrong_line.get_ydata()[-1]), 15.0, delta=0.1)   # 100°C에서 +15°C

    def test_budget_and_battery(self) -> None:
        _, facts = render_figure("data-budget", measurement_lab.FIGURES)
        self.assertEqual(facts[0], "1 ch, 1 kHz, 12-bit raw: 1500 B/s, 하루 129.6 MB")
        _, battery = render_figure("battery-dip", measurement_lab.FIGURES)
        self.assertEqual(battery[:3], ["1Hz: 강하 안에 든 샘플 0개, 시작 시각이 무작위라면 잡을 확률 3%",
                                       "10Hz: 강하 안에 든 샘플 0개, 시작 시각이 무작위라면 잡을 확률 30%",
                                       "100Hz: 강하 안에 든 샘플 3개, 시작 시각이 무작위라면 잡을 확률 100%"])


if __name__ == "__main__":
    unittest.main()
