"""Lab 3 도구 테스트: 점검기, 신호선 수, 같은 데이터의 선 위 시간, 지연 예산, 처리량, 그림·창.

실행: python3 -m unittest discover -s lab3-bus-choice-and-latency -v  (차시 폴더에서)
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

import bus_choice_lab as lab  # noqa: E402
import check_choice_exercises  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_CHOICE = '''
def require_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name)


def spi_signal_wires(device_count):
    if isinstance(device_count, bool) or not isinstance(device_count, int) or device_count < 1:
        raise ValueError("device_count")
    return 3 + device_count


def whole_read_speedup(fixed_milliseconds, wire_milliseconds, clock_factor):
    for name, value in (("fixed", fixed_milliseconds), ("wire", wire_milliseconds), ("factor", clock_factor)):
        require_number(value, name)
    if fixed_milliseconds < 0 or wire_milliseconds < 0 or fixed_milliseconds + wire_milliseconds == 0 or clock_factor <= 0:
        raise ValueError("range")
    return (fixed_milliseconds + wire_milliseconds) / (fixed_milliseconds + wire_milliseconds / clock_factor)


def frames_per_second_limit(frame_bytes, clock_hertz):
    if isinstance(frame_bytes, bool) or not isinstance(frame_bytes, int) or frame_bytes < 1:
        raise ValueError("frame_bytes")
    require_number(clock_hertz, "clock")
    if clock_hertz <= 0:
        raise ValueError("clock")
    return clock_hertz / (frame_bytes * 8)
'''

MUTANTS = (
    ("CS를 하나만 센다", "return 3 + device_count", "return 4", "spi_signal_wires"),
    ("장치마다 네 선", "return 3 + device_count", "return 4 * device_count", "spi_signal_wires"),
    ("고정 시간까지 나눈다", "(fixed_milliseconds + wire_milliseconds / clock_factor)",
     "((fixed_milliseconds + wire_milliseconds) / clock_factor)", "whole_read_speedup"),
    ("선 위 시간만의 배율", "return (fixed_milliseconds + wire_milliseconds) / (fixed_milliseconds + wire_milliseconds / clock_factor)",
     "return clock_factor", "whole_read_speedup"),
    ("비트가 아닌 바이트로", "return clock_hertz / (frame_bytes * 8)", "return clock_hertz / frame_bytes", "frames_per_second_limit"),
    ("UART처럼 10비트", "return clock_hertz / (frame_bytes * 8)", "return clock_hertz / (frame_bytes * 10)", "frames_per_second_limit"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "choice_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_choice_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_CHOICE)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"spi_signal_wires": (10, 10), "whole_read_speedup": (10, 10), "frames_per_second_limit": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_choice_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_CHOICE)
                results = checked(CORRECT_CHOICE.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class BusModelTest(unittest.TestCase):
    def test_signal_wires(self) -> None:
        self.assertEqual([lab.spi_signal_wires(count) for count in (1, 2, 8)], [4, 5, 11])
        self.assertEqual([lab.i2c_signal_wires(count) for count in (1, 8)], [2, 2])
        self.assertEqual([lab.uart_signal_wires(count) for count in (1, 8)], [2, 16])
        with self.assertRaises(ValueError):
            lab.spi_signal_wires(0)

    def test_lecture_wire_times(self) -> None:
        self.assertAlmostEqual(lab.spi_wire_seconds(3, 1e6), 24e-6)
        self.assertAlmostEqual(lab.spi_wire_seconds(3, 500e3), 48e-6)        # 본문 23절의 약 0.05ms
        times = {entry.label: entry.seconds for entry in lab.same_data_times(3)}
        self.assertAlmostEqual(times["UART 115200 baud"], 30 / 115200)
        self.assertAlmostEqual(times["I2C 400 kHz"], 57 / 400e3)
        self.assertAlmostEqual(times["SPI 100 kHz"], 240e-6)               # 느린 주변장치에서는 UART와 비슷하다

    def test_latency_budget(self) -> None:
        slow = lab.total_seconds(lab.sensor_read_stages(500e3))
        fast = lab.total_seconds(lab.sensor_read_stages(1e6))
        self.assertAlmostEqual(slow - fast, 24e-6)
        self.assertLess(1 - fast / slow, 0.01)
        self.assertAlmostEqual(lab.latency_speedup(10e-3, 0.05e-3, 2), 10.05 / 10.025)
        self.assertEqual([stage.name for stage in lab.sensor_read_stages(1e6)][0], "sensor conversion")
        with self.assertRaises(ValueError):
            lab.sensor_read_stages(1e6, conversion_seconds=-1.0)

    def test_throughput(self) -> None:
        self.assertEqual(lab.display_frame_bytes(), 115200)
        self.assertAlmostEqual(lab.frames_per_second_limit(115200, 8e6), 8e6 / 921600)
        self.assertAlmostEqual(lab.camera_bits_per_second(), 92.16e6)
        report = lab.throughput_report((1e6,))
        self.assertIn("921.6 ms", report[1])

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["wires", "--devices", "0"]), 2)
            self.assertEqual(lab.main(["latency", "--spi-hertz", "0"]), 2)
            self.assertEqual(lab.main(["same-data", "--bytes", "0"]), 2)
            self.assertEqual(lab.main(["throughput", "--spi-hertz", "-1"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        for name in lab.FIGURES:
            _, lines = render_figure(name, lab.FIGURES)
            self.assertTrue(lines)
        _, latency = render_figure("latency-budget", lab.FIGURES)
        self.assertIn("10.34 ms", latency[1])
        self.assertIn("0.23%", latency[2])

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("  whole read 0.23 % shorter", explorer.readout_lines())
        self.assertIn("  sensor conversion", explorer.readout_lines())
        explorer.sliders["conversion-milliseconds"].set_val(0.0)
        explorer.sliders["software-milliseconds"].set_val(0.0)
        self.assertIn("  whole read 50.00 % shorter", explorer.readout_lines())
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_race_scene)
        last = scene.show_frame(lab.ANIMATION_FRAMES - 1)
        self.assertTrue(last[0].startswith("Sensor read 10.368 ms"))
        self.assertIn("Display frame 1843.200 ms", last[0])
        self.assertTrue(math.isfinite(float(last[1].split("about ")[1].split("x")[0])))


if __name__ == "__main__":
    unittest.main()
