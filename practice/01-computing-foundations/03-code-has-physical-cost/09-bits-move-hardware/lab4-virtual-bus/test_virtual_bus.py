"""Lab 4 단위 테스트: 가상 I²C 버스, 드라이버 점검기, 단계별 검증 도구. 컴파일러가 필요 없다.

실행: python3 -m unittest discover -s lab4-virtual-bus -v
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

import check_sensor_driver  # noqa: E402
import verification_stages as stages  # noqa: E402
import virtual_i2c  # noqa: E402
from virtual_i2c import DeviceNotResponding, RegisterNotAvailable, VirtualI2CBus, make_virtual_motion_sensor  # noqa: E402

CORRECT_DRIVER = '''
from virtual_i2c import VirtualI2CBus

WHO_AM_I_REGISTER = 0x75
POWER_MANAGEMENT_REGISTER = 0x6B
ACCEL_X_HIGH_REGISTER = 0x3B
ACCEL_X_LOW_REGISTER = 0x3C
MOTION_SENSOR_IDENTITY = 0x68
SLEEP_BIT = 0x40


def identify_motion_sensor(bus: VirtualI2CBus, device_address: int) -> bool:
    return bus.read_byte(device_address, WHO_AM_I_REGISTER) == MOTION_SENSOR_IDENTITY


def read_accel_x_raw(bus: VirtualI2CBus, device_address: int) -> int:
    high = bus.read_byte(device_address, ACCEL_X_HIGH_REGISTER)
    low = bus.read_byte(device_address, ACCEL_X_LOW_REGISTER)
    raw = (high << 8) | low
    return raw - 0x10000 if raw >= 0x8000 else raw


def wake_motion_sensor(bus: VirtualI2CBus, device_address: int) -> int:
    current = bus.read_byte(device_address, POWER_MANAGEMENT_REGISTER)
    bus.write_byte(device_address, POWER_MANAGEMENT_REGISTER, current & ~SLEEP_BIT & 0xFF)
    confirmed = bus.read_byte(device_address, POWER_MANAGEMENT_REGISTER)
    if confirmed & SLEEP_BIT:
        raise RuntimeError("SLEEP 비트가 여전히 1이다")
    return confirmed
'''


def run_checker(source: str | None) -> tuple[int, str]:
    output = io.StringIO()
    with tempfile.TemporaryDirectory() as folder_text:
        arguments: list[str] = []
        if source is not None:
            path = Path(folder_text) / "driver_under_test.py"
            path.write_text(source, encoding="utf-8")
            arguments = [str(path)]
        with contextlib.redirect_stdout(output):
            code = check_sensor_driver.main(arguments)
    return code, output.getvalue()


def run_cli(module_main, arguments: list[str]) -> tuple[int, str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = module_main(arguments)
    return code, output.getvalue()


class VirtualBusTest(unittest.TestCase):
    def test_device_address_and_register_address_are_different(self):
        bus = VirtualI2CBus()
        bus.attach(0x68, make_virtual_motion_sensor())
        self.assertEqual(bus.read_byte(0x68, 0x75), 0x68)
        with self.assertRaises(DeviceNotResponding):
            bus.read_byte(0x69, 0x75)
        with self.assertRaises(RegisterNotAvailable):
            bus.read_byte(0x68, 0x10)
        self.assertEqual([item.outcome == "ok" for item in bus.transactions], [True, False, False])

    def test_read_only_registers_and_value_checks(self):
        bus = VirtualI2CBus()
        bus.attach(0x68, make_virtual_motion_sensor())
        with self.assertRaises(RegisterNotAvailable):
            bus.write_byte(0x68, 0x75, 0x00)
        for bad in (-1, 0x100, True):
            with self.assertRaises(ValueError):
                bus.write_byte(0x68, 0x6B, bad)
        with self.assertRaises(ValueError):
            bus.read_byte(0x80, 0x75)                  # 7비트 주소 밖
        with self.assertRaises(ValueError):
            bus.attach(0x68, make_virtual_motion_sensor())

    def test_cli(self):
        code, text = run_cli(virtual_i2c.main, ["read", "0x69", "0x75"])
        self.assertEqual(code, 1)
        self.assertIn("0x69에 응답하는 장치가 없다", text)
        code, text = run_cli(virtual_i2c.main, ["dump", "0x68"])
        self.assertEqual(code, 0)
        self.assertIn("0x3B      0xFC", text)
        self.assertIn("0x75      0x68", text)


class DriverCheckerTest(unittest.TestCase):
    def assert_caught(self, original: str, mutated: str) -> None:
        self.assertEqual(CORRECT_DRIVER.count(original), 1, original)
        code, text = run_checker(CORRECT_DRIVER.replace(original, mutated))
        self.assertEqual(code, 1, f"잡지 못한 결함: {mutated!r}\n{text}")
        self.assertIn("[실패]", text)

    def test_starter_is_reported_as_not_written(self):
        code, text = run_checker(None)
        self.assertEqual(code, 1)
        self.assertEqual(text.count("아직 작성하지 않았다"), 3)

    def test_correct_driver_passes(self):
        code, text = run_checker(CORRECT_DRIVER)
        self.assertEqual(code, 0, text)
        for line in ("■ identify_motion_sensor: 5/5 통과", "■ read_accel_x_raw: 8/8 통과", "■ wake_motion_sensor: 6/6 통과"):
            self.assertIn(line, text)

    def test_unloadable_driver(self):
        self.assertEqual(run_checker("def broken(:\n")[0], 2)

    def test_identify_mutations(self):
        self.assert_caught("return bus.read_byte(device_address, WHO_AM_I_REGISTER) == MOTION_SENSOR_IDENTITY",
                           "return bus.read_byte(device_address, WHO_AM_I_REGISTER) != 0")
        self.assert_caught("return bus.read_byte(device_address, WHO_AM_I_REGISTER) == MOTION_SENSOR_IDENTITY",
                           "try:\n        return bus.read_byte(device_address, WHO_AM_I_REGISTER) == MOTION_SENSOR_IDENTITY\n"
                           "    except Exception:\n        return False")                     # 장치 없음을 삼킴
        self.assert_caught("return bus.read_byte(device_address, WHO_AM_I_REGISTER) == MOTION_SENSOR_IDENTITY",
                           "return bus.read_byte(0x68, WHO_AM_I_REGISTER) == MOTION_SENSOR_IDENTITY")

    def test_accel_mutations(self):
        self.assert_caught("raw = (high << 8) | low", "raw = (low << 8) | high")
        self.assert_caught("raw = (high << 8) | low", "raw = high + low")
        self.assert_caught("return raw - 0x10000 if raw >= 0x8000 else raw", "return raw")
        self.assert_caught("return raw - 0x10000 if raw >= 0x8000 else raw", "return raw - 0x10000 if raw > 0x8000 else raw")

    def test_wake_mutations(self):
        self.assert_caught("bus.write_byte(device_address, POWER_MANAGEMENT_REGISTER, current & ~SLEEP_BIT & 0xFF)",
                           "bus.write_byte(device_address, POWER_MANAGEMENT_REGISTER, 0x00)")   # 읽지 않고 덮어씀
        self.assert_caught("bus.write_byte(device_address, POWER_MANAGEMENT_REGISTER, current & ~SLEEP_BIT & 0xFF)",
                           "bus.write_byte(device_address, POWER_MANAGEMENT_REGISTER, current ^ SLEEP_BIT)")
        self.assert_caught("    if confirmed & SLEEP_BIT:\n        raise RuntimeError(\"SLEEP 비트가 여전히 1이다\")\n", "")
        self.assert_caught("    return confirmed\n", "    return current\n")                      # 다시 읽은 값이 아니라 읽기 전 값
        self.assert_caught("    confirmed = bus.read_byte(device_address, POWER_MANAGEMENT_REGISTER)\n",
                           "    confirmed = current & ~SLEEP_BIT & 0xFF\n")                    # 요청을 결과로 간주
        self.assert_caught("bus.write_byte(device_address, POWER_MANAGEMENT_REGISTER, current & ~SLEEP_BIT & 0xFF)",
                           "bus.devices[device_address].registers[POWER_MANAGEMENT_REGISTER] = current & ~SLEEP_BIT & 0xFF")


class VerificationStagesTest(unittest.TestCase):
    def test_lecture_packets(self):
        indicator = stages.VirtualIndicator()
        reports = [stages.run_stages(text, indicator) for text in stages.LECTURE_PACKETS]
        self.assertEqual([report.result.value for report in reports],
                         ["OK", "OK", "OK", "BAD_HEADER", "BAD_STATUS", "BAD_STATUS", "BAD_RANGE"])
        self.assertEqual([report.app_warning for report in reports[:3]], [False, True, False])   # 30.0 °C는 초과가 아니다

    def test_device_alert_and_program_warning_are_separate(self):
        indicator = stages.VirtualIndicator()
        hot_without_alert = stages.run_stages("A5 80 01 2D", indicator)
        self.assertEqual((hot_without_alert.reading.sensor_alert, hot_without_alert.app_warning), (False, True))
        alert_while_cool = stages.run_stages("A5 82 00 64", indicator)
        self.assertEqual((alert_while_cool.reading.sensor_alert, alert_while_cool.app_warning), (True, False))

    def test_interpretation_sweeps(self):
        for status in range(256):
            result, _ = stages.interpret_packet(bytes([0xA5, status, 0x01, 0x5E]))
            self.assertEqual(result is stages.PacketResult.OK, status in (0x80, 0x82), hex(status))
        for raw in (0, 300, 301, 1000, 1001, 0xFFFF):
            result, reading = stages.interpret_packet(bytes([0xA5, 0x80]) + raw.to_bytes(2, "big"))
            self.assertEqual(result is stages.PacketResult.OK, raw <= 1000)
            if reading is not None:
                self.assertEqual(reading.temperature_decicelsius, raw)
        self.assertIs(stages.interpret_packet(bytes([0xA5, 0x80, 0x00]))[0], stages.PacketResult.BAD_LENGTH)

    def test_input_stage(self):
        self.assertEqual(stages.read_input("A5 80 00 FA"), bytes([0xA5, 0x80, 0x00, 0xFA]))
        for bad in ("A5 80 0 FA", "A5 80 00 GG", "A580 00FA"):
            self.assertIsNone(stages.read_input(bad))
        self.assertIs(stages.run_stages("zz", stages.VirtualIndicator()).result, stages.PacketResult.BAD_INPUT)

    def test_request_is_not_observation(self):
        code, text = run_cli(stages.main, ["--fault", "disconnected"])
        self.assertEqual(code, 1)
        self.assertIn("불일치: 요청 ON, 관측 OFF", text)
        code, text = run_cli(stages.main, ["--fault", "stuck-on", "--packet", "A5 80 00 FA"])
        self.assertEqual(code, 1)
        self.assertIn("불일치: 요청 OFF, 관측 ON", text)
        code, text = run_cli(stages.main, [])
        self.assertEqual(code, 0)
        self.assertEqual(text.count("요청 = 관측"), 3)
        self.assertEqual(text.count("출력 없음"), 4)


if __name__ == "__main__":
    unittest.main()
