"""이 프로세스를 CPU 하나에만 올리기 (Lab 2, Lab 4가 함께 쓴다).

여러 작업이 "같은 코어 하나를 나눠 쓰는" 상황을 일부러 만들기 위한 도구다. 바꾸는 것은 **호출한 프로세스 자신의**
CPU 친화도(affinity)뿐이며, 다른 프로세스나 시스템 설정은 바꾸지 않는다. 프로세스가 끝나면 효과도 사라진다.

  Linux  : os.sched_getaffinity / os.sched_setaffinity
  Windows: kernel32 GetProcessAffinityMask / SetProcessAffinityMask (ctypes)
  그 밖  : 지원하지 않음 → None
"""

from __future__ import annotations

import os
import sys

MAX_CPU_INDEX = 1023


def choose_single_cpu() -> int | None:
    """이 프로세스가 쓸 수 있는 CPU 중 번호가 가장 작은 것. 알 수 없으면 None."""
    if hasattr(os, "sched_getaffinity"):
        allowed = os.sched_getaffinity(0)
        return min(allowed) if allowed else None
    if sys.platform == "win32":
        process_mask = _read_windows_affinity_mask()
        if process_mask:
            return (process_mask & -process_mask).bit_length() - 1
    return None


def pin_current_process(cpu_index: int) -> None:
    """이 프로세스를 cpu_index 하나에만 올린다. 실패하면 OSError."""
    if not 0 <= cpu_index <= MAX_CPU_INDEX:
        raise ValueError(f"CPU 번호는 0~{MAX_CPU_INDEX}: {cpu_index}")
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {cpu_index})
        return
    if sys.platform == "win32":
        _write_windows_affinity_mask(1 << cpu_index)
        return
    raise OSError("이 운영체제에서는 CPU 고정을 지원하지 않는다")


def _windows_kernel32():
    import ctypes  # Windows에서만 필요하므로 호출할 때 불러온다
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t),
                                                ctypes.POINTER(ctypes.c_size_t)]
    kernel32.GetProcessAffinityMask.restype = wintypes.BOOL
    kernel32.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    kernel32.SetProcessAffinityMask.restype = wintypes.BOOL
    return ctypes, kernel32


def _read_windows_affinity_mask() -> int:
    ctypes, kernel32 = _windows_kernel32()
    process_mask, system_mask = ctypes.c_size_t(0), ctypes.c_size_t(0)
    if not kernel32.GetProcessAffinityMask(kernel32.GetCurrentProcess(), ctypes.byref(process_mask),
                                           ctypes.byref(system_mask)):
        raise OSError(ctypes.get_last_error(), "GetProcessAffinityMask 실패")
    return process_mask.value


def _write_windows_affinity_mask(mask: int) -> None:
    ctypes, kernel32 = _windows_kernel32()
    if not kernel32.SetProcessAffinityMask(kernel32.GetCurrentProcess(), mask):
        raise OSError(ctypes.get_last_error(), "SetProcessAffinityMask 실패")
