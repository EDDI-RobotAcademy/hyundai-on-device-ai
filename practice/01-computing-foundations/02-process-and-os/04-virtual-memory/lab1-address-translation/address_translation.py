"""Lab 1: 가상 주소가 물리 주소가 되기까지 — 페이지 테이블, TLB, 페이지 폴트 모형 (본문 02~11, 16절).

실제 하드웨어가 아니라 **계산 모형**이다. 다음을 단순화했다.
  - 페이지 테이블은 1단계 사전(dict)이다. 실제 ARM64·x86-64는 4단계 정도의 트리다.
  - TLB는 (프로세스, 가상 페이지 번호)를 키로 쓰는 LRU 캐시다 (ASID로 구분하는 방식과 비슷).
  - 스왑과 파일 매핑은 없다. 빈 프레임이 없으면 OUT_OF_MEMORY로 끝난다.

한 번의 접근 결과는 다음 중 하나다.
  TLB_HIT              TLB에 변환이 있었다
  TLB_MISS             TLB에 없어 페이지 테이블을 탐색했고, 매핑은 유효했다 (페이지 폴트 아님)
  MINOR_FAULT_ZERO     유효한 영역의 첫 접근. 커널이 빈 프레임을 0으로 채워 연결했다 (요구 페이징)
  MINOR_FAULT_COPY     Copy-on-Write 페이지에 쓰기. 커널이 새 프레임에 복사해 분리했다
  SEGMENTATION_FAULT   어느 영역에도 속하지 않는 주소
  PROTECTION_FAULT     영역은 있지만 권한(읽기·쓰기·실행)이 없다 → Linux에서는 SIGSEGV
  OUT_OF_MEMORY        유효한 접근이지만 줄 프레임이 없다

명령:
  lecture                       본문 03·06절 숫자 재현 (0x1234 → 0x9234)
  trace                         요구 페이징 → 보호 위반 → fork와 CoW를 한 줄씩
  tlb --pages 64 --tlb-entries 16  작업 페이지 수가 TLB보다 크면 무엇이 바뀌는가
"""

from __future__ import annotations

import argparse
import sys
from collections import OrderedDict
from dataclasses import dataclass, field
from enum import Enum
from typing import Sequence

DEFAULT_PAGE_SIZE_BYTES = 4096
MAX_FRAME_COUNT = 1 << 20
MAX_TLB_ENTRIES = 4096
MAX_SIMULATED_PAGES = 1 << 16


class AccessKind(Enum):
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"


class Outcome(Enum):
    TLB_HIT = "TLB_HIT"
    TLB_MISS = "TLB_MISS"
    MINOR_FAULT_ZERO = "MINOR_FAULT_ZERO"
    MINOR_FAULT_COPY = "MINOR_FAULT_COPY"
    SEGMENTATION_FAULT = "SEGMENTATION_FAULT"
    PROTECTION_FAULT = "PROTECTION_FAULT"
    OUT_OF_MEMORY = "OUT_OF_MEMORY"

    @property
    def is_page_fault(self) -> bool:
        """커널의 페이지 폴트 처리 경로로 들어갔는가 (해결 여부와 무관)."""
        return self not in (Outcome.TLB_HIT, Outcome.TLB_MISS)

    @property
    def is_successful(self) -> bool:
        return self in (Outcome.TLB_HIT, Outcome.TLB_MISS, Outcome.MINOR_FAULT_ZERO, Outcome.MINOR_FAULT_COPY)


@dataclass(frozen=True)
class Permissions:
    readable: bool
    writable: bool
    executable: bool

    def allows(self, kind: AccessKind) -> bool:
        return {AccessKind.READ: self.readable, AccessKind.WRITE: self.writable,
                AccessKind.EXECUTE: self.executable}[kind]

    def describe(self) -> str:
        return ("r" if self.readable else "-") + ("w" if self.writable else "-") + ("x" if self.executable else "-")


CODE = Permissions(readable=True, writable=False, executable=True)
READ_ONLY = Permissions(readable=True, writable=False, executable=False)
READ_WRITE = Permissions(readable=True, writable=True, executable=False)


