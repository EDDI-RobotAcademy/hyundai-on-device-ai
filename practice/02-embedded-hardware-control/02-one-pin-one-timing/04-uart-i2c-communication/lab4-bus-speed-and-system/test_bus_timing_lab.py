"""Lab 4 도구 테스트: 점검기, 상승 시간·풀업 범위, 오버헤드 비트 수, 버스 사용률, 시스템 예산, 핀 번호, 바이트 해석, 그림·창.

실행: python3 -m unittest discover -s lab4-bus-speed-and-system -v  (차시 폴더에서)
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

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bus_timing_lab as lab  # noqa: E402
import check_bus_exercises  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_BUS = '''
import math


def require_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not value > 0:
        raise ValueError("positive number")


def require_count(value, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError("integer range")


def rise_time_ns(pull_up_ohms, capacitance_pf):
    require_number(pull_up_ohms)
    require_number(capacitance_pf)
    return math.log(0.7 / 0.3) * pull_up_ohms * capacitance_pf * 1e-12 / 1e-9


def i2c_read_bits(byte_count):
    require_count(byte_count, 1, 10**9)
    return 3 + 9 * (3 + byte_count)


def combine_signed_16(high_byte, low_byte):
    require_count(high_byte, 0, 255)
    require_count(low_byte, 0, 255)
    value = high_byte * 256 + low_byte
    return value - 65536 if value >= 32768 else value
'''

MUTANTS = (
    ("반올림한 상수", "math.log(0.7 / 0.3)", "0.85", "rise_time_ns"),
    ("pF를 그대로 F로", "* capacitance_pf * 1e-12 / 1e-9", "* capacitance_pf / 1e-9", "rise_time_ns"),
    ("시정수 RC만", "math.log(0.7 / 0.3) * ", "", "rise_time_ns"),
    ("ACK를 빼고 센다", "return 3 + 9 * (3 + byte_count)", "return 3 + 8 * (3 + byte_count)", "i2c_read_bits"),
    ("Repeated START 없이", "return 3 + 9 * (3 + byte_count)", "return 2 + 9 * (3 + byte_count)", "i2c_read_bits"),
    ("부호 없이", "return value - 65536 if value >= 32768 else value", "return value", "combine_signed_16"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "bus_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_bus_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_BUS)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"rise_time_ns": (10, 10), "i2c_read_bits": (10, 10), "combine_signed_16": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_bus_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_BUS)
                results = checked(CORRECT_BUS.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class ElectricalTest(unittest.TestCase):
    def test_rise_time_and_clock_check(self) -> None:
        self.assertAlmostEqual(lab.RISE_FACTOR, 0.8473, places=4)
        self.assertAlmostEqual(lab.rise_time(4.7e3, 100e-12), 398.23e-9, delta=0.01e-9)
        slow = lab.clock_check(10e3, 200e-12, 400e3)
        self.assertFalse(slow.reaches_high())
        self.assertFalse(slow.within_rise_limit())
        self.assertTrue(lab.clock_check(10e3, 200e-12, 100e3).reaches_high())          # 100kHz에서는 닿지만 한계는 넘는다
        self.assertFalse(lab.clock_check(10e3, 200e-12, 100e3).within_rise_limit())
        self.assertIsNone(lab.clock_check(2.2e3, 100e-12, 1e6).within_rise_limit())
        borderline = lab.clock_check(10e3, 120e-12, 400e3)          # t_r 1017ns < HIGH 1250ns < 0.7 VDD까지 1445ns
        self.assertLess(borderline.rise, borderline.high_time)
        self.assertFalse(borderline.reaches_high())
        voltage_at_rise_end = lab.SUPPLY_VOLTS * (1 - math.exp(-lab.time_to_fraction(0.7, 1e3, 1e-9) / 1e-6))
        self.assertAlmostEqual(voltage_at_rise_end, 0.7 * lab.SUPPLY_VOLTS)

    def test_pull_up_window(self) -> None:
        self.assertAlmostEqual(lab.minimum_pull_up(), 966.67, places=1)
        self.assertAlmostEqual(lab.maximum_pull_up(100e-12, 400e3), 3540.7, places=0)
        self.assertAlmostEqual(lab.parallel_ohms([10e3, 10e3]), 5e3)
        with self.assertRaises(ValueError):
            lab.maximum_pull_up(100e-12, 1e6)


class TrafficTest(unittest.TestCase):
    def test_overhead_and_times(self) -> None:
        self.assertEqual([row.total() for row in lab.overhead_rows()], [39, 156, 70])
        self.assertAlmostEqual(lab.i2c_read_time(14, 400e3), 390e-6)
        self.assertAlmostEqual(lab.i2c_read_time(14, 100e3), 1.56e-3)
        self.assertAlmostEqual(lab.uart_message_time(7, 9600), 7.2917e-3, places=6)
        self.assertAlmostEqual(lab.bus_utilization(1000, 14, 100e3), 1.56)

    def test_system_budget(self) -> None:
        fast = lab.system_stages(400e3, 115200)
        self.assertAlmostEqual(sum(stage.longest for stage in fast), 13.1976e-3, places=6)
        slow = lab.system_stages(100e3, 9600)
        self.assertAlmostEqual(sum(stage.longest for stage in slow), 21.0517e-3, places=6)
        self.assertIn("최대 13.2 ms", lab.system_report()[1])

    def test_pins_and_interpretation(self) -> None:
        self.assertEqual([lab.physical_pin(gpio) for gpio in (2, 3, 14, 15, 18)], [3, 5, 8, 10, 12])
        self.assertEqual(lab.HEADER_PINS[2], "5V")
        self.assertEqual(sorted(lab.HEADER_PINS), list(range(1, 41)))
        with self.assertRaises(ValueError):
            lab.physical_pin(28)
        self.assertEqual(lab.combine_signed_16(0xC0, 0x00), -16384)
        self.assertIn("49152 → +3.0000 g", lab.interpret_report(0xC0, 0x00)[3])

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["rise-time", "--pull-up-ohms", "4700", "--capacitance-pf", "100", "200"]), 2)
            self.assertEqual(lab.main(["rise-time", "--pull-up-ohms", "0", "--capacitance-pf", "100"]), 2)
            self.assertEqual(lab.main(["pull-up", "--module-pull-up-ohms", "-1"]), 2)
            self.assertEqual(lab.main(["rate", "--read-hertz", "0"]), 2)
            self.assertEqual(lab.main(["interpret", "--high", "0x100"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, rise = render_figure("rise-time-comparison", lab.FIGURES)
        self.assertIn("못 닿음", rise[2])
        _, budget = render_figure("system-latency-budget", lab.FIGURES)
        self.assertIn("최대 13.2 ms", budget[0])
        _, pins = render_figure("pi-header-pins", lab.FIGURES)
        self.assertIn("물리 핀 3", pins[1])
        for name in ("pull-up-window", "protocol-overhead", "bus-utilization"):
            render_figure(name, lab.FIGURES)

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 1, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        lines = explorer.readout_lines()
        self.assertIn("t_r      398 ns", lines)
        self.assertIn("Limit Fm  300 ns: over", lines)
        explorer.sliders["pull-up-kilohms"].set_val(10.0)
        explorer.sliders["capacitance-pf"].set_val(200.0)
        self.assertIn("NEVER reaches HIGH", explorer.readout_lines())
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_system_scene)
        self.assertIn("wait for next sensor sample", scene.show_frame(0)[0])
        last = scene.show_frame(lab.ANIMATION_FRAMES - 1)
        self.assertIn("PWM output updated", last[0])
        self.assertIn("total 9 ms", last[1])
        slow = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_system_scene,
                              {"i2c-kilohertz": 100.0, "uart-baud": 9600.0})
        self.assertIn("total 17 ms", slow.show_frame(lab.ANIMATION_FRAMES - 1)[1])


if __name__ == "__main__":
    unittest.main()
