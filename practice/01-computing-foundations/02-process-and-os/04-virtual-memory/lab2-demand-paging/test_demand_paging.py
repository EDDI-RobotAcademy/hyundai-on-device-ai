"""demand_paging 테스트. 실제로 작은 메모리(16 MiB)를 예약해 OS 카운터를 읽는다.

VSZ·RSS는 프로세스 전체 값이라 Python 할당기 등의 움직임이 섞인다. 그래서 기준은 영역 크기의 절반처럼 넉넉하게 잡았다."""

import contextlib
import io
import unittest

import demand_paging as paging

SIZE_BYTES = 16 * paging.BYTES_PER_MEBIBYTE
HALF_PAGES = SIZE_BYTES // 2 // paging.PAGE_SIZE_BYTES


class ParseTest(unittest.TestCase):
    def test_kibibyte_fields(self):
        text = "Name:\tpython3\nVmSize:\t  204800 kB\nVmRSS:\t   10240 kB\nThreads:\t1\n"
        self.assertEqual(paging.parse_kibibyte_fields(text, ("VmSize", "VmRSS")),
                         {"VmSize": 204800 * 1024, "VmRSS": 10240 * 1024})
        self.assertEqual(paging.parse_kibibyte_fields("VmSize: x kB\n", ("VmSize",)), {})

    def test_size_limit(self):
        paging.check_size_allowed(100, None)  # 알 수 없으면 막지 않는다
        paging.check_size_allowed(50, 100)
        with self.assertRaises(ValueError):
            paging.check_size_allowed(51, 100)


class ReserveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.steps = paging.run_reserve_experiment(SIZE_BYTES)

    def test_reserve_grows_virtual_not_resident(self):
        start, reserved = self.steps[0], self.steps[1]
        self.assertGreaterEqual(reserved.counters.virtual_bytes - start.counters.virtual_bytes, SIZE_BYTES / 2)
        self.assertLess(reserved.counters.resident_bytes - start.counters.resident_bytes, SIZE_BYTES / 4)

    def test_first_write_faults_and_becomes_resident(self):
        reserved, first_write = self.steps[1], self.steps[2]
        self.assertEqual(first_write.touched_pages, HALF_PAGES)
        self.assertGreaterEqual(first_write.fault_delta, HALF_PAGES // 2)
        self.assertGreaterEqual(first_write.counters.resident_bytes - reserved.counters.resident_bytes, SIZE_BYTES / 4)

    def test_second_write_has_few_faults(self):
        self.assertLess(self.steps[3].fault_delta, HALF_PAGES // 10)

    def test_release_returns_virtual(self):
        before_release, released = self.steps[4], self.steps[5]
        self.assertGreaterEqual(before_release.counters.virtual_bytes - released.counters.virtual_bytes,
                                SIZE_BYTES / 2)

    def test_invalid_size(self):
        for size in (paging.PAGE_SIZE_BYTES, paging.PAGE_SIZE_BYTES * 3 + 1):
            with self.assertRaises(ValueError):
                paging.run_reserve_experiment(size)


class BytearrayTest(unittest.TestCase):
    def test_faults_happen_while_creating(self):
        steps = paging.run_bytearray_experiment(SIZE_BYTES)
        pages = SIZE_BYTES // paging.PAGE_SIZE_BYTES
        self.assertGreaterEqual(steps[1].fault_delta, pages // 2)  # 0으로 채우며 만든다
        self.assertLess(steps[2].fault_delta, pages // 10)         # 이미 상주한 페이지에 쓰기
        self.assertEqual(steps[2].touched_pages, pages)


class CommandLineTest(unittest.TestCase):
    def test_small_runs(self):
        for command in ("reserve", "bytearray"):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(paging.main([command, "--size-mib", "4"]), 0)
            self.assertIn("RSS", output.getvalue())

    def test_invalid_arguments(self):
        for arguments in (["reserve", "--size-mib", "0"], ["reserve", "--size-mib", "1025"], ["bytearray", "--size-mib", "x"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                paging.main(arguments)


if __name__ == "__main__":
    unittest.main()