@dataclass(frozen=True)
class Region:
    """가상 주소 공간의 한 영역 (Code, Heap, Stack 등). 페이지 단위로 시작·크기를 정한다."""
    name: str
    first_page: int
    page_count: int
    permissions: Permissions

    def contains(self, page_number: int) -> bool:
        return self.first_page <= page_number < self.first_page + self.page_count


@dataclass
class PageTableEntry:
    frame_number: int
    permissions: Permissions
    copy_on_write: bool = False  # 원래 쓰기 가능하지만 공유 중이라 지금은 읽기 전용으로 둔 페이지


@dataclass(frozen=True)
class TlbEntry:
    """TLB가 기억하는 것: 프레임과 그때의 권한 (페이지 테이블 항목의 복사본)."""
    frame_number: int
    permissions: Permissions


@dataclass(frozen=True)
class AccessRecord:
    process_name: str
    virtual_address: int
    kind: AccessKind
    outcome: Outcome
    physical_address: int | None
    note: str


def split_address(virtual_address: int, page_size_bytes: int) -> tuple[int, int]:
    """(가상 페이지 번호, 페이지 내부 오프셋)."""
    if virtual_address < 0:
        raise ValueError("주소는 0 이상")
    return divmod(virtual_address, page_size_bytes)


def validate_page_size(page_size_bytes: int) -> None:
    if page_size_bytes < 256 or page_size_bytes & (page_size_bytes - 1):
        raise ValueError(f"페이지 크기는 256 이상의 2의 거듭제곱: {page_size_bytes}")


@dataclass
class AddressSpace:
    process_name: str
    regions: list[Region] = field(default_factory=list)
    page_table: dict[int, PageTableEntry] = field(default_factory=dict)

    def find_region(self, page_number: int) -> Region | None:
        return next((region for region in self.regions if region.contains(page_number)), None)


