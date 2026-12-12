"""Windows에서 CPU 캐시 구조를 확인한다 (Linux의 `lscpu -C`, sysfs 캐시 정보에 해당).

Windows API `GetLogicalProcessorInformation`이 돌려주는 캐시 정보를 단계(L1d, L1i, L2, L3)별로 묶어
크기, 라인 크기, way 수, 세트 수, 이 캐시를 함께 쓰는 논리 CPU 수를 출력한다.

- 읽기(`read_cache_descriptors`)와 묶기·계산(`summarize_cache_descriptors`)을 나눴다.
  묶기·계산은 운영체제와 무관하게 테스트할 수 있다.
- 논리 CPU가 64개를 넘는 PC에서는 이 API가 현재 프로세서 그룹만 보고한다. 실습용 PC와는 무관하다.
- Linux(Raspberry Pi, Jetson)에서는 이 도구 대신 `lscpu -C`를 쓴다.

실행 예: python windows_cache_info.py
"""

from __future__ import annotations

import argparse
import ctypes
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Sequence

FULLY_ASSOCIATIVE_MARKER = 0xFF  # CACHE_DESCRIPTOR.Associativity가 이 값이면 완전 결합 캐시다
RELATIONSHIP_CACHE = 2  # LOGICAL_PROCESSOR_RELATIONSHIP의 RelationCache
ERROR_INSUFFICIENT_BUFFER = 122


class CacheType(Enum):
    UNIFIED = 0
    INSTRUCTION = 1
    DATA = 2
    TRACE = 3

    @property
    def short_name(self) -> str:
        return {CacheType.UNIFIED: "", CacheType.INSTRUCTION: "i", CacheType.DATA: "d", CacheType.TRACE: "t"}[self]


class UnsupportedPlatformError(RuntimeError):
    """Windows가 아닌 운영체제에서 Windows API를 읽으려 했다."""


@dataclass(frozen=True)
class RawCacheDescriptor:
    """API가 캐시 하나마다 돌려주는 값. 같은 종류의 캐시가 코어 수만큼 반복해서 나온다."""

    level: int
    cache_type: CacheType
    size_bytes: int
    line_size_bytes: int
    associativity: int  # way 수. FULLY_ASSOCIATIVE_MARKER면 완전 결합, 0이면 보고되지 않음
    processor_mask: int  # 이 캐시를 쓰는 논리 CPU의 비트 마스크

    def __post_init__(self) -> None:
        if self.level <= 0:
            raise ValueError("level은 1 이상이어야 한다")
        if self.size_bytes <= 0:
            raise ValueError("size_bytes는 1 이상이어야 한다")
        if self.line_size_bytes < 0 or self.associativity < 0 or self.processor_mask < 0:
            raise ValueError("line_size_bytes, associativity, processor_mask는 음수일 수 없다")


@dataclass(frozen=True)
class CacheLevelSummary:
    """같은 단계·종류·모양의 캐시들을 하나로 묶은 결과."""

    level: int
    cache_type: CacheType
    size_bytes: int  # 캐시 하나의 크기
    line_size_bytes: int
    way_count: int | None  # None: 완전 결합 또는 보고되지 않음
    is_fully_associative: bool
    logical_processors_sharing: int  # 캐시 하나를 함께 쓰는 논리 CPU 수
    instance_count: int  # 이 캐시가 몇 개 있는가

    @property
    def name(self) -> str:
        return f"L{self.level}{self.cache_type.short_name}"

    @property
    def total_size_bytes(self) -> int:
        return self.size_bytes * self.instance_count

    @property
    def set_count(self) -> int | None:
        """세트 수 = 크기 / (way 수 x 라인 크기). 계산할 수 없거나 나누어떨어지지 않으면 None."""
        if self.is_fully_associative and self.line_size_bytes > 0:
            return 1
        if self.way_count is None or self.line_size_bytes == 0:
            return None
        lines_per_set_bytes = self.way_count * self.line_size_bytes
        if self.size_bytes % lines_per_set_bytes != 0:
            return None
        return self.size_bytes // lines_per_set_bytes


def summarize_cache_descriptors(descriptors: Iterable[RawCacheDescriptor]) -> list[CacheLevelSummary]:
    """같은 (단계, 종류, 크기, 라인, way, 공유 CPU 수)의 캐시를 묶어 L1d, L1i, L2, L3 순으로 돌려준다."""
    instance_counts: dict[tuple[int, CacheType, int, int, int, int], int] = {}
    for descriptor in descriptors:
        sharing_count = bin(descriptor.processor_mask).count("1")
        key = (descriptor.level, descriptor.cache_type, descriptor.size_bytes, descriptor.line_size_bytes,
               descriptor.associativity, sharing_count)
        instance_counts[key] = instance_counts.get(key, 0) + 1

    type_order = {CacheType.DATA: 0, CacheType.INSTRUCTION: 1, CacheType.UNIFIED: 2, CacheType.TRACE: 3}
    summaries = []
    for (level, cache_type, size_bytes, line_size_bytes, associativity, sharing_count), count in instance_counts.items():
        is_fully_associative = associativity == FULLY_ASSOCIATIVE_MARKER
        way_count = None if is_fully_associative or associativity == 0 else associativity
        summaries.append(CacheLevelSummary(level, cache_type, size_bytes, line_size_bytes, way_count,
                                           is_fully_associative, sharing_count, count))
    return sorted(summaries, key=lambda summary: (summary.level, type_order[summary.cache_type], summary.size_bytes))


