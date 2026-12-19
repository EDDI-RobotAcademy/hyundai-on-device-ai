"""Lab 3 도구 테스트: 점검기, 오픈 드레인, 본문 13절 주소 바이트, 본문 16절 단계, 스캔·충돌·NACK, 파형 규칙, 그림·창.

실행: python3 -m unittest discover -s lab3-i2c-address-and-ack -v  (차시 폴더에서)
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

import check_i2c_exercises  # noqa: E402
import i2c_bus_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_I2C = '''
def require_integer(value, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError("range")


def address_byte(address, read_write_bit):
    require_integer(address, 0, 0x7F)
    require_integer(read_write_bit, 0, 1)
    return (address << 1) | read_write_bit


def split_address_byte(first_byte):
    require_integer(first_byte, 0, 0xFF)
    return (first_byte >> 1, first_byte & 1)


def bus_level(device_outputs):
    for output in device_outputs:
        require_integer(output, 0, 1)
    return 0 if 0 in device_outputs else 1
'''

MUTANTS = (
    ("R/W를 앞에 붙인다", "return (address << 1) | read_write_bit", "return (read_write_bit << 7) | address", "address_byte"),
    ("8비트 주소를 받아 준다", "    require_integer(address, 0, 0x7F)\n", "    require_integer(address, 0, 0xFF)\n", "address_byte"),
    ("주소를 그대로 둔다", "return (first_byte >> 1, first_byte & 1)", "return (first_byte, first_byte & 1)", "split_address_byte"),
    ("R/W를 MSB에서 읽는다", "return (first_byte >> 1, first_byte & 1)", "return (first_byte >> 1, first_byte >> 7)",
     "split_address_byte"),
    ("OR 버스 (푸시풀처럼)", "return 0 if 0 in device_outputs else 1", "return 1 if 1 in device_outputs else 0", "bus_level"),
    ("장치가 없으면 LOW", "return 0 if 0 in device_outputs else 1",
     "return 0 if (0 in device_outputs or not device_outputs) else 1", "bus_level"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "i2c_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_i2c_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_I2C)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"address_byte": (10, 10), "split_address_byte": (10, 10), "bus_level": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_i2c_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_I2C)
                results = checked(CORRECT_I2C.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class BusModelTest(unittest.TestCase):
    def test_open_drain_and_address_byte(self) -> None:
        self.assertIs(lab.bus_level([lab.Drive.RELEASE, lab.Drive.RELEASE]), lab.BusLevel.HIGH)
        self.assertIs(lab.bus_level([lab.Drive.RELEASE, lab.Drive.PULL_LOW]), lab.BusLevel.LOW)
        self.assertIs(lab.bus_level([lab.Drive.RELEASE], lab.PullUp.MISSING), lab.BusLevel.FLOATING)
        self.assertEqual(lab.address_byte(0x68, lab.Direction.WRITE), 0xD0)
        self.assertEqual(lab.address_byte(0x68, lab.Direction.READ), 0xD1)
        self.assertEqual(lab.split_address_byte(0xD1), (0x68, lab.Direction.READ))
        with self.assertRaises(ValueError):
            lab.address_byte(0xD0, lab.Direction.WRITE)

    def test_whoami_follows_section_16_steps(self) -> None:
        transaction = lab.read_register([lab.mpu6050(), lab.temperature_sensor()], 0x68, 0x75)
        self.assertEqual(transaction.data, bytes([0x68]))
        kinds = [event.kind.value for event in transaction.events]
        self.assertEqual(kinds, ["START", "byte", "ACK", "byte", "ACK", "Sr", "byte", "ACK", "byte", "NACK", "STOP"])
        self.assertEqual([event.step for event in transaction.events], [1, 2, 3, 4, 5, 6, 7, 8, 8, 9, 9])
        self.assertEqual([event.value for event in transaction.events if event.kind is lab.EventKind.BYTE], [0xD0, 0x75, 0xD1, 0x68])
        self.assertEqual(transaction.events[2].driver, "MPU-6050")              # ACK는 장치가 SDA를 당긴다
        self.assertEqual(transaction.events[-2].driver, lab.RELEASED)          # 마지막 바이트 뒤 컨트롤러는 놓는다(NACK)

    def test_scan_conflict_and_nack(self) -> None:
        found = {setup.name: lab.scan(setup.devices, setup.pull_up) for setup in lab.SCAN_SETUPS}
        self.assertEqual(list(found.values()), [[0x48, 0x68], [0x48, 0x69], [0x48], [0x48, 0x68], []])
        both = lab.read_register([lab.mpu6050(), lab.device_b()], 0x68, 0x75)
        self.assertEqual((both.data, both.outcome, len(both.responders)), (bytes([0x28]), lab.Outcome.COMPLETED, 2))
        wrong = lab.read_register([lab.mpu6050(lab.AddressPin.HIGH)], 0x68, 0x75)
        self.assertEqual((wrong.outcome, wrong.data), (lab.Outcome.ADDRESS_NACK, b""))
        unpowered = lab.read_register([lab.mpu6050(power=lab.Power.OFF)], 0x68, 0x75)
        self.assertIs(unpowered.outcome, lab.Outcome.ADDRESS_NACK)
        floating = lab.read_register([lab.mpu6050()], 0x68, 0x75, pull_up=lab.PullUp.MISSING)
        self.assertIs(floating.outcome, lab.Outcome.BUS_NOT_HIGH)

    def test_waveform_rules(self) -> None:
        wave = lab.waveform(lab.read_register([lab.mpu6050()], 0x68, 0x75).events)
        for index in range(1, len(wave.scl)):
            if wave.sda[index] != wave.sda[index - 1] and wave.scl[index] == 1 and wave.scl[index - 1] == 1:
                start = wave.times[index]
                kinds = [label[2] for label in wave.labels if label[0] <= start < label[1]]
                self.assertTrue(set(kinds) <= {"START", "Sr", "STOP"}, kinds)  # SCL HIGH 중 SDA 변화는 START·Sr·STOP뿐
        clock_pulses = sum(1 for index in range(1, len(wave.scl)) if wave.scl[index] == 1 and wave.scl[index - 1] == 0)
        self.assertEqual(clock_pulses, 4 * 9 + 1 + 1)       # 9비트 × 4바이트, Sr, STOP의 SCL 상승
        durations = wave.times[1:] - wave.times[:-1]
        sampled = [int(wave.sda[index]) for index in range(len(wave.scl))       # 비트 구간의 SCL HIGH(2칸)에서 읽은 SDA
                   if wave.scl[index] == 1 and durations[index] == 2.0 and wave.drivers[index] != "idle"]
        self.assertEqual(sampled[:9], [1, 1, 0, 1, 0, 0, 0, 0, 0])      # 0xD0을 MSB부터, 이어서 ACK(0)
        self.assertEqual(sampled[27:36], [0, 1, 1, 0, 1, 0, 0, 0, 1])   # 데이터 0x68, 마지막 바이트라 NACK(1)

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["address", "--address", "0xD0"]), 2)
            self.assertEqual(lab.main(["address", "--address", "sixty"]), 2)
            self.assertEqual(lab.main(["whoami", "--address", "200"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, address = render_figure("address-byte-0x68", lab.FIGURES)
        self.assertIn("0xD0", address[0])
        _, conflict = render_figure("address-conflict", lab.FIGURES)
        self.assertIn("읽은 값 0x28", conflict[1])
        _, whoami = render_figure("whoami-transaction", lab.FIGURES)
        self.assertEqual(whoami[-1], "읽은 값 0x68")
        for name in ("open-drain-wired-and", "start-stop-conditions", "device-vs-register-address"):
            render_figure(name, lab.FIGURES)

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 1, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Data  0x68", explorer.readout_lines())
        explorer.sliders["ad0-level"].set_val(1.0)
        self.assertIn(lab.Outcome.ADDRESS_NACK.value, explorer.readout_lines())
        explorer.sliders["target-address"].set_val(0x69)
        explorer.sliders["second-device-address"].set_val(0x69)
        self.assertIn("Data  0x28", explorer.readout_lines())
        explorer.sliders["pull-up"].set_val(0.0)
        self.assertIn("Scan:  nothing", explorer.readout_lines())
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_transaction_scene)
        self.assertIn("bus idle", scene.show_frame(0)[0])
        self.assertIn("result WHO_AM_I: 0x68", scene.show_frame(lab.ANIMATION_FRAMES - 1)[0])
        wrong = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_transaction_scene, {"ad0-level": 1.0})
        self.assertIn("no ACK for the address", wrong.show_frame(lab.ANIMATION_FRAMES - 1)[0])


if __name__ == "__main__":
    unittest.main()
