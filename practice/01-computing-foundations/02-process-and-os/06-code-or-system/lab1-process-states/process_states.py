"""Lab 1: 프로세스가 있다고 CPU를 계속 쓰는 것은 아니다 — 상태 문자, ps와 top의 %CPU (본문 03~05절).

명령:
  states [--hold SECONDS]   : 자식 프로세스 네 개를 R(계산), S(대기), T(정지), Z(좀비) 상태로 만들고
                              /proc/<PID>/stat에서 상태 문자를 읽는다. --hold 동안 다른 터미널에서 ps로 같은 것을 본다
  cpu-percent [--busy-seconds 3 --idle-seconds 5 --threads 1]
                            : 자식이 계산하다가 쉬는 동안, ps 방식(시작 이후 평균)과 top 방식(최근 구간)의
                              %CPU를 나란히 계산한다. --threads 2 이상이면 100%를 넘는다
  worker ...                : cpu-percent가 실행하는 자식 (직접 쓸 일은 없다)

프로세스 관찰(read_process_sample)은 Lab 4에서도 쓴다.
Linux: /proc/<PID>/stat, status, io. Windows: GetProcessTimes, K32GetProcessMemoryInfo, GetProcessIoCounters (상태 문자 없음).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

NOT_REPORTED = "보고되지 않음"
PROCESS_FILESYSTEM_ROOT = Path("/proc")
MAX_SECONDS = 60.0
SAMPLE_INTERVAL_SECONDS = 0.5
STATE_MEANINGS = {
    "R": "실행 중이거나 CPU를 기다림 (Running/Runnable)",
    "S": "이벤트를 기다림 (Interruptible Sleep)",
    "D": "커널 안에서 완료를 기다림 (Uninterruptible Sleep)",
    "T": "정지됨 (Stopped)",
    "t": "추적으로 정지됨 (Tracing stop)",
    "Z": "종료됐지만 부모가 회수하지 않음 (Zombie)",
    "I": "유휴 커널 스레드 (Idle)",
    "X": "사라지는 중 (Dead)",
}


@dataclass(frozen=True)
class ProcessStat:
    """/proc/<PID>/stat 한 줄에서 이 실습이 쓰는 필드 (proc(5)의 필드 번호를 주석에 적는다)."""
    process_id: int          # 1
    command_name: str        # 2 (괄호 안, 공백·괄호가 들어갈 수 있다)
    state: str               # 3
    parent_process_id: int   # 4
    user_ticks: int          # 14
    system_ticks: int        # 15
    thread_count: int        # 20
    resident_pages: int      # 24


def parse_stat_line(text: str) -> ProcessStat:
    """명령 이름에 ')'가 들어갈 수 있으므로 마지막 ')'를 기준으로 나눈다."""
    open_index, close_index = text.find("("), text.rfind(")")
    if open_index < 0 or close_index < open_index:
        raise ValueError("stat 형식이 아니다: 괄호가 없다")
    fields = text[close_index + 1:].split()
    if len(fields) < 22:
        raise ValueError(f"stat 필드가 부족하다: {len(fields) + 2}개")
    return ProcessStat(int(text[:open_index]), text[open_index + 1:close_index], fields[0], int(fields[1]),
                       int(fields[11]), int(fields[12]), int(fields[17]), int(fields[21]))


@dataclass(frozen=True)
class ProcessSample:
    user_seconds: float
    system_seconds: float
    resident_bytes: int
    state: str | None              # Linux만
    parent_process_id: int | None  # Linux만
    thread_count: int | None       # Linux만
    read_bytes: int | None         # Linux: 저장장치까지 간 바이트, Windows: 모든 읽기 전송량
    write_bytes: int | None
    voluntary_switches: int | None  # Linux만: 스스로 CPU를 내놓은(기다린) 횟수

    @property
    def cpu_seconds(self) -> float:
        return self.user_seconds + self.system_seconds


def _parse_key_values(text: str) -> dict[str, str]:
    pairs = (line.split(":", 1) for line in text.splitlines() if ":" in line)
    return {key.strip(): value.strip() for key, value in pairs}


def _read_linux_sample(process_id: int) -> ProcessSample:
    directory = PROCESS_FILESYSTEM_ROOT / str(process_id)
    try:
        stat_fields = parse_stat_line(directory.joinpath("stat").read_text())
        status = _parse_key_values(directory.joinpath("status").read_text())
    except FileNotFoundError as error:
        raise ProcessLookupError(process_id) from error
    try:
        io_counters = _parse_key_values(directory.joinpath("io").read_text())
        read_bytes, write_bytes = int(io_counters["read_bytes"]), int(io_counters["write_bytes"])
    except (OSError, KeyError):
        read_bytes = write_bytes = None  # 다른 사용자의 프로세스이거나 커널이 지원하지 않음
    ticks_per_second = os.sysconf("SC_CLK_TCK")
    voluntary = status.get("voluntary_ctxt_switches")
    return ProcessSample(stat_fields.user_ticks / ticks_per_second, stat_fields.system_ticks / ticks_per_second,
                         stat_fields.resident_pages * os.sysconf("SC_PAGE_SIZE"), stat_fields.state,
                         stat_fields.parent_process_id, stat_fields.thread_count, read_bytes, write_bytes,
                         int(voluntary) if voluntary is not None else None)


def _read_windows_sample(process_id: int) -> ProcessSample:
    import ctypes
    from ctypes import wintypes

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),   # SDK 필드 이름 (N04)
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in
                    ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                     "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    query_limited_information, virtual_memory_read = 0x1000, 0x0010
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    handle = kernel32.OpenProcess(query_limited_information | virtual_memory_read, False, process_id)
    if not handle:
        raise ProcessLookupError(process_id)
    try:
        # 종료된 프로세스도 누군가 핸들을 쥐고 있으면 열린다. Linux의 좀비와 달리 상태 문자가 없으므로 "없음"으로 본다
        still_active, exit_code = 259, wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)) or exit_code.value != still_active:
            raise ProcessLookupError(process_id)
        creation, exit_time, kernel, user = (wintypes.FILETIME() for _ in range(4))
        counters = ProcessMemoryCounters(cb=ctypes.sizeof(ProcessMemoryCounters))
        io_counters = IoCounters()
        if not (kernel32.GetProcessTimes(handle, ctypes.byref(creation), ctypes.byref(exit_time),
                                         ctypes.byref(kernel), ctypes.byref(user))
                and kernel32.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
                and kernel32.GetProcessIoCounters(handle, ctypes.byref(io_counters))):
            raise OSError(ctypes.get_last_error(), "프로세스 정보를 읽지 못했다")
    finally:
        kernel32.CloseHandle(handle)

    def filetime_seconds(value: wintypes.FILETIME) -> float:
        return ((value.dwHighDateTime << 32) | value.dwLowDateTime) / 10_000_000  # 100 ns 단위

    return ProcessSample(filetime_seconds(user), filetime_seconds(kernel), counters.WorkingSetSize, None, None, None,
                         io_counters.ReadTransferCount, io_counters.WriteTransferCount, None)


def read_process_sample(process_id: int) -> ProcessSample:
    """프로세스가 없으면 ProcessLookupError."""
    if PROCESS_FILESYSTEM_ROOT.joinpath("self", "stat").exists():
        return _read_linux_sample(process_id)
    if os.name == "nt":
        return _read_windows_sample(process_id)
    raise OSError("이 OS에서는 프로세스 정보를 읽는 방법을 구현하지 않았다")


def lifetime_cpu_percent(cpu_seconds: float, elapsed_seconds: float) -> float:
    """ps 방식: 시작 이후 쓴 CPU 시간 / 시작 이후 지난 시간."""
    if elapsed_seconds <= 0:
        raise ValueError("경과 시간은 양수여야 한다")
    return 100.0 * cpu_seconds / elapsed_seconds


def interval_cpu_percent(previous: ProcessSample, current: ProcessSample, wall_seconds: float) -> float:
    """top 방식: 두 표본 사이에 쓴 CPU 시간 / 두 표본 사이의 시간. 코어 여러 개를 쓰면 100%를 넘는다."""
    if wall_seconds <= 0:
        raise ValueError("구간 길이는 양수여야 한다")
    return 100.0 * max(0.0, current.cpu_seconds - previous.cpu_seconds) / wall_seconds


# --- worker: 계산하다가 쉰다 ---
def _burn_until(deadline: float) -> None:
    # pbkdf2_hmac은 계산하는 동안 GIL을 놓으므로 스레드 여러 개가 실제로 여러 코어를 쓴다
    while time.monotonic() < deadline:
        hashlib.pbkdf2_hmac("sha256", b"frame", b"salt", 20_000)


def run_worker(busy_seconds: float, idle_seconds: float, thread_count: int) -> None:
    deadline = time.monotonic() + busy_seconds
    threads = [threading.Thread(target=_burn_until, args=(deadline,)) for _ in range(thread_count - 1)]
    for thread in threads:
        thread.start()
    _burn_until(deadline)
    for thread in threads:
        thread.join()
    time.sleep(idle_seconds)


def child_interpreter() -> str:
    """관찰할 PID가 실제로 일하는 프로세스여야 한다.
    Windows 가상환경의 python.exe는 진짜 인터프리터를 손자 프로세스로 다시 띄우는 실행기라서,
    그 PID를 관찰하면 CPU 시간이 거의 0으로 보인다. 자식은 표준 라이브러리만 쓰므로 기반 인터프리터로 실행한다."""
    base = getattr(sys, "_base_executable", "")
    if os.name == "nt" and base and Path(base).is_file():
        return base
    return sys.executable


def _spawn_python(arguments: Sequence[str]) -> subprocess.Popen:
    return subprocess.Popen([child_interpreter(), *arguments], stdin=subprocess.DEVNULL)


def _worker_arguments(busy_seconds: float, idle_seconds: float, thread_count: int) -> list[str]:
    return [str(Path(__file__).resolve()), "worker", "--busy-seconds", str(busy_seconds),
            "--idle-seconds", str(idle_seconds), "--threads", str(thread_count)]


def _stop_and_reap(children: Sequence[subprocess.Popen]) -> None:
    for child in children:
        if child.poll() is None:
            child.kill()  # 정지(T)된 프로세스도 SIGKILL로 끝난다
    for child in children:
        child.wait()


# --- states ---
@dataclass(frozen=True)
class StateObservation:
    role: str
    process_id: int
    sample: ProcessSample | None   # None: 사라졌거나 읽을 수 없음


def observe_states(hold_seconds: float = 0.0) -> tuple[list[StateObservation], list[StateObservation]]:
    """(회수 전 관찰, 회수 후 관찰). 자식은 모두 끝내고 회수한 뒤 돌아온다."""
    children: dict[str, subprocess.Popen] = {}
    try:
        children["계산 (busy)"] = _spawn_python(_worker_arguments(MAX_SECONDS, 0, 1))
        children["대기 (sleep)"] = _spawn_python(["-c", f"import time; time.sleep({MAX_SECONDS})"])
        children["정지 (SIGSTOP)"] = _spawn_python(["-c", f"import time; time.sleep({MAX_SECONDS})"])
        if hasattr(signal, "SIGSTOP"):
            os.kill(children["정지 (SIGSTOP)"].pid, signal.SIGSTOP)
        children["종료, 회수 전"] = _spawn_python(["-c", "pass"])  # wait()를 아직 부르지 않는다
        time.sleep(1.0)
        before = [StateObservation(role, child.pid, _try_sample(child.pid)) for role, child in children.items()]
        time.sleep(hold_seconds)
    finally:
        _stop_and_reap(list(children.values()))
    after = [StateObservation(role, child.pid, _try_sample(child.pid)) for role, child in children.items()]
    return before, after


def _try_sample(process_id: int) -> ProcessSample | None:
    try:
        return read_process_sample(process_id)
    except (ProcessLookupError, OSError):
        return None


def format_states(observations: Sequence[StateObservation], title: str) -> str:
    lines = [title, f"{'역할':<16}{'PID':>8}{'PPID':>8}  상태  CPU 시간(s)  의미"]
    for item in observations:
        if item.sample is None:
            lines.append(f"{item.role:<16}{item.process_id:>8}{'-':>8}  -     -            사라짐 (부모가 회수했다)")
            continue
        state = item.sample.state
        parent = "-" if item.sample.parent_process_id is None else str(item.sample.parent_process_id)
        meaning = NOT_REPORTED if state is None else STATE_MEANINGS.get(state, "?")
        lines.append(f"{item.role:<16}{item.process_id:>8}{parent:>8}  {state or '-':<4}  "
                     f"{item.sample.cpu_seconds:>10.2f}  {meaning}")
    return "\n".join(lines)


# --- cpu-percent ---
@dataclass(frozen=True)
class CpuPercentRow:
    elapsed_seconds: float
    cpu_seconds: float
    lifetime_percent: float
    interval_percent: float
    state: str | None


def observe_cpu_percent(busy_seconds: float, idle_seconds: float, thread_count: int,
                        interval_seconds: float = SAMPLE_INTERVAL_SECONDS) -> list[CpuPercentRow]:
    child = _spawn_python(_worker_arguments(busy_seconds, idle_seconds, thread_count))
    started = time.monotonic()
    rows: list[CpuPercentRow] = []
    try:
        previous, previous_time = read_process_sample(child.pid), started
        while child.poll() is None:
            time.sleep(interval_seconds)
            now = time.monotonic()
            try:
                current = read_process_sample(child.pid)
            except ProcessLookupError:
                break
            if child.poll() is not None and current.state in (None, "Z"):
                break  # 끝난 뒤의 표본은 구간 계산에 쓰지 않는다
            rows.append(CpuPercentRow(now - started, current.cpu_seconds,
                                      lifetime_cpu_percent(current.cpu_seconds, now - started),
                                      interval_cpu_percent(previous, current, now - previous_time), current.state))
            previous, previous_time = current, now
    finally:
        _stop_and_reap([child])
    return rows


def format_cpu_percent(rows: Sequence[CpuPercentRow], busy_seconds: float) -> str:
    lines = [f"{'경과(s)':>8}{'CPU 누적(s)':>12}{'ps 방식 %':>11}{'top 방식 %':>12}  상태  구간"]
    for row in rows:
        # 부모 시계 기준의 대략적 표시: 자식은 인터프리터를 띄우는 만큼 늦게 시작하므로 경계 표본은 앞 구간에 넣는다
        phase = "계산" if row.elapsed_seconds <= busy_seconds + SAMPLE_INTERVAL_SECONDS / 2 else "쉼"
        lines.append(f"{row.elapsed_seconds:>8.1f}{row.cpu_seconds:>12.2f}{row.lifetime_percent:>11.0f}"
                     f"{row.interval_percent:>12.0f}  {row.state or '-':<4}  {phase}")
    return "\n".join(lines)


def _bounded_seconds(text: str) -> float:
    value = float(text)
    if not 0 <= value <= MAX_SECONDS:
        raise argparse.ArgumentTypeError(f"0~{MAX_SECONDS:.0f}초만 허용한다")
    return value


def _thread_count(text: str) -> int:
    value, limit = int(text), os.cpu_count() or 1
    if not 1 <= value <= limit:
        raise argparse.ArgumentTypeError(f"1~{limit}(논리 CPU 수)만 허용한다")
    return value


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="프로세스 상태와 %CPU의 의미")
    commands = parser.add_subparsers(dest="command_name", required=True)
    states_parser = commands.add_parser("states")
    states_parser.add_argument("--hold", type=_bounded_seconds, default=0.0)
    for name in ("cpu-percent", "worker"):
        sub_parser = commands.add_parser(name)
        sub_parser.add_argument("--busy-seconds", type=_bounded_seconds, default=3.0)
        sub_parser.add_argument("--idle-seconds", type=_bounded_seconds, default=5.0)
        sub_parser.add_argument("--threads", type=_thread_count, default=1)
    options = parser.parse_args(arguments)

    if options.command_name == "worker":
        run_worker(options.busy_seconds, options.idle_seconds, options.threads)
        return 0
    if options.command_name == "states":
        if options.hold:
            print(f"부모 PID {os.getpid()}. {options.hold:.0f}초 동안 다른 터미널에서:\n"
                  f"  ps -o pid,ppid,stat,%cpu,comm --ppid {os.getpid()}\n", flush=True)
        before, after = observe_states(options.hold)
        print(format_states(before, "자식 네 개를 만들고 1초 뒤:"))
        print()
        print(format_states(after, "모두 끝내고 wait()로 회수한 뒤:"))
        return 0
    rows = observe_cpu_percent(options.busy_seconds, options.idle_seconds, options.threads)
    print(f"자식: {options.threads}개 스레드로 {options.busy_seconds:.0f}초 계산 → {options.idle_seconds:.0f}초 쉼, "
          f"{SAMPLE_INTERVAL_SECONDS}초마다 관찰")
    print(format_cpu_percent(rows, options.busy_seconds))
    return 0


if __name__ == "__main__":
    sys.exit(main())
