"""Lab 4 (1): 영상의 메모리와 시간 예산 (본문 11, 12, 18, 19절).

명령:
  memory [--fps 30] [--buffer 4]
        : 해상도별 프레임 한 장의 크기, 그대로 보낼 때의 초당 데이터량(본문 11절 표), 대기 버퍼가 차지하는 메모리
  budget [--fps 30] [--sizes 320x180,640x360,1280x720,1920x1080] [--repeats 20] [--threads N]
        : 해상도마다 한 프레임의 흑백 → 블러 → Canny 시간을 재고, 프레임 간격 안에 끝나는지 본다

시간은 이 장비, 이 순간의 값이다. 카메라 읽기·디코딩·화면 출력 시간은 포함하지 않는다 (Lab 2 measure, camera_probe.py).
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-video-is-frames"))
import sample_video  # noqa: E402  (Lab 1의 합성 영상)

MEBIBYTE = 1024 * 1024
LECTURE_RESOLUTIONS = ((640, 480), (1280, 720), (1920, 1080))   # 본문 11절
FPS_RANGE = (1.0, 240.0)
BUFFER_RANGE = (1, 1000)
SIDE_RANGE = (16, 3840)
MAX_SIZES = 6
REPEAT_RANGE = (1, 200)
THREAD_RANGE = (1, 64)


def _require_range(value: float, bounds: tuple[float, float], name: str) -> None:
    if not bounds[0] <= value <= bounds[1]:
        raise ValueError(f"{name}는 {bounds[0]:g}~{bounds[1]:g} (받은 값 {value:g})")


def frame_bytes(width: int, height: int, channels: int = 3) -> int:
    return width * height * channels


def format_memory(fps: float, buffer_frames: int) -> str:
    _require_range(fps, FPS_RANGE, "fps")
    _require_range(buffer_frames, BUFFER_RANGE, "buffer")
    lines = [f"비압축 BGR uint8 (가로 × 세로 × 3 × 1바이트), {fps:g} FPS, 대기 버퍼 {buffer_frames}장",
             f"{'해상도':>10} {'한 장':>10} {'초당':>12} {'버퍼':>10}"]
    for width, height in LECTURE_RESOLUTIONS:
        one = frame_bytes(width, height) / MEBIBYTE
        lines.append(f"{f'{width}x{height}':>10} {one:>6.2f} MiB {one * fps:>7.1f} MiB/s {one * buffer_frames:>6.1f} MiB")
    lines += ["본문 11절의 표와 같은 계산이다. 압축 전의 숫자이며 실제 전송량·카메라 버퍼 크기를 잰 것이 아니다",
              f"참고: Lab 1의 합성 영상 48장은 배열로 {48 * frame_bytes(640, 360):,} 바이트, mp4v 파일로는 수십 KB였다 (sample_video.py 출력)"]
    return "\n".join(lines)


def parse_sizes(text: str) -> list[tuple[int, int]]:
    sizes = []
    for part in text.split(","):
        pieces = part.strip().lower().split("x")
        if len(pieces) != 2 or not all(piece.isdigit() for piece in pieces):
            raise ValueError(f"크기는 '가로x세로' 형식 (받은 값 {part!r})")
        width, height = int(pieces[0]), int(pieces[1])
        _require_range(width, SIDE_RANGE, "가로")
        _require_range(height, SIDE_RANGE, "세로")
        sizes.append((width, height))
    if not 1 <= len(sizes) <= MAX_SIZES:
        raise ValueError(f"크기는 1~{MAX_SIZES}개")
    return sizes


@dataclass(frozen=True)
class FrameBudget:
    width: int
    height: int
    processing_ms: float       # repeats회의 중앙값
    interval_ms: float

    @property
    def share_of_interval(self) -> float:
        return self.processing_ms / self.interval_ms

    @property
    def serial_fps_limit(self) -> float:
        return 1000 / self.processing_ms if self.processing_ms > 0 else float("inf")


def process_frame(frame: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return cv2.Canny(cv2.GaussianBlur(gray, (9, 9), 0), 80, 160)


def measure_budgets(sizes: Sequence[tuple[int, int]], fps: float, repeats: int) -> list[FrameBudget]:
    _require_range(fps, FPS_RANGE, "fps")
    _require_range(repeats, REPEAT_RANGE, "repeats")
    source = sample_video.sample_frames("pan")[0]
    budgets = []
    for width, height in sizes:
        frame = cv2.resize(source, (width, height), interpolation=cv2.INTER_AREA)
        process_frame(frame)                     # 첫 호출은 재지 않는다
        durations = []
        for _ in range(repeats):
            start = time.perf_counter()
            process_frame(frame)
            durations.append(time.perf_counter() - start)
        budgets.append(FrameBudget(width, height, statistics.median(durations) * 1e3, 1000 / fps))
    return budgets


def format_budget(sizes: Sequence[tuple[int, int]], fps: float, repeats: int, threads: int | None) -> str:
    if threads is not None:
        _require_range(threads, THREAD_RANGE, "threads")
    previous_threads = cv2.getNumThreads()
    if threads is not None:
        cv2.setNumThreads(threads)
    try:
        budgets = measure_budgets(sizes, fps, repeats)
        used_threads = cv2.getNumThreads()
    finally:
        cv2.setNumThreads(previous_threads)
    lines = [f"OpenCV {cv2.__version__}, 스레드 {used_threads}, {fps:g} FPS → 프레임 간격 {1000 / fps:.1f} ms, {repeats}회의 중앙값",
             f"{'해상도':>10} {'처리':>9} {'간격 중 사용':>10} {'직렬 상한':>10}"]
    for budget in budgets:
        lines.append(f"{f'{budget.width}x{budget.height}':>10} {budget.processing_ms:>6.3f} ms {budget.share_of_interval:>10.1%} "
                     f"{budget.serial_fps_limit:>7.0f} FPS")
    lines += ["처리만 잰 값이다. 카메라 읽기, 디코딩, 추론, 전송, 화면 출력이 더해지면 남는 시간이 줄어든다 (본문 18, 19절)",
              "Raspberry Pi·Jetson에서는 그 장비에서 같은 명령으로 다시 잰다. 이 PC의 값으로 짐작하지 않는다"]
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="영상의 메모리와 시간 예산")
    commands = parser.add_subparsers(dest="command_name", required=True)
    memory = commands.add_parser("memory")
    memory.add_argument("--fps", type=float, default=30.0)
    memory.add_argument("--buffer", type=int, default=4)
    budget = commands.add_parser("budget")
    budget.add_argument("--fps", type=float, default=30.0)
    budget.add_argument("--sizes", default="320x180,640x360,1280x720,1920x1080")
    budget.add_argument("--repeats", type=int, default=20)
    budget.add_argument("--threads", type=int)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "memory":
            report = format_memory(options.fps, options.buffer)
        else:
            report = format_budget(parse_sizes(options.sizes), options.fps, options.repeats, options.threads)
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