class Machine:
    """물리 프레임, 프로세스별 주소 공간, 하나의 TLB."""

    def __init__(self, frame_count: int, tlb_entries: int, page_size_bytes: int = DEFAULT_PAGE_SIZE_BYTES) -> None:
        validate_page_size(page_size_bytes)
        if not 1 <= frame_count <= MAX_FRAME_COUNT:
            raise ValueError(f"프레임 수는 1~{MAX_FRAME_COUNT}")
        if not 1 <= tlb_entries <= MAX_TLB_ENTRIES:
            raise ValueError(f"TLB 항목 수는 1~{MAX_TLB_ENTRIES}")
        self.page_size_bytes = page_size_bytes
        self.frame_count = frame_count
        self.tlb_entries = tlb_entries
        self.frame_reference_counts: dict[int, int] = {}  # 사용 중인 프레임 → 연결된 페이지 수
        self.address_spaces: dict[str, AddressSpace] = {}
        self.tlb: OrderedDict[tuple[str, int], TlbEntry] = OrderedDict()  # (프로세스, 페이지) → 변환·권한
        self.history: list[AccessRecord] = []

    # --- 커널이 하는 일 ---
    def create_process(self, process_name: str, regions: Sequence[Region]) -> AddressSpace:
        if process_name in self.address_spaces:
            raise ValueError(f"이미 있는 프로세스: {process_name}")
        for index, region in enumerate(regions):
            if region.page_count < 1 or region.first_page < 0:
                raise ValueError(f"잘못된 영역: {region.name}")
            for other in regions[index + 1:]:
                if region.first_page < other.first_page + other.page_count and \
                        other.first_page < region.first_page + region.page_count:
                    raise ValueError(f"영역이 겹친다: {region.name}, {other.name}")
        space = AddressSpace(process_name, list(regions))
        self.address_spaces[process_name] = space
        return space

    def map_page(self, process_name: str, page_number: int, frame_number: int) -> None:
        """특정 프레임을 미리 연결한다 (본문 예시 재현용). 영역 안의 페이지여야 한다."""
        space = self.address_spaces[process_name]
        region = space.find_region(page_number)
        if region is None:
            raise ValueError(f"영역 밖 페이지: {page_number}")
        if not 0 <= frame_number < self.frame_count:
            raise ValueError(f"프레임 범위 밖: {frame_number}")
        if frame_number in self.frame_reference_counts:
            raise ValueError(f"이미 사용 중인 프레임: {frame_number}")
        self.frame_reference_counts[frame_number] = 1
        space.page_table[page_number] = PageTableEntry(frame_number, region.permissions)

    def _allocate_frame(self) -> int | None:
        return next((frame for frame in range(self.frame_count) if frame not in self.frame_reference_counts), None)

    def _release_frame(self, frame_number: int) -> None:
        self.frame_reference_counts[frame_number] -= 1
        if self.frame_reference_counts[frame_number] == 0:
            del self.frame_reference_counts[frame_number]

    def fork(self, parent_name: str, child_name: str) -> AddressSpace:
        """부모의 매핑을 복사한다. 쓰기 가능한 페이지는 양쪽 모두 CoW(읽기 전용)로 바꾼다. 프레임은 복사하지 않는다."""
        parent = self.address_spaces[parent_name]
        child = self.create_process(child_name, parent.regions)
        for page_number, entry in parent.page_table.items():
            if entry.permissions.writable or entry.copy_on_write:
                entry.copy_on_write = True
                entry.permissions = Permissions(entry.permissions.readable, False, entry.permissions.executable)
                self._invalidate_tlb(parent_name, page_number)  # 권한이 바뀌었으니 오래된 변환을 버린다
            child.page_table[page_number] = PageTableEntry(entry.frame_number, entry.permissions, entry.copy_on_write)
            self.frame_reference_counts[entry.frame_number] += 1
        return child

    def _invalidate_tlb(self, process_name: str, page_number: int) -> None:
        self.tlb.pop((process_name, page_number), None)

    def _fill_tlb(self, process_name: str, page_number: int, entry: PageTableEntry) -> None:
        self.tlb[(process_name, page_number)] = TlbEntry(entry.frame_number, entry.permissions)
        self.tlb.move_to_end((process_name, page_number))
        while len(self.tlb) > self.tlb_entries:
            self.tlb.popitem(last=False)

    def _handle_page_fault(self, space: AddressSpace, page_number: int, kind: AccessKind) -> tuple[Outcome, str]:
        region = space.find_region(page_number)
        if region is None:
            return Outcome.SEGMENTATION_FAULT, "어느 영역에도 속하지 않는다 → SIGSEGV"
        entry = space.page_table.get(page_number)
        if not region.permissions.allows(kind):
            return Outcome.PROTECTION_FAULT, f"{region.name} 영역 권한 {region.permissions.describe()}에서 {kind.value} → SIGSEGV"
        if entry is None:
            frame = self._allocate_frame()
            if frame is None:
                return Outcome.OUT_OF_MEMORY, "줄 프레임이 없다 (이 모형에는 스왑·회수가 없다)"
            self.frame_reference_counts[frame] = 1
            space.page_table[page_number] = PageTableEntry(frame, region.permissions)
            return Outcome.MINOR_FAULT_ZERO, f"첫 접근: 프레임 {frame}을 0으로 채워 연결"
        # 매핑은 있는데 권한이 부족 → CoW 쓰기인지 본다
        if kind is AccessKind.WRITE and entry.copy_on_write:
            if self.frame_reference_counts[entry.frame_number] == 1:
                entry.copy_on_write = False  # 이미 혼자 쓰는 페이지: 복사 없이 쓰기 권한만 되살린다
                entry.permissions = region.permissions
                return Outcome.MINOR_FAULT_COPY, f"공유가 끝난 페이지: 복사 없이 프레임 {entry.frame_number}에 쓰기 허용"
            frame = self._allocate_frame()
            if frame is None:
                return Outcome.OUT_OF_MEMORY, "CoW 복사에 쓸 프레임이 없다"
            old_frame = entry.frame_number
            self._release_frame(old_frame)
            self.frame_reference_counts[frame] = 1
            space.page_table[page_number] = PageTableEntry(frame, region.permissions)
            return Outcome.MINOR_FAULT_COPY, f"CoW: 프레임 {old_frame} 내용을 새 프레임 {frame}에 복사해 분리"
        return Outcome.PROTECTION_FAULT, f"페이지 권한 {entry.permissions.describe()}에서 {kind.value} → SIGSEGV"

    # --- CPU/MMU가 하는 일 ---
    def access(self, process_name: str, virtual_address: int, kind: AccessKind) -> AccessRecord:
        space = self.address_spaces[process_name]
        page_number, offset = split_address(virtual_address, self.page_size_bytes)
        if page_number >= MAX_SIMULATED_PAGES:
            raise ValueError(f"모형이 다루는 주소 범위 밖: {virtual_address:#x}")
        key = (process_name, page_number)
        cached = self.tlb.get(key)
        entry = space.page_table.get(page_number)
        if cached is not None and cached.permissions.allows(kind):
            # TLB가 변환과 권한을 함께 기억한다. 페이지 테이블은 보지 않는다:
            # 그래서 커널은 권한을 바꿀 때 TLB 항목을 반드시 지워야 한다 (fork 참고)
            self.tlb.move_to_end(key)
            frame = cached.frame_number
            outcome, note = Outcome.TLB_HIT, "TLB에 변환이 있었다"
        elif entry is not None and entry.permissions.allows(kind):
            frame = entry.frame_number
            outcome, note = Outcome.TLB_MISS, "페이지 테이블 탐색: 매핑 유효 (폴트 아님)"
        else:
            outcome, note = self._handle_page_fault(space, page_number, kind)
            frame = space.page_table[page_number].frame_number if outcome.is_successful else -1
        physical_address = None
        if outcome.is_successful:
            if outcome is not Outcome.TLB_HIT:
                self._fill_tlb(process_name, page_number, space.page_table[page_number])
            physical_address = frame * self.page_size_bytes + offset
        record = AccessRecord(process_name, virtual_address, kind, outcome, physical_address, note)
        self.history.append(record)
        return record


