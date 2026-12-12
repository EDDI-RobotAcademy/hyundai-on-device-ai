"""image_buffer_cost의 관찰 가능한 동작을 검증한다.

실행: python3 -m unittest discover -s lab4-access-and-copy-cost -v  (차시 폴더에서)
"""

import unittest

from image_buffer_cost import (
    FrameShape,
    measure_mean_elapsed_ns,
    measure_peak_allocation,
    simulate_pipeline_retention,
)

VGA_COLOR_FRAME = FrameShape(height_pixels=480, width_pixels=640, channel_count=3)


class FrameShapeTest(unittest.TestCase):
    def test_vga_color_frame_matches_lecture_example(self) -> None:
        self.assertEqual(VGA_COLOR_FRAME.size_bytes, 921_600)

    def test_two_bytes_per_channel_doubles_size(self) -> None:
        wide_frame = FrameShape(height_pixels=480, width_pixels=640, channel_count=3, bytes_per_channel=2)
        self.assertEqual(wide_frame.size_bytes, 2 * VGA_COLOR_FRAME.size_bytes)

    def test_non_positive_dimension_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            FrameShape(height_pixels=0, width_pixels=640, channel_count=3)
        with self.assertRaises(ValueError):
            FrameShape(height_pixels=480, width_pixels=-1, channel_count=3)

    def test_frame_larger_than_limit_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            FrameShape(height_pixels=100_000, width_pixels=100_000, channel_count=3)


class CopySemanticsTest(unittest.TestCase):
    def test_slice_is_independent_copy(self) -> None:
        frame = bytearray(8)
        sliced_copy = frame[:4]
        frame[0] = 255
        self.assertEqual(sliced_copy[0], 0)

    def test_memoryview_shares_original_buffer(self) -> None:
        frame = bytearray(8)
        shared_view = memoryview(frame)[:4]
        frame[0] = 255
        self.assertEqual(shared_view[0], 255)


class AllocationMeasurementTest(unittest.TestCase):
    def test_full_copy_allocates_at_least_frame_size(self) -> None:
        frame = bytearray(VGA_COLOR_FRAME.size_bytes)
        self.assertGreaterEqual(measure_peak_allocation(lambda: bytes(frame)), VGA_COLOR_FRAME.size_bytes)

    def test_memoryview_slice_allocates_far_less_than_frame(self) -> None:
        frame = bytearray(VGA_COLOR_FRAME.size_bytes)
        peak_bytes = measure_peak_allocation(lambda: memoryview(frame)[: len(frame) // 2])
        self.assertLess(peak_bytes, 4096)

    def test_copying_pipeline_retains_one_frame_per_stage(self) -> None:
        retained_bytes = simulate_pipeline_retention(VGA_COLOR_FRAME, stage_count=4, copy_each_stage=True)
        self.assertGreaterEqual(retained_bytes, 4 * VGA_COLOR_FRAME.size_bytes)
        self.assertLess(retained_bytes, 5 * VGA_COLOR_FRAME.size_bytes)

    def test_sharing_pipeline_retains_about_one_frame(self) -> None:
        retained_bytes = simulate_pipeline_retention(VGA_COLOR_FRAME, stage_count=4, copy_each_stage=False)
        self.assertGreaterEqual(retained_bytes, VGA_COLOR_FRAME.size_bytes)
        self.assertLess(retained_bytes, 2 * VGA_COLOR_FRAME.size_bytes)

    def test_zero_stage_pipeline_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            simulate_pipeline_retention(VGA_COLOR_FRAME, stage_count=0, copy_each_stage=True)

    def test_zero_repetitions_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            measure_mean_elapsed_ns(lambda: None, repetition_count=0)


if __name__ == "__main__":
    unittest.main()
