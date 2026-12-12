"""Lab 3: FPS가 높아도 늦을 수 있다 — Latency와 Throughput, p50·p95, 파이프라인과 버퍼 (본문 15, 16절).

명령:
  lecture
      : 본문 표(16+14+52+8+10 = 100 ms)로 순차 처리와 단계 병렬 처리의 FPS·지연을 계산한다
  simulate [--mode sequential|pipelined] [--camera-fps 30] [--frames 300] [--max-in-flight 4]
           [--spike-every 0 --spike-ms 250] [--inference-ms 52]
      : 계산으로 프레임마다 도착·완료 시각을 구한다 (실제로 기다리지 않는다)
  measure (simulate와 같은 인자, --frames 기본 60)
      : 같은 구성을 스레드와 sleep으로 실제 시간에 실행해 simulate와 비교한다

모형의 가정:
  - 단계마다 담당 자원이 하나씩 있다(카메라, CPU, 가속기, 네트워크). 각 단계는 한 번에 한 프레임만 처리하고 도착 순서를 지킨다.
  - 파이프라인 안에 동시에 있을 수 있는 프레임 수(max-in-flight)를 넘으면 카메라의 새 프레임은 버린다(drop).
  - sequential은 한 루프가 다섯 단계를 차례로 하고, 끝난 뒤에 들어온 프레임부터 받는다(max-in-flight = 1).
  - measure의 각 단계는 time.sleep으로 시간을 흉내 낸다. 계산(CPU) 비용이 아니라 구조(대기와 겹침)를 보는 실험이다.
"""

from __future__ import annotations

import argparse
import math
import queue
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Sequence

LECTURE_STAGES = (("capture", 16.0), ("preprocess", 14.0), ("inference", 52.0), ("postprocess", 8.0), ("send", 10.0))
INFERENCE_STAGE_INDEX = 2
MAX_FRAMES = 5000
MAX_MEASURE_FRAMES = 300
MAX_STAGE_MILLISECONDS = 1000.0


@dataclass(frozen=True)
class FrameRecord:
    arrival_ms: float
    finish_ms: float | None   # None: 버린 프레임

    @property
    def latency_ms(self) -> float | None:
        return None if self.finish_ms is None else self.finish_ms - self.arrival_ms


def build_durations(stage_milliseconds: Sequence[float], frame_count: int, spike_every: int = 0,
                    spike_stage_index: int = INFERENCE_STAGE_INDEX, spike_ms: float = 0.0) -> list[tuple[float, ...]]:
    """프레임별 단계 시간. spike_every > 0이면 그 간격마다 한 단계가 spike_ms 걸린다(가끔 느린 추론)."""
    if frame_count < 1 or any(value < 0 for value in stage_milliseconds):
        raise ValueError("프레임 수는 1 이상, 단계 시간은 0 이상이어야 한다")
    durations = []
    for frame_index in range(frame_count):
        frame = list(stage_milliseconds)
        if spike_every > 0 and (frame_index + 1) % spike_every == 0:
            frame[spike_stage_index] = spike_ms
        durations.append(tuple(frame))
    return durations


def merge_stages(durations: Sequence[Sequence[float]]) -> list[tuple[float, ...]]:
    """순차 처리: 다섯 단계를 한 루프가 차례로 하므로 하나의 단계로 합친다."""
    return [(sum(frame),) for frame in durations]


