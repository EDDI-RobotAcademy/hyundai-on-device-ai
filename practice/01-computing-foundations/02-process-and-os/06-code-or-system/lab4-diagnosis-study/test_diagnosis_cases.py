"""diagnosis_cases 테스트: 네 사례가 바깥 관찰에서 서로 다른 신호를 내는지 실제 자식 프로세스로 확인한다."""

import contextlib
import io
import re
import unittest

import diagnosis_cases as cases
from process_states import ProcessSample

STUDY_SECONDS = 4.0


def sample(cpu_seconds, resident_bytes, write_bytes=None, switches=None, state=None):
    return ProcessSample(cpu_seconds, 0.0, resident_bytes, state, None, None, 0 if write_bytes is not None else None,
                         write_bytes, switches)


class PureTest(unittest.TestCase):
    def test_memory_limit(self):
        self.assertEqual(cases.memory_case_limit_bytes(100 * cases.MEBIBYTE), 25 * cases.MEBIBYTE)
        self.assertEqual(cases.memory_case_limit_bytes(64 * 1024 * cases.MEBIBYTE), cases.MEMORY_LIMIT_BYTES)

    def test_observation_row(self):
        row = cases.observation_row(sample(1.0, 0, 0, 10), sample(1.5, 64 * cases.MEBIBYTE, 2048 * 1024, 30, "S"),
                                    2.0, 3.0)
        self.assertEqual((row.cpu_percent, row.resident_mebibytes), (25.0, 64.0))
        self.assertEqual((row.write_kibibytes_per_second, row.voluntary_switches_per_second), (1024.0, 10.0))
        missing = cases.observation_row(sample(0, 0), sample(0, 0), 1.0, 1.0)
        self.assertIsNone(missing.write_kibibytes_per_second)
        self.assertIn(" -", cases.format_observation(missing))

    def test_calibration_scales_with_target(self):
        # 목표가 5배면 반복 횟수도 대략 5배 (보정 측정의 잡음을 고려해 2.5~10배)
        short, long = cases.calibrate_hash_iterations(0.01), cases.calibrate_hash_iterations(0.05)
        self.assertTrue(2.5 < long / short < 10, (short, long))


class CaseSignatureTest(unittest.TestCase):
    """사례마다 '증상'은 같은 형식이지만 원인 신호는 다르다."""

    @classmethod
    def setUpClass(cls):
        cls.results = {number: cases.study(number, STUDY_SECONDS) for number in cases.CASE_NUMBERS}

    def rows(self, number):
        rows = self.results[number].rows
        self.assertGreaterEqual(len(rows), 2, self.results[number].program_output)
        return rows

    def average_cpu(self, number):
        rows = self.rows(number)
        return sum(row.cpu_percent for row in rows) / len(rows)

    def test_memory_growth(self):
        rows = self.rows(1)
        self.assertGreater(rows[-1].resident_mebibytes - rows[0].resident_mebibytes, 20)
        self.assertLess(self.average_cpu(1), 30)

    def test_cpu_saturation(self):
        self.assertGreater(self.average_cpu(2), 70)
        rows = self.rows(2)
        self.assertLess(rows[-1].resident_mebibytes - rows[0].resident_mebibytes, 10)

    def test_lock_wait_is_slow_without_cpu(self):
        self.assertLess(self.average_cpu(3), 30)
        p95_values = [float(value) for value in re.findall(r"p95\s+([\d.]+)", self.results[3].program_output)]
        self.assertTrue(p95_values)
        self.assertGreater(max(p95_values), 20)        # 잠금을 쥔 40 ms 구간에 걸린 프레임
        writes = [row.write_kibibytes_per_second for row in self.rows(3) if row.write_kibibytes_per_second is not None]
        self.assertTrue(all(value < 100 for value in writes))

    def test_storage_writes(self):
        writes = [row.write_kibibytes_per_second for row in self.rows(4)]
        if writes[0] is None:
            self.skipTest("이 환경은 프로세스별 쓰기 바이트를 보고하지 않는다")
        self.assertGreater(max(writes), 2048)
        self.assertLess(self.average_cpu(4), 50)

    def test_cases_end_by_themselves(self):
        for number, result in self.results.items():
            self.assertIn("끝: 프레임", result.program_output, number)


class CommandLineTest(unittest.TestCase):
    def test_bounds(self):
        for arguments in (["run", "--case", "5"], ["run", "--case", "1", "--seconds", "601"],
                          ["study", "--case", "1", "--seconds", "1"], ["observe", "0"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cases.main(arguments)

    def test_observe_missing_process(self):
        child = cases.subprocess.Popen([cases.child_interpreter(), "-c", "pass"])
        child.wait()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cases.main(["observe", str(child.pid), "--count", "1"]), 1)


if __name__ == "__main__":
    unittest.main()
