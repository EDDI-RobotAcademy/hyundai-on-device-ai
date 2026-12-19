"""Lab 2 도구 테스트: 점검기, CS 선택과 MISO 대기 레벨, 동시 선택 충돌, MCP3008 명령·응답·코드, 고장 사례, 그림·창.

실행: python3 -m unittest discover -s lab2-chip-select-and-mcp3008 -v  (차시 폴더에서)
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

import check_device_exercises  # noqa: E402
import spi_device_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_DEVICE = '''
def require_integer(value, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError("integer range")


def mcp3008_command(channel):
    require_integer(channel, 0, 7)
    return [1, (8 + channel) << 4, 0]


def mcp3008_code(received):
    if len(received) != 3:
        raise ValueError("three bytes")
    for value in received:
        require_integer(value, 0, 255)
    return ((received[1] & 0x03) << 8) | received[2]


def code_to_volts(code, reference_volts):
    require_integer(code, 0, 1023)
    if isinstance(reference_volts, bool) or not isinstance(reference_volts, (int, float)) or not reference_volts > 0:
        raise ValueError("reference")
    return code * reference_volts / 1024
'''

MUTANTS = (
    ("단일 입력 비트를 빠뜨린다", "return [1, (8 + channel) << 4, 0]", "return [1, channel << 4, 0]", "mcp3008_command"),
    ("채널을 아래 4비트에", "return [1, (8 + channel) << 4, 0]", "return [1, 8 + channel, 0]", "mcp3008_command"),
    ("& 0x03을 뺀다", "return ((received[1] & 0x03) << 8) | received[2]", "return (received[1] << 8) | received[2]", "mcp3008_code"),
    ("바이트 순서를 바꾼다", "return ((received[1] & 0x03) << 8) | received[2]", "return ((received[2] & 0x03) << 8) | received[1]",
     "mcp3008_code"),
    ("받은 리스트를 바꾼다", "    if len(received) != 3:", "    received[0] = 0xAA\n    if len(received) != 3:",
     "mcp3008_code"),
    ("1023으로 나눈다", "return code * reference_volts / 1024", "return code * reference_volts / 1023", "code_to_volts"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "device_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_device_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_DEVICE)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"mcp3008_command": (10, 10), "mcp3008_code": (10, 10), "code_to_volts": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_device_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_DEVICE)
                results = checked(CORRECT_DEVICE.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class DeviceModelTest(unittest.TestCase):
    def test_section_18_numbers(self) -> None:
        self.assertEqual(lab.mcp3008_command(0), [1, 128, 0])
        self.assertEqual(lab.mcp3008_code([0x00, 0x02, 0x34]), 564)
        self.assertEqual(lab.volts_to_code(1.82), 564)
        read = lab.bus_transfer(lab.lecture_bus(), (0, 1), lab.mcp3008_command(0))
        self.assertEqual(read.received(), lab.LECTURE_RECEIVED)
        self.assertEqual(lab.volts_to_code(3.3), 1023)
        self.assertEqual(lab.volts_to_code(0.0), 0)

    def test_undefined_bits_and_voltage(self) -> None:
        self.assertEqual(lab.mcp3008_code([0xFF, 0xFA, 0x34]), 564)          # 정해지지 않은 비트가 1이어도 마스크로 걸러진다
        self.assertIn("64052", lab.decode_report([0x00, 0xFA, 0x34], 3.3)[-1])
        noisy = lab.SimulatedMcp3008(undefined_bit=1)
        bits = noisy.response_bits(lab.mcp3008_command(0))
        self.assertEqual(bits[:lab.NULL_BIT_POSITION], [1] * lab.NULL_BIT_POSITION)
        self.assertEqual(bits[lab.NULL_BIT_POSITION], 0)                     # 널 비트는 항상 0
        read = lab.bus_transfer([lab.BusDevice("MCP3008", 0, noisy)], (0, 1), lab.mcp3008_command(0))
        self.assertEqual(read.received(), (0xFF, 0xFA, 0x34))
        self.assertAlmostEqual(lab.code_to_volts(564), 564 * 3.3 / 1024)
        self.assertAlmostEqual(lab.code_to_volts(512, 5.0), 2.5)
        self.assertLess(lab.code_to_volts(1023), lab.ASSUMED_REFERENCE_VOLTS)

    def test_every_channel_and_code_round_trips(self) -> None:
        for channel in range(8):
            for code in (0, 1, 511, 564, 1023):
                volts = list(lab.ASSUMED_CHANNEL_VOLTS)
                volts[channel] = lab.code_to_volts(code)
                read = lab.bus_transfer(lab.lecture_bus(volts), (0, 1), lab.mcp3008_command(channel))
                self.assertEqual(lab.mcp3008_code([int(value) for value in read.received()]), code)

    def test_chip_select_and_idle_levels(self) -> None:
        command = lab.mcp3008_command(0)
        nobody = lab.bus_transfer(lab.lecture_bus(), (1, 1), command, lab.MisoIdle.PULL_UP)
        self.assertEqual((nobody.selected, nobody.received()), ((), (0xFF, 0xFF, 0xFF)))
        self.assertEqual(lab.bus_transfer(lab.lecture_bus(), (1, 1), command, lab.MisoIdle.PULL_DOWN).received(), (0, 0, 0))
        self.assertEqual(lab.bus_transfer(lab.lecture_bus(), (1, 1), command, lab.MisoIdle.FLOATING).received(), (None, None, None))
        display_only = lab.bus_transfer(lab.lecture_bus(), (1, 0), command)
        self.assertEqual(display_only.selected, ("display",))
        self.assertEqual(display_only.received(), (0xFF, 0xFF, 0xFF))

    def test_two_selected_devices_clash(self) -> None:
        read = lab.bus_transfer(lab.two_adc_bus(), (0, 0), lab.mcp3008_command(0))
        self.assertGreater(read.contention_bits, 0)
        self.assertEqual(read.received()[0], 0)
        self.assertIsNone(read.received()[2])

    def test_faults_share_the_same_symptom(self) -> None:
        cases = {case.name: case.received for case in lab.fault_cases()}
        self.assertEqual(cases["normal"], (0x00, 0x02, 0x34))
        for name in ("cs-not-connected", "miso-open", "adc-unpowered"):
            self.assertEqual(cases[name], (0xFF, 0xFF, 0xFF))
        self.assertEqual(cases["flash-erased"][4:], (0xFF, 0xFF))
        self.assertEqual(lab.mcp3008_code([int(value) for value in cases["wrong-command"]]), 378)   # 차동 CH0 − CH1 = 1.22V

    def test_frames_and_flash(self) -> None:
        read = lab.bus_transfer([lab.BusDevice("flash", 0, lab.SimulatedFlash())], (0, 1), [0x03, 0x00, 0x10, 0x00, 0x00, 0x00])
        self.assertEqual(read.received(), (0xFF, 0xFF, 0xFF, 0xFF, 0x48, 0x69))
        self.assertIn("0x001000", lab.frames_report()[3])

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["mcp3008", "--channel", "8"]), 2)
            self.assertEqual(lab.main(["mcp3008", "--volts", "5"]), 2)
            self.assertEqual(lab.main(["decode", "--received", "0x00", "0x02"]), 2)
            self.assertEqual(lab.main(["decode", "--received", "0x00", "0x02", "0x134"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, assembly = render_figure("mcp3008-bit-assembly", lab.FIGURES)
        self.assertIn("564", assembly[2])
        _, faults = render_figure("all-ff-diagnosis", lab.FIGURES)
        self.assertIn("FF FF FF", faults[1])
        for name in ("chip-select-bus", "miso-contention", "device-defined-frames", "mcp3008-transaction"):
            render_figure(name, lab.FIGURES)

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Code     564", explorer.readout_lines())
        explorer.sliders["chip-select-1"].set_val(0.0)
        self.assertTrue(any(line.startswith("Clash on") for line in explorer.readout_lines()))
        explorer.sliders["chip-select-0"].set_val(1.0)
        explorer.sliders["chip-select-1"].set_val(1.0)
        self.assertIn("Received FF FF FF", explorer.readout_lines())
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_adc_scene)
        self.assertIn("0/24 clocks", scene.show_frame(0)[0])
        self.assertIn("code 564", scene.show_frame(lab.ANIMATION_FRAMES - 1)[0])
        full = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_adc_scene, {"channel": 2.0, "volts": 3.3})
        self.assertIn("code 1023", full.show_frame(lab.ANIMATION_FRAMES - 1)[0])


if __name__ == "__main__":
    unittest.main()
