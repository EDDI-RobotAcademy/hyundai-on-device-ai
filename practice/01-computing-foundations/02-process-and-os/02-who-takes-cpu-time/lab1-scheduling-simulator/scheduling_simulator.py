"""Lab 1: FCFS와 Round Robin을 손으로 계산하듯 시뮬레이션한다 (본문 02~06, 13절).

모형의 가정 (본문 05절과 같다):
  - CPU 코어 1개. 작업은 CPU만 쓰고 I/O 대기는 없다.
  - 문맥 교환 비용은 --switch-cost로 준다 (기본 0). CPU가 "다른 작업"으로 바뀔 때만 든다.
    맨 처음 시작과, 같은 작업이 이어서 실행될 때는 들지 않는다.
  - Round Robin에서 할당량을 다 쓴 작업은 Ready Queue 맨 뒤로 간다. 그 할당량 동안 도착한 작업은
    다 쓴 작업보다 먼저 줄에 선다.
  - 시간은 내부에서 마이크로초 정수로 계산한다 (0.1 ms 같은 소수의 누적 오차를 피하기 위해).

이것은 교육용 모형이다. 실제 Linux의 일반 작업 스케줄러(CFS, EEVDF)는 이렇게 동작하지 않는다 (본문 15절).

명령:
  lecture : 본문 04·05절 예 (A 5 ms, B 3 ms, C 1 ms, 할당량 2 ms)
  compare : 작업 목록을 FCFS와 RR로 비교 (--jobs "A:0:5,B:0:3,C:0:1")
  sweep   : 할당량을 바꿔 가며 평균 응답·완료 시간과 전환 비용 비율 비교
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Sequence

MICROSECONDS_PER_MILLISECOND = 1000
MAX_JOBS = 26
MAX_TIME_MS = 1_000_000.0
MIN_QUANTUM_MS = 0.1
MAX_QUANTUM_MS = 1000.0
MAX_SWITCH_COST_MS = 100.0
MAX_GANTT_WIDTH = 120
JOB_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,16}$")
SWITCH_LABEL = "switch"
IDLE_LABEL = "idle"


class Policy(Enum):
    FCFS = "FCFS"
    ROUND_ROBIN = "RR"


@dataclass(frozen=True)
class Job:
    name: str
    arrival_us: int
    burst_us: int


@dataclass(frozen=True)
class Segment:
    """CPU가 [start_us, end_us) 동안 한 일. label은 작업 이름, SWITCH_LABEL, IDLE_LABEL 중 하나."""
    label: str
    start_us: int
    end_us: int


@dataclass(frozen=True)
class JobOutcome:
    name: str
    arrival_us: int
    burst_us: int
    first_run_us: int
    completion_us: int

    @property
    def response_us(self) -> int:
        """도착 → 처음 CPU에서 실행 (본문 13절 응답 시간)."""
        return self.first_run_us - self.arrival_us

    @property
    def turnaround_us(self) -> int:
        """도착 → 완료 (완료 시간)."""
        return self.completion_us - self.arrival_us

    @property
    def waiting_us(self) -> int:
        """Ready 상태로 기다린 시간 = 완료 시간 - 실제 실행 시간. 전환 비용 시간도 기다림에 들어간다."""
        return self.turnaround_us - self.burst_us


@dataclass(frozen=True)
class Schedule:
    policy: Policy
    quantum_us: int | None
    switch_cost_us: int
    segments: tuple[Segment, ...]
    outcomes: tuple[JobOutcome, ...]

    @property
    def switch_count(self) -> int:
        return sum(1 for segment in self.segments if segment.label == SWITCH_LABEL)

    @property
    def makespan_us(self) -> int:
        return self.segments[-1].end_us if self.segments else 0

    @property
    def switch_overhead_ratio(self) -> float:
        """전체 시간 중 문맥 교환에 쓴 비율."""
        switch_time = sum(segment.end_us - segment.start_us for segment in self.segments
                          if segment.label == SWITCH_LABEL)
        return switch_time / self.makespan_us if self.makespan_us else 0.0


def milliseconds_to_microseconds(milliseconds: float) -> int:
    return round(milliseconds * MICROSECONDS_PER_MILLISECOND)


def parse_jobs(text: str) -> list[Job]:
    """'A:0:5,B:1:3' → 이름:도착 ms:실행 ms. 이름은 고유해야 하고 실행 시간은 0보다 커야 한다."""
    jobs = []
    for item in text.split(","):
        parts = item.strip().split(":")
        if len(parts) != 3:
            raise ValueError(f"'이름:도착ms:실행ms' 형식이 아니다: {item!r}")
        name, arrival_text, burst_text = parts
        if not JOB_NAME_PATTERN.match(name):
            raise ValueError(f"작업 이름은 영문·숫자·_- 1~16자: {name!r}")
        try:
            arrival_ms, burst_ms = float(arrival_text), float(burst_text)
        except ValueError as error:
            raise ValueError(f"도착·실행 시간은 숫자여야 한다: {item!r}") from error
        if not 0 <= arrival_ms <= MAX_TIME_MS or not 0 < burst_ms <= MAX_TIME_MS:
            raise ValueError(f"도착 0~{MAX_TIME_MS:g} ms, 실행 0 초과~{MAX_TIME_MS:g} ms: {item!r}")
        burst_us = milliseconds_to_microseconds(burst_ms)
        if burst_us == 0:
            raise ValueError(f"실행 시간이 1 µs보다 짧다: {item!r}")
        jobs.append(Job(name, milliseconds_to_microseconds(arrival_ms), burst_us))
    if not 1 <= len(jobs) <= MAX_JOBS:
        raise ValueError(f"작업은 1~{MAX_JOBS}개")
    if len({job.name for job in jobs}) != len(jobs):
        raise ValueError("작업 이름이 겹친다")
    return jobs


class _Timeline:
    """세그먼트를 쌓으며 '지금 CPU에 올라 있는 작업'을 기억해 전환 비용을 넣는다."""

    def __init__(self, switch_cost_us: int) -> None:
        self.switch_cost_us = switch_cost_us
        self.now_us = 0
        self.segments: list[Segment] = []
        self.last_job_name: str | None = None

    def idle_until(self, time_us: int) -> None:
        if time_us > self.now_us:
            self.segments.append(Segment(IDLE_LABEL, self.now_us, time_us))
            self.now_us = time_us

    def run(self, job_name: str, duration_us: int) -> None:
        if self.last_job_name is not None and self.last_job_name != job_name and self.switch_cost_us > 0:
            self.segments.append(Segment(SWITCH_LABEL, self.now_us, self.now_us + self.switch_cost_us))
            self.now_us += self.switch_cost_us
        if self.segments and self.segments[-1].label == job_name:
            previous = self.segments.pop()  # 같은 작업이 이어 달리면 한 구간으로 합친다
            self.segments.append(Segment(job_name, previous.start_us, self.now_us + duration_us))
        else:
            self.segments.append(Segment(job_name, self.now_us, self.now_us + duration_us))
        self.now_us += duration_us
        self.last_job_name = job_name


def _sorted_by_arrival(jobs: Sequence[Job]) -> list[Job]:
    return sorted(jobs, key=lambda job: job.arrival_us)  # 같은 시각이면 입력 순서 유지 (안정 정렬)


def simulate_fcfs(jobs: Sequence[Job], switch_cost_us: int = 0) -> Schedule:
    timeline = _Timeline(switch_cost_us)
    first_run, completion = {}, {}
    for job in _sorted_by_arrival(jobs):
        timeline.idle_until(job.arrival_us)
        timeline.run(job.name, job.burst_us)  # 앞 작업과 다르면 timeline.run이 전환 비용을 먼저 넣는다
        first_run[job.name] = timeline.now_us - job.burst_us
        completion[job.name] = timeline.now_us
    return _build_schedule(Policy.FCFS, None, switch_cost_us, jobs, timeline, first_run, completion)


def simulate_round_robin(jobs: Sequence[Job], quantum_us: int, switch_cost_us: int = 0) -> Schedule:
    if quantum_us <= 0:
        raise ValueError("할당량은 0보다 커야 한다")
    pending = deque(_sorted_by_arrival(jobs))
    ready: deque[str] = deque()
    remaining = {job.name: job.burst_us for job in jobs}
    timeline = _Timeline(switch_cost_us)
    first_run, completion = {}, {}

    def admit_arrivals(until_us: int) -> None:
        while pending and pending[0].arrival_us <= until_us:
            ready.append(pending.popleft().name)

    admit_arrivals(timeline.now_us)
    while ready or pending:
        if not ready:
            timeline.idle_until(pending[0].arrival_us)
            admit_arrivals(timeline.now_us)
            continue
        job_name = ready.popleft()
        slice_us = min(quantum_us, remaining[job_name])
        timeline.run(job_name, slice_us)
        first_run.setdefault(job_name, timeline.now_us - slice_us)
        remaining[job_name] -= slice_us
        admit_arrivals(timeline.now_us)  # 이 할당량 동안 도착한 작업이 먼저 줄에 선다
        if remaining[job_name] > 0:
            ready.append(job_name)
        else:
            completion[job_name] = timeline.now_us
    return _build_schedule(Policy.ROUND_ROBIN, quantum_us, switch_cost_us, jobs, timeline, first_run, completion)


def _build_schedule(policy: Policy, quantum_us: int | None, switch_cost_us: int, jobs: Sequence[Job],
                    timeline: _Timeline, first_run: dict[str, int], completion: dict[str, int]) -> Schedule:
    outcomes = tuple(JobOutcome(job.name, job.arrival_us, job.burst_us, first_run[job.name], completion[job.name])
                     for job in jobs)
    return Schedule(policy, quantum_us, switch_cost_us, tuple(timeline.segments), outcomes)


def average(values: Sequence[int]) -> float:
    return sum(values) / len(values)


def format_milliseconds(microseconds: float) -> str:
    """소수 셋째 자리까지, 뒤의 0은 지운다: 2000 → '2', 4333.33 → '4.333'."""
    text = f"{microseconds / MICROSECONDS_PER_MILLISECOND:.3f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def describe_policy(schedule: Schedule) -> str:
    if schedule.policy is Policy.FCFS:
        return "FCFS"
    return f"RR (할당량 {format_milliseconds(schedule.quantum_us or 0)} ms)"


def format_segment_table(schedule: Schedule) -> str:
    lines = [f"{'시간 (ms)':<16}{'CPU':<10}"]
    for segment in schedule.segments:
        span = f"{format_milliseconds(segment.start_us)}–{format_milliseconds(segment.end_us)}"
        lines.append(f"{span:<16}{segment.label:<10}")
    return "\n".join(lines)


def format_gantt(schedule: Schedule, width: int = 60) -> str:
    """한 글자 = makespan/width. 전환은 '|', 쉬는 시간은 '.'."""
    width = max(10, min(width, MAX_GANTT_WIDTH))
    makespan = schedule.makespan_us
    if makespan == 0:
        return ""
    cells = []
    for index in range(width):
        midpoint = (index + 0.5) * makespan / width
        label = next(segment.label for segment in schedule.segments if segment.start_us <= midpoint < segment.end_us)
        cells.append("|" if label == SWITCH_LABEL else "." if label == IDLE_LABEL else label[0])
    return f"[{''.join(cells)}] 0–{format_milliseconds(makespan)} ms"


def format_outcomes(schedule: Schedule) -> str:
    lines = [f"{'작업':<8}{'도착':>7}{'실행':>7}{'첫 실행':>9}{'완료':>8}{'응답':>8}{'대기':>8}{'완료 시간':>10}"]
    for outcome in schedule.outcomes:
        lines.append(f"{outcome.name:<8}{format_milliseconds(outcome.arrival_us):>7}{format_milliseconds(outcome.burst_us):>7}"
                     f"{format_milliseconds(outcome.first_run_us):>9}{format_milliseconds(outcome.completion_us):>8}"
                     f"{format_milliseconds(outcome.response_us):>8}{format_milliseconds(outcome.waiting_us):>8}"
                     f"{format_milliseconds(outcome.turnaround_us):>10}")
    lines.append(f"{'평균':<8}{'':>7}{'':>7}{'':>9}{'':>8}"
                 f"{format_milliseconds(average([o.response_us for o in schedule.outcomes])):>8}"
                 f"{format_milliseconds(average([o.waiting_us for o in schedule.outcomes])):>8}"
                 f"{format_milliseconds(average([o.turnaround_us for o in schedule.outcomes])):>10}")
    lines.append(f"문맥 교환 {schedule.switch_count}회, 전환에 쓴 시간 비율 {schedule.switch_overhead_ratio:.1%}, "
                 f"전체 {format_milliseconds(schedule.makespan_us)} ms")
    return "\n".join(lines)


def format_report(schedule: Schedule, with_segments: bool) -> str:
    parts = [f"== {describe_policy(schedule)}, 전환 비용 {format_milliseconds(schedule.switch_cost_us)} ms ==",
             format_gantt(schedule)]
    if with_segments:
        parts.append(format_segment_table(schedule))
    parts.append(format_outcomes(schedule))
    return "\n".join(parts)


def format_sweep(jobs: Sequence[Job], quanta_us: Sequence[int], switch_cost_us: int) -> str:
    rows = [("FCFS", simulate_fcfs(jobs, switch_cost_us))]
    rows += [(f"RR {format_milliseconds(quantum)}", simulate_round_robin(jobs, quantum, switch_cost_us))
             for quantum in quanta_us]
    lines = [f"전환 비용 {format_milliseconds(switch_cost_us)} ms",
             f"{'정책':<10}{'평균 응답':>10}{'평균 완료':>10}{'전환 횟수':>10}{'전환 비율':>10}{'전체 ms':>10}"]
    for label, schedule in rows:
        lines.append(f"{label:<10}"
                     f"{format_milliseconds(average([o.response_us for o in schedule.outcomes])):>10}"
                     f"{format_milliseconds(average([o.turnaround_us for o in schedule.outcomes])):>10}"
                     f"{schedule.switch_count:>10}{schedule.switch_overhead_ratio:>10.1%}"
                     f"{format_milliseconds(schedule.makespan_us):>10}")
    return "\n".join(lines)


def bounded_milliseconds(minimum: float, maximum: float):
    def parse(text: str) -> float:
        try:
            parsed = float(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(f"숫자가 아니다: {text}") from error
        if not minimum <= parsed <= maximum:
            raise argparse.ArgumentTypeError(f"{minimum:g}~{maximum:g} ms 범위여야 한다: {text}")
        return parsed
    return parse


def parse_jobs_argument(text: str) -> list[Job]:
    try:
        return parse_jobs(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def parse_quantum_list(text: str) -> list[float]:
    parse_one = bounded_milliseconds(MIN_QUANTUM_MS, MAX_QUANTUM_MS)
    values = [parse_one(part) for part in text.split(",") if part.strip()]
    if not values or len(values) > 12:
        raise argparse.ArgumentTypeError("할당량은 1~12개")
    return values


LECTURE_JOBS = "A:0:5,B:0:3,C:0:1"


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FCFS와 Round Robin 시뮬레이터 (교육용 모형)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("lecture", help="본문 04·05절 예 재현")
    compare_parser = commands.add_parser("compare", help="FCFS와 RR 비교")
    compare_parser.add_argument("--jobs", type=parse_jobs_argument, default=parse_jobs(LECTURE_JOBS),
                                help="이름:도착ms:실행ms를 쉼표로 (기본 본문 예)")
    compare_parser.add_argument("--quantum", type=bounded_milliseconds(MIN_QUANTUM_MS, MAX_QUANTUM_MS), default=2.0)
    compare_parser.add_argument("--switch-cost", type=bounded_milliseconds(0.0, MAX_SWITCH_COST_MS), default=0.0)
    sweep_parser = commands.add_parser("sweep", help="할당량에 따른 변화")
    sweep_parser.add_argument("--jobs", type=parse_jobs_argument, default=parse_jobs(LECTURE_JOBS))
    sweep_parser.add_argument("--quanta", type=parse_quantum_list, default=[0.5, 1.0, 2.0, 4.0, 8.0])
    sweep_parser.add_argument("--switch-cost", type=bounded_milliseconds(0.0, MAX_SWITCH_COST_MS), default=0.1)
    options = parser.parse_args(arguments)

    if options.command_name == "lecture":
        jobs = parse_jobs(LECTURE_JOBS)
        fcfs = simulate_fcfs(jobs)
        round_robin = simulate_round_robin(jobs, milliseconds_to_microseconds(2))
        print("본문 예: A 5 ms, B 3 ms, C 1 ms가 0 ms에 A→B→C 순서로 도착. CPU 1개, 전환 비용 0 (가상 사례)\n")
        print(format_report(fcfs, with_segments=True))
        print()
        print(format_report(round_robin, with_segments=True))
        c_fcfs = next(o for o in fcfs.outcomes if o.name == "C")
        c_round_robin = next(o for o in round_robin.outcomes if o.name == "C")
        print(f"\nC가 처음 실행되기까지: FCFS {format_milliseconds(c_fcfs.response_us)} ms, "
              f"RR {format_milliseconds(c_round_robin.response_us)} ms (본문: 8 ms vs 4 ms)")
        return 0

    switch_cost_us = milliseconds_to_microseconds(options.switch_cost)
    if options.command_name == "compare":
        print(format_report(simulate_fcfs(options.jobs, switch_cost_us), with_segments=False))
        print()
        print(format_report(simulate_round_robin(options.jobs, milliseconds_to_microseconds(options.quantum),
                                                 switch_cost_us), with_segments=False))
        return 0
    print(format_sweep(options.jobs, [milliseconds_to_microseconds(quantum) for quantum in options.quanta],
                       switch_cost_us))
    return 0


if __name__ == "__main__":
    sys.exit(main())