def count_outcomes(records: Sequence[AccessRecord]) -> dict[Outcome, int]:
    counts = {outcome: 0 for outcome in Outcome}
    for record in records:
        counts[record.outcome] += 1
    return counts


def format_record(record: AccessRecord) -> str:
    physical = f"{record.physical_address:#07x}" if record.physical_address is not None else "-"
    return (f"{record.process_name:<4}{record.kind.value:<8}{record.virtual_address:#07x} → {physical:<9}"
            f"{record.outcome.value:<20}{record.note}")


def build_lecture_machine() -> Machine:
    """본문 03·06절: A와 B가 같은 가상 페이지 1을 쓰지만 프레임 3과 9에 연결된다."""
    machine = Machine(frame_count=16, tlb_entries=8)
    for process_name, frame in (("A", 3), ("B", 9)):
        machine.create_process(process_name, [Region("heap", 1, 1, READ_WRITE)])
        machine.map_page(process_name, 1, frame)
    return machine


def run_lecture() -> list[AccessRecord]:
    machine = build_lecture_machine()
    return [machine.access("B", 0x1234, AccessKind.READ), machine.access("A", 0x1234, AccessKind.READ),
            machine.access("B", 0x1234, AccessKind.READ)]


def run_trace() -> list[AccessRecord]:
    machine = Machine(frame_count=8, tlb_entries=4)
    machine.create_process("P", [Region("code", 0, 1, CODE), Region("heap", 2, 2, READ_WRITE)])
    machine.map_page("P", 0, 0)  # 코드는 이미 올라와 있다고 가정
    steps = [("P", 0x0010, AccessKind.EXECUTE),  # 코드 실행: TLB_MISS
             ("P", 0x0020, AccessKind.EXECUTE),  # 같은 페이지: TLB_HIT
             ("P", 0x2000, AccessKind.WRITE),    # Heap 첫 쓰기: 요구 페이징
             ("P", 0x2008, AccessKind.READ),     # 같은 페이지: TLB_HIT
             ("P", 0x0010, AccessKind.WRITE),    # 코드에 쓰기: 보호 위반
             ("P", 0x2000, AccessKind.EXECUTE),  # 데이터 실행: 보호 위반
             ("P", 0x9000, AccessKind.READ)]     # 영역 밖: Segmentation fault
    records = [machine.access(*step) for step in steps]
    machine.fork("P", "C")
    for step in [("C", 0x2008, AccessKind.READ),   # 자식 읽기: 공유 프레임, 폴트 없음
                 ("C", 0x2008, AccessKind.WRITE),  # 자식 쓰기: CoW 복사
                 ("P", 0x2008, AccessKind.WRITE),  # 부모 쓰기: 이제 혼자 쓰는 페이지
                 ("C", 0x3000, AccessKind.WRITE)]: # 자식만의 새 Heap 페이지
        records.append(machine.access(*step))
    return records


