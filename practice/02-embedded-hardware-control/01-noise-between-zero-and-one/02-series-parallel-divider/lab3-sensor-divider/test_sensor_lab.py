"""Lab 3 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 센서 사슬 계산·그림 숫자를 확인한다.

실행: python3 -m unittest discover -s lab3-sensor-divider -v  (차시 폴더에서)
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

import check_sensor_exercises  # noqa: E402
import sensor_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402
from sensor_model import SensorPosition, light_sensor_ohms, thermistor_celsius, thermistor_ohms  # noqa: E402

CORRECT_SENSOR = '''
import math

from sensor_model import SensorPosition


def _require_adc(reference_volts, resolution_bits):
    if type(resolution_bits) is not int or not 1 <= resolution_bits <= 24:
        raise ValueError("bits")
    if not math.isfinite(reference_volts) or reference_volts <= 0:
        raise ValueError("reference")


def adc_code(voltage_volts, reference_volts, resolution_bits):
    _require_adc(reference_volts, resolution_bits)
    if not math.isfinite(voltage_volts):
        raise ValueError("voltage")
    levels = 2 ** resolution_bits
    code = math.floor(voltage_volts / reference_volts * levels)
    return min(max(code, 0), levels - 1)


def code_to_volts(code, reference_volts, resolution_bits):
    _require_adc(reference_volts, resolution_bits)
    if type(code) is not int or not 0 <= code < 2 ** resolution_bits:
        raise ValueError("code")
    return code * reference_volts / 2 ** resolution_bits


def sensor_resistance_ohms(output_volts, input_volts, fixed_ohms, position):
    if not isinstance(position, SensorPosition):
        raise ValueError("position")
    for value in (output_volts, input_volts, fixed_ohms):
        if not math.isfinite(value):
            raise ValueError("not finite")
    if fixed_ohms <= 0 or not 0 < output_volts < input_volts:
        raise ValueError("range")
    if position is SensorPosition.BOTTOM:
        return fixed_ohms * output_volts / (input_volts - output_volts)
    return fixed_ohms * (input_volts - output_volts) / output_volts
'''

MUTANTS = (
    ("반올림", "    code = math.floor(voltage_volts / reference_volts * levels)",
     "    code = round(voltage_volts / reference_volts * levels)", "adc_code"),
    ("자르지 않는다", "    return min(max(code, 0), levels - 1)", "    return code", "adc_code"),
    ("2^bits - 1로 나눈다", "    code = math.floor(voltage_volts / reference_volts * levels)",
     "    code = math.floor(voltage_volts / reference_volts * (levels - 1))", "adc_code"),
    ("bool 비트를 받는다", "    if type(resolution_bits) is not int", "    if not isinstance(resolution_bits, int)", "adc_code"),
    ("범위 밖 숫자를 받는다", "or not 0 <= code < 2 ** resolution_bits:", "or code < 0:", "code_to_volts"),
    ("위치를 무시한다", "    if position is SensorPosition.BOTTOM:\n", "    if True:\n", "sensor_resistance_ohms"),
    ("양 끝 전압을 받는다", "not 0 < output_volts < input_volts:", "not 0 <= output_volts <= input_volts:",
     "sensor_resistance_ohms"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "sensor_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_sensor_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_SENSOR)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"adc_code": (15, 15), "code_to_volts": (10, 10), "sensor_resistance_ohms": (11, 11)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_sensor_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_SENSOR)
                results = checked(CORRECT_SENSOR.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ModelTest(unittest.TestCase):
    def test_thermistor_model_is_invertible(self) -> None:
        self.assertAlmostEqual(float(thermistor_ohms(25.0)), 10000.0)
        for celsius in (-20.0, 0.0, 37.5, 100.0):
            with self.subTest(celsius=celsius):
                self.assertAlmostEqual(thermistor_celsius(float(thermistor_ohms(celsius))), celsius, places=9)
        self.assertGreater(float(thermistor_ohms(0.0)), float(thermistor_ohms(50.0)))   # NTC
        self.assertGreater(float(light_sensor_ohms(1.0)), float(light_sensor_ohms(1000.0)))
        with self.assertRaises(ValueError):
            thermistor_celsius(0.0)

    def test_adc_matches_exercise_rule(self) -> None:
        self.assertEqual(list(sensor_lab.ideal_adc_codes([-1.0, 0.0, 1.65, 3.3, 9.0], 3.3, 10)), [0, 0, 512, 1023, 1023])


class ReportTest(unittest.TestCase):
    def test_chain_at_reference_temperature(self) -> None:
        lines = sensor_lab.chain_report(25.0)
        self.assertEqual(lines[2], "3. 10비트 ADC 숫자 = floor(1.65 ÷ 3.3 × 1024) = 512 (한 칸 3.223 mV)")
        self.assertEqual(lines[4], "5. 실제와의 차이 +0.00°C (ADC 칸 크기 때문. 센서·저항 오차는 아직 없다)")

    def test_fewer_bits_give_larger_error(self) -> None:
        coarse = sensor_lab.chain_report(90.0, bits=8)
        self.assertEqual(coarse[-1], "5. 실제와의 차이 +1.47°C (ADC 칸 크기 때문. 센서·저항 오차는 아직 없다)")
        fine = sensor_lab.chain_report(90.0, bits=12)
        self.assertLess(abs(float(fine[-1].split()[3].rstrip("°C"))), 1.47)

    def test_code_at_rail_cannot_be_interpreted(self) -> None:
        lines = sensor_lab.chain_report(100.0, bits=1)
        self.assertTrue(lines[-1].startswith("4. 숫자 0 → 0 V: 해석 불가"))

    def test_rejects_wrong_inputs(self) -> None:
        for arguments in ({"celsius": 150.0}, {"celsius": float("nan")}, {"celsius": 25.0, "bits": 0},
                          {"celsius": 25.0, "fixed_ohms": -1.0}):
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                sensor_lab.chain_report(**arguments)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sensor_lab.main(["chain", "--celsius", "200"]), 2)


class FigureTest(unittest.TestCase):
    def test_signal_chain_facts(self) -> None:
        _, facts = render_figure("signal-chain", sensor_lab.FIGURES)
        self.assertEqual(facts[1], "25°C: 10000Ω → 1.650V → 숫자 512 (한 칸 ≈ 0.09°C)")

    def test_position_reverses_direction(self) -> None:
        figure, facts = render_figure("sensor-position", sensor_lab.FIGURES)
        bottom, top = figure.axes[0].get_lines()[:2]
        self.assertLess(bottom.get_ydata()[-1], bottom.get_ydata()[0])
        self.assertGreater(top.get_ydata()[-1], top.get_ydata()[0])
        self.assertEqual(facts[:2], ["센서 bottom: 0°C 2.54V → 50°C 0.87V (내려간다)", "센서 top: 0°C 0.76V → 50°C 2.43V (올라간다)"])

    def test_fixed_resistor_and_adc_steps(self) -> None:
        _, facts = render_figure("fixed-resistor-choice", sensor_lab.FIGURES)
        self.assertEqual(facts[1], "고정 10kΩ: 1 lux 0.55V → 1000 lux 3.17V (폭 2.62V)")
        _, adc_facts = render_figure("adc-staircase", sensor_lab.FIGURES)
        self.assertEqual(adc_facts[3], "10비트: 1024칸, 한 칸 3.223 mV (숫자로 되돌린 전압은 최대 한 칸까지 낮다)")


if __name__ == "__main__":
    unittest.main()
