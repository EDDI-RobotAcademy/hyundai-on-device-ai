"""Lab 2: 기다리는 코드와 확인하는 코드 — delay()의 대가, millis() 순환, 놓친 주기의 처리, 여러 주기와 마감
(본문 07, 08, 11, 19, 20절).

명령:
  blocking [--press-ms P]
        본문 07절 코드(delay(1000)으로 LED 깜빡임)에 10ms 센서 읽기와 버튼 확인을 붙였을 때 vs 비차단 방식
  wrap [--bits B] [--period-ms P]
        millis() 카운터가 한 바퀴 돌 때: 본문 11절의 (now - previous) 방식과 '마감 시각을 미리 더해 두는' 방식
  policy [--period-ms P] [--loop-us L] [--work-ms W] [--stall-ms S]
        주기를 놓쳤을 때: previous = now (본문 11절), previous += PERIOD, 놓친 주기 건너뛰기
  schedule [--sensor-work-ms W]
        10ms·20ms·50ms 작업 셋을 한 반복문에서 돌릴 때 시작 지연·마감 초과 (본문 19, 20절)
  explore [...] [--snapshot 파일.png]    주기·반복문 한 바퀴·작업 시간·멈춤 → 세 처리 방식 비교
  animate [--press-ms P] [--save 파일.gif]
        가상 보드 두 개: delay() 방식과 비차단 방식이 같은 시간 동안 센서를 몇 번 읽고 버튼에 언제 반응하는가
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. GPIO·센서에 접근하지 않는다. 시간은 정수 마이크로초로 계산한다(실수 누적 오차를 피한다).
반복문 한 바퀴의 다른 일 350µs, 작업 시간, 멈춤 35ms, 센서 읽기 0.2ms, 작업별 실행 시간은 설명용 가정이다.
"""

from __future__ import annotations

import argparse
import enum
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from clock_model import require_non_negative, require_whole, whole_from_float  # noqa: E402
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MICROSECONDS_PER_MILLISECOND = 1000
MICROSECONDS_PER_SECOND = 1_000_000
SECONDS_PER_DAY = 86_400
LECTURE_DELAY_MS = 1000                     # 본문 07절: delay(1000)
LECTURE_SENSOR_PERIOD_MS = 10               # 본문 08절
LECTURE_TOGGLE_PERIOD_MS = 500              # 본문 11절: PERIOD_MS = 500
LECTURE_MILLIS_BITS = 32                    # 본문 11절: uint32_t
DEMO_MILLIS_BITS = 16                       # 순환을 1분 안에 보이려고 줄인 카운터 (설명용)
ASSUMED_LOOP_US = 350                       # loop() 한 바퀴에서 다른 일에 쓰는 시간 (가정, 10ms를 나누어떨어지지 않게 고른 값)
ASSUMED_SENSOR_READ_US = 200                # 센서 한 번 읽기 (가정)
ASSUMED_WORK_US = 1000                      # 주기 작업 한 번 (가정)
ASSUMED_STALL_START_US = 200_000            # 반복문이 한 번 멈추는 시각 (예: 저장 장치 쓰기, 가정)
ASSUMED_STALL_US = 35_000
POLICY_SPAN_US = 500_000
BLOCKING_SPAN_US = 2_500_000
DEFAULT_PRESS_MS = 300                      # 버튼을 누르는 시각 (예)
SCHEDULE_SPAN_US = 200_000
OVERLOAD_SENSOR_WORK_US = 12_000            # 본문 20절: 10ms마다 해야 하는데 12ms가 걸린다
ANIMATION_FRAMES = 125


class MissedPeriodPolicy(enum.Enum):
    RESET_TO_NOW = "now"         # 본문 11절 코드: previous_ms = now
    ADD_PERIOD = "add"           # previous_ms += PERIOD_MS: 격자를 지키고, 놓친 만큼 몰아서 실행한다
    SKIP_MISSED = "skip"         # 격자를 지키고, 놓친 주기는 버린다


POLICY_COLORS = {MissedPeriodPolicy.RESET_TO_NOW: "tab:orange", MissedPeriodPolicy.ADD_PERIOD: "tab:blue",
                 MissedPeriodPolicy.SKIP_MISSED: "tab:green"}
POLICY_LABELS = {MissedPeriodPolicy.RESET_TO_NOW: "previous = now", MissedPeriodPolicy.ADD_PERIOD: "previous += PERIOD",
                 MissedPeriodPolicy.SKIP_MISSED: "skip missed periods"}


@dataclass(frozen=True)
class PeriodicTask:
    name: str
    period_us: int
    work_us: int

    def __post_init__(self) -> None:
        require_whole(1, period_us=self.period_us)
        require_whole(0, work_us=self.work_us)


LECTURE_TASKS = (PeriodicTask("sensor", 10_000, 2_000), PeriodicTask("control", 20_000, 3_000),
                 PeriodicTask("communication", 50_000, 4_000))      # 주기는 본문 19절, 실행 시간은 가정

