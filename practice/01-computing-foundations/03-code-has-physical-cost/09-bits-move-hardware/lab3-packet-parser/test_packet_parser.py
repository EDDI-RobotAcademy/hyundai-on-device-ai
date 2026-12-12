"""Lab 3 단위 테스트: 패킷 파서 점검기, 본문 20절 데모 출력, assert와 NDEBUG.

C 컴파일러가 없으면 건너뛴다. 실행: python3 -m unittest discover -s lab3-packet-parser -v
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUPPORT_FOLDER = HERE.parents[1] / "08-c-pointers" / "lab1-pointer-basics"
sys.path.insert(0, str(SUPPORT_FOLDER))

import c_build  # noqa: E402

COMPILER = c_build.find_compiler()
NEEDS_COMPILER = unittest.skipIf(COMPILER is None, "C 컴파일러가 없다")

LECTURE_OUTPUT = [
    "case 1: OK / 25.0 C / sensor_alert=0 / app_warning=0",
    "case 2: OK / 35.0 C / sensor_alert=1 / app_warning=1",
    "case 3: OK / 30.0 C / sensor_alert=0 / app_warning=0",
    "case 4: BAD_HEADER",
    "case 5: BAD_STATUS",
    "case 6: BAD_STATUS",
    "case 7: BAD_RANGE",
]

CORRECT_PACKET = r"""
#include "sensor_packet.h"
#include <stdio.h>

PacketResult parse_sensor_packet(const uint8_t *packet, size_t length, SensorReading *reading)
{
    if (packet == NULL || reading == NULL) {
        return PACKET_NULL_ARGUMENT;
    }
    if (length != SENSOR_PACKET_LENGTH) {
        return PACKET_BAD_LENGTH;
    }
    if (packet[0] != SENSOR_PACKET_HEADER) {
        return PACKET_BAD_HEADER;
    }
    const uint8_t status = packet[1];
    if ((status & SENSOR_STATUS_VALID) == 0u || (status & SENSOR_STATUS_RESERVED) != 0u) {
        return PACKET_BAD_STATUS;
    }
    const uint16_t raw = (uint16_t)(((uint16_t)packet[2] << 8) | packet[3]);
    if (raw > SENSOR_RAW_MAXIMUM) {
        return PACKET_BAD_RANGE;
    }
    reading->temperature_decicelsius = raw;
    reading->sensor_alert = (status & SENSOR_STATUS_ALERT) != 0u;
    reading->app_warning = raw > APP_WARNING_ABOVE_DECICELSIUS;
    return PACKET_OK;
}

