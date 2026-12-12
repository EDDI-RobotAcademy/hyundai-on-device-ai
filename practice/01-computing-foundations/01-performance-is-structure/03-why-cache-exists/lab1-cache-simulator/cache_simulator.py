"""교육용 CPU 캐시 시뮬레이터.

주소를 하나씩 넣으면 캐시 히트/미스를 판정하고, 미스를 세 종류(최초 접근·용량·충돌)로 분류한다.
실제 CPU 캐시가 아니라 본문 04~11절의 개념을 확인하기 위한 단순화 모델이다.

- 캐시 라인 단위로 저장한다 (본문 05절).
- 세트 결합(set-associative) 구조와 LRU 교체 정책을 쓴다 (본문 10절).
- 미스 분류 방법:
    최초 접근(compulsory): 이 캐시 라인에 처음 접근했다.
    용량(capacity)        : 같은 총 용량의 "완전 결합" LRU 캐시에서도 미스였다. 캐시가 작아서 생긴 미스다.
    충돌(conflict)        : 완전 결합 캐시였다면 히트였다. 같은 세트를 두고 경쟁해서 생긴 미스다.

실행 예: python3 cache_simulator.py lecture
"""

from __future__ import annotations

import argparse
import sys
from collections import OrderedDict
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Sequence


def _is_power_of_two(candidate: int) -> bool:
    return candidate > 0 and (candidate & (candidate - 1)) == 0


@dataclass(frozen=True)
class CacheGeometry:
    """캐시의 모양: 라인 크기 x 세트 수 x 세트당 라인 수(way) = 총 용량."""

    line_size_bytes: int
    set_count: int
    way_count: int

    def __post_init__(self) -> None:
        if not _is_power_of_two(self.line_size_bytes):
            raise ValueError("line_size_bytes는 2의 거듭제곱이어야 한다")
        if not _is_power_of_two(self.set_count):
            raise ValueError("set_count는 2의 거듭제곱이어야 한다")
        if self.way_count <= 0:
            raise ValueError("way_count는 1 이상이어야 한다")

    @property
    def line_capacity(self) -> int:
        return self.set_count * self.way_count

    @property
    def capacity_bytes(self) -> int:
        return self.line_capacity * self.line_size_bytes

    def line_number_of(self, address: int) -> int:
        if address < 0:
            raise ValueError("주소는 0 이상이어야 한다")
        return address // self.line_size_bytes

    def set_number_of(self, line_number: int) -> int:
        return line_number % self.set_count

    def describe(self) -> str:
        return (f"{self.capacity_bytes:,} B = 라인 {self.line_size_bytes} B x {self.set_count} 세트"
                f" x {self.way_count} way")


class AccessOutcome(Enum):
    HIT = "Hit"
    COMPULSORY_MISS = "Miss (최초 접근)"
    CAPACITY_MISS = "Miss (용량)"
    CONFLICT_MISS = "Miss (충돌)"

    @property
    def is_hit(self) -> bool:
        return self is AccessOutcome.HIT


class SetAssociativeLruCache:
    """세트마다 LRU 순서(오래된 것 -> 최근 것)로 캐시 라인 번호를 보관한다."""

    def __init__(self, geometry: CacheGeometry) -> None:
        self.geometry = geometry
        self._sets: list[OrderedDict[int, None]] = [OrderedDict() for _ in range(geometry.set_count)]

    def access_line(self, line_number: int) -> tuple[bool, int | None]:
        """라인에 접근한다. (히트 여부, 교체되어 나간 라인 번호 또는 None)을 반환한다."""
        cache_set = self._sets[self.geometry.set_number_of(line_number)]
        if line_number in cache_set:
            cache_set.move_to_end(line_number)
            return True, None
        evicted_line: int | None = None
        if len(cache_set) >= self.geometry.way_count:
            evicted_line, _ = cache_set.popitem(last=False)
        cache_set[line_number] = None
        return False, evicted_line

    def resident_lines(self) -> tuple[tuple[int, ...], ...]:
        """세트별로 현재 보관 중인 라인 번호. 각 세트 안에서는 오래된 것부터 최근 것 순서다."""
        return tuple(tuple(cache_set) for cache_set in self._sets)


