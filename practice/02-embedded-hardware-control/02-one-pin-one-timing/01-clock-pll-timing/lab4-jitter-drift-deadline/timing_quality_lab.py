"""Lab 4: 시간의 품질 — 지터, 드리프트, 마감 시간, busy-wait, 타임스탬프, tick, 전력 (본문 10, 13~17, 19, 21, 23, 24절).

명령:
  drift --ppm p [p ...] [--seconds s]       일정한 오차 p ppm이 s초 동안 쌓인 시간 차이 (본문 14절: 20ppm, 하루 → 1.728초)
  deadline --budget-ms b --steps-ms t [t ...]   단계별 처리 시간의 합과 남는 시간(음수면 마감 초과) (본문 15절)
  sampling --hertz f [f ...]                센서 수집 속도별 이상적 측정 간격 (본문 13절 표)
  tick --tick-hertz f --milliseconds m [m ...]   FreeRTOS pdMS_TO_TICKS와 tick 경계 모델의 실제 대기 범위 (본문 19, 21절)
  power --from-megahertz f --to-megahertz f [--from-volts v --to-volts v]   P ∝ αCV²f 의 비율 (본문 16절)
  explore [...] [--snapshot 파일.png]      10ms 주기 작업의 지터·처리 시간·마감 초과·클록 오차를 슬라이더로
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

실제 Raspberry Pi에서 재는 도구는 같은 폴더의 periodic_loop_probe.py 다.
지연 분포·처리 시간·통신 대기·명령 사이클 수·IMU 회전 속도는 설명용 가정이며 측정값이 아니다. 장비에 접근하지 않는다.
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
CHAPTER = HERE.parents[2]
sys.path.insert(0, str(LESSON / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(CHAPTER / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import ControlSpecification, ExplorerUnavailable  # noqa: E402
from clock_model import (frequency_text, period_seconds, require_finite, require_non_negative, require_positive,  # noqa: E402
                         require_whole, time_text)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI = 1e-3
MICRO = 1e-6
PER_MILLION = 1e6
SECONDS_PER_DAY = 86_400
SECONDS_PER_HOUR = 3_600
LECTURE_PERIOD_SECONDS = 10 * MILLI
LECTURE_STEPS_MILLISECONDS = (2.0, 1.0, 1.0, 1.0)   # 본문 15절: 센서 읽기, 필터, 판단, 출력
LECTURE_DRIFT_PPM = 20.0
SIMULATION_CYCLES = 200
SIMULATION_SEED = 20261217
BASE_LATENCY_SECONDS = 20 * MICRO                   # 인터럽트·문맥 전환의 최소 지연 (설명용 가정)
EXTRA_WAIT_EVERY_CYCLES = 25                        # 가끔 생기는 통신 대기의 빈도 (설명용 가정)
BUSY_WAIT_CYCLES_PER_ITERATION = 4                  # 빈 반복 한 번에 드는 CPU 사이클 (설명용 가정)
GYRO_RATE_DEGREES_PER_SECOND = 90.0                 # 일정하게 도는 IMU (설명용 가정)
EXPLORE_CONTROLS = (
    ControlSpecification("jitter-microseconds", "Start jitter σ (µs)", 0.0, 2000.0, 200.0, 10.0),
    ControlSpecification("processing-milliseconds", "Processing (ms)", 0.5, 12.0, 5.0, 0.1),
    ControlSpecification("extra-milliseconds", "Extra wait every 25th (ms)", 0.0, 10.0, 0.0, 0.1),
    ControlSpecification("clock-ppm", "Timer clock error (ppm)", -500.0, 500.0, 20.0, 1.0),
)


# --- 계산 명령 ---
def drift_seconds(error_ppm: float, elapsed_seconds: float) -> float:
    """일정한 오차가 쌓인 시간 차이 = 경과 시간 × ppm / 1,000,000 (부호 유지)."""
    require_finite(error_ppm=error_ppm)
    require_non_negative(elapsed_seconds=elapsed_seconds)
    return elapsed_seconds * error_ppm / PER_MILLION


def drift_report(ppm_values: Sequence[float], elapsed_seconds: float) -> list[str]:
    lines = []
    for ppm in ppm_values:
        lines.append(f"{ppm:+g} ppm, {number_text(elapsed_seconds)}초: {drift_seconds(ppm, elapsed_seconds):+.4g}초 "
                     f"(10ms 주기 하나에서는 {drift_seconds(ppm, LECTURE_PERIOD_SECONDS) / MICRO:+.3g}µs)")
    return lines + ["주기 하나에서는 보이지 않을 만큼 작아도 오래 쌓이면 커진다. 일정 오차를 가정한 계산이다 (본문 14절)"]


def deadline_slack_seconds(budget_seconds: float, step_seconds: Sequence[float]) -> float:
    """마감까지 남는 시간 = 기한 - 단계별 시간의 합. 음수면 마감 초과."""
    require_positive(budget_seconds=budget_seconds)
    if not step_seconds:
        raise ValueError("단계가 하나 이상 있어야 한다")
    for step in step_seconds:
        require_non_negative(step_seconds=step)
    return budget_seconds - math.fsum(step_seconds)


def deadline_report(budget_milliseconds: float, step_milliseconds: Sequence[float]) -> list[str]:
    slack = deadline_slack_seconds(budget_milliseconds * MILLI, [step * MILLI for step in step_milliseconds])
    total = math.fsum(step_milliseconds)
    steps = " + ".join(f"{step:g}" for step in step_milliseconds)
    verdict = (f"남는 시간 {slack / MILLI:g} ms" if slack >= 0 else
               f"마감 {-slack / MILLI:g} ms 초과 → 다음 주기의 작업과 겹친다")
    return [f"처리 {steps} = {total:g} ms, 기한 {budget_milliseconds:g} ms: {verdict}",
            "평균이 아니라 최악의 경우(통신 대기, 인터럽트, 캐시 미스)로 확인한다. 높은 CPU 클록만으로 실시간성이 보장되지 않는다 (본문 15절)"]


def sampling_report(hertz_values: Sequence[float]) -> list[str]:
    return [f"{frequency_text(hertz)}: 이상적 측정 간격 {time_text(period_seconds(hertz))}" for hertz in hertz_values] + \
        ["데이터가 N개 있다고 'N/f초 동안 f Hz로 쟀다'고 단정하지 않는다. 각 측정의 시각(타임스탬프)을 남긴다 (본문 13절)"]


@dataclass(frozen=True)
class TickDelay:
    ticks: int
    shortest_seconds: float     # 호출 직후 tick이 오면
    longest_seconds: float      # tick 직후에 호출하면 (스케줄링 지연은 별도)


def tick_delay(tick_hertz: float, milliseconds: float) -> TickDelay:
    """pdMS_TO_TICKS(ms) = ms × tick_hz / 1000 (정수 나눗셈, 버림). n tick 지연은 tick 경계 모델에서 (n-1)~n tick 주기."""
    require_positive(tick_hertz=tick_hertz)
    require_non_negative(milliseconds=milliseconds)
    ticks = int(milliseconds * tick_hertz // 1000)
    tick = 1 / tick_hertz
    return TickDelay(ticks, max(ticks - 1, 0) * tick, ticks * tick)


def tick_report(tick_hertz: float, milliseconds_list: Sequence[float]) -> list[str]:
    lines = [f"tick {frequency_text(tick_hertz)} (한 tick {time_text(1 / tick_hertz)}) — tick 주기는 프로젝트 설정값이다"]
    for milliseconds in milliseconds_list:
        delay = tick_delay(tick_hertz, milliseconds)
        if delay.ticks == 0:
            lines.append(f"{milliseconds:g} ms → 0 tick: 지연이 생기지 않는다 (다른 작업에 양보만 한다)")
        else:
            shortest = "거의 0" if delay.shortest_seconds == 0 else time_text(delay.shortest_seconds)
            lines.append(f"{milliseconds:g} ms → {delay.ticks} tick: 실제 대기 약 {shortest} ~ "
                         f"{time_text(delay.longest_seconds)} (+ 스케줄링 지연)")
    return lines + ["vTaskDelay는 정밀 타이머가 아니다. 정밀한 주기는 하드웨어 타이머(GPTimer), 경과 시간은 esp_timer_get_time으로 잰다 (본문 19, 21절)",
                    "Raspberry Pi(Linux)에서는 time.sleep이 비슷한 역할이다. 실제 값은 periodic_loop_probe.py로 잰다"]


def power_report(from_megahertz: float, to_megahertz: float, from_volts: float | None, to_volts: float | None) -> list[str]:
    require_positive(from_megahertz=from_megahertz, to_megahertz=to_megahertz)
    frequency_ratio = to_megahertz / from_megahertz
    lines = [f"전압이 같으면 동적 전력 비율 = f 비율 = {to_megahertz:g} / {from_megahertz:g} = {frequency_ratio:.3g}"]
    if (from_volts is None) != (to_volts is None):
        raise ValueError("--from-volts와 --to-volts는 함께 준다")
    if from_volts is not None and to_volts is not None:
        require_positive(from_volts=from_volts, to_volts=to_volts)
        voltage_ratio = (to_volts / from_volts) ** 2
        lines.append(f"전압도 {from_volts:g} → {to_volts:g} V이면 × (V 비율)² {voltage_ratio:.3g} = {frequency_ratio * voltage_ratio:.3g}")
    return lines + ["P ∝ αCV²f는 대략적 관계다. 누설 전력·무선·주변장치는 빠져 있다. 같은 일을 오래 하면 에너지(전력 × 시간)는 줄지 않을 수도 있다 (본문 16, 24절)"]


# --- 주기 작업 시뮬레이션 ---
@dataclass(frozen=True)
class PeriodicRun:
    event_times: np.ndarray       # 타이머 이벤트 (클록 오차 포함, 실제 시간 기준)
    start_times: np.ndarray       # 작업이 실제로 시작한 시각
    finish_times: np.ndarray
    deadline_times: np.ndarray    # 다음 이벤트 시각

    @property
    def start_intervals(self) -> np.ndarray:
        return np.diff(self.start_times)

    @property
    def overruns(self) -> int:
        return int(np.count_nonzero(self.finish_times > self.deadline_times))

    @property
    def response_times(self) -> np.ndarray:
        return self.finish_times - self.event_times


def simulate_periodic_task(period: float, jitter_sigma: float, processing: float, extra_wait: float, clock_ppm: float,
                           cycles: int = SIMULATION_CYCLES, seed: int = SIMULATION_SEED,
                           extra_wait_every: int = EXTRA_WAIT_EVERY_CYCLES) -> PeriodicRun:
    """이벤트 → (지연) → 시작 → 처리 → 끝. 앞 작업이 안 끝났으면 끝날 때까지 기다렸다 시작한다. 지연 = 기본 20µs + |N(0, σ)|."""
    require_positive(period=period, processing=processing)
    require_non_negative(jitter_sigma=jitter_sigma, extra_wait=extra_wait)
    require_finite(clock_ppm=clock_ppm)
    require_whole(3, cycles=cycles)
    require_whole(1, extra_wait_every=extra_wait_every)
    random = np.random.default_rng(seed)
    actual_period = period * (1 - clock_ppm / PER_MILLION)       # 클록이 빠르면(+ppm) 이벤트 간격이 짧다
    event_times = np.arange(cycles) * actual_period
    latencies = BASE_LATENCY_SECONDS + np.abs(random.normal(0.0, jitter_sigma, cycles)) if jitter_sigma > 0 else \
        np.full(cycles, BASE_LATENCY_SECONDS)
    durations = np.full(cycles, processing)
    durations[extra_wait_every - 1::extra_wait_every] += extra_wait
    start_times = np.empty(cycles)
    finish_times = np.empty(cycles)
    previous_finish = -math.inf
    for index in range(cycles):
        start_times[index] = max(event_times[index] + latencies[index], previous_finish)
        finish_times[index] = start_times[index] + durations[index]
        previous_finish = finish_times[index]
    return PeriodicRun(event_times, start_times, finish_times, event_times + actual_period)


# --- 그림 ---
def draw_jitter_versus_drift(figure: Figure) -> list[str]:
    timeline, accumulated = figure.subplots(2, 1, gridspec_kw={"height_ratios": [1.3, 1]})
    ticks = np.arange(0, 11)
    random = np.random.default_rng(SIMULATION_SEED)
    jitter = random.normal(0, 0.2, len(ticks)) * MILLI
    jitter[0] = 0
    drift_ratio = 0.02                                            # 보이게 키운 설명용 오차 2%
    rows = (("ideal 10 ms", ticks * LECTURE_PERIOD_SECONDS, "black"),
            ("jitter (±0.2 ms, assumed)", ticks * LECTURE_PERIOD_SECONDS + jitter, "tab:blue"),
            ("drift (clock 2 % slow, exaggerated)", ticks * LECTURE_PERIOD_SECONDS * (1 + drift_ratio), "tab:red"))
    for row, (label, times, color) in enumerate(rows):
        timeline.vlines(times / MILLI, 2 - row - 0.3, 2 - row + 0.3, color=color, linewidth=2)
        timeline.text(-2, 2 - row, label, ha="right", va="center", fontsize=9, color=color)
    timeline.set_xlim(-45, 106)
    timeline.set_xticks(np.arange(0, 101, 20))
    timeline.set_yticks([])
    timeline.set_xlabel("Time (ms)")
    timeline.set_title("Jitter wobbles around the grid; drift walks away from it", fontsize=10)
    timeline.grid(alpha=0.3, axis="x")
    accumulated.plot(ticks, jitter / MILLI, "o-", color="tab:blue", label="jitter: error stays small")
    accumulated.plot(ticks, ticks * LECTURE_PERIOD_SECONDS * drift_ratio / MILLI, "o-", color="tab:red", label="drift: error grows")
    accumulated.axhline(0, color="black", linewidth=0.8)
    accumulated.set_xlabel("Event number")
    accumulated.set_ylabel("Error vs ideal (ms)")
    accumulated.legend(fontsize=8)
    accumulated.grid(alpha=0.3)
    intervals = np.diff(rows[1][1]) / MILLI
    return [f"지터 예: 간격이 {intervals.min():.2f} ~ {intervals.max():.2f} ms로 흔들리지만 10번째 이벤트의 오차는 {jitter[-1] / MILLI:+.2f} ms",
            f"드리프트 예(2%, 보이게 키움): 10번째 이벤트에서 {10 * LECTURE_PERIOD_SECONDS * drift_ratio / MILLI:.1f} ms 늦고 계속 커진다",
            "모터 제어는 낮은 지터, 장시간 로거는 작은 드리프트가 중요하다 (본문 14절)"]


def draw_drift_per_day(figure: Figure) -> list[str]:
    axes = figure.subplots()
    hours = np.linspace(0, 24, 200)
    facts = []
    for ppm, color, label in ((LECTURE_DRIFT_PPM, "tab:blue", "20 ppm (lecture)"), (100.0, "tab:orange", "100 ppm (assumed)"),
                              (10_000.0, "tab:red", "1 % = 10000 ppm (assumed RC)")):
        axes.plot(hours, [drift_seconds(ppm, hour * SECONDS_PER_HOUR) for hour in hours], color=color, linewidth=2, label=label)
        facts.append(f"{ppm:g} ppm: 1시간 {drift_seconds(ppm, SECONDS_PER_HOUR):.4g}초, 하루 {drift_seconds(ppm, SECONDS_PER_DAY):.4g}초")
    axes.set_yscale("log")
    axes.set_xlabel("Elapsed time (hours)")
    axes.set_ylabel("Accumulated time error (s, log)")
    axes.set_title("A constant frequency error becomes a growing time error")
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3, which="both")
    return facts + ["86,400 s × 20 / 1,000,000 = 1.728 s (본문 14절). 일정 오차 가정이며 실제 오차는 온도·전원·보정에 따라 바뀐다"]


def draw_deadline_budget(figure: Figure) -> list[str]:
    bars, timeline = figure.subplots(1, 2, gridspec_kw={"width_ratios": [1, 1.6]})
    names = ("read sensor", "filter", "decide", "update output")
    colors = ("tab:blue", "tab:green", "tab:purple", "tab:orange")
    cases = (("normal", LECTURE_STEPS_MILLISECONDS), ("+ 7 ms comm wait", (2.0 + 7.0, 1.0, 1.0, 1.0)))
    for row, (label, steps) in enumerate(cases):
        left = 0.0
        for name, step, color in zip(names, steps, colors):
            bars.barh(row, step, left=left, color=color, edgecolor="black", label=name if row == 0 else None)
            left += step
        bars.text(left + 0.2, row, f"{left:g} ms", va="center", fontsize=9)
    bars.axvline(10, color="tab:red", linestyle="--", label="deadline 10 ms")
    bars.set_yticks([0, 1], [case[0] for case in cases])
    bars.set_xlim(0, 15)
    bars.set_xlabel("Time (ms)")
    bars.set_title("One cycle", fontsize=10)
    bars.legend(fontsize=7, loc="lower right")
    run = simulate_periodic_task(LECTURE_PERIOD_SECONDS, 0.0, 5 * MILLI, 7 * MILLI, 0.0, cycles=12, extra_wait_every=4)
    for index in range(len(run.event_times)):
        late = run.finish_times[index] > run.deadline_times[index]
        timeline.barh(0, (run.finish_times[index] - run.start_times[index]) / MILLI, left=run.start_times[index] / MILLI,
                      color="tab:red" if late else "tab:gray", edgecolor="black", height=0.5)
    timeline.vlines(run.event_times / MILLI, -0.5, 0.5, color="black", linewidth=1)
    timeline.set_yticks([])
    timeline.set_xlabel("Time (ms) — black lines: timer events every 10 ms")
    timeline.set_title("12 cycles of 5 ms work, 7 ms comm wait added to every 4th (assumed): red = overran", fontsize=9)
    timeline.grid(alpha=0.3, axis="x")
    return [*deadline_report(10, LECTURE_STEPS_MILLISECONDS)[:1], *deadline_report(10, (9.0, 1.0, 1.0, 1.0))[:1],
            f"12주기 중 마감 초과 {run.overruns}번, 가장 늦은 끝 {float(np.max(run.response_times)) / MILLI:g} ms (이벤트 기준)",
            "마감을 넘으면 다음 주기의 시작이 밀리고, 그 영향이 다음 작업으로 이어질 수 있다 (본문 15, 23절)"]


def draw_busy_wait_versus_timer(figure: Figure) -> list[str]:
    axes = figure.subplots()
    target = 1 * MILLI
    iterations = round(target * 240e6 / BUSY_WAIT_CYCLES_PER_ITERATION)
    cpu_megahertz = np.array([80.0, 160.0, 240.0])
    loop_delays = iterations * BUSY_WAIT_CYCLES_PER_ITERATION / (cpu_megahertz * 1e6)
    positions = np.arange(len(cpu_megahertz))
    axes.bar(positions - 0.2, loop_delays / MILLI, 0.4, color="tab:red", label=f"busy-wait loop ({iterations} iterations, tuned at 240 MHz)")
    axes.bar(positions + 0.2, np.full(len(cpu_megahertz), target / MILLI), 0.4, color="tab:blue", label="hardware timer (own clock)")
    for position, delay in zip(positions, loop_delays):
        axes.text(position - 0.2, delay / MILLI + 0.05, f"{delay / MILLI:.2f} ms", ha="center", fontsize=9)
    axes.set_xticks(positions, [f"CPU {value:g} MHz" for value in cpu_megahertz])
    axes.set_ylabel("Delay produced (ms)")
    axes.set_title("A delay made by counting loop iterations changes when the CPU clock changes")
    axes.legend(fontsize=8)
    axes.grid(alpha=0.3, axis="y")
    return [f"240MHz에서 1ms가 되도록 맞춘 반복 {iterations}번 (반복당 {BUSY_WAIT_CYCLES_PER_ITERATION}사이클 가정): "
            + ", ".join(f"{value:g}MHz → {delay / MILLI:.2f} ms" for value, delay in zip(cpu_megahertz, loop_delays)),
            "하드웨어 타이머는 자기 입력 클록을 세므로 CPU 클록이 바뀌어도 1ms다 (그 입력 클록이 바뀌지 않는 한)",
            "컴파일러 최적화·인터럽트도 반복문의 시간을 바꾼다. 동적 주파수 조절이 있으면 고정 반복 지연을 믿지 않는다 (본문 10, 16절)"]


def draw_timestamps_matter(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2)
    random = np.random.default_rng(SIMULATION_SEED + 1)
    intervals = 10.4 * MILLI + random.normal(0, 0.6, 100) * MILLI        # 읽기 루프가 조금씩 늦는다 (설명용 가정)
    intervals = np.clip(intervals, 8 * MILLI, None)
    timestamps = np.concatenate(([0.0], np.cumsum(intervals)))
    left.plot(np.arange(1, 101), intervals / MILLI, ".-", color="tab:blue", markersize=4, linewidth=0.8, label="actual interval")
    left.axhline(10, color="black", linestyle="--", label="assumed 10 ms (100 Hz)")
    left.set_xlabel("Sample number")
    left.set_ylabel("Interval (ms)")
    left.set_title("100 samples from a '100 Hz' read loop", fontsize=10)
    left.legend(fontsize=8)
    left.grid(alpha=0.3)
    true_angle = GYRO_RATE_DEGREES_PER_SECOND * timestamps
    assumed_angle = GYRO_RATE_DEGREES_PER_SECOND * np.arange(101) * LECTURE_PERIOD_SECONDS
    right.plot(timestamps, true_angle, color="black", linewidth=2, label="true angle = integrate with timestamps")
    right.plot(timestamps, assumed_angle, color="tab:red", linewidth=1.5, linestyle="--", label="integrate with assumed dt = 10 ms")
    right.set_xlabel("Real time (s)")
    right.set_ylabel("Angle (deg)")
    right.set_title(f"Gyro turning at {GYRO_RATE_DEGREES_PER_SECOND:g} deg/s (assumed)", fontsize=10)
    right.legend(fontsize=8)
    right.grid(alpha=0.3)
    return [f"샘플 100개가 걸린 실제 시간 {timestamps[-1]:.3f} s (가정한 1 s가 아니다)",
            f"각속도 적분: 타임스탬프로 {true_angle[-1]:.1f}°, dt = 10ms로 가정하면 {assumed_angle[-1]:.1f}° → {true_angle[-1] - assumed_angle[-1]:.1f}° 차이",
            "읽기 루프 간격(평균 10.4ms, 흔들림 0.6ms)은 설명용 가정이다. 센서의 데이터 준비 신호·버퍼·타임스탬프 전략을 확인한다 (본문 13절)"]


def draw_tick_delay(figure: Figure) -> list[str]:
    axes = figure.subplots()
    requests = (5.0, 15.0, 100.0)
    facts = []
    for row, tick_hertz in enumerate((100.0, 1000.0)):
        for column, milliseconds in enumerate(requests):
            delay = tick_delay(tick_hertz, milliseconds)
            position = column * 3 + row
            color = "tab:blue" if row == 0 else "tab:green"
            axes.bar(position, (delay.longest_seconds - delay.shortest_seconds) / MILLI, bottom=delay.shortest_seconds / MILLI,
                     color=color, alpha=0.7, label=f"tick {tick_hertz:g} Hz: possible wait" if column == 0 else None)
            axes.hlines(milliseconds, position - 0.4, position + 0.4, color="black", linewidth=2,
                        label="requested ms" if position == 0 else None)
            axes.text(position, max(delay.longest_seconds / MILLI, milliseconds) + 3, f"{delay.ticks} tick", ha="center", fontsize=8)
            facts.append(f"tick {tick_hertz:g} Hz, " + tick_report(tick_hertz, [milliseconds])[1])
    axes.set_xticks([column * 3 + 0.5 for column in range(len(requests))], [f"request {value:g} ms" for value in requests])
    axes.set_ylabel("Wait (ms)")
    axes.set_title("pdMS_TO_TICKS rounds down; a tick delay ends on a tick boundary (scheduling delay not shown)")
    axes.legend(fontsize=8, loc="upper left")
    axes.grid(alpha=0.3, axis="y")
    return facts + ["tick 경계 모델이다. 실제 대기에는 우선순위·다른 작업에 따른 스케줄링 지연이 더해진다 (본문 19, 21절)"]


FIGURES: dict[str, FigureEntry] = {
    "jitter-vs-drift": FigureEntry("14", "지터와 드리프트는 어떻게 다른가?", draw_jitter_versus_drift, (12, 5.5),
                                   "assumed jitter, exaggerated drift"),
    "drift-per-day": FigureEntry("14", "20ppm은 하루에 몇 초인가?", draw_drift_per_day, (10, 4.5), "constant error assumed"),
    "deadline-budget": FigureEntry("15, 23", "처리 시간이 10ms 기한을 넘으면 무슨 일이 생기는가?", draw_deadline_budget, (13, 4),
                                   "lecture example times, assumed 7 ms wait"),
    "busy-wait-vs-timer": FigureEntry("10, 16", "반복문 지연과 타이머는 CPU 클록이 바뀌면 어떻게 되는가?", draw_busy_wait_versus_timer,
                                      (10, 4.5), "assumed 4 cycles per loop iteration"),
    "timestamps-matter": FigureEntry("13", "샘플 수만 보고 시간을 가정하면 무엇이 틀리는가?", draw_timestamps_matter, (12, 4.5),
                                     "synthetic read-loop intervals, assumed gyro rate"),
    "tick-delay": FigureEntry("19, 21", "vTaskDelay(pdMS_TO_TICKS(15))는 15ms를 기다리는가?", draw_tick_delay, (11, 4.5),
                              "FreeRTOS tick-boundary model"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    run = simulate_periodic_task(LECTURE_PERIOD_SECONDS, values["jitter-microseconds"] * MICRO,
                                 values["processing-milliseconds"] * MILLI, values["extra-milliseconds"] * MILLI,
                                 values["clock-ppm"])
    interval_axes, response_axes = plot_axes
    cycles = np.arange(1, len(run.event_times))
    interval_axes.plot(cycles, run.start_intervals / MILLI, ".-", color="tab:blue", markersize=3, linewidth=0.7)
    interval_axes.axhline(10, color="black", linestyle="--", linewidth=1)
    interval_axes.set_ylabel("Start interval (ms)")
    interval_axes.set_ylim(min(5.0, float(np.min(run.start_intervals)) / MILLI - 0.5),
                           max(15.0, float(np.max(run.start_intervals)) / MILLI + 0.5))
    interval_axes.grid(alpha=0.3)
    late = run.finish_times > run.deadline_times
    indexes = np.arange(len(run.event_times))
    response_axes.bar(indexes[~late], run.response_times[~late] / MILLI, color="tab:gray", width=1.0)
    response_axes.bar(indexes[late], run.response_times[late] / MILLI, color="tab:red", width=1.0)
    response_axes.axhline((run.deadline_times[0] - run.event_times[0]) / MILLI, color="tab:red", linestyle="--", linewidth=1)
    response_axes.set_xlabel("Cycle (red: finished after the next timer event)")
    response_axes.set_ylabel("Event→finish (ms)")
    response_axes.grid(alpha=0.3, axis="y")
    intervals = run.start_intervals
    return [f"Cycles     {len(run.event_times)}", f"Timer      {float(run.deadline_times[0] - run.event_times[0]) / MILLI:.5f} ms",
            f"Interval   {float(np.mean(intervals)) / MILLI:.4f} ms",
            f"  std      {float(np.std(intervals)) / MICRO:.0f} µs", f"  p-p      {float(np.ptp(intervals)) / MICRO:.0f} µs", "",
            f"Worst resp {float(np.max(run.response_times)) / MILLI:.2f} ms", f"Overruns   {run.overruns}", "",
            f"Clock      {values['clock-ppm']:+.0f} ppm", f"  per day  {drift_seconds(values['clock-ppm'], SECONDS_PER_DAY):+.3f} s",
            "", "Jitter: std, p-p.", "Drift: ppm x time.", "Deadline: red bars."]


EXPLORE_TITLE = "Periodic 10 ms task: start jitter, processing time, deadline overruns, clock drift (simulation)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="지터·드리프트·마감·tick·전력: 계산, 그림, 슬라이더 창")
    commands = parser.add_subparsers(dest="command_name", required=True)
    drift = commands.add_parser("drift", help="ppm 오차가 쌓인 시간 (본문 14절)")
    drift.add_argument("--ppm", type=float, nargs="+", required=True)
    drift.add_argument("--seconds", type=float, default=float(SECONDS_PER_DAY))
    deadline = commands.add_parser("deadline", help="단계별 처리 시간과 기한 (본문 15절)")
    deadline.add_argument("--budget-ms", type=float, required=True)
    deadline.add_argument("--steps-ms", type=float, nargs="+", required=True)
    sampling = commands.add_parser("sampling", help="수집 속도별 측정 간격 (본문 13절)")
    sampling.add_argument("--hertz", type=float, nargs="+", required=True)
    tick = commands.add_parser("tick", help="FreeRTOS tick 지연 (본문 19, 21절)")
    tick.add_argument("--tick-hertz", type=float, required=True)
    tick.add_argument("--milliseconds", type=float, nargs="+", required=True)
    power = commands.add_parser("power", help="P ∝ αCV²f 비율 (본문 16절)")
    power.add_argument("--from-megahertz", type=float, required=True)
    power.add_argument("--to-megahertz", type=float, required=True)
    power.add_argument("--from-volts", type=float)
    power.add_argument("--to-volts", type=float)
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "drift":
            print("\n".join(drift_report(options.ppm, options.seconds)))
        elif options.command_name == "deadline":
            print("\n".join(deadline_report(options.budget_ms, options.steps_ms)))
        elif options.command_name == "sampling":
            print("\n".join(sampling_report(options.hertz)))
        elif options.command_name == "tick":
            print("\n".join(tick_report(options.tick_hertz, options.milliseconds)))
        elif options.command_name == "power":
            print("\n".join(power_report(options.from_megahertz, options.to_megahertz, options.from_volts, options.to_volts)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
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
