"""array_cost 테스트: 크기·메모리 공유 같은 정확한 값과, 시간의 '몇 배' 수준의 큰 차이만 확인한다.

시간 비교는 바쁜 장비에서도 흔들리지 않도록 큰 차이만 본다.
"""

import contextlib
import io
import unittest

import array_cost as cost


class VectorizeTest(unittest.TestCase):
    def test_small_arrays_lose_large_arrays_win(self):
        small, large = cost.measure_vectorize([10, 200_000])
        self.assertGreater(small.array_seconds, small.list_seconds)        # 원소 10개: 호출 고정 비용이 더 크다
        self.assertLess(large.array_seconds, large.list_seconds / 3)       # 20만 개: 배열 연산이 훨씬 빠르다

    def test_size_limits(self):
        for size in (0, cost.MAX_ELEMENTS + 1):
            with self.assertRaises(ValueError):
                cost.measure_vectorize([size])


class DtypeTest(unittest.TestCase):
    def test_bytes_per_dtype(self):
        rows = cost.measure_dtype()
        self.assertEqual([row.data_bytes for row in rows[:3]], [921_600, 3_686_400, 7_372_800])   # 본문 22절


class CopiesTest(unittest.TestCase):
    def test_only_slice_shares_memory(self):
        rows = cost.measure_copies(100_000)
        self.assertEqual([row.shares_memory for row in rows], [True, False, False, False])
        self.assertLess(rows[0].seconds * 10, rows[1].seconds)   # 뷰는 원소 수와 상관없이 짧다

    def test_size_limits(self):
        for size in (9, cost.MAX_ELEMENTS + 1):
            with self.assertRaises(ValueError):
                cost.measure_copies(size)


class RowsTest(unittest.TestCase):
    def test_same_answer_much_faster(self):
        measured = cost.measure_rows(20_000)
        self.assertEqual(measured.loop_count, measured.column_count)
        self.assertGreater(measured.loop_seconds, measured.column_seconds * 10)

    def test_row_limits(self):
        for rows in (0, cost.MAX_ROWS + 1):
            with self.assertRaises(ValueError):
                cost.measure_rows(rows)


class CommandTest(unittest.TestCase):
    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(cost.main(["vectorize", "--sizes", "10,1000"]), 0)
            self.assertEqual(cost.main(["copies", "--size", "1000"]), 0)
            self.assertEqual(cost.main(["rows", "--rows", "1000"]), 0)
        self.assertIn("배열÷list", output.getvalue())
        self.assertIn("메모리 공유", output.getvalue())

    def test_bad_inputs(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cost.main(["vectorize", "--sizes", "ten"]), 2)
            self.assertEqual(cost.main(["vectorize", "--sizes", "1,2,3,4,5,6,7"]), 2)
            self.assertEqual(cost.main(["rows", "--rows", "0"]), 2)


if __name__ == "__main__":
    unittest.main()