@dataclass(frozen=True)
class AccessRecord:
    """접근 한 번의 결과."""

    label: str
    address: int
    line_number: int
    set_number: int
    outcome: AccessOutcome
    evicted_line: int | None
    resident_lines_after: tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class CacheStatistics:
    access_count: int
    hit_count: int
    compulsory_miss_count: int
    capacity_miss_count: int
    conflict_miss_count: int

    @property
    def miss_count(self) -> int:
        return self.access_count - self.hit_count

    @property
    def hit_rate(self) -> float:
        return self.hit_count / self.access_count if self.access_count else 0.0


class CacheSimulator:
    """실제로 쓰는 캐시와, 미스 분류용 '같은 용량의 완전 결합 캐시'를 함께 돌린다."""

    def __init__(self, geometry: CacheGeometry) -> None:
        self.geometry = geometry
        self._cache = SetAssociativeLruCache(geometry)
        self._fully_associative_shadow = SetAssociativeLruCache(
            CacheGeometry(geometry.line_size_bytes, set_count=1, way_count=geometry.line_capacity)
        )
        self._touched_lines: set[int] = set()
        self._outcome_counts = {outcome: 0 for outcome in AccessOutcome}

    def access(self, address: int, label: str = "") -> AccessRecord:
        line_number = self.geometry.line_number_of(address)
        is_hit, evicted_line = self._cache.access_line(line_number)
        is_shadow_hit, _ = self._fully_associative_shadow.access_line(line_number)

        if is_hit:
            outcome = AccessOutcome.HIT
        elif line_number not in self._touched_lines:
            outcome = AccessOutcome.COMPULSORY_MISS
        elif not is_shadow_hit:
            outcome = AccessOutcome.CAPACITY_MISS
        else:
            outcome = AccessOutcome.CONFLICT_MISS

        self._touched_lines.add(line_number)
        self._outcome_counts[outcome] += 1
        return AccessRecord(
            label=label or f"0x{address:X}",
            address=address,
            line_number=line_number,
            set_number=self.geometry.set_number_of(line_number),
            outcome=outcome,
            evicted_line=evicted_line,
            resident_lines_after=self._cache.resident_lines(),
        )

    def statistics(self) -> CacheStatistics:
        return CacheStatistics(
            access_count=sum(self._outcome_counts.values()),
            hit_count=self._outcome_counts[AccessOutcome.HIT],
            compulsory_miss_count=self._outcome_counts[AccessOutcome.COMPULSORY_MISS],
            capacity_miss_count=self._outcome_counts[AccessOutcome.CAPACITY_MISS],
            conflict_miss_count=self._outcome_counts[AccessOutcome.CONFLICT_MISS],
        )


def simulate_addresses(geometry: CacheGeometry, addresses: Iterable[int]) -> CacheStatistics:
    simulator = CacheSimulator(geometry)
    for address in addresses:
        simulator.access(address)
    return simulator.statistics()


def average_access_time_ns(hit_rate: float, hit_time_ns: float, miss_time_ns: float) -> float:
    """본문 11절의 단순 모델: 히트면 hit_time_ns, 미스면 miss_time_ns(전체 접근 시간)가 걸린다."""
    if not 0.0 <= hit_rate <= 1.0:
        raise ValueError("hit_rate는 0~1 사이여야 한다")
    if hit_time_ns < 0 or miss_time_ns < 0:
        raise ValueError("시간은 0 이상이어야 한다")
    return hit_rate * hit_time_ns + (1.0 - hit_rate) * miss_time_ns


