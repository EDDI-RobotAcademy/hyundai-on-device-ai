"""Lab 2: 예약한 메모리는 언제 RAM이 되는가 — 요구 페이징, VSZ vs RSS, 페이지 폴트 (본문 08~10, 13, 19절).

명령:
  reserve --size-mib 256 : 익명 메모리를 예약(mmap)한 뒤, 절반을 쓰고, 같은 절반을 다시 쓰고, 나머지 절반은 읽기만 한다.
                           단계마다 가상 크기(VSZ), 상주 크기(RSS), 페이지 폴트 증가, 걸린 시간을 기록한다.
  bytearray --size-mib 8 : 본문 19절 예제를 둘로 나눈다. bytearray를 **만드는 동안**과 페이지마다 **쓰는 동안**의 폴트.

숫자를 읽는 곳:
  Linux   : /proc/self/status의 VmSize·VmRSS, getrusage의 ru_minflt·ru_majflt
  Windows : GlobalMemoryStatusEx(전체 가상 − 남은 가상 = 이 프로세스가 예약한 가상 크기),
            GetProcessMemoryInfo의 WorkingSetSize(RSS에 해당)와 PageFaultCount(소프트·하드 폴트 합계)

메모리는 사용 가능한 물리 메모리의 절반을 넘게 잡지 않는다. 다 쓰면 바로 해제한다.
"""

from __future__ import annotations

import argparse
import mmap
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

BYTES_PER_MEBIBYTE = 1024 * 1024
MIN_SIZE_MIB, MAX_SIZE_MIB = 1, 1024
MAX_SHARE_OF_AVAILABLE = 0.5
STATUS_PATH = Path("/proc/self/status")
MEMINFO_PATH = Path("/proc/meminfo")
MAX_KERNEL_REPORT_BYTES = 1024 * 1024
PAGE_SIZE_BYTES = mmap.PAGESIZE


@dataclass(frozen=True)
class MemoryCounters:
    virtual_bytes: int
    resident_bytes: int
    fault_count: int               # Linux: minor + major, Windows: PageFaultCount
    major_fault_count: int | None  # Windows는 따로 주지 않는다


@dataclass(frozen=True)
class StepResult:
    label: str
    counters: MemoryCounters
    fault_delta: int
    major_fault_delta: int | None
    elapsed_seconds: float
    touched_pages: int


def read_kernel_report(path: Path) -> str | None:
    try:
        with path.open("rb") as report_file:
            content = report_file.read(MAX_KERNEL_REPORT_BYTES + 1)
    except OSError:
        return None
    if len(content) > MAX_KERNEL_REPORT_BYTES:
        return None
    return content.decode("utf-8", errors="replace")


def parse_kibibyte_fields(text: str, keys: Sequence[str]) -> dict[str, int]:
    """'VmRSS:   1234 kB' 형식에서 keys의 값을 바이트로. 없는 키는 빠진다."""
    values = {}
    for line in text.splitlines():
        key, separator, rest = line.partition(":")
        if separator and key in keys:
            fields = rest.split()
            if fields and fields[0].isdigit():
                multiplier = 1024 if len(fields) > 1 and fields[1] == "kB" else 1
                values[key] = int(fields[0]) * multiplier
    return values


