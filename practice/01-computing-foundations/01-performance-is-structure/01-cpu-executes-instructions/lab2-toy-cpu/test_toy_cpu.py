"""TOY-32 시뮬레이터의 관찰 가능한 동작을 검증한다.

실행: python3 -m unittest discover -s lab2-toy-cpu -v  (차시 폴더에서)
"""

import unittest

from toy_cpu import (
    ADD_THREE_AND_FIVE_SOURCE,
    SUM_ONE_TO_TEN_SOURCE,
    AssemblyError,
    DecodedInstruction,
    ExecutionFault,
    InvalidInstructionError,
    Opcode,
    ToyCpu,
    assemble,
    decode_instruction,
    encode_instruction,
    estimate_pipelined_cycles,
    estimate_sequential_cycles,
)


def run_source(source_text: str, step_limit: int = 1_000):
    return ToyCpu(assemble(source_text)).run(step_limit=step_limit)


class ProgramExecutionTest(unittest.TestCase):
    def test_add_three_and_five_leaves_eight_in_r2(self) -> None:
        report = run_source(ADD_THREE_AND_FIVE_SOURCE)
        self.assertEqual(report.final_state.registers[2], 8)
        self.assertEqual(report.executed_instruction_count, 4)

    def test_sum_one_to_ten_stores_fifty_five_at_address_sixteen(self) -> None:
        report = run_source(SUM_ONE_TO_TEN_SOURCE)
        self.assertEqual(report.final_state.data_memory[16], 55)
        # 초기화 3 + 반복 10회 x 3 + STORE + HALT = 35
        self.assertEqual(report.executed_instruction_count, 35)
        # 마지막 반복에서는 r0 == r1이므로 분기가 성립하지 않는다
        self.assertEqual(report.taken_branch_count, 9)

    def test_program_counter_points_to_next_instruction_after_fetch(self) -> None:
        cpu = ToyCpu(assemble(ADD_THREE_AND_FIVE_SOURCE))
        cpu.fetch()
        self.assertEqual(cpu.state.program_counter, 1)

    def test_taken_branch_overrides_program_counter(self) -> None:
        cpu = ToyCpu(assemble("MOVI r0, 1\nBNE r0, r1, @3\nHALT\nHALT\n"))
        cpu.step(step_number=1)
        entry = cpu.step(step_number=2)
        self.assertTrue(entry.is_branch_taken)
        self.assertEqual(cpu.state.program_counter, 3)

    def test_subtraction_below_zero_wraps_to_32_bits(self) -> None:
        report = run_source("MOVI r0, 0\nMOVI r1, 1\nSUB r2, r0, r1\nHALT\n")
        self.assertEqual(report.final_state.registers[2], 0xFFFF_FFFF)

    def test_load_reads_value_written_by_store(self) -> None:
        report = run_source("MOVI r0, 42\nSTORE r0, [7]\nLOAD r3, [7]\nHALT\n")
        self.assertEqual(report.final_state.registers[3], 42)


class EncodingTest(unittest.TestCase):
    def test_decode_reverses_encode(self) -> None:
        instruction = DecodedInstruction(
            opcode=Opcode.ADD,
            destination_register=2,
            first_source_register=0,
            second_source_register=1,
        )
        self.assertEqual(decode_instruction(encode_instruction(instruction)), instruction)

    def test_add_r2_r0_r1_has_expected_bit_pattern(self) -> None:
        word = assemble("ADD r2, r0, r1")[0]
        self.assertEqual(word, 0x0220_1000)

    def test_unknown_opcode_is_rejected(self) -> None:
        with self.assertRaises(InvalidInstructionError):
            decode_instruction(0x4200_0000)

    def test_register_field_beyond_r7_is_rejected(self) -> None:
        with self.assertRaises(InvalidInstructionError):
            decode_instruction(0x0290_0000)  # ADD r9, r0, r0

    def test_immediate_wider_than_twelve_bits_is_rejected(self) -> None:
        with self.assertRaises(InvalidInstructionError):
            encode_instruction(DecodedInstruction(opcode=Opcode.MOVI, immediate=4096))


class AssemblerTest(unittest.TestCase):
    def test_unknown_mnemonic_reports_line_number(self) -> None:
        with self.assertRaisesRegex(AssemblyError, "2행"):
            assemble("MOVI r0, 1\nMUL r2, r0, r0\n")

    def test_undefined_label_is_rejected(self) -> None:
        with self.assertRaises(AssemblyError):
            assemble("BNE r0, r1, nowhere\nHALT\n")

    def test_wrong_operand_count_is_rejected(self) -> None:
        with self.assertRaises(AssemblyError):
            assemble("ADD r0, r1\n")

    def test_forward_label_resolves_to_later_address(self) -> None:
        words = assemble("BNE r0, r1, finish\nMOVI r0, 1\nfinish: HALT\n")
        self.assertEqual(decode_instruction(words[0]).immediate, 2)


class ExecutionFaultTest(unittest.TestCase):
    def test_infinite_loop_stops_at_step_limit(self) -> None:
        with self.assertRaises(ExecutionFault):
            run_source("MOVI r0, 1\nspin: BNE r0, r1, spin\n", step_limit=50)

    def test_program_without_halt_fails_when_counter_leaves_program(self) -> None:
        with self.assertRaises(ExecutionFault):
            run_source("MOVI r0, 1\n")

    def test_load_outside_data_memory_is_rejected(self) -> None:
        with self.assertRaises(ExecutionFault):
            run_source("LOAD r0, [300]\nHALT\n")

    def test_empty_program_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            ToyCpu([])


class CycleModelTest(unittest.TestCase):
    def test_sequential_model_spends_three_cycles_per_instruction(self) -> None:
        estimate = estimate_sequential_cycles(35)
        self.assertEqual(estimate.total_cycles, 105)
        self.assertAlmostEqual(estimate.cycles_per_instruction, 3.0)

    def test_pipeline_model_for_sum_program(self) -> None:
        # 채우기 2 + 명령 35 + 성립 분기 9 x 2 = 55
        estimate = estimate_pipelined_cycles(instruction_count=35, taken_branch_count=9)
        self.assertEqual(estimate.total_cycles, 55)
        self.assertAlmostEqual(estimate.cycles_per_instruction, 55 / 35)

    def test_pipeline_without_branches_approaches_cpi_of_one(self) -> None:
        estimate = estimate_pipelined_cycles(instruction_count=1_000, taken_branch_count=0)
        self.assertLess(estimate.cycles_per_instruction, 1.01)

    def test_more_taken_branches_than_instructions_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            estimate_pipelined_cycles(instruction_count=3, taken_branch_count=4)


if __name__ == "__main__":
    unittest.main()
