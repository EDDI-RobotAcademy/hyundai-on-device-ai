"""Lab 4 도구 테스트: 점검기, 핀 표, 장치 파일, 가상 포트 읽기, 진단 사례, 그림·창.

실행: python3 -m unittest discover -s lab4-pi-jetson-spi-setup -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import board_spi_lab as lab  # noqa: E402
import check_board_exercises  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_BOARD = '''
DEVICE_PREFIX = "/dev/spidev"


def require_whole(value, low, high=None):
    if isinstance(value, bool) or not isinstance(value, int) or value < low or (high is not None and value > high):
        raise ValueError("range")


def parse_spidev_path(path):
    if not isinstance(path, str) or not path.startswith(DEVICE_PREFIX):
        raise ValueError("prefix")
    parts = path[len(DEVICE_PREFIX):].split(".")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise ValueError("format")
    return (int(parts[0]), int(parts[1]))


def find_spidev_path(paths, bus, chip_select):
    require_whole(bus, 0)
    require_whole(chip_select, 0)
    found = None
    for path in paths:
        if parse_spidev_path(path) == (bus, chip_select):
            found = path
    if found is None:
        raise FileNotFoundError(f"{DEVICE_PREFIX}{bus}.{chip_select}")
    return found


def read_adc_code(port, channel):
    require_whole(channel, 0, 7)
    received = port.xfer2([1, (8 + channel) << 4, 0])
    if len(received) != 3 or received[1] & 0x04:
        raise ValueError("not an MCP3008 reply")
    return ((received[1] & 0x03) << 8) | received[2]
'''

MUTANTS = (
    ("음수·부호를 허용", "not all(part.isdigit() for part in parts)", "False", "parse_spidev_path"),
    ("버스와 CS를 바꾼다", "return (int(parts[0]), int(parts[1]))", "return (int(parts[1]), int(parts[0]))", "parse_spidev_path"),
    ("문자열 포함으로 찾는다", "if parse_spidev_path(path) == (bus, chip_select):",
     "if path.startswith(f'{DEVICE_PREFIX}{bus}') and path.endswith(str(chip_select)):", "find_spidev_path"),
    ("없으면 0.0으로 가정", 'raise FileNotFoundError(f"{DEVICE_PREFIX}{bus}.{chip_select}")', 'return "/dev/spidev0.0"', "find_spidev_path"),
    ("목록을 정렬해 바꾼다", "    found = None", "    paths.sort()\n    found = None", "find_spidev_path"),
    ("널 비트를 확인하지 않는다", "if len(received) != 3 or received[1] & 0x04:", "if len(received) != 3:", "read_adc_code"),
    ("마스크를 뺀다", "return ((received[1] & 0x03) << 8) | received[2]", "return (received[1] << 8) | received[2]", "read_adc_code"),
    ("채널 비트를 빠뜨린다", "received = port.xfer2([1, (8 + channel) << 4, 0])", "received = port.xfer2([1, 8 << 4, 0])", "read_adc_code"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "board_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_board_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_BOARD)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"parse_spidev_path": (10, 10), "find_spidev_path": (10, 10), "read_adc_code": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_board_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_BOARD)
                results = checked(CORRECT_BOARD.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))

    def test_fake_ports_follow_the_lab_model(self) -> None:
        for channel in range(8):
            command = lab.device_model.mcp3008_command(channel)
            reply = check_board_exercises.FakeMcp3008Port().xfer2(command)
            self.assertEqual(lab.device_model.mcp3008_code(reply), check_board_exercises.ASSUMED_CODES[channel])
            self.assertEqual(reply[1] & lab.NULL_BIT_MASK, 0)
        self.assertEqual(check_board_exercises.FakeMcp3008Port().xfer2([1, 0x00, 0]), [0xFF, 0xFF, 0xFF])


class BoardModelTest(unittest.TestCase):
    def test_pin_tables_match_the_lecture_and_header_map(self) -> None:
        self.assertEqual([(signal.signal, signal.physical_pin, signal.board_name) for signal in lab.PI_SPI0_SIGNALS[:5]],
                         [("MOSI", 19, "GPIO10"), ("MISO", 21, "GPIO9"), ("SCLK", 23, "GPIO11"), ("CE0", 24, "GPIO8"), ("CE1", 26, "GPIO7")])
        self.assertEqual([signal.physical_pin for signal in lab.JETSON_J12_SIGNALS], [19, 21, 23, 24, 26, 6])
        self.assertIn("물리 핀 35", lab.pins_report(lab.Board.RASPBERRY_PI_4)[-1])

    def test_device_files_depend_on_setup(self) -> None:
        pi, jetson = lab.Board.RASPBERRY_PI_4, lab.Board.JETSON_ORIN_NANO
        self.assertEqual(lab.simulated_device_files(pi, lab.SetupProgress.REBOOTED), ["/dev/spidev0.0", "/dev/spidev0.1"])
        self.assertEqual(lab.simulated_device_files(pi, lab.SetupProgress.ENABLED), [])
        self.assertEqual(lab.simulated_device_files(jetson, lab.SetupProgress.REBOOTED, 2), ["/dev/spidev2.0", "/dev/spidev2.1"])
        with self.assertRaises(ValueError):
            lab.simulated_device_files(jetson, lab.SetupProgress.REBOOTED, -1)

    def test_simulated_reads(self) -> None:
        normal = lab.simulate_read(lab.ReadScenario())
        self.assertEqual((normal.outcome, normal.received, normal.code, normal.message), (lab.ReadOutcome.CODE, (0, 2, 52), 564, "ADC 코드: 564"))
        jetson = lab.ReadScenario(board=lab.Board.JETSON_ORIN_NANO)
        self.assertIs(lab.simulate_read(jetson).outcome, lab.ReadOutcome.NO_DEVICE_FILE)
        self.assertEqual(lab.simulate_read(lab.ReadScenario(board=lab.Board.JETSON_ORIN_NANO, bus=lab.ASSUMED_JETSON_BUS)).code, 564)
        self.assertIs(lab.simulate_read(lab.ReadScenario(chip_select=1)).outcome, lab.ReadOutcome.NULL_BIT_NOT_ZERO)
        self.assertIs(lab.simulate_read(lab.ReadScenario(miso_connected=False)).outcome, lab.ReadOutcome.NULL_BIT_NOT_ZERO)
        self.assertIs(lab.simulate_read(lab.ReadScenario(mode=3)).outcome, lab.ReadOutcome.CODE)
        self.assertIs(lab.simulate_read(lab.ReadScenario(mode=2)).outcome, lab.ReadOutcome.TIMING_UNRELIABLE)
        fast = lab.simulate_read(lab.ReadScenario(speed_hertz=4e6))
        self.assertIs(fast.outcome, lab.ReadOutcome.TIMING_UNRELIABLE)
        self.assertNotEqual(fast.code, 564)
        self.assertIs(lab.simulate_read(lab.ReadScenario(speed_hertz=1.35e6)).outcome, lab.ReadOutcome.CODE)

    def test_port_contract(self) -> None:
        port = lab.SimulatedSpiPort(["/dev/spidev0.0"], [])
        with self.assertRaises(RuntimeError):
            port.xfer2([1, 128, 0])
        with self.assertRaises(FileNotFoundError):
            port.open(0, 1)
        port.open(0, 0)
        self.assertEqual(port.xfer2([1, 128, 0]), [0xFF, 0xFF, 0xFF])
        port.close()
        with self.assertRaises(RuntimeError):
            port.xfer2([1, 128, 0])

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["read", "--channel", "9"]), 2)
            self.assertEqual(lab.main(["read", "--mode", "4"]), 2)
            self.assertEqual(lab.main(["read", "--speed-hertz", "0"]), 2)
            self.assertEqual(lab.main(["read", "--bus", "-1"]), 2)
            self.assertEqual(lab.main(["setup", "--board", "jetson-orin-nano", "--jetson-bus", "-1"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        for name in lab.FIGURES:
            _, lines = render_figure(name, lab.FIGURES)
            self.assertTrue(lines)

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Result: code 564", explorer.readout_lines())
        explorer.sliders["board-number"].set_val(1.0)
        self.assertIn("Result: open() failed", explorer.readout_lines())
        explorer.sliders["open-bus"].set_val(float(lab.ASSUMED_JETSON_BUS))
        self.assertIn("Result: code 564", explorer.readout_lines())
        explorer.sliders["setup-progress"].set_val(1.0)
        self.assertIn("  (nothing)", explorer.readout_lines())
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_stack_scene)
        self.assertIn("going down", scene.show_frame(0)[0])
        self.assertIn("clock", scene.show_frame(60)[0])
        self.assertIn("ADC code: 564", scene.show_frame(lab.ANIMATION_FRAMES - 1)[1])


if __name__ == "__main__":
    unittest.main()
