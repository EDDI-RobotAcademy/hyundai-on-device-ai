"""Lab 2: Load Average는 CPU 사용률이 아니다 — r, b, us, sy, id, wa, si, so를 직접 계산한다 (본문 08~11절).

명령:
  watch [--interval 1 --count 5] [--busy N] [--sleepers N] [--writers N] [--seconds S]
      : 배경 작업을 일부러 만든 뒤 vmstat과 같은 열을 /proc에서 직접 계산해 출력한다
        --busy     계산만 하는 프로세스 N개 (R 상태 → r, us, load가 오른다)
        --sleepers 잠만 자는 프로세스 N개 (S 상태 → 어디에도 거의 나타나지 않는다)
        --writers  쓰고 fsync하는 프로세스 N개 (D 상태가 될 수 있다 → b, wa, load)
  worker cpu|sleep|write --seconds S : watch가 띄우는 배경 작업 (직접 쓸 일은 없다)

Linux: /proc/loadavg, /proc/stat, /proc/vmstat. Windows: GetSystemTimes (사용자·커널·유휴만, 나머지는 보고되지 않음).
배경 작업은 --seconds가 지나면 스스로 끝나고, watch가 끝날 때 남은 것은 종료·회수한다.
writer는 임시 폴더의 16 MiB 파일 하나를 덮어쓰고 끝에 지운다 (SD 카드 수명을 생각해 크기와 시간을 제한한다).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab1-process-states"))
from process_states import child_interpreter  # noqa: E402  (Windows 가상환경 실행기 대신 실제 인터프리터)

NOT_REPORTED = "-"
PROCESS_FILESYSTEM_ROOT = Path("/proc")
WRITE_BLOCK_BYTES = 1024 * 1024
WRITE_FILE_BYTES = 16 * WRITE_BLOCK_BYTES
MAX_SECONDS = 120.0
MAX_SLEEPERS = 64
MAX_WRITERS = 4


@dataclass(frozen=True)
class LoadAverage:
    one_minute: float
    five_minutes: float
    fifteen_minutes: float
    runnable_entities: int   # 지금 실행 가능한 스케줄 단위 수 (스레드 포함)
    total_entities: int


def parse_loadavg(text: str) -> LoadAverage:
    """예: '0.52 0.58 0.59 2/1234 56789' (proc_loadavg(5))."""
    fields = text.split()
    if len(fields) < 4 or "/" not in fields[3]:
        raise ValueError(f"loadavg 형식이 아니다: {text!r}")
    runnable, total = fields[3].split("/", 1)
    return LoadAverage(float(fields[0]), float(fields[1]), float(fields[2]), int(runnable), int(total))


@dataclass(frozen=True)
class CpuTimes:
    """/proc/stat 첫 줄 'cpu ...'의 누적 tick (iowait, steal은 Windows에서 None)."""
    user: int
    system: int
    idle: int
    iowait: int | None
    steal: int | None

    @property
    def total(self) -> int:
        return self.user + self.system + self.idle + (self.iowait or 0) + (self.steal or 0)


@dataclass(frozen=True)
class KernelCounters:
    cpu: CpuTimes
    running: int | None      # procs_running: 지금 실행 중이거나 실행을 기다리는 작업 (vmstat r)
    blocked: int | None      # procs_blocked: I/O 완료를 기다리는 작업 (vmstat b)
    swap_in_pages: int | None
    swap_out_pages: int | None
    load: LoadAverage | None


def parse_cpu_line(line: str) -> CpuTimes:
    """vmstat과 같은 묶음: us = user + nice, sy = system + irq + softirq, guest는 user에 이미 포함."""
    values = [int(value) for value in line.split()[1:]]
    if len(values) < 4:
        raise ValueError(f"cpu 줄 필드가 부족하다: {line!r}")
    values += [0] * (8 - len(values))
    user, nice, system, idle, iowait, irq, softirq, steal = values[:8]
    return CpuTimes(user + nice, system + irq + softirq, idle, iowait, steal)


def parse_stat(text: str) -> tuple[CpuTimes, int | None, int | None]:
    cpu, running, blocked = None, None, None
    for line in text.splitlines():
        if line.startswith("cpu "):
            cpu = parse_cpu_line(line)
        elif line.startswith("procs_running "):
            running = int(line.split()[1])
        elif line.startswith("procs_blocked "):
            blocked = int(line.split()[1])
    if cpu is None:
        raise ValueError("/proc/stat에 'cpu ' 줄이 없다")
    return cpu, running, blocked


def parse_swap_pages(vmstat_text: str) -> tuple[int | None, int | None]:
    counters = dict(line.split()[:2] for line in vmstat_text.splitlines() if len(line.split()) >= 2)
    swap_in, swap_out = counters.get("pswpin"), counters.get("pswpout")
    return (int(swap_in) if swap_in else None, int(swap_out) if swap_out else None)


def _read_windows_cpu() -> CpuTimes:
    import ctypes
    from ctypes import wintypes
    idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
    if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        raise OSError("GetSystemTimes 실패")

    def ticks(value: wintypes.FILETIME) -> int:
        return (value.dwHighDateTime << 32) | value.dwLowDateTime

    # Windows의 커널 시간에는 유휴 시간이 포함되어 있다
    return CpuTimes(ticks(user), ticks(kernel) - ticks(idle), ticks(idle), None, None)


def read_counters() -> KernelCounters:
    stat_path = PROCESS_FILESYSTEM_ROOT / "stat"
    if stat_path.exists():
        cpu, running, blocked = parse_stat(stat_path.read_text())
        swap_in, swap_out = parse_swap_pages(PROCESS_FILESYSTEM_ROOT.joinpath("vmstat").read_text())
        load = parse_loadavg(PROCESS_FILESYSTEM_ROOT.joinpath("loadavg").read_text())
        return KernelCounters(cpu, running, blocked, swap_in, swap_out, load)
    if os.name == "nt":
        return KernelCounters(_read_windows_cpu(), None, None, None, None, None)
    raise OSError("이 OS에서는 커널 카운터를 읽는 방법을 구현하지 않았다")


@dataclass(frozen=True)
class IntervalRow:
    running: int | None
    blocked: int | None
    user_percent: float
    system_percent: float
    idle_percent: float
    iowait_percent: float | None
    swap_in_pages_per_second: float | None
    swap_out_pages_per_second: float | None
    load_one_minute: float | None


def _rate(previous: int | None, current: int | None, seconds: float) -> float | None:
    if previous is None or current is None:
        return None
    return max(0, current - previous) / seconds


def interval_row(previous: KernelCounters, current: KernelCounters, seconds: float) -> IntervalRow:
    """누적 카운터 두 개의 차이로 구간 비율을 만든다 (vmstat의 두 번째 줄부터와 같은 방식)."""
    if seconds <= 0:
        raise ValueError("구간 길이는 양수여야 한다")
    total = current.cpu.total - previous.cpu.total
    if total <= 0:
        raise ValueError("CPU 카운터가 늘지 않았다: 구간이 너무 짧다")

    def share(name: str) -> float | None:
        before, after = getattr(previous.cpu, name), getattr(current.cpu, name)
        return None if before is None or after is None else 100.0 * (after - before) / total

    return IntervalRow(current.running, current.blocked, share("user"), share("system"), share("idle"),
                       share("iowait"), _rate(previous.swap_in_pages, current.swap_in_pages, seconds),
                       _rate(previous.swap_out_pages, current.swap_out_pages, seconds),
                       None if current.load is None else current.load.one_minute)


def _text(value: float | int | None, width: int, digits: int = 0) -> str:
    return f"{NOT_REPORTED:>{width}}" if value is None else f"{value:>{width}.{digits}f}"


ROW_HEADER = f"{'r':>3}{'b':>3} {'us':>4}{'sy':>4}{'id':>4}{'wa':>4} {'si':>6}{'so':>6} {'load1':>7}"


def format_row(row: IntervalRow) -> str:
    return (f"{_text(row.running, 3)}{_text(row.blocked, 3)} {_text(row.user_percent, 4)}{_text(row.system_percent, 4)}"
            f"{_text(row.idle_percent, 4)}{_text(row.iowait_percent, 4)} {_text(row.swap_in_pages_per_second, 6)}"
            f"{_text(row.swap_out_pages_per_second, 6)} {_text(row.load_one_minute, 7, 2)}")


def describe_load(load: LoadAverage | None, logical_cpus: int) -> str:
    if load is None:
        return f"Load Average: {NOT_REPORTED} (이 OS는 제공하지 않는다)"
    return (f"Load Average {load.one_minute:.2f} / {load.five_minutes:.2f} / {load.fifteen_minutes:.2f}, "
            f"논리 CPU {logical_cpus}개 → 1분 값을 코어당으로 나누면 {load.one_minute / logical_cpus:.2f}. "
            f"R와 D 상태 작업의 평균 개수이지 사용률(%)이 아니다")


# --- 배경 작업 ---
def run_worker(kind: str, seconds: float) -> None:
    deadline = time.monotonic() + seconds
    if kind == "sleep":
        time.sleep(seconds)
        return
    if kind == "cpu":
        counter = 0
        while time.monotonic() < deadline:
            counter += 1
        return
    block = os.urandom(WRITE_BLOCK_BYTES)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "writer.bin"
        with open(path, "wb") as target:
            offset = 0
            while time.monotonic() < deadline:
                target.seek(offset)
                target.write(block)
                target.flush()
                os.fsync(target.fileno())   # 장치에 기록될 때까지 기다린다
                offset = (offset + WRITE_BLOCK_BYTES) % WRITE_FILE_BYTES


@dataclass(frozen=True)
class BackgroundPlan:
    busy: int = 0
    sleepers: int = 0
    writers: int = 0


def start_background(plan: BackgroundPlan, seconds: float) -> list[subprocess.Popen]:
    script = str(Path(__file__).resolve())
    commands = (["cpu"] * plan.busy) + (["sleep"] * plan.sleepers) + (["write"] * plan.writers)
    return [subprocess.Popen([child_interpreter(), script, "worker", kind, "--seconds", str(seconds)],
                             stdin=subprocess.DEVNULL) for kind in commands]


def stop_background(children: Sequence[subprocess.Popen]) -> None:
    for child in children:
        if child.poll() is None:
            child.terminate()
    for child in children:
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def watch(plan: BackgroundPlan, interval_seconds: float, count: int, seconds: float) -> list[IntervalRow]:
    children = start_background(plan, seconds)
    rows = []
    try:
        previous, previous_time = read_counters(), time.monotonic()
        for _ in range(count):
            time.sleep(interval_seconds)
            current, now = read_counters(), time.monotonic()
            rows.append(interval_row(previous, current, now - previous_time))
            print(format_row(rows[-1]), flush=True)
            previous, previous_time = current, now
    finally:
        stop_background(children)
    return rows


def _bounded(kind: type, low: float, high: float):
    def convert(text: str):
        value = kind(text)
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"{low:g}~{high:g}만 허용한다")
        return value
    return convert


def main(arguments: Sequence[str] | None = None) -> int:
    logical_cpus = os.cpu_count() or 1
    parser = argparse.ArgumentParser(description="Load Average와 vmstat 열의 의미")
    commands = parser.add_subparsers(dest="command_name", required=True)
    watch_parser = commands.add_parser("watch")
    watch_parser.add_argument("--interval", type=_bounded(float, 0.2, 10), default=1.0)
    watch_parser.add_argument("--count", type=_bounded(int, 1, 120), default=5)
    watch_parser.add_argument("--busy", type=_bounded(int, 0, 2 * logical_cpus), default=0)
    watch_parser.add_argument("--sleepers", type=_bounded(int, 0, MAX_SLEEPERS), default=0)
    watch_parser.add_argument("--writers", type=_bounded(int, 0, MAX_WRITERS), default=0)
    watch_parser.add_argument("--seconds", type=_bounded(float, 1, MAX_SECONDS), default=None,
                              help="배경 작업의 최대 수명 (기본: interval × count + 2초)")
    worker_parser = commands.add_parser("worker")
    worker_parser.add_argument("kind", choices=("cpu", "sleep", "write"))
    worker_parser.add_argument("--seconds", type=_bounded(float, 0, MAX_SECONDS), required=True)
    options = parser.parse_args(arguments)

    if options.command_name == "worker":
        run_worker(options.kind, options.seconds)
        return 0
    plan = BackgroundPlan(options.busy, options.sleepers, options.writers)
    seconds = options.seconds or min(MAX_SECONDS, options.interval * options.count + 2)
    print(f"배경 작업: 계산 {plan.busy}, 대기 {plan.sleepers}, 쓰기+fsync {plan.writers} / 논리 CPU {logical_cpus}")
    print("us·sy·id·wa는 구간 비율(%), si·so는 초당 페이지, r·b는 표본 순간의 개수")
    print(ROW_HEADER)
    watch(plan, options.interval, options.count, seconds)
    print(describe_load(read_counters().load, logical_cpus))
    return 0


if __name__ == "__main__":
    sys.exit(main())
