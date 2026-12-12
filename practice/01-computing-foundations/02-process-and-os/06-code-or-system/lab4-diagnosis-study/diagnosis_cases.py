"""Lab 4: 같은 "느리다", 다른 원인 — 관찰로 원인 후보를 가린다 (본문 01, 03, 06, 14, 19~21절).

명령:
  run --case N [--seconds 60]        : 사례 N(1~4)의 "프레임 처리 프로그램"을 실행한다. 자기 PID와
                                       5초마다 프레임 지연 p50·p95를 출력한다 (증상만 보인다)
  observe PID [--interval 1 --count 10]
                                     : 다른 프로세스를 바깥에서 관찰한다 (상태, CPU%, RSS, 읽기·쓰기, 자발적 문맥 교환)
  study --case N [--seconds 10]      : run과 observe를 한 터미널에서 함께 한다

사례의 원인은 코드를 읽기 전에 관찰로 맞힌다. 정답은 worksheet의 접힌 해설에 있다.
모든 사례는 --seconds가 지나면 스스로 끝난다. 메모리 사례는 min(512 MiB, 사용 가능 메모리의 25%)에서 더 늘리지 않는다.
저장장치 사례는 임시 폴더의 16 MiB 파일 하나를 덮어쓰고, 끝나면 지운다.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

LESSON_DIRECTORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LESSON_DIRECTORY / "lab1-process-states"))
sys.path.insert(0, str(LESSON_DIRECTORY / "lab3-latency-and-throughput"))
from process_states import (ProcessSample, child_interpreter, interval_cpu_percent,  # noqa: E402
                            read_process_sample)
from pipeline_latency import percentile  # noqa: E402

MEBIBYTE = 1024 * 1024
MAX_SECONDS = 600.0
REPORT_SECONDS = 5.0
MEMORY_LIMIT_BYTES = 512 * MEBIBYTE
MEMORY_LIMIT_SHARE_OF_AVAILABLE = 0.25
FRAME_PERIOD_SECONDS = 0.050          # 카메라 20 FPS처럼 일정한 간격으로 프레임을 처리한다
STORAGE_FILE_BYTES = 16 * MEBIBYTE
STORAGE_BLOCK_BYTES = 512 * 1024      # 프레임당 512 KiB × 20 FPS = 초당 약 10 MiB (저장장치 수명을 고려한 상한)
CPU_FRAME_SHARE_OF_PERIOD = 1.5       # 계산 사례의 한 프레임이 프레임 간격의 1.5배 걸리도록 장비마다 맞춘다
CPU_CALIBRATION_ITERATIONS = 2_000
LOCK_HOLD_SECONDS = 0.040
LOCK_CYCLE_SECONDS = 0.047            # 프레임 간격과 딱 맞지 않게 해서 겹치는 위치가 계속 바뀌게 한다
CASE_NUMBERS = (1, 2, 3, 4)


def read_available_bytes() -> int:
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        for line in meminfo.read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
        raise OSError("MemAvailable이 없다")
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),   # SDK 필드 이름 (N04)
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        status = MemoryStatus(dwLength=ctypes.sizeof(MemoryStatus))
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise OSError("GlobalMemoryStatusEx 실패")
        return status.ullAvailPhys
    raise OSError("이 OS에서는 사용 가능 메모리를 읽는 방법을 구현하지 않았다")


def memory_case_limit_bytes(available_bytes: int) -> int:
    return min(MEMORY_LIMIT_BYTES, int(available_bytes * MEMORY_LIMIT_SHARE_OF_AVAILABLE))


# --- 사례: 프레임 하나를 처리하는 방법만 다르다 ---
class FrameProcessor:
    """process_frame()을 반복 호출한다. close()에서 자원을 정리한다."""

    def process_frame(self) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass


class GrowingHistory(FrameProcessor):
    def __init__(self) -> None:
        self.limit_bytes = memory_case_limit_bytes(read_available_bytes())
        self.history: list[bytearray] = []

    def process_frame(self) -> None:
        if len(self.history) * MEBIBYTE < self.limit_bytes:
            self.history.append(bytearray(b"\x01") * MEBIBYTE)   # 실제로 써서 물리 페이지를 받는다


def calibrate_hash_iterations(target_seconds: float) -> int:
    """이 장비에서 target_seconds만큼 걸리는 반복 횟수 (장비가 빠르든 느리든 계산 사례가 CPU를 채우도록)."""
    started = time.perf_counter()
    hashlib.pbkdf2_hmac("sha256", b"frame", b"salt", CPU_CALIBRATION_ITERATIONS)
    elapsed = max(time.perf_counter() - started, 1e-6)
    return max(1, int(CPU_CALIBRATION_ITERATIONS * target_seconds / elapsed))


class HeavyComputation(FrameProcessor):
    def __init__(self) -> None:
        self.iterations = calibrate_hash_iterations(FRAME_PERIOD_SECONDS * CPU_FRAME_SHARE_OF_PERIOD)

    def process_frame(self) -> None:
        hashlib.pbkdf2_hmac("sha256", b"frame", b"salt", self.iterations)


class SharedLock(FrameProcessor):
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.holder = threading.Thread(target=self._hold_lock_repeatedly, daemon=True)
        self.holder.start()

    def _hold_lock_repeatedly(self) -> None:
        while not self.stopping.is_set():
            with self.lock:
                time.sleep(LOCK_HOLD_SECONDS)        # 잠금을 쥔 채 기다린다
            time.sleep(LOCK_CYCLE_SECONDS - LOCK_HOLD_SECONDS)

    def process_frame(self) -> None:
        with self.lock:
            pass

    def close(self) -> None:
        self.stopping.set()
        self.holder.join()


class DurableStorageWrite(FrameProcessor):
    def __init__(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.target = open(Path(self.folder.name) / "frames.bin", "wb")
        self.block = os.urandom(STORAGE_BLOCK_BYTES)
        self.offset = 0

    def process_frame(self) -> None:
        self.target.seek(self.offset)
        self.target.write(self.block)
        self.target.flush()
        os.fsync(self.target.fileno())
        self.offset = (self.offset + STORAGE_BLOCK_BYTES) % STORAGE_FILE_BYTES

    def close(self) -> None:
        self.target.close()
        self.folder.cleanup()


CASES: dict[int, Callable[[], FrameProcessor]] = {1: GrowingHistory, 2: HeavyComputation, 3: SharedLock,
                                                  4: DurableStorageWrite}


def run_case(case_number: int, seconds: float, report_seconds: float = REPORT_SECONDS) -> int:
    def stop_on_signal(signal_number: int, frame: object) -> None:
        raise SystemExit(0)   # finally에서 임시 파일과 스레드를 정리하도록

    signal.signal(signal.SIGTERM, stop_on_signal)
    processor = CASES[case_number]()
    print(f"사례 {case_number} 실행 중, PID {os.getpid()}, {seconds:.0f}초 뒤 스스로 끝난다", flush=True)
    started = next_report = time.monotonic()
    next_report += report_seconds
    latencies_ms: list[float] = []
    total_frames = 0
    try:
        while (now := time.monotonic()) - started < seconds:
            frame_started = time.perf_counter()
            processor.process_frame()
            frame_seconds = time.perf_counter() - frame_started
            latencies_ms.append(frame_seconds * 1000.0)
            total_frames += 1
            if frame_seconds < FRAME_PERIOD_SECONDS:
                time.sleep(FRAME_PERIOD_SECONDS - frame_seconds)   # 다음 프레임이 올 때까지 쉰다 (늦었으면 바로)
            if time.monotonic() >= next_report:
                print(f"t={now - started:5.1f}s 프레임 {len(latencies_ms):5d}개, 지연 p50 {percentile(latencies_ms, 50):7.1f} ms,"
                      f" p95 {percentile(latencies_ms, 95):7.1f} ms", flush=True)
                latencies_ms.clear()
                next_report += report_seconds
    finally:
        processor.close()
    print(f"끝: 프레임 {total_frames}개", flush=True)
    return 0


# --- observe ---
@dataclass(frozen=True)
class ObservationRow:
    elapsed_seconds: float
    state: str | None
    cpu_percent: float
    resident_mebibytes: float
    read_kibibytes_per_second: float | None
    write_kibibytes_per_second: float | None
    voluntary_switches_per_second: float | None


def _rate(previous: int | None, current: int | None, seconds: float, scale: float = 1.0) -> float | None:
    if previous is None or current is None:
        return None
    return max(0, current - previous) / seconds / scale


def observation_row(previous: ProcessSample, current: ProcessSample, seconds: float,
                    elapsed_seconds: float) -> ObservationRow:
    return ObservationRow(elapsed_seconds, current.state, interval_cpu_percent(previous, current, seconds),
                          current.resident_bytes / MEBIBYTE,
                          _rate(previous.read_bytes, current.read_bytes, seconds, 1024),
                          _rate(previous.write_bytes, current.write_bytes, seconds, 1024),
                          _rate(previous.voluntary_switches, current.voluntary_switches, seconds))


def observe(process_id: int, interval_seconds: float, count: int,
            on_row: Callable[[ObservationRow], None] = lambda row: None) -> list[ObservationRow]:
    rows: list[ObservationRow] = []
    started = previous_time = time.monotonic()
    previous = read_process_sample(process_id)
    for _ in range(count):
        time.sleep(interval_seconds)
        try:
            current = read_process_sample(process_id)
        except ProcessLookupError:
            break
        now = time.monotonic()
        if current.state == "Z":
            break
        rows.append(observation_row(previous, current, now - previous_time, now - started))
        on_row(rows[-1])
        previous, previous_time = current, now
    return rows


def _text(value: float | None, width: int, digits: int = 0) -> str:
    return f"{'-':>{width}}" if value is None else f"{value:>{width}.{digits}f}"


OBSERVATION_HEADER = f"{'t(s)':>5}  상태 {'CPU%':>6}{'RSS MiB':>9}{'읽기 KiB/s':>11}{'쓰기 KiB/s':>11}{'자발적 전환/s':>13}"


def format_observation(row: ObservationRow) -> str:
    return (f"{row.elapsed_seconds:>5.1f}  {row.state or '-':<4}{row.cpu_percent:>6.0f}{row.resident_mebibytes:>9.1f}"
            f"{_text(row.read_kibibytes_per_second, 11)}{_text(row.write_kibibytes_per_second, 11)}"
            f"{_text(row.voluntary_switches_per_second, 13)}")


def _print_row(row: ObservationRow) -> None:
    print(format_observation(row), flush=True)


@dataclass(frozen=True)
class StudyResult:
    rows: list[ObservationRow]
    program_output: str


def study(case_number: int, seconds: float, interval_seconds: float = 1.0,
          on_row: Callable[[ObservationRow], None] = lambda row: None) -> StudyResult:
    """사례를 자식으로 seconds + 1초 실행하고 seconds 동안 관찰한다. 자식은 스스로 끝나기를 기다린다."""
    child = subprocess.Popen([child_interpreter(), str(Path(__file__).resolve()), "run", "--case", str(case_number),
                              "--seconds", str(seconds + 1), "--report-seconds", str(max(1.0, seconds / 2))],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        time.sleep(0.5)   # 인터프리터가 뜨고 사례가 준비될 시간
        rows = observe(child.pid, interval_seconds, max(1, int(seconds / interval_seconds)), on_row)
        output, _ = child.communicate(timeout=seconds + 30)
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait()
    return StudyResult(rows, output)


def _bounded(kind: type, low: float, high: float):
    def convert(text: str):
        value = kind(text)
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"{low:g}~{high:g}만 허용한다")
        return value
    return convert


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="관찰로 원인 후보 가리기")
    commands = parser.add_subparsers(dest="command_name", required=True)
    run_parser = commands.add_parser("run")
    run_parser.add_argument("--case", type=int, choices=CASE_NUMBERS, required=True)
    run_parser.add_argument("--seconds", type=_bounded(float, 1, MAX_SECONDS), default=60.0)
    run_parser.add_argument("--report-seconds", type=_bounded(float, 1, MAX_SECONDS), default=REPORT_SECONDS)
    observe_parser = commands.add_parser("observe")
    observe_parser.add_argument("process_id", type=_bounded(int, 1, 2**31 - 1))
    observe_parser.add_argument("--interval", type=_bounded(float, 0.2, 10), default=1.0)
    observe_parser.add_argument("--count", type=_bounded(int, 1, 600), default=10)
    study_parser = commands.add_parser("study")
    study_parser.add_argument("--case", type=int, choices=CASE_NUMBERS, required=True)
    study_parser.add_argument("--seconds", type=_bounded(float, 2, 120), default=10.0)
    options = parser.parse_args(arguments)

    if options.command_name == "run":
        return run_case(options.case, options.seconds, options.report_seconds)
    if options.command_name == "observe":
        print(OBSERVATION_HEADER)
        try:
            observe(options.process_id, options.interval, options.count, _print_row)
        except ProcessLookupError:
            print(f"PID {options.process_id}를 찾을 수 없다 (끝났거나 권한이 없다)")
            return 1
        return 0
    print(f"사례 {options.case}를 {options.seconds:.0f}초 관찰한다")
    print(OBSERVATION_HEADER)
    result = study(options.case, options.seconds, on_row=_print_row)
    print("\n프로그램이 스스로 보고한 증상:")
    print(result.program_output.rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
