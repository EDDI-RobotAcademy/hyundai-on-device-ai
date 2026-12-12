"""address_translation 모형 테스트."""

import contextlib
import io
import unittest

import address_translation as translation
from address_translation import AccessKind, Machine, Outcome, Region


class AddressSplitTest(unittest.TestCase):
    def test_lecture_address(self):
        self.assertEqual(translation.split_address(0x1234, 4096), (1, 0x234))
        self.assertEqual(translation.split_address(0x1234, 16384), (0, 0x1234))  # 16 KiB 페이지라면

    def test_invalid(self):
        with self.assertRaises(ValueError):
            translation.split_address(-1, 4096)
        for size in (0, 100, 3000, 4095):
            with self.assertRaises(ValueError):
                translation.validate_page_size(size)


class LectureTest(unittest.TestCase):
    def test_same_virtual_address_different_physical(self):
        first_b, first_a, second_b = translation.run_lecture()
        self.assertEqual(first_b.physical_address, 0x9234)
        self.assertEqual(first_a.physical_address, 0x3234)
        self.assertEqual([first_b.outcome, first_a.outcome, second_b.outcome],
                         [Outcome.TLB_MISS, Outcome.TLB_MISS, Outcome.TLB_HIT])


class FaultTest(unittest.TestCase):
    def setUp(self):
        self.machine = Machine(frame_count=4, tlb_entries=4)
        self.machine.create_process("P", [Region("code", 0, 1, translation.CODE),
                                          Region("heap", 2, 2, translation.READ_WRITE)])

    def access(self, address, kind=AccessKind.READ, process_name="P"):
        return self.machine.access(process_name, address, kind)

    def test_demand_paging_then_hit(self):
        first = self.access(0x2010, AccessKind.WRITE)
        self.assertEqual(first.outcome, Outcome.MINOR_FAULT_ZERO)
        self.assertTrue(first.outcome.is_page_fault and first.outcome.is_successful)
        self.assertEqual(self.access(0x2fff).outcome, Outcome.TLB_HIT)
        self.assertEqual(self.access(0x2fff).physical_address % 4096, 0xfff)  # 오프셋은 그대로

    def test_protection_and_segmentation(self):
        self.assertEqual(self.access(0x0000, AccessKind.WRITE).outcome, Outcome.PROTECTION_FAULT)
        self.assertEqual(self.access(0x2000, AccessKind.EXECUTE).outcome, Outcome.PROTECTION_FAULT)
        self.assertEqual(self.access(0x1000).outcome, Outcome.SEGMENTATION_FAULT)  # 영역 사이의 빈 페이지
        self.assertEqual(self.access(0x4000).outcome, Outcome.SEGMENTATION_FAULT)
        self.assertEqual(self.machine.frame_reference_counts, {})  # 실패한 접근은 프레임을 쓰지 않는다
        self.assertIsNone(self.access(0x4000).physical_address)

    def test_tlb_miss_is_not_a_fault(self):
        machine = Machine(frame_count=8, tlb_entries=1)
        machine.create_process("P", [Region("heap", 0, 2, translation.READ_WRITE)])
        machine.access("P", 0x0000, AccessKind.READ)
        machine.access("P", 0x1000, AccessKind.READ)  # TLB 1칸: 페이지 0의 변환이 밀려난다
        again = machine.access("P", 0x0000, AccessKind.READ)
        self.assertEqual(again.outcome, Outcome.TLB_MISS)
        self.assertFalse(again.outcome.is_page_fault)

    def test_out_of_memory(self):
        machine = Machine(frame_count=1, tlb_entries=4)
        machine.create_process("P", [Region("heap", 0, 2, translation.READ_WRITE)])
        self.assertEqual(machine.access("P", 0x0000, AccessKind.WRITE).outcome, Outcome.MINOR_FAULT_ZERO)
        self.assertEqual(machine.access("P", 0x1000, AccessKind.WRITE).outcome, Outcome.OUT_OF_MEMORY)