def simulate_pipeline(arrival_interval_ms: float, durations: Sequence[Sequence[float]],
                      max_in_flight: int) -> list[FrameRecord]:
    """단계 k의 시작 = max(앞 단계에서 이 프레임이 끝난 시각, 이 단계가 앞 프레임을 끝낸 시각)."""
    if arrival_interval_ms <= 0 or max_in_flight < 1:
        raise ValueError("도착 간격은 양수, max_in_flight는 1 이상이어야 한다")
    stage_free_ms = [0.0] * len(durations[0])
    in_flight_finishes: deque[float] = deque()   # 순서를 지키므로 완료 시각도 오름차순
    records = []
    for frame_index, frame in enumerate(durations):
        arrival = frame_index * arrival_interval_ms
        while in_flight_finishes and in_flight_finishes[0] <= arrival:
            in_flight_finishes.popleft()
        if len(in_flight_finishes) >= max_in_flight:
            records.append(FrameRecord(arrival, None))
            continue
        moment = arrival
        for stage_index, stage_ms in enumerate(frame):
            moment = max(moment, stage_free_ms[stage_index]) + stage_ms
            stage_free_ms[stage_index] = moment
        in_flight_finishes.append(moment)
        records.append(FrameRecord(arrival, moment))
    return records


def percentile(values: Sequence[float], percent: float) -> float:
    """nearest-rank: 정렬한 값에서 ceil(p/100 × n)번째. 관측값 중 하나를 돌려준다."""
    if not values or not 0 < percent <= 100:
        raise ValueError("값이 있어야 하고 percent는 (0, 100]이어야 한다")
    ordered = sorted(values)
    return ordered[math.ceil(percent / 100 * len(ordered)) - 1]


@dataclass(frozen=True)
class PipelineSummary:
    offered: int
    completed: int
    dropped: int
    throughput_fps: float
    latency_mean_ms: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_max_ms: float


def summarize(records: Sequence[FrameRecord]) -> PipelineSummary:
    latencies = [record.latency_ms for record in records if record.latency_ms is not None]
    if not latencies:
        raise ValueError("완료된 프레임이 없다")
    finished = [record for record in records if record.finish_ms is not None]
    span_ms = max(record.finish_ms for record in finished) - finished[0].arrival_ms
    throughput = 1000.0 * len(finished) / span_ms if span_ms > 0 else float("inf")
    return PipelineSummary(len(records), len(finished), len(records) - len(finished), throughput,
                           sum(latencies) / len(latencies), percentile(latencies, 50), percentile(latencies, 95),
                           max(latencies))


def format_summary(label: str, summary: PipelineSummary) -> str:
    return (f"{label:<24} 처리 {summary.throughput_fps:6.1f} FPS, 완료 {summary.completed}/{summary.offered} "
            f"(버림 {summary.dropped}) | 지연 평균 {summary.latency_mean_ms:6.1f}, p50 {summary.latency_p50_ms:6.1f}, "
            f"p95 {summary.latency_p95_ms:6.1f}, max {summary.latency_max_ms:6.1f} ms")


# --- measure: 같은 구성을 실제 시간으로 ---
def measure_pipeline(arrival_interval_ms: float, durations: Sequence[Sequence[float]],
                     max_in_flight: int) -> list[FrameRecord]:
    """단계마다 스레드 하나, 단계 사이는 큐. 시간은 measure를 시작한 순간부터 ms."""
    stage_count = len(durations[0])
    queues: list[queue.Queue] = [queue.Queue() for _ in range(stage_count)]
    finishes: dict[int, float] = {}
    in_flight = threading.Semaphore(max_in_flight)
    started = time.perf_counter()

    def elapsed_ms() -> float:
        return (time.perf_counter() - started) * 1000.0

    def run_stage(stage_index: int) -> None:
        while (item := queues[stage_index].get()) is not None:
            time.sleep(durations[item][stage_index] / 1000.0)
            if stage_index + 1 < stage_count:
                queues[stage_index + 1].put(item)
            else:
                finishes[item] = elapsed_ms()
                in_flight.release()
        if stage_index + 1 < stage_count:
            queues[stage_index + 1].put(None)

    workers = [threading.Thread(target=run_stage, args=(index,), daemon=True) for index in range(stage_count)]
    for worker in workers:
        worker.start()
    arrivals: list[float] = []
    for frame_index in range(len(durations)):
        target = frame_index * arrival_interval_ms
        delay = target / 1000.0 - (time.perf_counter() - started)
        if delay > 0:
            time.sleep(delay)
        arrivals.append(elapsed_ms())
        if in_flight.acquire(blocking=False):
            queues[0].put(frame_index)
    queues[0].put(None)
    for worker in workers:
        worker.join()
    return [FrameRecord(arrival, finishes.get(index)) for index, arrival in enumerate(arrivals)]