# --- Windows ---
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    class _ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

    class _MemoryStatus(ctypes.Structure):
        _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                    ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
                    ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
                    ("ullAvailExtendedVirtual", ctypes.c_uint64)]

    def _windows_memory_status() -> _MemoryStatus:
        status = _MemoryStatus()
        status.dwLength = ctypes.sizeof(_MemoryStatus)
        if not ctypes.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx(ctypes.byref(status)):
            raise OSError(ctypes.get_last_error(), "GlobalMemoryStatusEx 실패")
        return status

    def _read_windows_counters() -> MemoryCounters:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        counters = _ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(_ProcessMemoryCounters)
        get_info = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
        get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessMemoryCounters), wintypes.DWORD]
        if not get_info(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise OSError(ctypes.get_last_error(), "GetProcessMemoryInfo 실패")
        status = _windows_memory_status()
        return MemoryCounters(status.ullTotalVirtual - status.ullAvailVirtual, counters.WorkingSetSize,
                              counters.PageFaultCount, None)


def read_counters() -> MemoryCounters:
    if sys.platform == "win32":
        return _read_windows_counters()
    import resource
    usage = resource.getrusage(resource.RUSAGE_SELF)
    status_text = read_kernel_report(STATUS_PATH)
    if status_text is None:
        raise OSError("/proc/self/status를 읽을 수 없다")
    fields = parse_kibibyte_fields(status_text, ("VmSize", "VmRSS"))
    if len(fields) != 2:
        raise OSError("VmSize/VmRSS가 없다")
    return MemoryCounters(fields["VmSize"], fields["VmRSS"], usage.ru_minflt + usage.ru_majflt, usage.ru_majflt)


def read_available_bytes() -> int | None:
    if sys.platform == "win32":
        return _windows_memory_status().ullAvailPhys
    meminfo_text = read_kernel_report(MEMINFO_PATH)
    if meminfo_text is None:
        return None
    return parse_kibibyte_fields(meminfo_text, ("MemAvailable",)).get("MemAvailable")


def check_size_allowed(size_bytes: int, available_bytes: int | None) -> None:
    if available_bytes is not None and size_bytes > available_bytes * MAX_SHARE_OF_AVAILABLE:
        raise ValueError(f"{size_bytes // BYTES_PER_MEBIBYTE} MiB는 사용 가능한 메모리 "
                         f"{available_bytes // BYTES_PER_MEBIBYTE} MiB의 {MAX_SHARE_OF_AVAILABLE:.0%}를 넘는다")


def create_anonymous_mapping(size_bytes: int) -> mmap.mmap:
    """파일과 연결되지 않은 개인(private) 메모리 영역. malloc이 큰 블록을 얻는 방식과 같다."""
    if hasattr(mmap, "MAP_PRIVATE"):
        return mmap.mmap(-1, size_bytes, flags=mmap.MAP_PRIVATE | getattr(mmap, "MAP_ANONYMOUS", 0))
    return mmap.mmap(-1, size_bytes)


def write_each_page(memory: mmap.mmap, start_bytes: int, stop_bytes: int) -> int:
    touched = 0
    for offset in range(start_bytes, stop_bytes, PAGE_SIZE_BYTES):
        memory[offset] = 1
        touched += 1
    return touched


def read_each_page(memory: mmap.mmap, start_bytes: int, stop_bytes: int) -> int:
    checksum = 0
    for offset in range(start_bytes, stop_bytes, PAGE_SIZE_BYTES):
        checksum += memory[offset]
    if checksum != 0:
        raise RuntimeError("처음 읽은 익명 메모리는 0이어야 한다")
    return len(range(start_bytes, stop_bytes, PAGE_SIZE_BYTES))


def measure_step(label: str, previous: MemoryCounters, action: Callable[[], int]) -> StepResult:
    start = time.perf_counter()
    touched_pages = action()
    elapsed = time.perf_counter() - start
    counters = read_counters()
    major_delta = None
    if counters.major_fault_count is not None and previous.major_fault_count is not None:
        major_delta = counters.major_fault_count - previous.major_fault_count
    return StepResult(label, counters, counters.fault_count - previous.fault_count, major_delta, elapsed, touched_pages)


def starting_step() -> StepResult:
    counters = read_counters()
    return StepResult("시작", counters, 0, None if counters.major_fault_count is None else 0, 0.0, 0)


def run_reserve_experiment(size_bytes: int) -> list[StepResult]:
    if size_bytes < 2 * PAGE_SIZE_BYTES or size_bytes % PAGE_SIZE_BYTES:
        raise ValueError("크기는 페이지 크기의 배수이고 두 페이지 이상")
    half_bytes = size_bytes // 2
    results = [starting_step()]
    memory: mmap.mmap | None = None

    def reserve() -> int:
        nonlocal memory
        memory = create_anonymous_mapping(size_bytes)
        return 0

    results.append(measure_step("1 예약 (mmap)", results[-1].counters, reserve))
    assert memory is not None
    try:
        results.append(measure_step("2 앞 절반 첫 쓰기", results[-1].counters,
                                    lambda: write_each_page(memory, 0, half_bytes)))
        results.append(measure_step("3 앞 절반 다시 쓰기", results[-1].counters,
                                    lambda: write_each_page(memory, 0, half_bytes)))
        results.append(measure_step("4 뒤 절반 읽기만", results[-1].counters,
                                    lambda: read_each_page(memory, half_bytes, size_bytes)))
    finally:
        mapping = memory
        results.append(measure_step("5 해제 (munmap)", results[-1].counters, lambda: mapping.close() or 0))
    return results


def run_bytearray_experiment(size_bytes: int) -> list[StepResult]:
    """본문 19절. bytearray(size)는 CPython 안에서 0으로 채워지며 만들어진다. 폴트가 어느 단계에서 나는지 본다."""
    results = [starting_step()]
    holder: list[bytearray] = []

    def create() -> int:
        holder.append(bytearray(size_bytes))
        return 0

    def write_pages() -> int:
        buffer = holder[0]
        touched = 0
        for offset in range(0, size_bytes, PAGE_SIZE_BYTES):
            buffer[offset] = 1
            touched += 1
        return touched

    results.append(measure_step("1 bytearray 만들기", results[-1].counters, create))
    results.append(measure_step("2 페이지마다 1 쓰기", results[-1].counters, write_pages))
    results.append(measure_step("3 해제", results[-1].counters, lambda: holder.clear() or 0))
    return results


def format_results(results: Sequence[StepResult]) -> str:
    lines = [f"페이지 크기 {PAGE_SIZE_BYTES} 바이트",
             f"{'단계':<16}{'VSZ MiB':>10}{'RSS MiB':>10}{'폴트 증가':>10}{'major':>7}{'만진 페이지':>11}"
             f"{'시간 ms':>10}{'페이지당 ns':>12}"]
    for result in results:
        major = "-" if result.major_fault_delta is None else str(result.major_fault_delta)
        per_page = f"{result.elapsed_seconds * 1e9 / result.touched_pages:.0f}" if result.touched_pages > 0 else "-"
        lines.append(f"{result.label:<16}{result.counters.virtual_bytes / BYTES_PER_MEBIBYTE:>10.1f}"
                     f"{result.counters.resident_bytes / BYTES_PER_MEBIBYTE:>10.1f}{result.fault_delta:>10}"
                     f"{major:>7}{result.touched_pages:>11}{result.elapsed_seconds * 1000:>10.2f}{per_page:>12}")
    return "\n".join(lines)


def bounded_size_mib(text: str) -> int:
    try:
        size = int(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"정수가 아니다: {text}") from error
    if not MIN_SIZE_MIB <= size <= MAX_SIZE_MIB:
        raise argparse.ArgumentTypeError(f"{MIN_SIZE_MIB}~{MAX_SIZE_MIB} MiB: {text}")
    return size


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="요구 페이징, VSZ vs RSS, 페이지 폴트")
    commands = parser.add_subparsers(dest="command_name", required=True)
    reserve_parser = commands.add_parser("reserve")
    reserve_parser.add_argument("--size-mib", type=bounded_size_mib, default=256)
    bytearray_parser = commands.add_parser("bytearray")
    bytearray_parser.add_argument("--size-mib", type=bounded_size_mib, default=8)
    options = parser.parse_args(arguments)

    size_bytes = options.size_mib * BYTES_PER_MEBIBYTE
    try:
        check_size_allowed(size_bytes, read_available_bytes())
        experiment = run_reserve_experiment if options.command_name == "reserve" else run_bytearray_experiment
        results = experiment(size_bytes)
    except (ValueError, OSError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    print(f"PID {os.getpid()}, {options.command_name} {options.size_mib} MiB")
    print(format_results(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
