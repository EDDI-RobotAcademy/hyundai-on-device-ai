"""Lab 2 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab2-quantization-and-lsb -v  (차시 폴더에서)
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

import check_quantization_exercises  # noqa: E402
import quantization_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_QUANTIZATION = '''
import math


def _require(reference_volts, bits):
    if type(bits) is not int or not 1 <= bits <= 24:
        raise ValueError("bits")
    if not math.isfinite(reference_volts) or reference_volts <= 0:
        raise ValueError("reference")


def lsb_volts(reference_volts, bits):
    _require(reference_volts, bits)
    return reference_volts / 2 ** bits


def adc_code(volts, reference_volts, bits):
    _require(reference_volts, bits)
    if not math.isfinite(volts):
        raise ValueError("volts")
    code = math.floor(volts / lsb_volts(reference_volts, bits))
    return max(0, min(code, 2 ** bits - 1))


def code_midpoint_volts(code, reference_volts, bits):
    _require(reference_volts, bits)
    if type(code) is not int or not 0 <= code < 2 ** bits:
        raise ValueError("code")
    return (code + 0.5) * lsb_volts(reference_volts, bits)


def successive_approximation_codes(volts, reference_volts, bits):
    _require(reference_volts, bits)
    if not math.isfinite(volts):
        raise ValueError("volts")
    step = lsb_volts(reference_volts, bits)
    code = 0
    trials = []
    for bit in reversed(range(bits)):
        trial = code | (1 << bit)
        if volts >= trial * step:
            code = trial
        trials.append(trial)
    return trials
'''

MUTANTS = (
    ("2^bits - 1로 나눈다", "    return reference_volts / 2 ** bits", "    return reference_volts / (2 ** bits - 1)", "lsb_volts"),
    ("bool bits를 받는다", "    if type(bits) is not int or not 1 <= bits <= 24:", "    if not isinstance(bits, int) or not 1 <= bits <= 24:",
     "lsb_volts"),
    ("최대 코드를 4096으로", "    return max(0, min(code, 2 ** bits - 1))", "    return max(0, min(code, 2 ** bits))", "adc_code"),
    ("반올림한다", "    code = math.floor(volts / lsb_volts(reference_volts, bits))",
     "    code = round(volts / lsb_volts(reference_volts, bits))", "adc_code"),
    ("음수를 막지 않는다", "    return max(0, min(code, 2 ** bits - 1))", "    return min(code, 2 ** bits - 1)", "adc_code"),
    ("구간의 아래 끝을 돌려준다", "    return (code + 0.5) * lsb_volts(reference_volts, bits)",
     "    return code * lsb_volts(reference_volts, bits)", "code_midpoint_volts"),
    ("최대 코드 + 1을 받는다", "not 0 <= code < 2 ** bits:", "not 0 <= code <= 2 ** bits:", "code_midpoint_volts"),
    ("남긴 코드만 돌려준다", "        trials.append(trial)\n", "        trials.append(code)\n", "successive_approximation_codes"),
    ("작은 비트부터", "    for bit in reversed(range(bits)):", "    for bit in range(bits):", "successive_approximation_codes"),
    ("같을 때 버린다", "        if volts >= trial * step:", "        if volts > trial * step:", "successive_approximation_codes"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "quantization_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_quantization_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_QUANTIZATION)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"lsb_volts": (10, 10), "adc_code": (13, 13), "code_midpoint_volts": (9, 9),
                                  "successive_approximation_codes": (9, 9)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_quantization_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 4)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_QUANTIZATION)
                results = checked(CORRECT_QUANTIZATION.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ReportTest(unittest.TestCase):
    def test_lecture_section_22_output(self) -> None:
        lines = quantization_lab.convert_report([0.0, 0.825, 1.65, 2.475, 3.3])
        self.assertEqual([line[:13] for line in lines[1:6]],
                         ["0.000 V →   0", "0.825 V →1024", "1.650 V →2048", "2.475 V →3072", "3.300 V →4095"])
        self.assertEqual(lines[-1], "1 LSB = 0.806 mV")
        self.assertIn("포화", lines[5])
        self.assertIn("(+0.50 LSB)", lines[3])

    def test_sar_lines(self) -> None:
        lines = quantization_lab.convert_report([1.65], bits=3, show_sar=True)
        self.assertEqual(lines[2], "    SAR 비교: 4✓ → 6✗ → 5✗")

    def test_rejects_wrong_inputs(self) -> None:
        for call in (lambda: quantization_lab.convert_report([]), lambda: quantization_lab.convert_report([float("nan")]),
                     lambda: quantization_lab.convert_report([1.0], bits=0), lambda: quantization_lab.convert_report([1.0], 0.0)):
            with self.assertRaises(ValueError):
                call()
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(quantization_lab.main(["convert", "--volts", "1", "--bits", "30"]), 2)


class FigureTest(unittest.TestCase):
    def test_lsb_table(self) -> None:
        _, facts = render_figure("lsb-by-bits", quantization_lab.FIGURES)
        self.assertEqual(facts[:4], ["8비트: 256단계, 1 LSB 12.891mV", "10비트: 1024단계, 1 LSB 3.223mV",
                                     "12비트: 4096단계, 1 LSB 0.806mV", "16비트: 65536단계, 1 LSB 0.050mV"])

    def test_error_and_sar(self) -> None:
        _, facts = render_figure("quantization-error", quantization_lab.FIGURES)
        self.assertEqual(facts[0], "3비트 1 LSB = 0.4125V. 오차는 -0.50 ~ +0.50 LSB 사이의 톱니")
        _, sar_facts = render_figure("sar-search", quantization_lab.FIGURES)
        self.assertEqual(sar_facts[0], "1.0V를 8비트로: 시험 코드 128✗, 64✓, 96✗, 80✗, 72✓, 76✓, 78✗, 77✓")
        self.assertEqual(sar_facts[1], "8번 비교 뒤 코드 77 (내림 계산 77과 같다)")

    def test_reference_and_staircase(self) -> None:
        _, facts = render_figure("reference-changes-code", quantization_lab.FIGURES)
        self.assertEqual(facts[:4], ["1.65V, 범위 0~3.3V → 코드 2048", "1.65V, 범위 0~3V → 코드 2252",
                                     "코드 2048을 범위 0~3.3V로 해석 → 1.650V", "코드 2048을 범위 0~3V로 해석 → 1.500V"])
        _, stair_facts = render_figure("staircase-3-vs-8", quantization_lab.FIGURES)
        self.assertEqual(stair_facts[:2], ["3비트: 코드 8개, 한 칸 412.5mV", "8비트: 코드 256개, 한 칸 12.89mV"])


if __name__ == "__main__":
    unittest.main()
