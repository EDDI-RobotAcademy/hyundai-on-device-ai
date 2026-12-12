"""Lab 4 단위 테스트: 조각의 실제 결과, struct_layout, 센서 연습 점검기.

C 컴파일러가 없으면 건너뛴다. 실행: python3 -m unittest discover -s lab4-struct-and-sensor -v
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

import struct_lab  # noqa: E402  (Lab 1 폴더를 sys.path에 넣는다)
import c_build  # noqa: E402

COMPILER = c_build.find_compiler()
NEEDS_COMPILER = unittest.skipIf(COMPILER is None, "C 컴파일러가 없다")

CORRECT_SENSOR = r"""
#include "sensor.h"

SensorResult update_sensor(Sensor *sensor, float new_temperature_celsius)
{
    if (sensor == NULL) {
        return SENSOR_RESULT_NULL_ARGUMENT;
    }
    if (!(new_temperature_celsius >= SENSOR_MINIMUM_CELSIUS && new_temperature_celsius <= SENSOR_MAXIMUM_CELSIUS)) {
        return SENSOR_RESULT_OUT_OF_RANGE;
    }
    sensor->temperature_celsius = new_temperature_celsius;
    if (new_temperature_celsius >= SENSOR_DANGER_CELSIUS) {
        sensor->status = SENSOR_STATUS_DANGER;
    } else if (new_temperature_celsius >= SENSOR_CAUTION_CELSIUS) {
        sensor->status = SENSOR_STATUS_CAUTION;
    } else {
        sensor->status = SENSOR_STATUS_NORMAL;
    }
    return SENSOR_RESULT_OK;
}

SensorResult count_sensors_with_status(const Sensor *sensors, size_t count, SensorStatus status, size_t *matched)
{
    if (sensors == NULL || matched == NULL) {
        return SENSOR_RESULT_NULL_ARGUMENT;
    }
    if (status != SENSOR_STATUS_NORMAL && status != SENSOR_STATUS_CAUTION && status != SENSOR_STATUS_DANGER) {
        return SENSOR_RESULT_OUT_OF_RANGE;
    }
    size_t total = 0;
    for (size_t i = 0; i < count; ++i) {
        if (sensors[i].status == status) {
            ++total;
        }
    }
    *matched = total;
    return SENSOR_RESULT_OK;
}