def run_tlb_experiment(page_count: int, tlb_entries: int, passes: int) -> dict[Outcome, int]:
    """page_count개 페이지를 passes번 차례로 읽는다. 첫 바퀴는 요구 페이징."""
    machine = Machine(frame_count=page_count, tlb_entries=tlb_entries)
    machine.create_process("P", [Region("heap", 0, page_count, READ_WRITE)])
    for _ in range(passes):
        for page_number in range(page_count):
            machine.access("P", page_number * machine.page_size_bytes, AccessKind.READ)
    return count_outcomes(machine.history)


def bounded_integer(minimum: int, maximum: int):
    def parse(text: str) -> int:
        try:
            parsed = int(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(f"정수가 아니다: {text}") from error
        if not minimum <= parsed <= maximum:
            raise argparse.ArgumentTypeError(f"{minimum}~{maximum}: {text}")
        return parsed
    return parse


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="페이지 테이블·TLB·페이지 폴트 모형")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("lecture")
    commands.add_parser("trace")
    tlb_parser = commands.add_parser("tlb")
    tlb_parser.add_argument("--pages", type=bounded_integer(1, 4096), default=64)
    tlb_parser.add_argument("--tlb-entries", type=bounded_integer(1, MAX_TLB_ENTRIES), default=16)
    tlb_parser.add_argument("--passes", type=bounded_integer(1, 100), default=5)
    options = parser.parse_args(arguments)

    if options.command_name == "tlb":
        counts = run_tlb_experiment(options.pages, options.tlb_entries, options.passes)
        total = sum(counts.values())
        print(f"페이지 {options.pages}개 × {options.passes}바퀴 읽기, TLB {options.tlb_entries}항목, 접근 {total}번")
        for outcome in (Outcome.TLB_HIT, Outcome.TLB_MISS, Outcome.MINOR_FAULT_ZERO):
            print(f"  {outcome.value:<18}{counts[outcome]:>7}  ({counts[outcome] / total:.0%})")
        print(f"  페이지 폴트는 첫 바퀴의 {counts[Outcome.MINOR_FAULT_ZERO]}번뿐이다. TLB_MISS는 폴트가 아니다")
        return 0
    records = run_lecture() if options.command_name == "lecture" else run_trace()
    print(f"{'who':<4}{'access':<8}{'virtual':<10}{'physical':<10}{'outcome':<20}설명")
    for record in records:
        print(format_record(record))
    if options.command_name == "lecture":
        page_number, offset = split_address(0x1234, DEFAULT_PAGE_SIZE_BYTES)
        print(f"\n0x1234 = 페이지 {page_number} (시작 {page_number * DEFAULT_PAGE_SIZE_BYTES:#x}) + 오프셋 {offset:#x}. "
              "B는 프레임 9(0x9000), A는 프레임 3(0x3000)에 연결되어 있다")
    return 0


if __name__ == "__main__":
    sys.exit(main())
