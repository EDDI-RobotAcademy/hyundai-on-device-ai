"""Lab 2: 문맥 교환 횟수와 CPU 몫을 관찰한다 (본문 03, 07, 11, 12, 16절).

명령:
  workload --kind compute|sleep_loop|mixed --seconds 2
      지금 스레드에서 작업을 돌리고, 전후 /proc/thread-self/status의 문맥 교환 카운터 차이를 출력한다.
        compute    : 계산만 한다 (CPU-bound)
        sleep_loop : 1 ms 잠자기를 반복한다 (기다림 모형. 실제 I/O가 아니다)
        mixed      : 0.5 ms 계산 + 1 ms 잠자기를 반복한다
  share --processes 4 --seconds 3 [--single-core]
      계산만 하는 자식 프로세스 N개를 동시에 돌리고, 각자의 CPU 시간/경과 시간(=CPU 몫)과 문맥 교환 횟수를 출력한다.
      --single-core: 자식들을 모두 CPU 하나에 고정한다 → N개가 한 코어를 나눠 쓴다.

voluntary   : 잠들기·기다리기처럼 스스로 CPU를 내려놓은 횟수
nonvoluntary: 할당 시간이 끝나거나 다른 작업에 밀려 스케줄러가 CPU를 넘긴 횟수
카운터는 Linux /proc에서만 읽는다. 다른 OS에서는 "보고되지 않음"으로 표시하고 CPU 몫만 비교한다.
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import sys
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Callable, Sequence

from cpu_placement import choose_single_cpu, pin_current_process

NOT_REPORTED = "보고되지 않음"
MAX_STATUS_BYTES = 64 * 1024
MIN_SECONDS, MAX_SECONDS = 0.5, 30.0
MAX_PROCESSES = 32
SLEEP_STEP_SECONDS = 0.001
MIXED_COMPUTE_SECONDS = 0.0005
CHILD_START_TIMEOUT_SECONDS = 30.0
THREAD_STATUS_PATH = Path("/proc/thread-self/status")
PROCESS_STATUS_PATH = Path("/proc/self/status")


class WorkloadKind(Enum):
    COMPUTE = "compute"
    SLEEP_LOOP = "sleep_loop"
    MIXED = "mixed"


@dataclass(frozen=True)
class ContextSwitchCounts:
    voluntary: int
    nonvoluntary: int

    def minus(self, earlier: "ContextSwitchCounts") -> "ContextSwitchCounts":
        return ContextSwitchCounts(self.voluntary - earlier.voluntary, self.nonvoluntary - earlier.nonvoluntary)


@dataclass(frozen=True)
class RunObservation:
    label: str
    wall_seconds: float
    cpu_seconds: float
    iterations: int
    switches: ContextSwitchCounts | None
    cpu_index: int | None = None

    @property
    def cpu_share(self) -> float:
        """경과 시간 중 이 실행 흐름이 CPU를 쓴 비율. 1.0이면 내내 CPU를 썼다."""
        return self.cpu_seconds / self.wall_seconds if self.wall_seconds > 0 else 0.0


def parse_context_switches(status_text: str) -> ContextSwitchCounts | None:
    values = {}
    for line in status_text.splitlines():
        key, separator, field_value = line.partition(":")
        if separator and key in ("voluntary_ctxt_switches", "nonvoluntary_ctxt_switches"):
            try:
                values[key] = int(field_value.strip())
            except ValueError:
                return None
    if len(values) != 2:
        return None
    return ContextSwitchCounts(values["voluntary_ctxt_switches"], values["nonvoluntary_ctxt_switches"])


def read_context_switches(status_path: Path) -> ContextSwitchCounts | None:
    """카운터를 읽는다. 파일이 없거나(비 Linux) 형식이 다르면 None."""
    try:
        with status_path.open("rb") as status_file:
            content = status_file.read(MAX_STATUS_BYTES + 1)
    except OSError:
        return None
    if len(content) > MAX_STATUS_BYTES:
        return None
    return parse_context_switches(content.decode("utf-8", errors="replace"))


def spin_compute(deadline: float, read_clock: Callable[[], float] = time.perf_counter) -> int:
    """deadline까지 정수 계산을 반복하고 반복 횟수를 돌려준다."""
    iterations, accumulator = 0, 0
    while read_clock() < deadline:
        for number in range(1000):
            accumulator += number * number
        iterations += 1
    return iterations if accumulator >= 0 else -1


def run_workload(kind: WorkloadKind, seconds: float, status_path: Path = THREAD_STATUS_PATH) -> RunObservation:
    before = read_context_switches(status_path)
    wall_start, cpu_start = time.perf_counter(), time.thread_time()
    deadline = wall_start + seconds
    iterations = 0
    if kind is WorkloadKind.COMPUTE:
        iterations = spin_compute(deadline)
    else:
        while time.perf_counter() < deadline:
            if kind is WorkloadKind.MIXED:
                spin_compute(time.perf_counter() + MIXED_COMPUTE_SECONDS)
            time.sleep(SLEEP_STEP_SECONDS)
            iterations += 1
    wall_seconds, cpu_seconds = time.perf_counter() - wall_start, time.thread_time() - cpu_start
    after = read_context_switches(status_path)
    switches = after.minus(before) if before is not None and after is not None else None
    return RunObservation(kind.value, wall_seconds, cpu_seconds, iterations, switches)


def _compute_child(label: str, seconds: float, cpu_index: int | None, start_event, results) -> None:
    """자식 프로세스 본체. 고정(선택) → 시작 신호 대기 → 계산 → 결과 전송."""
    try:
        if cpu_index is not None:
            pin_current_process(cpu_index)
        if not start_event.wait(CHILD_START_TIMEOUT_SECONDS):
            raise TimeoutError("시작 신호를 받지 못했다")
        before = read_context_switches(PROCESS_STATUS_PATH)
        wall_start, cpu_start = time.perf_counter(), time.process_time()
        iterations = spin_compute(wall_start + seconds)
        wall_seconds, cpu_seconds = time.perf_counter() - wall_start, time.process_time() - cpu_start
        after = read_context_switches(PROCESS_STATUS_PATH)
        switches = after.minus(before) if before is not None and after is not None else None
        results.put(("ok", RunObservation(label, wall_seconds, cpu_seconds, iterations, switches, cpu_index)))
    except Exception as error:  # 부모에게 실패 원인을 전달한다 (자식에서 삼키지 않는다)
        results.put(("error", f"{label}: {type(error).__name__}: {error}"))


def run_compute_processes(process_count: int, seconds: float, single_core: bool) -> list[RunObservation]:
    if not 1 <= process_count <= MAX_PROCESSES:
        raise ValueError(f"프로세스 수는 1~{MAX_PROCESSES}")
    cpu_index = choose_single_cpu() if single_core else None
    if single_core and cpu_index is None:
        raise OSError("이 운영체제에서는 CPU 고정을 지원하지 않는다")
    start_event, results = multiprocessing.Event(), multiprocessing.Queue()
    children = [multiprocessing.Process(target=_compute_child,
                                        args=(f"worker-{number}", seconds, cpu_index, start_event, results))
                for number in range(1, process_count + 1)]
    for child in children:
        child.start()
    observations, errors = [], []
    try:
        time.sleep(0.5)  # 자식들이 시작 신호를 기다리는 자리까지 오도록 (spawn 방식은 인터프리터 시작이 느리다)
        start_event.set()
        for _ in children:
            status, payload = results.get(timeout=seconds + CHILD_START_TIMEOUT_SECONDS)
            (observations if status == "ok" else errors).append(payload)
    finally:
        for child in children:
            child.join(timeout=5)
            if child.is_alive():
                child.terminate()
                child.join()
    if errors:
        raise RuntimeError("; ".join(errors))
    return sorted(observations, key=lambda observation: observation.label)


def format_switches(switches: ContextSwitchCounts | None) -> tuple[str, str]:
    if switches is None:
        return NOT_REPORTED, NOT_REPORTED
    return str(switches.voluntary), str(switches.nonvoluntary)


def format_observations(observations: Sequence[RunObservation]) -> str:
    lines = [f"{'실행':<12}{'경과 s':>8}{'CPU s':>8}{'CPU 몫':>8}{'반복':>10}{'voluntary':>14}{'nonvoluntary':>14}"]
    for observation in observations:
        voluntary, nonvoluntary = format_switches(observation.switches)
        lines.append(f"{observation.label:<12}{observation.wall_seconds:>8.2f}{observation.cpu_seconds:>8.2f}"
                     f"{observation.cpu_share:>8.0%}{observation.iterations:>10}{voluntary:>14}{nonvoluntary:>14}")
    return "\n".join(lines)


def bounded_seconds(text: str) -> float:
    try:
        seconds = float(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"숫자가 아니다: {text}") from error
    if not MIN_SECONDS <= seconds <= MAX_SECONDS:
        raise argparse.ArgumentTypeError(f"{MIN_SECONDS}~{MAX_SECONDS}초: {text}")
    return seconds


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="문맥 교환 횟수와 CPU 몫 관찰")
    commands = parser.add_subparsers(dest="command_name", required=True)
    workload_parser = commands.add_parser("workload", help="이 스레드에서 작업 하나 실행")
    workload_parser.add_argument("--kind", choices=[kind.value for kind in WorkloadKind], required=True)
    workload_parser.add_argument("--seconds", type=bounded_seconds, default=2.0)
    share_parser = commands.add_parser("share", help="계산 프로세스 여러 개가 CPU를 나눠 쓰기")
    share_parser.add_argument("--processes", type=int, choices=range(1, MAX_PROCESSES + 1), default=4,
                              metavar=f"1~{MAX_PROCESSES}")
    share_parser.add_argument("--seconds", type=bounded_seconds, default=3.0)
    share_parser.add_argument("--single-core", action="store_true", help="모든 자식을 CPU 하나에 고정")
    options = parser.parse_args(arguments)

    print(f"논리 CPU {os.cpu_count()}개, 카운터 출처: "
          f"{'/proc (Linux)' if PROCESS_STATUS_PATH.exists() else NOT_REPORTED + ' (Linux /proc 없음)'}")
    if options.command_name == "workload":
        print(format_observations([run_workload(WorkloadKind(options.kind), options.seconds)]))
        return 0
    try:
        observations = run_compute_processes(options.processes, options.seconds, options.single_core)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    placement = f"CPU {observations[0].cpu_index} 하나에 고정" if options.single_core else "운영체제가 배치"
    print(f"계산 프로세스 {options.processes}개, {options.seconds:g}초, {placement}")
    print(format_observations(observations))
    total_share = sum(observation.cpu_share for observation in observations)
    print(f"CPU 몫 합계 {total_share:.2f} (코어 몇 개 분량을 썼는가)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
