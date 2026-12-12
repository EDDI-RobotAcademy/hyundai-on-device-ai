"""TOY-32 교육용 CPU 시뮬레이터.

Fetch -> Decode -> Execute를 한 단계씩 실행하며 PC, 레지스터, 메모리의 변화를 기록한다.
실제 ISA(AArch64, x86-64)가 아니라 개념 학습을 위해 단순화한 모델이다.

명령어 인코딩 (32비트 고정 길이)::

    31      24 23  20 19  16 15  12 11          0
    +---------+------+------+------+-------------+
    | opcode  |  rd  | rs1  | rs2  |  immediate  |
    +---------+------+------+------+-------------+

- rd: 결과를 쓸 레지스터, rs1/rs2: 값을 읽을 레지스터 (r0~r7)
- immediate: 12비트 부호 없는 상수, 데이터 메모리 주소 또는 분기 목표 주소
- 주소 단위는 "명령어 1개(word)"다. 실제 AArch64는 바이트 주소를 쓰며 PC가 4씩 증가한다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from pathlib import Path
from typing import Sequence

REGISTER_COUNT = 8
WORD_MASK = 0xFFFF_FFFF
OPCODE_FIELD_MASK = 0xFF
REGISTER_FIELD_MASK = 0xF
IMMEDIATE_FIELD_MASK = 0xFFF
DATA_MEMORY_WORD_COUNT = 256
DEFAULT_STEP_LIMIT = 10_000
PIPELINE_STAGE_COUNT = 3
BRANCH_PENALTY_CYCLES = 2


class Opcode(IntEnum):
    """TOY-32 명령어. 멤버 이름이 어셈블리 니모닉이다."""

    MOVI = 0x01  # rd <- immediate
    ADD = 0x02  # rd <- rs1 + rs2
    SUB = 0x03  # rd <- rs1 - rs2
    ADDI = 0x04  # rd <- rs1 + immediate
    BNE = 0x05  # rs1 != rs2 이면 PC <- immediate
    LOAD = 0x06  # rd <- data_memory[immediate]
    STORE = 0x07  # data_memory[immediate] <- rs1
    HALT = 0xFF  # 실행 종료


class OperandKind(Enum):
    """어셈블리 피연산자의 의미. 인코딩의 어느 필드에 들어가는지를 결정한다."""

    DESTINATION_REGISTER = "destination_register"
    FIRST_SOURCE_REGISTER = "first_source_register"
    SECOND_SOURCE_REGISTER = "second_source_register"
    IMMEDIATE = "immediate"
    MEMORY_ADDRESS = "memory_address"
    BRANCH_TARGET = "branch_target"


OPERAND_LAYOUTS: dict[Opcode, tuple[OperandKind, ...]] = {
    Opcode.MOVI: (OperandKind.DESTINATION_REGISTER, OperandKind.IMMEDIATE),
    Opcode.ADD: (
        OperandKind.DESTINATION_REGISTER,
        OperandKind.FIRST_SOURCE_REGISTER,
        OperandKind.SECOND_SOURCE_REGISTER,
    ),
    Opcode.SUB: (
        OperandKind.DESTINATION_REGISTER,
        OperandKind.FIRST_SOURCE_REGISTER,
        OperandKind.SECOND_SOURCE_REGISTER,
    ),
    Opcode.ADDI: (
        OperandKind.DESTINATION_REGISTER,
        OperandKind.FIRST_SOURCE_REGISTER,
        OperandKind.IMMEDIATE,
    ),
    Opcode.BNE: (
        OperandKind.FIRST_SOURCE_REGISTER,
        OperandKind.SECOND_SOURCE_REGISTER,
        OperandKind.BRANCH_TARGET,
    ),
    Opcode.LOAD: (OperandKind.DESTINATION_REGISTER, OperandKind.MEMORY_ADDRESS),
    Opcode.STORE: (OperandKind.FIRST_SOURCE_REGISTER, OperandKind.MEMORY_ADDRESS),
    Opcode.HALT: (),
}

REGISTER_OPERAND_KINDS = frozenset(
    {
        OperandKind.DESTINATION_REGISTER,
        OperandKind.FIRST_SOURCE_REGISTER,
        OperandKind.SECOND_SOURCE_REGISTER,
    }
)


class InvalidInstructionError(ValueError):
    """인코딩할 수 없거나 해석(Decode)할 수 없는 명령어."""


class AssemblyError(ValueError):
    """어셈블리 소스의 문법 오류. 메시지에 행 번호를 포함한다."""


class ExecutionFault(RuntimeError):
    """실행 중 발생한 오류: PC 범위 이탈, 잘못된 메모리 주소, 실행 단계 한도 초과."""


@dataclass(frozen=True)
class DecodedInstruction:
    """Decode 단계의 결과: 비트 필드를 의미 있는 값으로 나눈 명령어."""

    opcode: Opcode
    destination_register: int = 0
    first_source_register: int = 0
    second_source_register: int = 0
    immediate: int = 0

    def to_assembly(self) -> str:
        """사람이 읽을 수 있는 어셈블리 표기로 바꾼다. 레이블 이름은 복원되지 않는다."""
        operand_texts = [
            _format_operand(kind, self) for kind in OPERAND_LAYOUTS[self.opcode]
        ]
        if not operand_texts:
            return self.opcode.name
        return f"{self.opcode.name} {', '.join(operand_texts)}"


def _format_operand(kind: OperandKind, instruction: DecodedInstruction) -> str:
    if kind is OperandKind.DESTINATION_REGISTER:
        return f"r{instruction.destination_register}"
    if kind is OperandKind.FIRST_SOURCE_REGISTER:
        return f"r{instruction.first_source_register}"
    if kind is OperandKind.SECOND_SOURCE_REGISTER:
        return f"r{instruction.second_source_register}"
    if kind is OperandKind.MEMORY_ADDRESS:
        return f"[{instruction.immediate}]"
    if kind is OperandKind.BRANCH_TARGET:
        return f"@{instruction.immediate}"
    return f"#{instruction.immediate}"


def encode_instruction(instruction: DecodedInstruction) -> int:
    """명령어를 32비트 기계어 word로 인코딩한다.

    Raises:
        InvalidInstructionError: 레지스터 번호나 immediate가 필드 범위를 벗어난 경우.
    """
    for register_number in (
        instruction.destination_register,
        instruction.first_source_register,
        instruction.second_source_register,
    ):
        if not 0 <= register_number < REGISTER_COUNT:
            raise InvalidInstructionError(
                f"레지스터 번호 {register_number}는 r0~r{REGISTER_COUNT - 1} 범위를 벗어난다"
            )
    if not 0 <= instruction.immediate <= IMMEDIATE_FIELD_MASK:
        raise InvalidInstructionError(
            f"immediate {instruction.immediate}는 0~{IMMEDIATE_FIELD_MASK} 범위를 벗어난다"
        )
    return (
        (int(instruction.opcode) << 24)
        | (instruction.destination_register << 20)
        | (instruction.first_source_register << 16)
        | (instruction.second_source_register << 12)
        | instruction.immediate
    )


def decode_instruction(instruction_word: int) -> DecodedInstruction:
    """32비트 기계어 word를 필드별로 해석한다 (Decode 단계).

    Raises:
        InvalidInstructionError: word가 32비트 범위를 벗어나거나, opcode를 모르거나,
            레지스터 번호가 존재하지 않는 레지스터를 가리키는 경우.
    """
    if not 0 <= instruction_word <= WORD_MASK:
        raise InvalidInstructionError(f"0x{instruction_word:X}는 32비트 word가 아니다")

    opcode_bits = (instruction_word >> 24) & OPCODE_FIELD_MASK
    try:
        opcode = Opcode(opcode_bits)
    except ValueError as unknown_opcode:
        raise InvalidInstructionError(
            f"알 수 없는 opcode 0x{opcode_bits:02X} (word 0x{instruction_word:08X})"
        ) from unknown_opcode

    decoded = DecodedInstruction(
        opcode=opcode,
        destination_register=(instruction_word >> 20) & REGISTER_FIELD_MASK,
        first_source_register=(instruction_word >> 16) & REGISTER_FIELD_MASK,
        second_source_register=(instruction_word >> 12) & REGISTER_FIELD_MASK,
        immediate=instruction_word & IMMEDIATE_FIELD_MASK,
    )
    # 4비트 필드는 r0~r15를 표현할 수 있지만 TOY-32에는 r0~r7만 존재한다.
    encode_instruction(decoded)
    return decoded


def assemble(source_text: str) -> list[int]:
    """TOY-32 어셈블리 소스를 기계어 word 목록으로 변환한다.

    문법: 한 줄에 명령어 하나. ``;`` 뒤는 주석. ``loop:`` 형태의 레이블을 쓸 수 있다.
    예: ``MOVI r0, 3`` / ``ADD r2, r0, r1`` / ``BNE r0, r1, loop`` / ``STORE r2, [16]``

    Raises:
        AssemblyError: 문법 오류, 알 수 없는 니모닉/레이블, 범위를 벗어난 값.
    """
    statements: list[tuple[int, str]] = []
    label_addresses: dict[str, int] = {}

    # 1차 패스: 레이블 주소를 먼저 모은다. 뒤에 정의된 레이블로도 분기할 수 있게 하기 위함이다.
    for line_number, raw_line in enumerate(source_text.splitlines(), start=1):
        statement = raw_line.split(";", 1)[0].strip()
        while ":" in statement:
            label, _, remainder = statement.partition(":")
            label = label.strip()
            if not label.isidentifier():
                raise AssemblyError(f"{line_number}행: 잘못된 레이블 '{label}'")
            if label in label_addresses:
                raise AssemblyError(f"{line_number}행: 레이블 '{label}'이 중복 정의되었다")
            label_addresses[label] = len(statements)
            statement = remainder.strip()
        if statement:
            statements.append((line_number, statement))

    # 2차 패스: 명령어를 인코딩한다.
    return [
        _assemble_statement(line_number, statement, label_addresses)
        for line_number, statement in statements
    ]


def _assemble_statement(
    line_number: int, statement: str, label_addresses: dict[str, int]
) -> int:
    mnemonic, *operand_section = statement.split(maxsplit=1)
    try:
        opcode = Opcode[mnemonic.upper()]
    except KeyError as unknown_mnemonic:
        raise AssemblyError(
            f"{line_number}행: 알 수 없는 명령어 '{mnemonic}'"
        ) from unknown_mnemonic

    operand_tokens = (
        [token.strip() for token in operand_section[0].split(",")] if operand_section else []
    )
    layout = OPERAND_LAYOUTS[opcode]
    if len(operand_tokens) != len(layout):
        raise AssemblyError(
            f"{line_number}행: {opcode.name}는 피연산자 {len(layout)}개가 필요하다"
            f" (입력 {len(operand_tokens)}개)"
        )

    field_values = {
        "destination_register": 0,
        "first_source_register": 0,
        "second_source_register": 0,
        "immediate": 0,
    }
    try:
        for kind, token in zip(layout, operand_tokens):
            if kind in REGISTER_OPERAND_KINDS:
                field_values[kind.value] = _parse_register(token)
            elif kind is OperandKind.MEMORY_ADDRESS:
                field_values["immediate"] = _parse_memory_address(token)
            elif kind is OperandKind.BRANCH_TARGET:
                field_values["immediate"] = _resolve_branch_target(token, label_addresses)
            else:
                field_values["immediate"] = _parse_unsigned_number(token.removeprefix("#"))
        return encode_instruction(DecodedInstruction(opcode=opcode, **field_values))
    except (ValueError, InvalidInstructionError) as invalid_operand:
        raise AssemblyError(f"{line_number}행: {invalid_operand}") from invalid_operand


def _parse_register(token: str) -> int:
    if len(token) < 2 or token[0].lower() != "r" or not token[1:].isdigit():
        raise ValueError(f"'{token}'은 레지스터 표기(r0~r{REGISTER_COUNT - 1})가 아니다")
    return int(token[1:])


def _parse_unsigned_number(token: str) -> int:
    if not token.isdigit():
        raise ValueError(f"'{token}'은 0 이상의 10진수가 아니다")
    return int(token)


def _parse_memory_address(token: str) -> int:
    if not (token.startswith("[") and token.endswith("]")):
        raise ValueError(f"메모리 주소는 [16]처럼 대괄호로 표기한다: '{token}'")
    return _parse_unsigned_number(token[1:-1].strip())


def _resolve_branch_target(token: str, label_addresses: dict[str, int]) -> int:
    if token in label_addresses:
        return label_addresses[token]
    if token.startswith("@"):
        return _parse_unsigned_number(token[1:])
    raise ValueError(f"정의되지 않은 레이블 '{token}'")


@dataclass
class CpuState:
    """프로그래머가 볼 수 있는 CPU 상태 (ISA가 정의하는 범위)."""

    registers: list[int] = field(default_factory=lambda: [0] * REGISTER_COUNT)
    data_memory: list[int] = field(default_factory=lambda: [0] * DATA_MEMORY_WORD_COUNT)
    program_counter: int = 0
    is_halted: bool = False


@dataclass(frozen=True)
class TraceEntry:
    """명령어 하나를 실행한 기록."""

    step_number: int
    fetched_from_address: int
    instruction_word: int
    assembly_text: str
    state_change: str
    is_branch_taken: bool


@dataclass(frozen=True)
class ExecutionReport:
    """프로그램 실행 결과와 통계."""

    final_state: CpuState
    trace: tuple[TraceEntry, ...]

    @property
    def executed_instruction_count(self) -> int:
        return len(self.trace)

    @property
    def taken_branch_count(self) -> int:
        return sum(1 for entry in self.trace if entry.is_branch_taken)


class ToyCpu:
    """TOY-32 CPU. 명령어 메모리는 읽기 전용이며 데이터 메모리와 분리되어 있다."""

    def __init__(self, program_words: Sequence[int]) -> None:
        if not program_words:
            raise ValueError("프로그램이 비어 있다")
        for address, instruction_word in enumerate(program_words):
            if not 0 <= instruction_word <= WORD_MASK:
                raise ValueError(f"주소 {address}의 값 {instruction_word}는 32비트 word가 아니다")
        self._instruction_memory: tuple[int, ...] = tuple(program_words)
        self.state = CpuState()

    def fetch(self) -> int:
        """PC가 가리키는 명령어를 가져오고 PC를 다음 명령어로 옮긴다."""
        address = self.state.program_counter
        if not 0 <= address < len(self._instruction_memory):
            raise ExecutionFault(
                f"PC={address}가 프로그램 범위(0~{len(self._instruction_memory) - 1})를 벗어났다."
                " HALT가 빠졌는지 확인한다"
            )
        self.state.program_counter = address + 1
        return self._instruction_memory[address]

    def execute(self, instruction: DecodedInstruction) -> tuple[str, bool]:
        """해석된 명령어를 실행한다.

        Returns:
            (상태 변화 설명, 분기 성립 여부)
        """
        registers = self.state.registers
        opcode = instruction.opcode

        if opcode is Opcode.MOVI:
            return self._write_register(instruction.destination_register, instruction.immediate), False
        if opcode is Opcode.ADD:
            operand_sum = (
                registers[instruction.first_source_register]
                + registers[instruction.second_source_register]
            )
            return self._write_register(instruction.destination_register, operand_sum), False
        if opcode is Opcode.SUB:
            difference = (
                registers[instruction.first_source_register]
                - registers[instruction.second_source_register]
            )
            return self._write_register(instruction.destination_register, difference), False
        if opcode is Opcode.ADDI:
            operand_sum = registers[instruction.first_source_register] + instruction.immediate
            return self._write_register(instruction.destination_register, operand_sum), False
        if opcode is Opcode.BNE:
            is_not_equal = (
                registers[instruction.first_source_register]
                != registers[instruction.second_source_register]
            )
            if is_not_equal:
                self.state.program_counter = instruction.immediate
                return f"PC <- {instruction.immediate} (분기 성립)", True
            return "분기 불성립 (다음 명령으로)", False
        if opcode is Opcode.LOAD:
            address = self._validate_data_address(instruction.immediate)
            loaded_word = self.state.data_memory[address]
            return self._write_register(instruction.destination_register, loaded_word), False
        if opcode is Opcode.STORE:
            address = self._validate_data_address(instruction.immediate)
            stored_word = registers[instruction.first_source_register]
            self.state.data_memory[address] = stored_word
            return f"mem[{address}] <- {stored_word}", False
        if opcode is Opcode.HALT:
            self.state.is_halted = True
            return "정지 (HALT)", False
        # 새 Opcode를 추가하고 실행 규칙을 빠뜨리면 조용히 넘어가지 않고 여기서 멈춘다.
        raise InvalidInstructionError(f"{opcode.name}의 실행 규칙이 정의되지 않았다")

    def step(self, step_number: int) -> TraceEntry:
        """Fetch -> Decode -> Execute를 한 번 수행한다."""
        if self.state.is_halted:
            raise ExecutionFault("이미 HALT된 CPU다")
        fetched_from_address = self.state.program_counter
        instruction_word = self.fetch()
        instruction = decode_instruction(instruction_word)
        state_change, is_branch_taken = self.execute(instruction)
        return TraceEntry(
            step_number=step_number,
            fetched_from_address=fetched_from_address,
            instruction_word=instruction_word,
            assembly_text=instruction.to_assembly(),
            state_change=state_change,
            is_branch_taken=is_branch_taken,
        )

    def run(self, step_limit: int = DEFAULT_STEP_LIMIT) -> ExecutionReport:
        """HALT까지 실행한다. 무한 반복을 막기 위해 step_limit을 넘으면 중단한다.

        Raises:
            ExecutionFault: step_limit 초과, PC 범위 이탈, 잘못된 메모리 주소.
            InvalidInstructionError: 해석할 수 없는 명령어를 만난 경우.
        """
        if step_limit <= 0:
            raise ValueError("step_limit은 1 이상이어야 한다")
        trace: list[TraceEntry] = []
        while not self.state.is_halted:
            if len(trace) >= step_limit:
                raise ExecutionFault(
                    f"{step_limit}개 명령을 실행해도 HALT하지 않았다. 무한 반복인지 확인한다"
                )
            trace.append(self.step(step_number=len(trace) + 1))
        return ExecutionReport(final_state=self.state, trace=tuple(trace))

    def _write_register(self, register_number: int, unbounded_value: int) -> str:
        # 레지스터는 32비트다. 범위를 넘는 결과는 하드웨어처럼 하위 32비트만 남긴다.
        register_word = unbounded_value & WORD_MASK
        self.state.registers[register_number] = register_word
        return f"r{register_number} <- {register_word}"

    def _validate_data_address(self, address: int) -> int:
        if not 0 <= address < DATA_MEMORY_WORD_COUNT:
            raise ExecutionFault(
                f"데이터 메모리 주소 {address}는 0~{DATA_MEMORY_WORD_COUNT - 1} 범위를 벗어난다"
            )
        return address


@dataclass(frozen=True)
class CycleEstimate:
    """단순화한 사이클 모델의 추정 결과."""

    model_name: str
    total_cycles: int
    instruction_count: int

    @property
    def cycles_per_instruction(self) -> float:
        return self.total_cycles / self.instruction_count


def estimate_sequential_cycles(instruction_count: int) -> CycleEstimate:
    """파이프라인 없음: 명령 하나가 3단계를 모두 마쳐야 다음 명령을 시작한다."""
    _validate_instruction_count(instruction_count)
    return CycleEstimate(
        model_name="순차 실행 (파이프라인 없음)",
        total_cycles=instruction_count * PIPELINE_STAGE_COUNT,
        instruction_count=instruction_count,
    )


def estimate_pipelined_cycles(instruction_count: int, taken_branch_count: int) -> CycleEstimate:
    """3단계 파이프라인: 매 사이클 명령 하나가 완료된다.

    가정:
    - 첫 명령이 완료되기까지 (단계 수 - 1) 사이클이 더 필요하다 (파이프라인 채우기).
    - 분기는 "성립하지 않는다"고 예측하고 계속 다음 명령을 가져온다.
      Execute 단계에서 분기가 성립하면 이미 가져온 2개 명령을 버리므로 2사이클을 잃는다.
    - 데이터 의존성으로 인한 대기(stall)와 메모리 지연은 모델링하지 않는다.
    """
    _validate_instruction_count(instruction_count)
    if not 0 <= taken_branch_count <= instruction_count:
        raise ValueError("taken_branch_count는 0 이상, instruction_count 이하여야 한다")
    total_cycles = (
        (PIPELINE_STAGE_COUNT - 1)
        + instruction_count
        + taken_branch_count * BRANCH_PENALTY_CYCLES
    )
    return CycleEstimate(
        model_name="3단계 파이프라인 (분기 성립 시 2사이클 손실)",
        total_cycles=total_cycles,
        instruction_count=instruction_count,
    )


def _validate_instruction_count(instruction_count: int) -> None:
    if instruction_count <= 0:
        raise ValueError("instruction_count는 1 이상이어야 한다")


ADD_THREE_AND_FIVE_SOURCE = """\
; 본문 04절의 mov/add 예제를 TOY-32로 옮긴 것
MOVI r0, 3
MOVI r1, 5
ADD  r2, r0, r1
HALT
"""

SUM_ONE_TO_TEN_SOURCE = """\
; 1 + 2 + ... + 10 을 계산해 데이터 메모리 16번지에 저장한다
; r0: 현재 더할 수, r1: 마지막 수(10), r2: 누적 합계
        MOVI  r0, 0
        MOVI  r1, 10
        MOVI  r2, 0