def matrix_traversal_addresses(
    row_count: int, column_count: int, element_size_bytes: int, is_row_first: bool, base_address: int = 0
) -> list[int]:
    """행 우선(row-major)으로 저장된 2차원 배열을 행 방향 또는 열 방향으로 읽을 때의 주소 순서 (본문 09절)."""
    if row_count <= 0 or column_count <= 0 or element_size_bytes <= 0:
        raise ValueError("행 수, 열 수, 원소 크기는 1 이상이어야 한다")

    def address_of(row: int, column: int) -> int:
        return base_address + (row * column_count + column) * element_size_bytes

    if is_row_first:
        return [address_of(row, column) for row in range(row_count) for column in range(column_count)]
    return [address_of(row, column) for column in range(column_count) for row in range(row_count)]


# 본문 10절 표: 데이터 2개만 담는 캐시, LRU. 데이터 하나가 캐시 라인 하나를 차지하도록 64바이트씩 떨어뜨린다.
LECTURE_GEOMETRY = CacheGeometry(line_size_bytes=64, set_count=1, way_count=2)
LECTURE_TRACE: tuple[tuple[str, int], ...] = (("A", 0), ("B", 64), ("A", 0), ("C", 128), ("B", 64))

# 충돌 미스 예시: 라인 2개짜리 캐시를 "직접 사상(1 way) x 2세트"로 만들고, 같은 세트에 가는 A와 B를 번갈아 읽는다.
CONFLICT_GEOMETRY = CacheGeometry(line_size_bytes=64, set_count=2, way_count=1)
CONFLICT_TRACE: tuple[tuple[str, int], ...] = (("A", 0), ("B", 128), ("A", 0), ("B", 128), ("A", 0), ("B", 128))

# L1D와 비슷한 크기의 예시 캐시: 32 KiB, 64 B 라인, 8 way. 실제 CPU의 L1D 구조와 같다고 가정하지 않는다.
EXAMPLE_L1_GEOMETRY = CacheGeometry(line_size_bytes=64, set_count=64, way_count=8)


def format_trace_table(geometry: CacheGeometry, trace: Sequence[tuple[str, int]]) -> str:
    simulator = CacheSimulator(geometry)
    labels_by_line: dict[int, str] = {}
    lines = [f"캐시: {geometry.describe()}, LRU",
             f"{'순서':>4} | {'요청':<4} | {'라인':>4} | {'세트':>4} | {'결과':<16} | 요청 후 캐시 (세트별, 오래된 것 -> 최근 것)"]
    for step_number, (label, address) in enumerate(trace, start=1):
        record = simulator.access(address, label)
        labels_by_line[record.line_number] = label
        contents = " / ".join(
            ", ".join(labels_by_line.get(line_number, str(line_number)) for line_number in cache_set) or "비어 있음"
            for cache_set in record.resident_lines_after
        )
        evicted_text = f" ({labels_by_line.get(record.evicted_line, '?')} 교체)" if record.evicted_line is not None else ""
        lines.append(f"{step_number:>4} | {label:<4} | {record.line_number:>4} | {record.set_number:>4} | "
                     f"{record.outcome.value:<16} | {contents}{evicted_text}")
    lines.append(format_statistics(simulator.statistics()))
    return "\n".join(lines)


def format_statistics(statistics: CacheStatistics) -> str:
    return (f"접근 {statistics.access_count}회: 히트 {statistics.hit_count}, 미스 {statistics.miss_count}"
            f" (최초 {statistics.compulsory_miss_count} / 용량 {statistics.capacity_miss_count}"
            f" / 충돌 {statistics.conflict_miss_count}), 히트율 {statistics.hit_rate:.2%}")