class CopyOnWriteTest(unittest.TestCase):
    def setUp(self):
        self.machine = Machine(frame_count=8, tlb_entries=8)
        self.machine.create_process("P", [Region("heap", 0, 2, translation.READ_WRITE)])
        self.machine.access("P", 0x0000, AccessKind.WRITE)
        self.machine.access("P", 0x1000, AccessKind.WRITE)
        self.machine.fork("P", "C")

    def test_fork_shares_frames(self):
        parent, child = self.machine.address_spaces["P"], self.machine.address_spaces["C"]
        self.assertEqual(parent.page_table[0].frame_number, child.page_table[0].frame_number)
        self.assertEqual(self.machine.frame_reference_counts[parent.page_table[0].frame_number], 2)
        self.assertEqual(len(self.machine.frame_reference_counts), 2)  # fork 직후 새 프레임 없음

    def test_read_after_fork_is_not_a_fault(self):
        self.assertEqual(self.machine.access("C", 0x0000, AccessKind.READ).outcome, Outcome.TLB_MISS)

    def test_parent_tlb_cannot_bypass_copy_on_write(self):
        self.assertEqual(self.machine.access("P", 0x0000, AccessKind.WRITE).outcome, Outcome.MINOR_FAULT_COPY)

    def test_write_copies_only_that_page(self):
        record = self.machine.access("C", 0x0004, AccessKind.WRITE)
        self.assertEqual(record.outcome, Outcome.MINOR_FAULT_COPY)
        parent, child = self.machine.address_spaces["P"], self.machine.address_spaces["C"]
        self.assertNotEqual(parent.page_table[0].frame_number, child.page_table[0].frame_number)
        self.assertEqual(parent.page_table[1].frame_number, child.page_table[1].frame_number)
        self.assertEqual(len(self.machine.frame_reference_counts), 3)
        # 이제 부모는 혼자 쓰는 페이지: 복사 없이 쓰기 권한만 되살린다
        before = dict(self.machine.frame_reference_counts)
        self.assertEqual(self.machine.access("P", 0x0004, AccessKind.WRITE).outcome, Outcome.MINOR_FAULT_COPY)
        self.assertEqual(self.machine.frame_reference_counts, before)
        self.assertEqual(self.machine.access("P", 0x0008, AccessKind.WRITE).outcome, Outcome.TLB_HIT)


class SetupValidationTest(unittest.TestCase):
    def test_overlapping_regions_and_duplicates(self):
        machine = Machine(frame_count=4, tlb_entries=4)
        with self.assertRaises(ValueError):
            machine.create_process("P", [Region("a", 0, 2, translation.READ_WRITE),
                                         Region("b", 1, 2, translation.READ_WRITE)])
        machine.create_process("Q", [Region("a", 0, 1, translation.READ_WRITE)])
        with self.assertRaises(ValueError):
            machine.create_process("Q", [])
        machine.map_page("Q", 0, 2)
        with self.assertRaises(ValueError):
            machine.map_page("Q", 5, 3)

    def test_machine_bounds(self):
        for arguments in ((0, 4), (4, 0), (translation.MAX_FRAME_COUNT + 1, 4)):
            with self.assertRaises(ValueError):
                Machine(*arguments)


class ExperimentTest(unittest.TestCase):
    def test_tlb_working_set(self):
        small = translation.run_tlb_experiment(page_count=8, tlb_entries=16, passes=3)
        large = translation.run_tlb_experiment(page_count=32, tlb_entries=16, passes=3)
        self.assertEqual(small[Outcome.TLB_HIT], 16)
        self.assertEqual(small[Outcome.MINOR_FAULT_ZERO], 8)
        self.assertEqual(large[Outcome.TLB_HIT], 0)  # LRU + 순차 반복: 매번 밀려난다
        self.assertEqual(large[Outcome.TLB_MISS], 64)
        self.assertEqual(large[Outcome.MINOR_FAULT_ZERO], 32)  # 폴트는 첫 바퀴뿐

    def test_trace_outcomes(self):
        outcomes = [record.outcome for record in translation.run_trace()]
        self.assertEqual(outcomes.count(Outcome.PROTECTION_FAULT), 2)
        self.assertEqual(outcomes.count(Outcome.SEGMENTATION_FAULT), 1)
        self.assertEqual(outcomes.count(Outcome.MINOR_FAULT_COPY), 2)


class CommandLineTest(unittest.TestCase):
    def test_commands(self):
        for arguments, marker in ((["lecture"], "0x09234"), (["trace"], "MINOR_FAULT_COPY"),
                                  (["tlb", "--pages", "8"], "TLB_HIT")):
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(translation.main(arguments), 0)
            self.assertIn(marker, output.getvalue())

    def test_invalid_arguments(self):
        for arguments in (["tlb", "--pages", "0"], ["tlb", "--tlb-entries", "x"], ["nothing"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                translation.main(arguments)


if __name__ == "__main__":
    unittest.main()