loop:   ADDI  r0, r0, 1
        ADD   r2, r2, r0
        BNE   r0, r1, loop
        STORE r2, [16]
        HALT
"""

SAMPLE_PROGRAMS: dict[str, str] = {
    "add-three-and-five": ADD_THREE_AND_FIVE_SOURCE,
    "sum-one-to-ten": SUM_ONE_TO_TEN_SOURCE,
}


def format_trace_table(trace: Sequence[TraceEntry]) -> str:
    header = f"{'step':>4} | {'PC':>3} | {'machine code':<12} | {'assembly':<20} | 상태 변화"
    lines = [header, "-" * 80]
    for entry in trace:
        lines.append(
            f"{entry.step_number:>4} | {entry.fetched_from_address:>3} | "
            f"0x{entry.instruction_word:08X}   | {entry.assembly_text:<20} | {entry.state_change}"
        )
    return "\n".join(lines)


def format_summary(report: ExecutionReport) -> str:
    registers_text = ", ".join(
        f"r{register_number}={register_word}"
        for register_number, register_word in enumerate(report.final_state.registers)
    )
    nonzero_memory_text = ", ".join(
        f"mem[{address}]={stored_word}"
        for address, stored_word in enumerate(report.final_state.data_memory)
        if stored_word != 0
    )
    estimates = (
        estimate_sequential_cycles(report.executed_instruction_count),
        estimate_pipelined_cycles(report.executed_instruction_count, report.taken_branch_count),
    )
    lines = [
        f"레지스터: {registers_text}",
        f"데이터 메모리(0이 아닌 값): {nonzero_memory_text or '없음'}",
        f"실행한 명령 수: {report.executed_instruction_count}, 성립한 분기 수: {report.taken_branch_count}",
    ]
    for estimate in estimates:
        lines.append(
            f"{estimate.model_name}: {estimate.total_cycles} 사이클,"
            f" CPI {estimate.cycles_per_instruction:.2f}"
        )
    return "\n".join(lines)


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="TOY-32 CPU 시뮬레이터")
    program_choice = parser.add_mutually_exclusive_group(required=True)
    program_choice.add_argument("--program", choices=sorted(SAMPLE_PROGRAMS), help="내장 예제 프로그램")
    program_choice.add_argument("--source", type=Path, help="직접 작성한 어셈블리 파일 경로")
    parser.add_argument("--trace", action="store_true", help="명령어별 실행 기록 출력")
    parser.add_argument("--machine-code", action="store_true", help="실행 전 기계어 목록 출력")
    parser.add_argument("--step-limit", type=int, default=DEFAULT_STEP_LIMIT, help="최대 실행 명령 수")
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_argument_parser().parse_args(arguments)
    try:
        if options.source is not None:
            source_text = options.source.read_text(encoding="utf-8")
        else:
            source_text = SAMPLE_PROGRAMS[options.program]
        program_words = assemble(source_text)
    except (OSError, AssemblyError) as loading_failure:
        print(f"프로그램 준비 실패: {loading_failure}", file=sys.stderr)
        return 2

    if options.machine_code:
        print("주소 | 기계어       | 해석")
        for address, instruction_word in enumerate(program_words):
            print(f"{address:>4} | 0x{instruction_word:08X}   | "
                  f"{decode_instruction(instruction_word).to_assembly()}")
        print()

    cpu = ToyCpu(program_words)
    try:
        report = cpu.run(step_limit=options.step_limit)
    except (ExecutionFault, InvalidInstructionError, ValueError) as execution_failure:
        print(f"실행 실패: {execution_failure}", file=sys.stderr)
        return 1

    if options.trace:
        print(format_trace_table(report.trace))
        print()
    print(format_summary(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