def run_matrix_demo(geometry: CacheGeometry, matrix_sizes: Sequence[int], element_size_bytes: int) -> str:
    lines = [f"캐시: {geometry.describe()}, LRU / 원소 {element_size_bytes} B, 정사각 행렬 전체를 한 번 읽기"]
    for matrix_size in matrix_sizes:
        matrix_bytes = matrix_size * matrix_size * element_size_bytes
        lines.append(f"\n{matrix_size}x{matrix_size} 행렬 ({matrix_bytes:,} B)")
        for is_row_first in (True, False):
            statistics = simulate_addresses(
                geometry, matrix_traversal_addresses(matrix_size, matrix_size, element_size_bytes, is_row_first)
            )
            order_name = "행 방향" if is_row_first else "열 방향"
            lines.append(f"  {order_name}: {format_statistics(statistics)}")
    return "\n".join(lines)


def run_average_time_demo(hit_rates: Sequence[float], hit_time_ns: float, miss_time_ns: float) -> str:
    lines = [f"가정: 히트 {hit_time_ns} ns, 미스 {miss_time_ns} ns (본문 11절의 가상 숫자, 실제 장비 값이 아니다)",
             f"{'히트율':>8} | {'평균 접근 시간':>14}"]
    for hit_rate in hit_rates:
        lines.append(f"{hit_rate:>8.1%} | {average_access_time_ns(hit_rate, hit_time_ns, miss_time_ns):>11.2f} ns")
    return "\n".join(lines)


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="교육용 캐시 시뮬레이터")
    demo_parsers = parser.add_subparsers(dest="demo_name", required=True)
    demo_parsers.add_parser("lecture", help="본문 10절 표 재현 (2칸 LRU 캐시)")
    demo_parsers.add_parser("conflict", help="충돌 미스 예시 (직접 사상 캐시)")

    matrix_parser = demo_parsers.add_parser("matrix", help="행 방향 vs 열 방향 읽기의 히트율 (본문 09절)")
    matrix_parser.add_argument("--sizes", type=int, nargs="+", default=[32, 64, 128, 256], help="정사각 행렬 한 변")
    matrix_parser.add_argument("--element-size", type=int, default=4, help="원소 크기 (바이트)")
    matrix_parser.add_argument("--line-size", type=int, default=EXAMPLE_L1_GEOMETRY.line_size_bytes)
    matrix_parser.add_argument("--sets", type=int, default=EXAMPLE_L1_GEOMETRY.set_count)
    matrix_parser.add_argument("--ways", type=int, default=EXAMPLE_L1_GEOMETRY.way_count)

    average_parser = demo_parsers.add_parser("average", help="히트율에 따른 평균 접근 시간 (본문 11절)")
    average_parser.add_argument("--hit-rates", type=float, nargs="+", default=[0.99, 0.95, 0.90, 0.80])
    average_parser.add_argument("--hit-ns", type=float, default=1.0)
    average_parser.add_argument("--miss-ns", type=float, default=50.0)
    return parser


MAX_MATRIX_SIZE = 1024


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_argument_parser().parse_args(arguments)
    try:
        if options.demo_name == "lecture":
            print(format_trace_table(LECTURE_GEOMETRY, LECTURE_TRACE))
        elif options.demo_name == "conflict":
            print(format_trace_table(CONFLICT_GEOMETRY, CONFLICT_TRACE))
            print("\n같은 용량(라인 2개)의 완전 결합 캐시였다면 A, B 모두 첫 접근 이후에는 히트였다.")
        elif options.demo_name == "matrix":
            if any(not 1 <= matrix_size <= MAX_MATRIX_SIZE for matrix_size in options.sizes):
                raise ValueError(f"행렬 크기는 1~{MAX_MATRIX_SIZE} 사이여야 한다")
            geometry = CacheGeometry(options.line_size, options.sets, options.ways)
            print(run_matrix_demo(geometry, options.sizes, options.element_size))
        else:
            print(run_average_time_demo(options.hit_rates, options.hit_ns, options.miss_ns))
    except ValueError as invalid_option:
        print(f"입력 오류: {invalid_option}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