FormatResult format_temperature(uint16_t temperature_decicelsius, char *text, size_t capacity)
{
    if (text == NULL) {
        return FORMAT_NULL_ARGUMENT;
    }
    const unsigned whole = temperature_decicelsius / 10u;
    const unsigned tenth = temperature_decicelsius % 10u;
    const int needed = snprintf(NULL, 0, "%u.%u", whole, tenth);
    if (needed < 0 || (size_t)needed >= capacity) {
        return FORMAT_BUFFER_TOO_SMALL;
    }
    snprintf(text, capacity, "%u.%u", whole, tenth);
    return FORMAT_OK;
}
"""


def run_checker(implementation: str | None) -> c_build.CheckerRun:
    with tempfile.TemporaryDirectory() as folder_text:
        folder = Path(folder_text)
        source = HERE / "sensor_packet.c"
        if implementation is not None:
            source = folder / "sensor_packet.c"
            source.write_text(implementation, encoding="utf-8")
        return c_build.run_exercise_checker(COMPILER, folder, HERE, source, "check_sensor_packet")


def build_and_run(sources: list[Path], extra_flags: tuple[str, ...] = ()) -> tuple[c_build.BuildResult, int, str]:
    with tempfile.TemporaryDirectory() as folder_text:
        output = c_build.executable_path(Path(folder_text), "program")
        flags = ("-O0", f"-I{HERE}", f"-I{SUPPORT_FOLDER}", *extra_flags)
        build = c_build.build_program(COMPILER, [*sources, SUPPORT_FOLDER / "exercise_check.c"], output, flags)
        if not build.succeeded:
            return build, -1, ""
        completed = c_build.run_program(output)
        return build, completed.returncode, completed.stdout


@NEEDS_COMPILER
class PacketCheckerTest(unittest.TestCase):
    def assert_caught(self, original: str, mutated: str) -> None:
        self.assertEqual(CORRECT_PACKET.count(original), 1, original)
        run = run_checker(CORRECT_PACKET.replace(original, mutated))
        self.assertTrue(run.build.succeeded, run.build.diagnostics)
        self.assertNotEqual(run.exit_code, 0, f"잡지 못한 결함: {mutated!r}\n{run.output}")

    def test_starter_is_reported_as_not_written(self):
        run = run_checker(None)
        self.assertEqual(run.exit_code, 1, run.build.diagnostics)
        self.assertEqual(run.output.count("아직 작성하지 않았다"), 2)

    def test_correct_implementation_passes_without_warnings(self):
        run = run_checker(CORRECT_PACKET)
        self.assertEqual(run.exit_code, 0, run.output)
        self.assertNotIn("warning", run.build.diagnostics)
        self.assertIn("■ parse_sensor_packet: 39/39 통과", run.output)
        self.assertIn("■ format_temperature: 16/16 통과", run.output)

    def test_lecture_null_handling_is_caught(self):
        # 본문 20절 코드처럼 NULL을 길이 오류로 알리면 원인이 섞인다 (Q09)
        self.assert_caught("        return PACKET_NULL_ARGUMENT;\n    }\n    if (length",
                           "        return PACKET_BAD_LENGTH;\n    }\n    if (length")

    def test_status_mutations(self):
        self.assert_caught("(status & SENSOR_STATUS_VALID) == 0u || (status & SENSOR_STATUS_RESERVED) != 0u",
                           "(status & SENSOR_STATUS_VALID) == 0u")                         # 예약 비트 무시
        self.assert_caught("(status & SENSOR_STATUS_VALID) == 0u || (status & SENSOR_STATUS_RESERVED) != 0u",
                           "status != SENSOR_STATUS_VALID")                                # ALERT 붙은 0x82도 거절
        self.assert_caught("(status & SENSOR_STATUS_VALID) == 0u || (status & SENSOR_STATUS_RESERVED) != 0u",
                           "(status && SENSOR_STATUS_VALID) == 0u || (status & SENSOR_STATUS_RESERVED) != 0u")
        self.assert_caught("reading->sensor_alert = (status & SENSOR_STATUS_ALERT) != 0u;",
                           "reading->sensor_alert = raw > APP_WARNING_ABOVE_DECICELSIUS;")  # 장치 상태와 판단을 섞음

    def test_value_mutations(self):
        self.assert_caught("const uint16_t raw = (uint16_t)(((uint16_t)packet[2] << 8) | packet[3]);",
                           "const uint16_t raw = (uint16_t)(((uint16_t)packet[3] << 8) | packet[2]);")
        self.assert_caught("    if (raw > SENSOR_RAW_MAXIMUM) {", "    if (raw >= SENSOR_RAW_MAXIMUM) {")
        self.assert_caught("reading->app_warning = raw > APP_WARNING_ABOVE_DECICELSIUS;",
                           "reading->app_warning = raw >= APP_WARNING_ABOVE_DECICELSIUS;")

    def test_order_and_untouched_mutations(self):
        self.assert_caught("    if (packet[0] != SENSOR_PACKET_HEADER) {\n        return PACKET_BAD_HEADER;\n    }\n", "")
        self.assert_caught("    if (raw > SENSOR_RAW_MAXIMUM) {\n        return PACKET_BAD_RANGE;\n    }\n"
                           "    reading->temperature_decicelsius = raw;",
                           "    reading->temperature_decicelsius = raw;\n"
                           "    if (raw > SENSOR_RAW_MAXIMUM) {\n        return PACKET_BAD_RANGE;\n    }")

    def test_format_mutations(self):
        self.assert_caught("if (needed < 0 || (size_t)needed >= capacity) {", "if (needed < 0 || (size_t)needed > capacity) {")
        self.assert_caught("    if (needed < 0 || (size_t)needed >= capacity) {\n        return FORMAT_BUFFER_TOO_SMALL;\n    }\n",
                           "")                                                              # 잘린 문자열을 남김
        self.assert_caught("const unsigned tenth = temperature_decicelsius % 10u;",
                           "const unsigned tenth = temperature_decicelsius / 100u;")


@NEEDS_COMPILER
class LectureDemoTest(unittest.TestCase):
    def test_demo_matches_lecture_output(self):
        with tempfile.TemporaryDirectory() as folder_text:
            source = Path(folder_text) / "sensor_packet.c"
            source.write_text(CORRECT_PACKET, encoding="utf-8")
            build, exit_code, text = build_and_run([HERE / "packet_demo.c", source])
        self.assertTrue(build.succeeded, build.diagnostics)
        self.assertEqual(exit_code, 0)
        self.assertEqual(text.splitlines(), LECTURE_OUTPUT)

    def test_demo_prints_alert_and_warning_separately(self):
        # 본문의 일곱 사례에서는 두 값이 늘 같으므로, 서로 다른 값을 돌려주는 가짜 파서로 출력 위치를 확인한다
        fake_parser = r"""
#include "sensor_packet.h"
#include <stdio.h>
PacketResult parse_sensor_packet(const uint8_t *packet, size_t length, SensorReading *reading)
{
    (void)packet;
    (void)length;
    reading->temperature_decicelsius = 5u;
    reading->sensor_alert = false;
    reading->app_warning = true;
    return PACKET_OK;
}
FormatResult format_temperature(uint16_t temperature_decicelsius, char *text, size_t capacity)
{
    snprintf(text, capacity, "%u.%u", temperature_decicelsius / 10u, temperature_decicelsius % 10u);
    return FORMAT_OK;
}
"""
        with tempfile.TemporaryDirectory() as folder_text:
            source = Path(folder_text) / "sensor_packet.c"
            source.write_text(fake_parser, encoding="utf-8")
            build, _, text = build_and_run([HERE / "packet_demo.c", source])
        self.assertTrue(build.succeeded, build.diagnostics)
        self.assertEqual(text.splitlines()[0], "case 1: OK / 0.5 C / sensor_alert=0 / app_warning=1")

    def test_assert_passes_silently(self):
        build, exit_code, text = build_and_run([HERE / "assert_demo.c"])
        self.assertTrue(build.succeeded, build.diagnostics)
        self.assertEqual((exit_code, text), (0, ""))

    def test_failing_assert_stops_but_ndebug_removes_it(self):
        build, exit_code, _ = build_and_run([HERE / "assert_demo.c"], ("-DSHOW_FAILING_ASSERT",))
        self.assertTrue(build.succeeded, build.diagnostics)
        self.assertNotEqual(exit_code, 0)
        build, exit_code, _ = build_and_run([HERE / "assert_demo.c"], ("-DSHOW_FAILING_ASSERT", "-DNDEBUG"))
        self.assertTrue(build.succeeded, build.diagnostics)
        self.assertEqual(exit_code, 0)                     # assert가 사라져 틀린 기대도 통과한다


if __name__ == "__main__":
    unittest.main()