def read_cache_descriptors() -> list[RawCacheDescriptor]:
    """Windows API로 캐시 정보를 읽는다. Windows가 아니면 UnsupportedPlatformError, API 실패 시 OSError."""
    if sys.platform != "win32":
        raise UnsupportedPlatformError("Windows 전용 도구다. Linux에서는 `lscpu -C`를 사용한다")

    from ctypes import wintypes

    class CacheDescriptor(ctypes.Structure):
        _fields_ = [("Level", ctypes.c_ubyte), ("Associativity", ctypes.c_ubyte), ("LineSize", wintypes.WORD),
                    ("Size", wintypes.DWORD), ("Type", ctypes.c_int)]

    class DescriptorUnion(ctypes.Union):
        _fields_ = [("Cache", CacheDescriptor), ("Reserved", ctypes.c_ulonglong * 2)]

    class LogicalProcessorInformation(ctypes.Structure):
        _fields_ = [("ProcessorMask", ctypes.c_size_t), ("Relationship", ctypes.c_int),
                    ("Information", DescriptorUnion)]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    required_bytes = wintypes.DWORD(0)
    if kernel32.GetLogicalProcessorInformation(None, ctypes.byref(required_bytes)):
        return []  # 크기 0 버퍼로 성공했다면 보고할 정보가 없다
    if ctypes.get_last_error() != ERROR_INSUFFICIENT_BUFFER:
        raise ctypes.WinError(ctypes.get_last_error())

    entry_count = required_bytes.value // ctypes.sizeof(LogicalProcessorInformation)
    entries = (LogicalProcessorInformation * entry_count)()
    if not kernel32.GetLogicalProcessorInformation(entries, ctypes.byref(required_bytes)):
        raise ctypes.WinError(ctypes.get_last_error())

    descriptors = []
    for entry in entries[: required_bytes.value // ctypes.sizeof(LogicalProcessorInformation)]:
        if entry.Relationship != RELATIONSHIP_CACHE:
            continue
        cache = entry.Information.Cache
        descriptors.append(RawCacheDescriptor(level=cache.Level, cache_type=CacheType(cache.Type),
                                              size_bytes=cache.Size, line_size_bytes=cache.LineSize,
                                              associativity=cache.Associativity,
                                              processor_mask=entry.ProcessorMask))
    return descriptors


def _format_size(size_bytes: int) -> str:
    if size_bytes >= 1024 * 1024 and size_bytes % (1024 * 1024) == 0:
        return f"{size_bytes // (1024 * 1024)} MiB"
    if size_bytes >= 1024 and size_bytes % 1024 == 0:
        return f"{size_bytes // 1024} KiB"
    return f"{size_bytes} B"


def format_summary_table(summaries: Sequence[CacheLevelSummary]) -> str:
    header = f"{'NAME':<5} {'ONE-SIZE':>9} {'ALL-SIZE':>9} {'COUNT':>5} {'WAYS':>6} {'SETS':>6} {'LINE':>6} {'SHARED-BY':>10}"
    lines = [header]
    for summary in summaries:
        ways_text = "full" if summary.is_fully_associative else (str(summary.way_count) if summary.way_count else "?")
        sets_text = str(summary.set_count) if summary.set_count is not None else "?"
        line_text = f"{summary.line_size_bytes} B" if summary.line_size_bytes else "?"
        lines.append(f"{summary.name:<5} {_format_size(summary.size_bytes):>9} {_format_size(summary.total_size_bytes):>9} "
                     f"{summary.instance_count:>5} {ways_text:>6} {sets_text:>6} {line_text:>6} "
                     f"{summary.logical_processors_sharing:>4} CPUs")
    lines.append("")
    lines.append("ONE-SIZE: 캐시 하나의 크기, ALL-SIZE: 전체 합, COUNT: 같은 캐시의 개수, "
                 "SHARED-BY: 캐시 하나를 함께 쓰는 논리 CPU 수, ?: 보고되지 않음")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    argparse.ArgumentParser(description="Windows에서 CPU 캐시 구조 확인 (lscpu -C 대체)").parse_args(arguments)
    try:
        descriptors = read_cache_descriptors()
    except UnsupportedPlatformError as error:
        print(error, file=sys.stderr)
        return 1
    except OSError as error:
        print(f"캐시 정보를 읽지 못했다: {error}", file=sys.stderr)
        return 1
    if not descriptors:
        print("운영체제가 캐시 정보를 보고하지 않았다", file=sys.stderr)
        return 1
    print(format_summary_table(summarize_cache_descriptors(descriptors)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