# --- 명령 ---
def lecture_report() -> str:
    stage_ms = [milliseconds for _, milliseconds in LECTURE_STAGES]
    total = sum(stage_ms)
    faster = list(stage_ms)
    faster[INFERENCE_STAGE_INDEX] /= 2
    lines = ["본문 16절 (가상 수치, 순차 합산 가정):"]
    lines += [f"  {name:<12}{milliseconds:6.0f} ms" for name, milliseconds in LECTURE_STAGES]
    lines.append(f"  {'합계':<12}{total:6.0f} ms")
    lines.append(f"추론만 2배 빨라지면: {total:.0f} → {sum(faster):.0f} ms, 전체 시간 {100 * (1 - sum(faster) / total):.0f}% 감소")
    lines.append("")
    lines.append("같은 단계 시간, 카메라 30 FPS, 200프레임:")
    durations = build_durations(stage_ms, 200)
    interval = 1000.0 / 30
    lines.append(format_summary("순차 (한 루프)", summarize(simulate_pipeline(interval, merge_stages(durations), 1))))
    for limit in (2, 4, 16):
        lines.append(format_summary(f"단계 병렬, 동시 {limit}프레임",
                                    summarize(simulate_pipeline(interval, durations, limit))))
    lines.append(f"→ 단계 병렬의 처리량 한계는 가장 긴 단계 {max(stage_ms):.0f} ms = {1000 / max(stage_ms):.1f} FPS. "
                 "동시에 담을 수 있는 프레임이 많을수록 버림은 줄지만 기다리는 시간이 지연에 더해진다")
    return "\n".join(lines)


def _bounded(kind: type, low: float, high: float):
    def convert(text: str):
        value = kind(text)
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"{low:g}~{high:g}만 허용한다")
        return value
    return convert


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Latency와 Throughput")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("lecture")
    for name, default_frames, frame_limit in (("simulate", 300, MAX_FRAMES), ("measure", 60, MAX_MEASURE_FRAMES)):
        sub_parser = commands.add_parser(name)
        sub_parser.add_argument("--mode", choices=("sequential", "pipelined"), default="pipelined")
        sub_parser.add_argument("--camera-fps", type=_bounded(float, 1, 240), default=30.0)
        sub_parser.add_argument("--frames", type=_bounded(int, 1, frame_limit), default=default_frames)
        sub_parser.add_argument("--max-in-flight", type=_bounded(int, 1, 1000), default=4)
        sub_parser.add_argument("--inference-ms", type=_bounded(float, 0, MAX_STAGE_MILLISECONDS), default=52.0)
        sub_parser.add_argument("--spike-every", type=_bounded(int, 0, MAX_FRAMES), default=0)
        sub_parser.add_argument("--spike-ms", type=_bounded(float, 0, MAX_STAGE_MILLISECONDS), default=250.0)
    options = parser.parse_args(arguments)

    if options.command_name == "lecture":
        print(lecture_report())
        return 0
    stage_ms = [milliseconds for _, milliseconds in LECTURE_STAGES]
    stage_ms[INFERENCE_STAGE_INDEX] = options.inference_ms
    durations = build_durations(stage_ms, options.frames, options.spike_every, INFERENCE_STAGE_INDEX, options.spike_ms)
    limit = options.max_in_flight
    if options.mode == "sequential":
        durations, limit = merge_stages(durations), 1
    interval = 1000.0 / options.camera_fps
    label = f"{options.mode}, 동시 {limit}"
    print(format_summary(f"simulate {label}", summarize(simulate_pipeline(interval, durations, limit))))
    if options.command_name == "measure":
        print(format_summary(f"measure  {label}", summarize(measure_pipeline(interval, durations, limit))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
