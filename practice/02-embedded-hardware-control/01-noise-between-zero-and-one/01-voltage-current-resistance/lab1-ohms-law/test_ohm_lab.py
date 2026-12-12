"""Lab 1 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 계산·그림 숫자가 본문과 같은지 확인한다.

실행: python3 -m unittest discover -s lab1-ohms-law -v  (차시 폴더에서)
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

import check_ohm_exercises  # noqa: E402
import ohm_lab  # noqa: E402
from circuit_check import Case, CaseStatus, ExpectedError, FunctionSpecification, check_module, close_value  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure, save_figures  # noqa: E402

CORRECT_OHM = '''
import math

PREFIX_SCALE = {"u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6}
UNIT_SPELLINGS = {"V": ("V",), "A": ("A",), "W": ("W",), "Ω": ("Ω", "ohm")}


def _finite(*values):
    for value in values:
        if not math.isfinite(value):
            raise ValueError("not finite")


def parse_quantity(text, unit_symbol):
    if unit_symbol not in UNIT_SPELLINGS:
        raise ValueError("unknown unit")
    for spelling in UNIT_SPELLINGS[unit_symbol]:
        if text.endswith(spelling):
            body = text[:-len(spelling)].strip()
            break
    else:
        raise ValueError("unit missing")
    scale = 1.0
    if body and body[-1] in PREFIX_SCALE:
        scale = PREFIX_SCALE[body[-1]]
        body = body[:-1].strip()
    number = float(body)
    _finite(number)
    return number * scale


def calculate_current_amperes(voltage_volts, resistance_ohms):
    _finite(voltage_volts, resistance_ohms)
    if resistance_ohms <= 0:
        raise ValueError("resistance")
    return voltage_volts / resistance_ohms


def calculate_voltage_volts(current_amperes, resistance_ohms):
    _finite(current_amperes, resistance_ohms)
    if resistance_ohms <= 0:
        raise ValueError("resistance")
    return current_amperes * resistance_ohms


def calculate_resistance_ohms(voltage_volts, current_amperes):
    _finite(voltage_volts, current_amperes)
    if current_amperes == 0:
        raise ValueError("open circuit")
    resistance = voltage_volts / current_amperes
    if resistance < 0:
        raise ValueError("negative")
    return resistance


def calculate_power_watts(voltage_volts, current_amperes):
    _finite(voltage_volts, current_amperes)
    return voltage_volts * current_amperes
'''

# (설명, 정답에서 바꿀 글자, 바꾼 글자, 실패해야 할 함수)
MUTANTS = (
    ("대문자 K도 접두어로 받는다", '"k": 1e3,', '"k": 1e3, "K": 1e3,', "parse_quantity"),
    ("m과 M을 구별하지 않는다", '"M": 1e6}', '"M": 1e-3}', "parse_quantity"),
    ("단위가 없어도 받는다", '        raise ValueError("unit missing")', "        body = text", "parse_quantity"),
    ("ohm 표기를 모른다", '"Ω": ("Ω", "ohm")', '"Ω": ("Ω",)', "parse_quantity"),
    ("nan을 받는다", "    number = float(body)\n    _finite(number)", "    number = float(body)", "parse_quantity"),
    ("0Ω을 받는다", "    if resistance_ohms <= 0:\n        raise ValueError(\"resistance\")\n    return voltage_volts / resistance_ohms",
     "    if resistance_ohms < 0:\n        raise ValueError(\"resistance\")\n    return voltage_volts / resistance_ohms if resistance_ohms else 0.0",
     "calculate_current_amperes"),
    ("전류를 mA로 돌려준다", "    return voltage_volts / resistance_ohms", "    return voltage_volts / resistance_ohms * 1000",
     "calculate_current_amperes"),
    ("V = I ÷ R로 쓴다", "    return current_amperes * resistance_ohms", "    return current_amperes / resistance_ohms",
     "calculate_voltage_volts"),
    ("음수 저항을 받는다", "    if resistance < 0:\n        raise ValueError(\"negative\")\n", "", "calculate_resistance_ohms"),
    ("전류 0을 0Ω으로 숨긴다", "    if current_amperes == 0:\n        raise ValueError(\"open circuit\")\n    resistance",
     "    if current_amperes == 0:\n        return 0.0\n    resistance", "calculate_resistance_ohms"),
    ("전력에서 inf를 받는다", "    _finite(voltage_volts, current_amperes)\n    return voltage_volts * current_amperes",
     "    return voltage_volts * current_amperes", "calculate_power_watts"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "ohm_exercises.py"
        path.write_text(source, encoding="utf-8")
        module = load_exercise_module(path)
        return check_module(module, check_ohm_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_OHM)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"parse_quantity": (18, 18), "calculate_current_amperes": (10, 10),
                                  "calculate_voltage_volts": (7, 7), "calculate_resistance_ohms": (7, 7),
                                  "calculate_power_watts": (5, 5)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exit_code = check_ohm_exercises.main([])
        self.assertEqual(exit_code, 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 5)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_OHM)
                report = checked(CORRECT_OHM.replace(original, mutated, 1))
                results = report[function_name]
                self.assertLess(passed_count(results), len(results))

    def test_missing_file_exits_with_2(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_ohm_exercises.main(["--file", str(HERE / "no_such_file.py")]), 2)


class CloseValueTest(unittest.TestCase):
    def test_tolerates_last_digit_but_not_unit_mistakes(self) -> None:
        self.assertTrue(close_value(3.3 / 330, 0.01))
        self.assertTrue(close_value(550, 550.0))
        self.assertFalse(close_value(10.0, 0.01))
        self.assertFalse(close_value(0.0101, 0.01))   # 1% 차이는 계산 순서 차이가 아니다
        self.assertFalse(close_value(True, 1.0))
        self.assertFalse(close_value([1.0, 2.0], (1.0, 2.0)))
        self.assertTrue(close_value((0.0033, 0.0033), (3.3 / 1000, 3.3 / 1000)))
        self.assertTrue(close_value({"R1": (5 / 3, 5 / 3000)}, {"R1": (1.6666666666666667, 0.0016666666666666668)}))
        self.assertFalse(close_value({"R1": (1.667, 0.001667)}, {"R1": (5 / 3, 5 / 3000)}))   # 반올림한 값은 다르다
        self.assertFalse(close_value({"R1": (1.0, 1.0)}, {"R1": (1.0, 1.0), "R2": (1.0, 1.0)}))
        self.assertFalse(close_value([("R1", 1.0)], {"R1": 1.0}))

    def test_expected_error_and_changed_argument(self) -> None:
        def appends(values: list) -> float:
            values.append(1.0)
            return 1.0

        specifications = (FunctionSpecification("appends", (Case(([2.0],), 1.0, arguments_after=([2.0],)),)),
                          FunctionSpecification("rejects", (Case((1,), ExpectedError(ValueError)),)))
        module = type("Module", (), {"appends": staticmethod(appends), "rejects": staticmethod(lambda value: value)})
        report = check_module(module, specifications)
        self.assertIs(report["appends"][0].status, CaseStatus.ARGUMENT_CHANGED)
        self.assertIs(report["rejects"][0].status, CaseStatus.FAIL)


def calc_lines(*arguments: str) -> list[str]:
    return ohm_lab.solve_ohms_law(ohm_lab.build_parser().parse_args(["calc", *arguments]))


class CalcTest(unittest.TestCase):
    def test_lecture_cases_a_b_c(self) -> None:
        self.assertIn("2. 계산한다: 3.3 ÷ 330 = 0.01 A", calc_lines("--volts", "3.3", "--ohms", "330"))
        self.assertIn("3. 읽기 쉬운 단위로: 0.01 A × 1000 = 10 mA", calc_lines("--volts", "3.3", "--ohms", "330"))
        case_b = calc_lines("--milliamperes", "5", "--ohms", "680")
        self.assertIn("   전류: 5 mA = 5 ÷ 1000 = 0.005 A", case_b)
        self.assertIn("2. 계산한다: 0.005 × 680 = 3.4 V", case_b)
        self.assertIn("2. 계산한다: 5 ÷ 0.01 = 500 Ω", calc_lines("--volts", "5", "--milliamperes", "10"))
        self.assertTrue(any("= 33 mW" in line for line in calc_lines("--volts", "3.3", "--kiloohms", "0.33")))

    def test_rejects_wrong_inputs(self) -> None:
        for arguments in (["--volts", "5"], ["--volts", "5", "--ohms", "0"], ["--volts", "5", "--amperes", "0"],
                          ["--volts", "5", "--amperes", "-0.01"], ["--volts", "nan", "--ohms", "330"],
                          ["--volts", "1", "--amperes", "1", "--ohms", "1"]):
            with self.subTest(arguments):
                with self.assertRaises(ValueError):
                    calc_lines(*arguments)

    def test_main_exit_codes(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ohm_lab.main(["calc", "--volts", "3.3", "--ohms", "330"]), 0)
            self.assertEqual(ohm_lab.main(["calc", "--volts", "3.3"]), 2)


class FigureTest(unittest.TestCase):
    def test_iv_lines_are_ohms_law(self) -> None:
        figure, facts = render_figure("iv-lines", ohm_lab.FIGURES)
        axes = figure.axes[0]
        slopes = sorted(round(line.get_ydata()[-1] / line.get_xdata()[-1], 3)
                        for line in axes.get_lines() if len(line.get_xdata()) > 2)
        self.assertEqual(slopes, [1.0, 3.03])
        self.assertIn("330Ω: 기울기 3.03 mA/V, 3.3V에서 10.0mA, 5V에서 15.2mA", facts)

    def test_same_voltage_and_power_numbers(self) -> None:
        _, facts = render_figure("same-voltage", ohm_lab.FIGURES)
        self.assertIn("330Ω → 660Ω: 저항 ×2, 전류 10.0 → 5.0mA (×1/2)", facts)
        figure, facts = render_figure("resistor-power", ohm_lab.FIGURES)
        self.assertIn("330Ω: 3.3V에서 33.0mW, 5V에서 75.8mW, 0.25W에 닿는 전압 9.08V", facts)
        self.assertIn("100Ω: 3.3V에서 108.9mW, 5V에서 250.0mW, 0.25W에 닿는 전압 5.00V", facts)

    def test_unit_slips_are_factors_of_1000(self) -> None:
        figure, facts = render_figure("unit-slips", ohm_lab.FIGURES)
        widths = [patch.get_width() for patch in figure.axes[0].patches]
        self.assertEqual([round(width, 6) for width in widths], [10.0, 10000.0, 10000.0, 0.01])
        self.assertEqual(figure.axes[0].get_xscale(), "log")

    def test_quiz_answer(self) -> None:
        _, facts = render_figure("quiz", ohm_lab.FIGURES)
        self.assertEqual(facts[0], "정답: 20mA = 0.02A (③)")
        self.assertIn("보기 300mA는 정답의 15배", facts)

    def test_save_rejects_unknown_name_before_creating_folder(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "figures"
            with self.assertRaises(ValueError):
                save_figures(["iv-lines", "no-such"], output, ohm_lab.FIGURES)
            self.assertFalse(output.exists())
            text = save_figures(["all"], output, ohm_lab.FIGURES)
            self.assertEqual(sorted(path.name for path in output.iterdir()),
                             sorted(f"{name}.png" for name in ohm_lab.FIGURES))
            self.assertIn("[quiz] 본문 22절", text)


if __name__ == "__main__":
    unittest.main()
