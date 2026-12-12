"""windows_cache_info 테스트. 묶기·계산은 모든 OS에서, 실제 API 호출은 Windows에서만 검증한다."""

import sys
import unittest
from unittest import mock

import windows_cache_info as cache_info
from windows_cache_info import CacheType, RawCacheDescriptor

KIB = 1024
MIB = 1024 * 1024


def make_descriptor(level, cache_type, size_bytes, associativity, processor_mask, line_size_bytes=64):
    return RawCacheDescriptor(level=level, cache_type=cache_type, size_bytes=size_bytes,
                              line_size_bytes=line_size_bytes, associativity=associativity,
                              processor_mask=processor_mask)


def make_two_core_descriptors():
    """코어 2개(논리 CPU 4개, SMT 2): 코어마다 L1d/L1i/L2, 모두가 공유하는 L3 하나."""
    descriptors = []
    for core_mask in (0b0011, 0b1100):
        descriptors.append(make_descriptor(1, CacheType.INSTRUCTION, 32 * KIB, 8, core_mask))
        descriptors.append(make_descriptor(1, CacheType.DATA, 48 * KIB, 12, core_mask))
        descriptors.append(make_descriptor(2, CacheType.UNIFIED, 1 * MIB, 16, core_mask))
    descriptors.append(make_descriptor(3, CacheType.UNIFIED, 32 * MIB, 16, 0b1111))
    return descriptors


class SummarizeTest(unittest.TestCase):
    def test_groups_per_core_caches_and_orders_levels(self):
        summaries = cache_info.summarize_cache_descriptors(make_two_core_descriptors())
        self.assertEqual([summary.name for summary in summaries], ["L1d", "L1i", "L2", "L3"])
        self.assertEqual([summary.instance_count for summary in summaries], [2, 2, 2, 1])

    def test_sharing_count_comes_from_processor_mask(self):
        summaries = cache_info.summarize_cache_descriptors(make_two_core_descriptors())
        self.assertEqual([summary.logical_processors_sharing for summary in summaries], [2, 2, 2, 4])

    def test_total_size_multiplies_instances(self):
        level_two = cache_info.summarize_cache_descriptors(make_two_core_descriptors())[2]
        self.assertEqual(level_two.total_size_bytes, 2 * MIB)

    def test_set_count_is_size_over_ways_times_line(self):
        level_one_data = cache_info.summarize_cache_descriptors(make_two_core_descriptors())[0]
        self.assertEqual(level_one_data.set_count, 64)  # 48 KiB / (12 x 64 B)

    def test_fully_associative_cache_has_one_set(self):
        summary = cache_info.summarize_cache_descriptors(
            [make_descriptor(1, CacheType.DATA, 4 * KIB, cache_info.FULLY_ASSOCIATIVE_MARKER, 0b1)])[0]
        self.assertTrue(summary.is_fully_associative)
        self.assertIsNone(summary.way_count)
        self.assertEqual(summary.set_count, 1)

    def test_unreported_ways_or_line_give_unknown_sets(self):
        unknown_ways = cache_info.summarize_cache_descriptors([make_descriptor(2, CacheType.UNIFIED, MIB, 0, 0b1)])[0]
        unknown_line = cache_info.summarize_cache_descriptors(
            [make_descriptor(2, CacheType.UNIFIED, MIB, 16, 0b1, line_size_bytes=0)])[0]
        self.assertIsNone(unknown_ways.set_count)
        self.assertIsNone(unknown_line.set_count)

    def test_table_shows_unknown_values_as_question_mark(self):
        table = cache_info.format_summary_table(
            cache_info.summarize_cache_descriptors([make_descriptor(2, CacheType.UNIFIED, MIB, 0, 0b1)]))
        self.assertIn("L2", table)
        self.assertIn("?", table.splitlines()[1])


class ValidationTest(unittest.TestCase):
    def test_rejects_impossible_descriptor_values(self):
        with self.assertRaises(ValueError):
            make_descriptor(0, CacheType.DATA, 32 * KIB, 8, 0b1)
        with self.assertRaises(ValueError):
            make_descriptor(1, CacheType.DATA, 0, 8, 0b1)
        with self.assertRaises(ValueError):
            make_descriptor(1, CacheType.DATA, 32 * KIB, -1, 0b1)


class PlatformTest(unittest.TestCase):
    def test_non_windows_is_reported_not_faked(self):
        with mock.patch.object(cache_info.sys, "platform", "linux"):
            with self.assertRaises(cache_info.UnsupportedPlatformError):
                cache_info.read_cache_descriptors()
            self.assertEqual(cache_info.main([]), 1)

    @unittest.skipUnless(sys.platform == "win32", "실제 Windows API 호출은 Windows에서만 검증한다")
    def test_real_api_reports_level_one_data_cache(self):
        summaries = cache_info.summarize_cache_descriptors(cache_info.read_cache_descriptors())
        level_one_data = [summary for summary in summaries if summary.name == "L1d"]
        self.assertTrue(level_one_data)
        self.assertGreater(level_one_data[0].line_size_bytes, 0)


if __name__ == "__main__":
    unittest.main()
