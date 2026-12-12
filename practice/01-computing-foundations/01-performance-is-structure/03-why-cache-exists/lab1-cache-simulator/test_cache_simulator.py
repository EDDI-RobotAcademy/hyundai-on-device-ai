"""캐시 시뮬레이터의 관찰 가능한 동작을 검증한다.

실행: python3 -m unittest discover -s lab1-cache-simulator -v  (차시 폴더에서)
"""

import unittest

from cache_simulator import (
    CONFLICT_GEOMETRY,
    CONFLICT_TRACE,
    EXAMPLE_L1_GEOMETRY,
    LECTURE_GEOMETRY,
    LECTURE_TRACE,
    AccessOutcome,
    CacheGeometry,
    CacheSimulator,
    average_access_time_ns,
    matrix_traversal_addresses,
    simulate_addresses,
)


def run_trace(geometry, trace):
    simulator = CacheSimulator(geometry)
    return [simulator.access(address, label) for label, address in trace], simulator.statistics()


class LectureTableTest(unittest.TestCase):
    """본문 10절 표를 한 줄씩 재현한다."""

    def test_outcomes_match_lecture_table(self) -> None:
        records, _ = run_trace(LECTURE_GEOMETRY, LECTURE_TRACE)
        self.assertEqual(
            [record.outcome.is_hit for record in records],
            [False, False, True, False, False],
        )

    def test_least_recently_used_line_is_evicted(self) -> None:
        records, _ = run_trace(LECTURE_GEOMETRY, LECTURE_TRACE)
        line_of = dict(LECTURE_TRACE)
        self.assertEqual(records[3].evicted_line, line_of["B"] // 64)  # 4번째: C가 들어오며 B를 교체
        self.assertEqual(records[4].evicted_line, line_of["A"] // 64)  # 5번째: B가 들어오며 A를 교체

    def test_returning_after_eviction_is_capacity_miss(self) -> None:
        records, _ = run_trace(LECTURE_GEOMETRY, LECTURE_TRACE)
        self.assertIs(records[4].outcome, AccessOutcome.CAPACITY_MISS)


class MissClassificationTest(unittest.TestCase):
    def test_first_touch_is_compulsory_miss(self) -> None:
        simulator = CacheSimulator(EXAMPLE_L1_GEOMETRY)
        self.assertIs(simulator.access(4096).outcome, AccessOutcome.COMPULSORY_MISS)

    def test_same_cache_line_neighbor_is_hit(self) -> None:
        simulator = CacheSimulator(EXAMPLE_L1_GEOMETRY)
        simulator.access(0x1018)
        self.assertTrue(simulator.access(0x1019).outcome.is_hit)  # 본문 05절 예시
        self.assertFalse(simulator.access(0x1040).outcome.is_hit)  # 다음 64바이트 라인

    def test_lines_competing_for_one_set_cause_conflict_misses(self) -> None:
        _, statistics = run_trace(CONFLICT_GEOMETRY, CONFLICT_TRACE)
        self.assertEqual(statistics.compulsory_miss_count, 2)
        self.assertEqual(statistics.conflict_miss_count, 4)
        self.assertEqual(statistics.hit_count, 0)

    def test_working_set_larger_than_cache_causes_capacity_misses(self) -> None:
        geometry = CacheGeometry(line_size_bytes=64, set_count=1, way_count=4)
        five_lines_twice = [line * 64 for line in range(5)] * 2
        statistics = simulate_addresses(geometry, five_lines_twice)
        self.assertEqual(statistics.compulsory_miss_count, 5)
        self.assertEqual(statistics.capacity_miss_count, 5)


class MatrixTraversalTest(unittest.TestCase):
    def test_row_first_visits_consecutive_addresses(self) -> None:
        self.assertEqual(matrix_traversal_addresses(2, 3, 4, is_row_first=True), [0, 4, 8, 12, 16, 20])

    def test_column_first_jumps_by_row_length(self) -> None:
        self.assertEqual(matrix_traversal_addresses(2, 3, 4, is_row_first=False), [0, 12, 4, 16, 8, 20])

    def test_both_orders_touch_every_element_once(self) -> None:
        row_first = matrix_traversal_addresses(5, 7, 4, is_row_first=True)
        column_first = matrix_traversal_addresses(5, 7, 4, is_row_first=False)
        self.assertEqual(sorted(row_first), sorted(column_first))

    def test_row_first_hit_rate_is_fifteen_of_sixteen_for_int32(self) -> None:
        statistics = simulate_addresses(EXAMPLE_L1_GEOMETRY, matrix_traversal_addresses(128, 128, 4, True))
        self.assertAlmostEqual(statistics.hit_rate, 15 / 16)

    def test_column_first_on_power_of_two_width_thrashes(self) -> None:
        statistics = simulate_addresses(EXAMPLE_L1_GEOMETRY, matrix_traversal_addresses(128, 128, 4, False))
        self.assertEqual(statistics.hit_count, 0)

    def test_one_column_of_padding_restores_column_hits(self) -> None:
        statistics = simulate_addresses(EXAMPLE_L1_GEOMETRY, matrix_traversal_addresses(129, 129, 4, False))
        self.assertGreater(statistics.hit_rate, 0.9)


class AverageAccessTimeTest(unittest.TestCase):
    def test_lecture_example_values(self) -> None:
        self.assertAlmostEqual(average_access_time_ns(0.95, 1.0, 50.0), 3.45)
        self.assertAlmostEqual(average_access_time_ns(0.90, 1.0, 50.0), 5.90)

    def test_hit_rate_outside_range_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            average_access_time_ns(1.5, 1.0, 50.0)


class GeometryValidationTest(unittest.TestCase):
    def test_capacity_is_line_size_times_lines(self) -> None:
        self.assertEqual(EXAMPLE_L1_GEOMETRY.capacity_bytes, 32 * 1024)

    def test_non_power_of_two_line_size_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            CacheGeometry(line_size_bytes=48, set_count=64, way_count=8)

    def test_zero_ways_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            CacheGeometry(line_size_bytes=64, set_count=64, way_count=0)

    def test_negative_address_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            CacheSimulator(EXAMPLE_L1_GEOMETRY).access(-1)


if __name__ == "__main__":
    unittest.main()