SensorResult find_hottest_sensor(const Sensor *sensors, size_t count, const Sensor **hottest)
{
    if (sensors == NULL || hottest == NULL) {
        return SENSOR_RESULT_NULL_ARGUMENT;
    }
    if (count == 0) {
        return SENSOR_RESULT_NOT_FOUND;
    }
    const Sensor *best = &sensors[0];
    for (size_t i = 1; i < count; ++i) {
        if (sensors[i].temperature_celsius > best->temperature_celsius) {
            best = &sensors[i];
        }
    }
    *hottest = best;
    return SENSOR_RESULT_OK;
}
"""


def run_reveal(section: int) -> list[str]:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        assert struct_lab.main(["reveal", str(section)]) == 0
    return output.getvalue().splitlines()


def shown(lines: list[str]) -> list[str]:
    return [line.removeprefix("  → ") for line in lines if line.startswith("  → ")]


def run_checker(implementation: str | None) -> c_build.CheckerRun:
    with tempfile.TemporaryDirectory() as folder_text:
        folder = Path(folder_text)
        source = HERE / "sensor.c"
        if implementation is not None:
            source = folder / "sensor.c"
            source.write_text(implementation, encoding="utf-8")
        return c_build.run_exercise_checker(COMPILER, folder, HERE, source, "check_sensor")


@NEEDS_COMPILER
class RevealTest(unittest.TestCase):
    def test_structs(self):
        self.assertEqual(shown(run_reveal(1)), ["7 25.5", "25.5 99.0", "3 0.0 0", "1 9", "9 9"])

    def test_sizes_and_padding(self):
        self.assertEqual(shown(run_reveal(2)), ["12", "6", "0 4 8", "8", "12", "16", "120"])

    def test_pointers_and_const(self):
        lines = run_reveal(3)
        values = shown(lines)
        self.assertEqual(values[0:2], ["30.0", "1"])
        self.assertIn("컴파일 실패", values[2])          # *p.id
        self.assertEqual(values[3:5], ["25.5", "40.0"])
        self.assertIn("컴파일 실패", values[5])          # const 경로로 쓰기
        self.assertEqual(values[6:], ["31.0", "30"])      # 본문 26절 정답 ② 30
        const_part = "\n".join(lines).split("[3-5]")[1].split("[3-6]")[0]
        self.assertTrue("read-only" in const_part or "const" in const_part, const_part)

    def test_predict_shows_prelude_once(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(struct_lab.main(["predict", "2"]), 0)
        self.assertEqual(output.getvalue().count("float temperature_celsius;"), 1)


@NEEDS_COMPILER
class StructLayoutTest(unittest.TestCase):
    def test_layout_program(self):
        with tempfile.TemporaryDirectory() as folder_text:
            executable = c_build.executable_path(Path(folder_text), "struct_layout")
            build = c_build.build_program(COMPILER, [HERE / "struct_layout.c"], executable, ("-O0",))
            self.assertTrue(build.succeeded, build.diagnostics)
            self.assertNotIn("warning", build.diagnostics)
            completed = c_build.run_program(executable)
        self.assertEqual(completed.returncode, 0)
        rows = {line.split()[0]: line.split() for line in completed.stdout.splitlines()
                if line[:1].isalpha() and len(line.split()) > 1 and line.split()[1].isdigit()}
        self.assertEqual(rows["Example"][1:5], ["12", "4", "6", "6"])
        self.assertEqual(rows["Reordered"][1:5], ["8", "4", "6", "2"])
        self.assertEqual(rows["Sensor"][1:5], ["12", "4", "12", "0"])
        self.assertEqual(rows["Reading"][1:5], ["16", "8", "9", "7"])
        self.assertIn("01 AA AA AA 04 03 02 01 02 AA AA AA", completed.stdout)   # 리틀 엔디언, 패딩에 0xAA


@NEEDS_COMPILER
class SensorCheckerTest(unittest.TestCase):
    def assert_caught(self, original: str, mutated: str) -> None:
        self.assertEqual(CORRECT_SENSOR.count(original), 1, original)
        run = run_checker(CORRECT_SENSOR.replace(original, mutated))
        self.assertTrue(run.build.succeeded, run.build.diagnostics)
        self.assertNotEqual(run.exit_code, 0, f"잡지 못한 결함: {mutated!r}\n{run.output}")

    def test_starter_is_reported_as_not_written(self):
        run = run_checker(None)
        self.assertEqual(run.exit_code, 1, run.build.diagnostics)
        self.assertEqual(run.output.count("아직 작성하지 않았다"), 3)

    def test_correct_implementation_passes_without_warnings(self):
        run = run_checker(CORRECT_SENSOR)
        self.assertEqual(run.exit_code, 0, run.output)
        self.assertNotIn("warning", run.build.diagnostics)
        for line in ("■ update_sensor: 23/23 통과", "■ count_sensors_with_status: 10/10 통과",
                     "■ find_hottest_sensor: 10/10 통과"):
            self.assertIn(line, run.output)

    def test_lecture_range_check_lets_nan_through(self):
        lecture = CORRECT_SENSOR.replace(
            "if (!(new_temperature_celsius >= SENSOR_MINIMUM_CELSIUS && new_temperature_celsius <= SENSOR_MAXIMUM_CELSIUS))",
            "if (new_temperature_celsius < SENSOR_MINIMUM_CELSIUS || new_temperature_celsius > SENSOR_MAXIMUM_CELSIUS)")
        run = run_checker(lecture)
        self.assertEqual(run.exit_code, 1)
        self.assertIn("NaN은 거절", run.output)
        self.assertIn("■ update_sensor: 21/23 통과", run.output)

    def test_update_mutations(self):
        self.assert_caught("new_temperature_celsius >= SENSOR_DANGER_CELSIUS", "new_temperature_celsius > SENSOR_DANGER_CELSIUS")
        self.assert_caught("new_temperature_celsius >= SENSOR_CAUTION_CELSIUS", "new_temperature_celsius > SENSOR_CAUTION_CELSIUS")
        self.assert_caught("new_temperature_celsius <= SENSOR_MAXIMUM_CELSIUS", "new_temperature_celsius < SENSOR_MAXIMUM_CELSIUS")
        self.assert_caught("    sensor->temperature_celsius = new_temperature_celsius;\n", "")
        self.assert_caught("    if (sensor == NULL) {\n        return SENSOR_RESULT_NULL_ARGUMENT;\n    }\n", "")

    def test_count_mutations(self):
        self.assert_caught("for (size_t i = 0; i < count; ++i) {\n        if (sensors[i].status",
                           "for (size_t i = 0; i <= count; ++i) {\n        if (sensors[i].status")
        self.assert_caught(" && status != SENSOR_STATUS_DANGER", "")
        self.assert_caught("    *matched = total;", "    *matched = total + (count == 0);")

    def test_find_mutations(self):
        self.assert_caught("if (sensors[i].temperature_celsius > best->temperature_celsius)",
                           "if (sensors[i].temperature_celsius >= best->temperature_celsius)")
        self.assert_caught("for (size_t i = 1; i < count; ++i)", "for (size_t i = 1; i <= count; ++i)")
        self.assert_caught("    if (count == 0) {\n        return SENSOR_RESULT_NOT_FOUND;\n    }\n", "")


if __name__ == "__main__":
    unittest.main()
