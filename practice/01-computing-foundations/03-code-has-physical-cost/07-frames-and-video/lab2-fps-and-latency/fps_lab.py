"""Lab 2: 입력 FPS, 처리 FPS, 지연은 서로 다른 숫자다 (본문 08~10, 19, 21, 22절).

명령:
  budget [--camera-fps 30] [--processing-ms 50]
        : 프레임 간격, 직렬 처리의 상한, 1초마다 쌓이는 프레임 수 (본문 09, 22절)
  simulate [--camera-fps 30] [--processing-ms 50] [--seconds 3] [--queue-size 4] [--width 640 --height 480]
        : 카메라와 처리기를 시간 순서대로 계산한다 (실제로 기다리지 않는다). 버퍼 정책 세 가지를 비교한다
          queue        모든 프레임을 줄 세워 차례로 처리 (버리지 않는다)
          drop-new     대기 줄이 queue-size장이면 새 프레임을 버린다
          drop-oldest  대기 줄이 queue-size장이면 가장 오래된 프레임을 버린다 (queue-size 1이면 '항상 최신')
  measure [--video 경로] [--resize 320x180] [--pace]
        : Lab 1의 영상을 실제로 읽고 흑백 → 블러 → Canny를 프레임마다 적용해 시간을 잰다
          --pace를 주면 파일의 FPS(12)에 맞춰 기다린다: 처리할 수 있는 속도와 실제로 처리한 속도가 달라진다

simulate의 숫자는 가정(고정 처리 시간, 처리기 하나)에서 계산한 것이다. 실제 카메라·드라이버의 버퍼 동작은 장치마다 다르다 (본문 10절).
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import cv2

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-video-is-frames"))
import sample_video  # noqa: E402  (Lab 1의 합성 영상)

MEBIBYTE = 1024 * 1024
POLICIES = ("queue", "drop-new", "drop-oldest")
CAMERA_FPS_RANGE = (1.0, 240.0)
PROCESSING_MS_RANGE = (0.1, 10_000.0)
SECONDS_RANGE = (0.1, 60.0)
QUEUE_SIZE_RANGE = (1, 1000)
SIDE_RANGE = (16, 3840)
MAX_VIDEO_FRAMES = 10_000


def _require_range(value: float, bounds: tuple[float, float], name: str) -> None:
    if not bounds[0] <= value <= bounds[1]:
        raise ValueError(f"{name}는 {bounds[0]:g}~{bounds[1]:g} (받은 값 {value:g})")


# --- 1. 예산 (본문 09, 22절) ---
def format_budget(camera_fps: float, processing_ms: float) -> str:
    _require_range(camera_fps, CAMERA_FPS_RANGE, "camera-fps")
    _require_range(processing_ms, PROCESSING_MS_RANGE, "processing-ms")
    interval_ms = 1000 / camera_fps
    serial_limit = 1000 / processing_ms
    lines = [f"카메라 {camera_fps:g} FPS: 새 프레임이 {interval_ms:.1f} ms마다 도착한다",
             f"한 장 처리 {processing_ms:g} ms: 하나씩 차례로 처리하면 1초에 최대 {serial_limit:.1f}장",
             f"프레임 간격 중 처리에 쓰는 비율: {processing_ms / interval_ms:.0%}"]
    if serial_limit < camera_fps:
        surplus = camera_fps - serial_limit
        lines.append(f"→ 1초마다 {surplus:.1f}장이 남는다. 쌓아 두면 줄이 길어지고(지연 증가), 버리면 프레임이 빠진다")
    else:
        lines.append("→ 처리가 입력보다 빠르다. 처리기는 프레임 사이에 쉬는 시간이 있다 (그래도 지연은 0이 아니다)")
    return "\n".join(lines)


# --- 2. 시뮬레이션 (본문 09, 10, 19절) ---
@dataclass(frozen=True)
class ProcessedFrame:
    index: int
    captured_ms: float
    started_ms: float
    finished_ms: float

    @property
    def latency_ms(self) -> float:
        """촬영된 순간부터 처리가 끝날 때까지 (기다린 시간 + 처리 시간)."""
        return self.finished_ms - self.captured_ms


@dataclass(frozen=True)
class SimulationResult:
    policy: str
    seconds: float
    captured: int
    processed: tuple[ProcessedFrame, ...]
    dropped: tuple[int, ...]
    max_waiting: int

    @property
    def processed_in_window(self) -> int:
        """촬영하는 동안(0 ~ seconds) 처리가 끝난 프레임 수."""
        return sum(frame.finished_ms <= self.seconds * 1000 for frame in self.processed)

    @property
    def throughput_fps(self) -> float:
        return self.processed_in_window / self.seconds

    def latency_percentile_ms(self, fraction: float) -> float:
        latencies = sorted(frame.latency_ms for frame in self.processed)
        return latencies[min(len(latencies) - 1, int(fraction * len(latencies)))]

    @property
    def last_latency_ms(self) -> float:
        return self.processed[-1].latency_ms

    @property
    def drained_at_ms(self) -> float:
        """마지막 프레임의 처리가 끝난 시각. 촬영이 끝난 뒤에도 줄에 남은 프레임을 처리하느라 늦어진다."""
        return self.processed[-1].finished_ms


def simulate(camera_fps: float, processing_ms: float, seconds: float, policy: str, queue_size: int) -> SimulationResult:
    """카메라는 1000/camera_fps ms마다 프레임을 만들고, 처리기 하나가 processing_ms씩 걸려 처리한다."""
    _require_range(camera_fps, CAMERA_FPS_RANGE, "camera-fps")
    _require_range(processing_ms, PROCESSING_MS_RANGE, "processing-ms")
    _require_range(seconds, SECONDS_RANGE, "seconds")
    _require_range(queue_size, QUEUE_SIZE_RANGE, "queue-size")
    if policy not in POLICIES:
        raise ValueError(f"policy는 {', '.join(POLICIES)} 중 하나")
    interval_ms = 1000 / camera_fps
    arrivals = [index * interval_ms for index in range(int(seconds * camera_fps))]
    waiting: deque[int] = deque()
    processed: list[ProcessedFrame] = []
    dropped: list[int] = []
    worker_free_ms = 0.0
    max_waiting = 0

    def start_waiting_frames(until_ms: float) -> None:
        nonlocal worker_free_ms
        while waiting and worker_free_ms <= until_ms:
            index = waiting.popleft()
            started = max(worker_free_ms, arrivals[index])
            worker_free_ms = started + processing_ms
            processed.append(ProcessedFrame(index, arrivals[index], started, worker_free_ms))

    for index, arrival_ms in enumerate(arrivals):
        start_waiting_frames(arrival_ms)
        if policy != "queue" and len(waiting) >= queue_size:
            if policy == "drop-new":
                dropped.append(index)
                continue
            dropped.append(waiting.popleft())
        waiting.append(index)
        max_waiting = max(max_waiting, len(waiting))
        start_waiting_frames(arrival_ms)
    start_waiting_frames(float("inf"))
    return SimulationResult(policy, seconds, len(arrivals), tuple(processed), tuple(sorted(dropped)), max_waiting)


def format_simulation(camera_fps: float, processing_ms: float, seconds: float, queue_size: int,
                      width: int, height: int) -> str:
    _require_range(width, SIDE_RANGE, "width")
    _require_range(height, SIDE_RANGE, "height")
    frame_mib = width * height * 3 / MEBIBYTE
    results = [simulate(camera_fps, processing_ms, seconds, policy, queue_size) for policy in POLICIES]
    lines = [f"카메라 {camera_fps:g} FPS × {seconds:g}초 = {results[0].captured}장, 한 장 처리 {processing_ms:g} ms, "
             f"queue-size {queue_size} (drop 정책), 프레임 {width}×{height} = {frame_mib:.2f} MiB",
             f"{'정책':<12} {'처리 FPS':>8} {'처리':>5} {'버림':>5} {'지연 중앙':>9} {'지연 마지막':>10} {'최대 대기':>8} "
             f"{'대기 메모리':>10} {'모두 끝난 시각':>12}"]
    for result in results:
        lines.append(f"{result.policy:<12} {result.throughput_fps:>8.1f} {len(result.processed):>5} {len(result.dropped):>5} "
                     f"{result.latency_percentile_ms(0.5):>7.0f}ms {result.last_latency_ms:>8.0f}ms {result.max_waiting:>8} "
                     f"{result.max_waiting * frame_mib:>7.1f}MiB {result.drained_at_ms / 1000:>10.2f}s")
    lines += ["처리 FPS: 촬영하는 동안 처리를 끝낸 프레임 수 ÷ 촬영 시간. 지연: 촬영된 순간부터 처리가 끝날 때까지",
              "세 정책의 처리 FPS는 거의 같다. 다른 것은 지연(결과가 얼마나 과거인가)과 버린 프레임이다 (본문 19절)"]
    return "\n".join(lines)


# --- 3. 실제 측정 (본문 07, 08, 12, 13절) ---
@dataclass(frozen=True)
class FrameTiming:
    read_ms: float
    process_ms: float


def parse_size(text: str) -> tuple[int, int]:
    pieces = text.lower().split("x")
    if len(pieces) != 2 or not all(piece.isdigit() for piece in pieces):
        raise ValueError(f"크기는 '가로x세로' 형식 (받은 값 {text!r})")
    width, height = int(pieces[0]), int(pieces[1])
    _require_range(width, SIDE_RANGE, "가로")
    _require_range(height, SIDE_RANGE, "세로")
    return width, height


def process_frame(frame, size: tuple[int, int] | None):
    """본문 13절의 처리: (크기 줄이기) → 흑백 → 블러 9×9 → Canny 80/160."""
    if size is not None:
        frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.Canny(cv2.GaussianBlur(gray, (9, 9), 0), 80, 160)


def measure_video(path: Path, size: tuple[int, int] | None, pace: bool) -> tuple[float, list[FrameTiming], float]:
    """(파일 FPS, 프레임별 시간, 전체 걸린 시간 s). pace면 파일 FPS의 간격에 맞춰 다음 프레임을 읽는다."""
    sample_video.require_video(path)
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        capture.release()
        raise ValueError(f"영상을 열지 못했다: {path}")
    timings: list[FrameTiming] = []
    try:
        file_fps = capture.get(cv2.CAP_PROP_FPS)
        if pace and not file_fps > 0:
            raise ValueError("파일에 FPS 정보가 없어 --pace를 쓸 수 없다")
        start = time.perf_counter()
        while len(timings) < MAX_VIDEO_FRAMES:
            if pace:
                delay = start + len(timings) / file_fps - time.perf_counter()
                if delay > 0:
                    time.sleep(delay)
            read_start = time.perf_counter()
            ok, frame = capture.read()
            read_end = time.perf_counter()
            if not ok:
                break
            if frame is None:
                raise ValueError(f"{len(timings)}번 프레임: read()가 성공했지만 프레임이 없다")
            process_frame(frame, size)
            timings.append(FrameTiming((read_end - read_start) * 1e3, (time.perf_counter() - read_end) * 1e3))
        elapsed = time.perf_counter() - start
    finally:
        capture.release()
    if not timings:
        raise ValueError(f"읽은 프레임이 없다: {path}")
    return file_fps, timings, elapsed


def format_measure(path: Path, size: tuple[int, int] | None, pace: bool) -> str:
    file_fps, timings, elapsed = measure_video(path, size, pace)
    read_times = [timing.read_ms for timing in timings]
    process_times = [timing.process_ms for timing in timings]
    busy_ms = sum(read_times) + sum(process_times)
    return "\n".join([
        f"영상 {path.name}: 파일 FPS {file_fps:g}, 읽은 프레임 {len(timings)}장, 처리 크기 {'원본' if size is None else f'{size[0]}x{size[1]}'}",
        f"한 장 읽기(디코딩)  중앙값 {statistics.median(read_times):.3f} ms, 최대 {max(read_times):.3f} ms",
        f"한 장 처리          중앙값 {statistics.median(process_times):.3f} ms, 최대 {max(process_times):.3f} ms",
        f"읽기+처리만 했다면 가능한 속도: {len(timings) / (busy_ms / 1000):.0f} FPS",
        f"실제로 걸린 시간 {elapsed:.3f} s → 처리 FPS {len(timings) / elapsed:.1f}" + (" (--pace: 파일 FPS에 맞춰 기다렸다)" if pace else ""),
        "파일 FPS는 파일에 적힌 재생 속도다. 처리 FPS는 이 프로그램이 이 PC에서 실제로 끝낸 속도다 (본문 08절)",
    ])


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FPS와 지연")
    commands = parser.add_subparsers(dest="command_name", required=True)
    budget = commands.add_parser("budget")
    budget.add_argument("--camera-fps", type=float, default=30.0)
    budget.add_argument("--processing-ms", type=float, default=50.0)
    simulation = commands.add_parser("simulate")
    simulation.add_argument("--camera-fps", type=float, default=30.0)
    simulation.add_argument("--processing-ms", type=float, default=50.0)
    simulation.add_argument("--seconds", type=float, default=3.0)
    simulation.add_argument("--queue-size", type=int, default=4)
    simulation.add_argument("--width", type=int, default=640)
    simulation.add_argument("--height", type=int, default=480)
    measure = commands.add_parser("measure")
    measure.add_argument("--video", type=Path, default=sample_video.video_path("pan"))
    measure.add_argument("--resize")
    measure.add_argument("--pace", action="store_true")
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "budget":
            report = format_budget(options.camera_fps, options.processing_ms)
        elif options.command_name == "simulate":
            report = format_simulation(options.camera_fps, options.processing_ms, options.seconds, options.queue_size,
                                       options.width, options.height)
        else:
            size = None if options.resize is None else parse_size(options.resize)
            report = format_measure(options.video, size, options.pace)
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