EXPLORE_CONTROLS = (
    ControlSpecification("period-ms", "Task period (ms)", 5.0, 50.0, 10.0, 1.0),
    ControlSpecification("loop-us", "Other work per loop (us)", 50.0, 3000.0, float(ASSUMED_LOOP_US), 50.0),
    ControlSpecification("work-ms", "Task work (ms)", 0.0, 15.0, ASSUMED_WORK_US / MICROSECONDS_PER_MILLISECOND, 0.5),
    ControlSpecification("stall-ms", "One stall at 200 ms (ms)", 0.0, 60.0, ASSUMED_STALL_US / MICROSECONDS_PER_MILLISECOND, 1.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("press-ms", "Button pressed at (ms)", 0.0, 2400.0, float(DEFAULT_PRESS_MS), 50.0),
)


# --- 본문 07절: delay() 방식과 비차단 방식 ---
@dataclass(frozen=True)
class LoopRun:
    """반복문이 한 일: LED를 바꾼 시각, 센서를 읽은 시각, 버튼을 확인한 시각 (모두 µs)."""
    led_toggles_us: list[int]
    sensor_reads_us: list[int]
    button_checks_us: list[int]

    def led_on_at(self, moment_us: int) -> bool:
        return sum(1 for toggle in self.led_toggles_us if toggle <= moment_us) % 2 == 1

    def button_seen_us(self, press_us: int) -> int | None:
        """버튼을 누른 뒤 처음 확인한 시각. 시뮬레이션 동안 확인하지 못했으면 None."""
        return next((check for check in self.button_checks_us if check >= press_us), None)


def blocking_loop(span_us: int) -> LoopRun:
    """본문 07절 loop()에 센서 읽기와 버튼 확인을 맨 끝에 붙였다:
    LED 켬 → delay(1000) → LED 끔 → delay(1000) → 센서 읽기 → 버튼 확인 → 처음으로."""
    require_whole(1, span_us=span_us)
    toggles, reads, checks = [], [], []
    now = 0
    while now < span_us:
        toggles.append(now)
        now += LECTURE_DELAY_MS * MICROSECONDS_PER_MILLISECOND
        toggles.append(now)
        now += LECTURE_DELAY_MS * MICROSECONDS_PER_MILLISECOND
        reads.append(now)
        now += ASSUMED_SENSOR_READ_US
        checks.append(now)
    return LoopRun([time for time in toggles if time < span_us], [time for time in reads if time < span_us],
                   [time for time in checks if time < span_us])


def nonblocking_loop(span_us: int, loop_us: int = ASSUMED_LOOP_US) -> LoopRun:
    """같은 일을 '시간이 되었는가'만 확인하는 방식으로: 매 바퀴 버튼 확인, 10ms마다 센서, 1000ms마다 LED (본문 11절 방식)."""
    require_whole(1, span_us=span_us, loop_us=loop_us)
    led_period = LECTURE_DELAY_MS * MICROSECONDS_PER_MILLISECOND
    sensor_period = LECTURE_SENSOR_PERIOD_MS * MICROSECONDS_PER_MILLISECOND
    toggles, reads, checks = [0], [], []
    previous_led = previous_sensor = 0
    now = 0
    while now < span_us:
        checks.append(now)
        if now - previous_led >= led_period:
            previous_led = now
            toggles.append(now)
        if now - previous_sensor >= sensor_period:
            previous_sensor = now
            reads.append(now)
            now += ASSUMED_SENSOR_READ_US
        now += loop_us
    return LoopRun(toggles, reads, checks)


def blocking_report(press_us: int) -> list[str]:
    require_whole(0, press_us=press_us)
    lines = [f"{BLOCKING_SPAN_US / MICROSECONDS_PER_SECOND:g}초 동안, 센서는 {LECTURE_SENSOR_PERIOD_MS}ms마다 읽고 싶다 "
             f"(기대 {BLOCKING_SPAN_US // (LECTURE_SENSOR_PERIOD_MS * MICROSECONDS_PER_MILLISECOND)}번). 버튼은 {press_us / 1000:g}ms에 누른다"]
    for name, run in (("delay(1000) 방식 (본문 07절)", blocking_loop(BLOCKING_SPAN_US)), ("비차단 방식 (본문 11절)", nonblocking_loop(BLOCKING_SPAN_US))):
        seen = run.button_seen_us(press_us)
        response = "끝까지 확인하지 못함" if seen is None else f"{(seen - press_us) / 1000:.1f}ms 뒤 확인"
        lines.append(f"{name}: LED 전환 {len(run.led_toggles_us)}번, 센서 읽기 {len(run.sensor_reads_us)}번, 버튼 {response}")
    return lines + ["delay()로 기다리는 동안 그 뒤에 적힌 코드는 진행하지 못한다. 기다리는 대신 '시간이 되었는가'를 확인하면 "
                    "한 반복문이 여러 일을 나눠 할 수 있다 (본문 07절)",
                    "Raspberry Pi의 Python에서도 time.sleep(1)은 같은 방식으로 그 흐름을 멈춘다"]


# --- 본문 11절: millis() 순환 ---
class DueCheck(enum.Enum):
    ELAPSED = "(now - previous) >= PERIOD"     # 본문 11절 방식
    DEADLINE_SUM = "now >= previous + PERIOD"  # 마감 시각을 미리 더해 두는 방식 (덧셈도 bits비트에서 넘친다)


def wrapped_elapsed(now: int, previous: int, bits: int) -> int:
    """부호 없는 bits비트 뺄셈: (now - previous) mod 2^bits. 본문 11절의 (uint32_t)(now - previous_ms)."""
    require_whole(1, bits=bits)
    limit = 2 ** bits
    for name, value in (("now", now), ("previous", previous)):
        require_whole(0, **{name: value})
        if value >= limit:
            raise ValueError(f"{name}은(는) {bits}비트 값(0 ~ {limit - 1}): {value}")
    return (now - previous) % limit


def toggle_times(start_ms: int, end_ms: int, period_ms: int, bits: int, check: DueCheck) -> list[int]:
    """1ms마다 확인하는 반복문이 LED를 바꾼 '실제 시각'(ms) 목록. 카운터 값은 실제 시각 mod 2^bits."""
    require_whole(0, start_ms=start_ms)
    require_whole(1, period_ms=period_ms, bits=bits)
    limit = 2 ** bits
    if period_ms >= limit:
        raise ValueError(f"주기 {period_ms}ms는 {bits}비트 카운터 한 바퀴({limit}ms)보다 짧아야 한다")
    previous = start_ms % limit
    toggles = []
    for moment in range(start_ms + 1, end_ms + 1):
        now = moment % limit
        due = (wrapped_elapsed(now, previous, bits) >= period_ms if check is DueCheck.ELAPSED
               else now >= (previous + period_ms) % limit)
        if due:
            previous = now
            toggles.append(moment)
    return toggles


def longest_burst(times: Sequence[int], gap: int) -> int:
    """간격이 gap 미만으로 이어진 가장 긴 연속 횟수."""
    longest = current = 1 if times else 0
    for index in range(1, len(times)):
        current = current + 1 if times[index] - times[index - 1] < gap else 1
        longest = max(longest, current)
    return longest


def wrap_window(bits: int, period_ms: int) -> tuple[int, int]:
    """순환 순간(2^bits ms) 앞뒤를 보여 줄 구간."""
    limit = 2 ** bits
    return limit - 4 * period_ms - 36, limit + 3 * period_ms


def wrap_report(bits: int, period_ms: int) -> list[str]:
    limit = 2 ** bits
    days = limit / 1000 / SECONDS_PER_DAY
    lasting = f"{limit / 1000:,.3f}초 = {days:.4g}일" if days >= 1 else f"{limit / 1000:,.3f}초"
    lines = [f"{bits}비트 millis()는 {limit:,}ms마다 0으로 돌아간다 ({lasting})"]
    if bits > 24:
        lines.append(f"{bits}비트는 너무 길어 순간만 보이기 어렵다. 같은 일이 {DEMO_MILLIS_BITS}비트에서 어떻게 생기는지 계산한다")
        bits = DEMO_MILLIS_BITS
        limit = 2 ** bits
    start, end = wrap_window(bits, period_ms)
    correct = toggle_times(start, end, period_ms, bits, DueCheck.ELAPSED)
    naive = toggle_times(start, end, period_ms, bits, DueCheck.DEADLINE_SUM)
    intervals = np.diff(correct)
    lines += [f"{bits}비트, PERIOD {period_ms}ms, {start:,} ~ {end:,}ms (순환 {limit:,}ms 포함):",
              f"  (now - previous) >= PERIOD: LED 전환 {len(correct)}번, 간격 {int(intervals.min())} ~ {int(intervals.max())}ms",
              f"  now >= previous + PERIOD : LED 전환 {len(naive)}번, 1ms 간격으로 연달아 {longest_burst(naive, 2)}번"]
    return lines + ["previous + PERIOD가 넘쳐 작은 값이 되면 now가 언제나 더 커 보여 매 바퀴 실행된다. 뺄셈 방식은 순환을 건너서도 경과 시간이 맞다",
                    "단, 경과 시간이 한 바퀴보다 길어지면 뺄셈 방식도 틀린다 (본문 11절의 '간격이 충분히 짧으면')",
                    "Raspberry Pi의 Python 정수는 넘치지 않고 time.monotonic()은 되돌아가지 않는다. MCU의 C 코드에서 이 문제가 생긴다"]


# --- 본문 11절: 놓친 주기를 어떻게 처리하는가 ---
@dataclass(frozen=True)
class PolicyRun:
    policy: MissedPeriodPolicy
    period_us: int
    run_times_us: list[int]
    slots: list[int]            # 실행마다 해당하는 격자 번호 k (k × period). previous = now 방식은 실행 순서

    def grid_offsets_us(self) -> list[int]:
        return [time - slot * self.period_us for time, slot in zip(self.run_times_us, self.slots)]

    def skipped(self) -> int:
        return (self.slots[-1] - len(self.slots)) if self.slots else 0


def periodic_runs(policy: MissedPeriodPolicy, period_us: int, loop_us: int, work_us: int, stall_us: int,
                  span_us: int = POLICY_SPAN_US) -> PolicyRun:
    """반복문은 바퀴마다 loop_us를 쓰고, 시간이 되면 작업(work_us)을 한다. ASSUMED_STALL_START_US에 한 번 stall_us만큼 멈춘다."""
    require_whole(1, period_us=period_us, loop_us=loop_us, span_us=span_us)
    require_whole(0, work_us=work_us, stall_us=stall_us)
    now = previous = 0
    stalled = stall_us == 0
    times: list[int] = []
    slots: list[int] = []
    while now < span_us:
        elapsed = now - previous
        if elapsed >= period_us:
            times.append(now)
            if policy is MissedPeriodPolicy.RESET_TO_NOW:
                previous = now
                slots.append(len(times))
            elif policy is MissedPeriodPolicy.ADD_PERIOD:
                previous += period_us
                slots.append(previous // period_us)
            else:
                previous += period_us * (elapsed // period_us)
                slots.append(previous // period_us)
            now += work_us
        now += loop_us
        if not stalled and now >= ASSUMED_STALL_START_US:
            now += stall_us
            stalled = True
    return PolicyRun(policy, period_us, times, slots)


def policy_lines(run: PolicyRun) -> list[str]:
    intervals = np.diff(run.run_times_us) / 1000
    offsets = run.grid_offsets_us()
    return [f"{POLICY_LABELS[run.policy]:<20}: 실행 {len(run.run_times_us)}번, 간격 {intervals.min():.1f} ~ {intervals.max():.1f}ms, "
            f"마지막 실행의 격자 밀림 {offsets[-1] / 1000:+.1f}ms, 연달아 실행 최대 {longest_burst(run.run_times_us, run.period_us // 2)}번, "
            f"버린 주기 {run.skipped()}번"]


def policy_report(period_us: int, loop_us: int, work_us: int, stall_us: int) -> list[str]:
    require_whole(1, period_us=period_us, loop_us=loop_us)
    lines = [f"주기 {period_us / 1000:g}ms, 반복문 한 바퀴 다른 일 {loop_us}µs, 작업 {work_us / 1000:g}ms, "
             f"{ASSUMED_STALL_START_US / 1000:g}ms에 {stall_us / 1000:g}ms 멈춤 (가정), {POLICY_SPAN_US / 1000:g}ms 동안 "
             f"(격자대로라면 {POLICY_SPAN_US // period_us}번)"]
    for policy in MissedPeriodPolicy:
        lines += policy_lines(periodic_runs(policy, period_us, loop_us, work_us, stall_us))
    return lines + ["previous = now: 늦은 만큼 다음 주기도 밀려 격자에서 점점 벗어난다(드리프트). 멈춘 뒤에는 한 번만 실행한다",
                    "previous += PERIOD: 격자를 지키지만, 멈춘 뒤 놓친 횟수만큼 연달아 실행한다",
                    "건너뛰기: 격자를 지키고 놓친 주기는 버린다. 어느 쪽이 맞는지는 작업의 의미가 정한다 (본문 11절)"]


# --- 본문 19, 20절: 여러 주기, 실행 시간, 마감 ---
@dataclass(frozen=True)
class Job:
    task: str
    release_us: int
    start_us: int
    end_us: int
    period_us: int

    def start_lateness_us(self) -> int:
        return self.start_us - self.release_us

    def misses_deadline(self) -> bool:
        """마감 = 다음 주기가 시작하는 시각 (본문 20절 표의 예)."""
        return self.end_us > self.release_us + self.period_us


def cooperative_schedule(tasks: Sequence[PeriodicTask], span_us: int) -> list[Job]:
    """한 반복문이 작업을 하나씩 끝까지 실행한다(중간에 끊지 않음). 앞에 적힌 작업이 우선.
    시각 0, 주기, 2×주기 ...마다 작업이 '해야 할 일'로 쌓이고, 쌓인 일은 빠짐없이 차례로 실행한다."""
    require_whole(1, span_us=span_us)
    pending = {task.name: deque() for task in tasks}
    next_release = {task.name: 0 for task in tasks}
    jobs: list[Job] = []
    now = 0
    while now < span_us:
        for task in tasks:
            while next_release[task.name] <= now:
                pending[task.name].append(next_release[task.name])
                next_release[task.name] += task.period_us
        ready = next((task for task in tasks if pending[task.name]), None)
        if ready is None:
            now = min(next_release.values())
            continue
        release = pending[ready.name].popleft()
        jobs.append(Job(ready.name, release, now, now + ready.work_us, ready.period_us))
        now += ready.work_us
    return jobs


def utilization(tasks: Sequence[PeriodicTask]) -> float:
    return sum(task.work_us / task.period_us for task in tasks)


def deadline_misses(task: PeriodicTask, jobs: Sequence[Job], span_us: int) -> int:
    """마감(해야 할 시각 + 주기)이 span 안에 있는 일 가운데, 마감까지 끝내지 못한 일의 수. 아예 실행되지 못한 일도 센다."""
    finished = {job.release_us: job.end_us for job in jobs if job.task == task.name}
    return sum(1 for release in range(0, span_us - task.period_us + 1, task.period_us)
               if finished.get(release, span_us + 1) > release + task.period_us)


def schedule_report(tasks: Sequence[PeriodicTask]) -> list[str]:
    jobs = cooperative_schedule(tasks, SCHEDULE_SPAN_US)
    lines = [f"CPU 사용률 = Σ 실행 시간/주기 = {utilization(tasks) * 100:.0f}% ({SCHEDULE_SPAN_US / 1000:g}ms 동안, 작업을 끊지 않는 반복문)"]
    for task in tasks:
        mine = [job for job in jobs if job.task == task.name]
        heading = f"  {task.name:<13} {task.period_us / 1000:g}ms마다 {task.work_us / 1000:g}ms: 실행 {len(mine)}번, "
        misses = f"마감 초과 {deadline_misses(task, jobs, SCHEDULE_SPAN_US)}번"
        if not mine:
            lines.append(heading + f"{misses} — 앞의 작업이 CPU를 다 써서 한 번도 실행되지 못했다")
            continue
        lines.append(heading + f"시작 지연 최대 {max(job.start_lateness_us() for job in mine) / 1000:.1f}ms, {misses}")
    if utilization(tasks) > 1:
        lines.append("사용률이 100%를 넘는다: 타이머를 아무리 정확히 맞춰도 일이 쌓이기만 한다 (본문 20절)")
    return lines + ["Period(시작 간격), Execution Time(실행 시간), Deadline(마감)은 서로 다른 값이다 (본문 20절 표)"]


def tasks_with_sensor_work(sensor_work_us: int) -> tuple[PeriodicTask, ...]:
    return (PeriodicTask("sensor", LECTURE_TASKS[0].period_us, sensor_work_us), *LECTURE_TASKS[1:])


# --- 그림 ---
def draw_loop_row(axes: Axes, run: LoopRun, press_us: int, title: str) -> None:
    times = np.arange(0, BLOCKING_SPAN_US, 2000)
    axes.step(times / MICROSECONDS_PER_SECOND, [1.2 if run.led_on_at(int(time)) else 0.8 for time in times], where="post",
              color="goldenrod", label="LED")
    axes.plot(np.array(run.sensor_reads_us) / MICROSECONDS_PER_SECOND, [0.3] * len(run.sensor_reads_us), "|", color="tab:blue",
              markersize=12, label="sensor read")
    axes.axvline(press_us / MICROSECONDS_PER_SECOND, color="tab:red", linestyle="--", linewidth=1)
    seen = run.button_seen_us(press_us)
    if seen is not None:
        axes.annotate("button seen", (seen / MICROSECONDS_PER_SECOND, 0.55), xytext=(seen / MICROSECONDS_PER_SECOND + 0.05, 0.55),
                      fontsize=8, color="tab:red", arrowprops={"arrowstyle": "->", "color": "tab:red"})
    axes.set_yticks([0.3, 0.8, 1.2], ["reads", "LED off", "LED on"])
    axes.set_ylim(0, 1.5)
    axes.set_title(title, fontsize=10, loc="left")
    axes.grid(alpha=0.3, axis="x")


def draw_blocking_versus_nonblocking(figure: Figure) -> list[str]:
    blocking_axes, nonblocking_axes = figure.subplots(2, 1, sharex=True)
    press = DEFAULT_PRESS_MS * MICROSECONDS_PER_MILLISECOND
    blocking = blocking_loop(BLOCKING_SPAN_US)
    nonblocking = nonblocking_loop(BLOCKING_SPAN_US)
    draw_loop_row(blocking_axes, blocking, press, f"delay(1000) loop: {len(blocking.sensor_reads_us)} sensor read(s) in 2.5 s")
    draw_loop_row(nonblocking_axes, nonblocking, press,
                  f"non-blocking loop: {len(nonblocking.sensor_reads_us)} sensor reads in 2.5 s (red dashed: button pressed)")
    nonblocking_axes.set_xlabel("Time (s)")
    return blocking_report(press)[:3]


def draw_millis_wraparound(figure: Figure) -> list[str]:
    counter_axes, correct_axes, naive_axes = figure.subplots(3, 1, sharex=True, height_ratios=[1.2, 1, 1])
    bits, period = DEMO_MILLIS_BITS, LECTURE_TOGGLE_PERIOD_MS
    start, end = wrap_window(bits, period)
    moments = np.arange(start, end + 1)
    counter_axes.plot(moments / 1000, moments % 2 ** bits, color="tab:purple")
    counter_axes.set_ylabel(f"millis()\n{bits}-bit", fontsize=8)
    counter_axes.axvline(2 ** bits / 1000, color="black", linestyle=":", linewidth=0.8)
    counter_axes.text(2 ** bits / 1000 + 0.02, 30000, "counter wraps to 0", fontsize=8)
    for axes, check, note in ((correct_axes, DueCheck.ELAPSED, "lecture section 11"), (naive_axes, DueCheck.DEADLINE_SUM, "sum overflows")):
        label = f"{check.value}  ({note})"
        toggles = toggle_times(start, end, period, bits, check)
        state = np.array([sum(1 for toggle in toggles if toggle <= moment) % 2 for moment in moments])
        axes.step(moments / 1000, state, where="post", color="goldenrod", linewidth=0.8)
        axes.plot(np.array(toggles) / 1000, [1.15] * len(toggles), "|", color="tab:red", markersize=8)
        axes.set_yticks([0, 1], ["LED off", "on"])
        axes.set_ylim(-0.2, 1.4)
        axes.set_title(f"{label}: {len(toggles)} toggles (red ticks)", fontsize=9, loc="left")
    naive_axes.set_xlabel("Real time (s)")
    for axes in (counter_axes, correct_axes, naive_axes):
        axes.grid(alpha=0.3)
    report = wrap_report(bits, period)
    return [report[0], *report[2:4]]


def draw_missed_period_policies(figure: Figure) -> list[str]:
    timeline_axes, offset_axes = figure.subplots(1, 2, width_ratios=[1.4, 1])
    period = LECTURE_SENSOR_PERIOD_MS * MICROSECONDS_PER_MILLISECOND
    facts = []
    for row, policy in enumerate(MissedPeriodPolicy):
        run = periodic_runs(policy, period, ASSUMED_LOOP_US, ASSUMED_WORK_US, ASSUMED_STALL_US)
        times = np.array(run.run_times_us) / 1000
        timeline_axes.plot(times, [2 - row] * len(times), "|", color=POLICY_COLORS[policy], markersize=14, markeredgewidth=2)
        offset_axes.plot(np.array(run.run_times_us) / 1000, np.array(run.grid_offsets_us()) / 1000, ".-", color=POLICY_COLORS[policy],
                         label=POLICY_LABELS[policy], markersize=4)
        facts += policy_lines(run)
    for grid in range(0, 301, LECTURE_SENSOR_PERIOD_MS):
        timeline_axes.axvline(grid, color="gray", linewidth=0.3)
    for axes in (timeline_axes, offset_axes):
        axes.axvspan(ASSUMED_STALL_START_US / 1000, (ASSUMED_STALL_START_US + ASSUMED_STALL_US) / 1000, color="tab:red", alpha=0.12)
        axes.grid(alpha=0.3)
    timeline_axes.set_xlim(150, 300)
    timeline_axes.set_yticks([2, 1, 0], [POLICY_LABELS[policy] for policy in MissedPeriodPolicy], fontsize=8)
    timeline_axes.set_ylim(-0.6, 2.6)
    timeline_axes.set_xlabel("Time (ms), zoom; gray lines = 10 ms grid, red = loop stalled 35 ms (assumed)")
    offset_axes.set_xlabel("Time (ms)")
    offset_axes.set_ylabel("Run time minus its grid slot (ms)")
    offset_axes.legend(fontsize=8)
    return facts


def draw_gantt(axes: Axes, jobs: Sequence[Job], tasks: Sequence[PeriodicTask], span_us: int) -> None:
    colors = ("tab:blue", "tab:green", "tab:purple")
    for row, (task, color) in enumerate(zip(tasks, colors)):
        mine = [job for job in jobs if job.task == task.name and job.start_us < span_us]
        axes.broken_barh([(job.start_us / 1000, job.end_us / 1000 - job.start_us / 1000) for job in mine], (row - 0.3, 0.6),
                         color=color, edgecolor=["tab:red" if job.misses_deadline() else "black" for job in mine])
        releases = np.arange(0, span_us, task.period_us) / 1000
        axes.plot(releases, [row + 0.42] * len(releases), "v", color=color, markersize=5)
    axes.set_yticks(range(len(tasks)), [f"{task.name}\n{task.period_us / 1000:g} ms / {task.work_us / 1000:g} ms" for task in tasks],
                    fontsize=8)
    axes.set_xlim(0, span_us / 1000)
    axes.set_ylim(-0.6, len(tasks) - 0.2)
    axes.grid(alpha=0.3, axis="x")


def draw_multi_rate_schedule(figure: Figure) -> list[str]:
    axes = figure.subplots()
    jobs = cooperative_schedule(LECTURE_TASKS, SCHEDULE_SPAN_US)
    draw_gantt(axes, jobs, LECTURE_TASKS, 100_000)
    axes.set_xlabel("Time (ms); triangles = when each task becomes due; work times assumed")
    axes.set_title(f"One loop, three periods (lecture section 19): CPU busy {utilization(LECTURE_TASKS) * 100:.0f}%", fontsize=10)
    return schedule_report(LECTURE_TASKS)[:4]


def draw_period_versus_execution(figure: Figure) -> list[str]:
    gantt_axes, lateness_axes = figure.subplots(2, 1, height_ratios=[1, 1.1])
    overloaded = tasks_with_sensor_work(OVERLOAD_SENSOR_WORK_US)
    jobs = cooperative_schedule(overloaded, SCHEDULE_SPAN_US)
    draw_gantt(gantt_axes, jobs, overloaded, 100_000)
    gantt_axes.set_title("Sensor task needs 12 ms every 10 ms (lecture section 20): red edges = deadline missed", fontsize=10)
    for work, color in ((LECTURE_TASKS[0].work_us, "tab:green"), (OVERLOAD_SENSOR_WORK_US, "tab:red")):
        sensor_jobs = [job for job in cooperative_schedule(tasks_with_sensor_work(work), SCHEDULE_SPAN_US) if job.task == "sensor"]
        lateness_axes.plot([job.release_us / 1000 for job in sensor_jobs], [job.start_lateness_us() / 1000 for job in sensor_jobs],
                           "o-", color=color, markersize=3, label=f"sensor work {work / 1000:g} ms")
    lateness_axes.set_xlabel("When the sensor read was due (ms)")
    lateness_axes.set_ylabel("Start lateness (ms)")
    lateness_axes.legend(fontsize=8)
    lateness_axes.grid(alpha=0.3)
    return schedule_report(overloaded)[:3] + ["실행 시간이 주기보다 길면 시작 지연이 계속 커진다. 더 정확한 타이머로는 풀리지 않는다 (본문 20절)"]


FIGURES: dict[str, FigureEntry] = {
    "blocking-vs-nonblocking": FigureEntry("07, 08", "delay(1000)을 쓰면 10ms 센서 읽기는 어떻게 되는가?", draw_blocking_versus_nonblocking,
                                           (12, 5), "simulation, assumed loop costs"),
    "millis-wraparound": FigureEntry("11", "millis()가 0으로 돌아가는 순간 무슨 일이 생기는가?", draw_millis_wraparound, (12, 6.5),
                                     "16-bit counter used to show the 32-bit case"),
    "missed-period-policies": FigureEntry("11", "반복문이 35ms 멈췄다 풀리면 주기 작업은 어떻게 되는가?", draw_missed_period_policies,
                                          (13, 4.8), "simulation, assumed stall"),
    "multi-rate-schedule": FigureEntry("19", "10ms·20ms·50ms 작업을 한 반복문에서 돌리면?", draw_multi_rate_schedule, (12, 4),
                                       "assumed work times"),
    "period-vs-execution": FigureEntry("20", "10ms마다 해야 하는 일이 12ms 걸리면?", draw_period_versus_execution, (12, 6.5),
                                       "assumed work times"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    period = whole_from_float("period-ms", values["period-ms"]) * MICROSECONDS_PER_MILLISECOND
    loop = whole_from_float("loop-us", values["loop-us"])
    work = int(round(values["work-ms"] * MICROSECONDS_PER_MILLISECOND))
    stall = whole_from_float("stall-ms", values["stall-ms"]) * MICROSECONDS_PER_MILLISECOND
    timeline_axes, offset_axes = plot_axes
    lines = [f"Period {period / 1000:g} ms", f"Grid runs {POLICY_SPAN_US // period}", ""]
    for row, policy in enumerate(MissedPeriodPolicy):
        run = periodic_runs(policy, period, loop, work, stall)
        times = np.array(run.run_times_us) / 1000
        timeline_axes.plot(times, [2 - row] * len(times), "|", color=POLICY_COLORS[policy], markersize=12, markeredgewidth=1.5)
        offset_axes.plot(times, np.array(run.grid_offsets_us()) / 1000, ".-", color=POLICY_COLORS[policy], markersize=3,
                         label=POLICY_LABELS[policy])
        lines += [POLICY_LABELS[policy], f"  runs {len(times):>3}  skipped {run.skipped()}",
                  f"  last offset {run.grid_offsets_us()[-1] / 1000:+.1f} ms",
                  f"  burst {longest_burst(run.run_times_us, period // 2)}"]
    for axes in plot_axes:
        if stall:
            axes.axvspan(ASSUMED_STALL_START_US / 1000, (ASSUMED_STALL_START_US + stall) / 1000, color="tab:red", alpha=0.12)
        axes.grid(alpha=0.3)
    timeline_axes.set_yticks([2, 1, 0], ["now", "+= PERIOD", "skip"])
    timeline_axes.set_ylim(-0.6, 2.6)
    timeline_axes.set_title("Run times per policy (red band: the loop is stalled)", fontsize=9, loc="left")
    offset_axes.set_xlabel("Time (ms)")
    offset_axes.set_ylabel("Offset from grid (ms)")
    offset_axes.legend(fontsize=7, loc="upper left")
    return lines


EXPLORE_TITLE = "Periodic loop explorer: what happens to a 10 ms task when the loop is slow or stalls (simulation)"


# --- animate ---
def build_two_boards_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    press = whole_from_float("press-ms", values["press-ms"]) * MICROSECONDS_PER_MILLISECOND
    runs = (("delay(1000)", blocking_loop(BLOCKING_SPAN_US)), ("non-blocking", nonblocking_loop(BLOCKING_SPAN_US)))
    grid = figure.add_gridspec(2, 2, width_ratios=[1, 4], bottom=0.17, top=0.9, hspace=0.5, wspace=0.1)
    lamps, cursors = [], []
    for row, (name, run) in enumerate(runs):
        lamp_axes = figure.add_subplot(grid[row, 0])
        lamp_axes.set_xlim(0, 2)
        lamp_axes.set_ylim(0, 2)
        lamp_axes.set_axis_off()
        lamp = Circle((1, 1.1), 0.55, facecolor="white", edgecolor="black", linewidth=2)
        lamp_axes.add_patch(lamp)
        lamp_axes.text(1, 0.15, name, ha="center", fontsize=9)
        lamps.append(lamp)
        timeline_axes = figure.add_subplot(grid[row, 1])
        draw_loop_row(timeline_axes, run, press, f"{name}: LED, sensor reads, button pressed (red dashed)")
        timeline_axes.set_xlim(0, BLOCKING_SPAN_US / MICROSECONDS_PER_SECOND)
        cursors.append(timeline_axes.axvline(0, color="black", linewidth=1))
    figure.axes[-1].set_xlabel("Time (s) — shown at about 1/4 speed")

    def update(frame: int) -> list[str]:
        now = int(BLOCKING_SPAN_US * frame / (ANIMATION_FRAMES - 1))
        parts = []
        for (name, run), lamp, cursor in zip(runs, lamps, cursors):
            lamp.set_facecolor("gold" if run.led_on_at(now) else "white")
            cursor.set_xdata([now / MICROSECONDS_PER_SECOND] * 2)
            reads = sum(1 for read in run.sensor_reads_us if read <= now)
            seen = run.button_seen_us(press)
            button = ("not pressed" if now < press else
                      "WAITING" if seen is None or seen > now else f"seen after {(seen - press) / 1000:.1f} ms")
            parts.append(f"{name}: reads {reads:>3}, button {button}")
        return [f"t = {now / MICROSECONDS_PER_SECOND:4.2f} s   " + "   |   ".join(parts),
                "Same work on two virtual boards: delay() blocks the rest of loop(); the other checks the time. Simulation only."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "delay(1000) vs checking the time: two virtual boards (simulation)"


def policy_argument(text: str) -> MissedPeriodPolicy:
    try:
        return MissedPeriodPolicy(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"now, add, skip 중 하나: {text}") from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="delay()·millis() 순환·놓친 주기·여러 주기 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    blocking = commands.add_parser("blocking", help="delay(1000) 방식 vs 비차단 방식")
    blocking.add_argument("--press-ms", type=int, default=DEFAULT_PRESS_MS)
    wrap = commands.add_parser("wrap", help="millis() 카운터가 한 바퀴 돌 때")
    wrap.add_argument("--bits", type=int, default=LECTURE_MILLIS_BITS)
    wrap.add_argument("--period-ms", type=int, default=LECTURE_TOGGLE_PERIOD_MS)
    policy = commands.add_parser("policy", help="놓친 주기의 처리 방식 셋")
    policy.add_argument("--period-ms", type=int, default=LECTURE_SENSOR_PERIOD_MS)
    policy.add_argument("--loop-us", type=int, default=ASSUMED_LOOP_US)
    policy.add_argument("--work-ms", type=float, default=ASSUMED_WORK_US / MICROSECONDS_PER_MILLISECOND)
    policy.add_argument("--stall-ms", type=int, default=ASSUMED_STALL_US // MICROSECONDS_PER_MILLISECOND)
    schedule = commands.add_parser("schedule", help="10·20·50ms 작업 셋")
    schedule.add_argument("--sensor-work-ms", type=float, default=LECTURE_TASKS[0].work_us / MICROSECONDS_PER_MILLISECOND)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "delay() 방식과 비차단 방식을 나란히 느리게 본다 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def microseconds_from_milliseconds(name: str, milliseconds: float) -> int:
    require_non_negative(**{name: milliseconds})
    return int(round(milliseconds * MICROSECONDS_PER_MILLISECOND))


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "blocking":
            print("\n".join(blocking_report(options.press_ms * MICROSECONDS_PER_MILLISECOND)))
        elif options.command_name == "wrap":
            print("\n".join(wrap_report(options.bits, options.period_ms)))
        elif options.command_name == "policy":
            print("\n".join(policy_report(options.period_ms * MICROSECONDS_PER_MILLISECOND, options.loop_us,
                                          microseconds_from_milliseconds("work_ms", options.work_ms),
                                          options.stall_ms * MICROSECONDS_PER_MILLISECOND)))
        elif options.command_name == "schedule":
            print("\n".join(schedule_report(tasks_with_sensor_work(
                microseconds_from_milliseconds("sensor_work_ms", options.sensor_work_ms)))))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_two_boards_scene))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    except ExplorerUnavailable as error:
        print(f"실행 환경: {error}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
