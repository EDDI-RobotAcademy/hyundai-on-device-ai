"""Lab 4: 이미지 한 장의 메모리와 처리 시간 (본문 19절: 가정하지 말고 측정한다).

명령:
  memory                         : 해상도별 원본·흑백 배열 크기(본문 19절 표)와 파이프라인 중간 배열, PNG·JPEG로 저장했을 때의 크기
  timing [--sizes 640x480,1280x720,1920x1080] [--repeats 20] [--threads N]
                                 : 해상도별 단계 시간(ms)과 픽셀당 시간(ns), 크기가 4배가 되면 시간도 4배인가

장면은 Lab 1의 합성 장면을 각 해상도로 만든 것이다. 시간은 이 PC, 이 순간, 이 OpenCV 빌드의 값이다.
Raspberry Pi나 Jetson의 값이 아니다. 그 장비에서는 같은 명령을 그 장비에서 다시 실행해야 한다.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-pixels-and-arrays"))
import synthetic_scene as scene  # noqa: E402  (Lab 1의 합성 장면)

MEBIBYTE = 1024 * 1024
LECTURE_RESOLUTIONS = ((640, 480), (1280, 720), (1920, 1080))   # 본문 19절
MAX_SIDE_PIXELS = 3840
MAX_SIZES = 6
REPEAT_RANGE = (1, 200)
THREAD_RANGE = (1, 64)
JPEG_QUALITY = 90


@dataclass(frozen=True)
class Resolution:
    width: int
    height: int

    @property
    def pixels(self) -> int:
        return self.width * self.height

    def __str__(self) -> str:
        return f"{self.width}x{self.height}"


def parse_sizes(text: str) -> list[Resolution]:
    """'640x480,1280x720' → [Resolution(640, 480), ...]. 형식과 크기를 확인한다."""
    resolutions = []
    for part in text.split(","):
        pieces = part.strip().lower().split("x")
        if len(pieces) != 2 or not all(piece.isdigit() for piece in pieces):
            raise ValueError(f"크기는 '가로x세로' 형식 (받은 값 {part!r})")
        width, height = int(pieces[0]), int(pieces[1])
        if not (16 <= width <= MAX_SIDE_PIXELS and 16 <= height <= MAX_SIDE_PIXELS):
            raise ValueError(f"가로·세로는 16~{MAX_SIDE_PIXELS}픽셀 (받은 값 {part!r})")
        resolutions.append(Resolution(width, height))
    if not 1 <= len(resolutions) <= MAX_SIZES:
        raise ValueError(f"크기는 1~{MAX_SIZES}개")
    return resolutions


def scene_at(resolution: Resolution) -> np.ndarray:
    return scene.noisy_scene() if (resolution.width, resolution.height) == (scene.SCENE_WIDTH, scene.SCENE_HEIGHT) \
        else cv2.resize(scene.noisy_scene(), (resolution.width, resolution.height), interpolation=cv2.INTER_AREA)


# --- 1. 메모리 ---
def encoded_bytes(image: np.ndarray, extension: str, parameters: Sequence[int] = ()) -> int:
    ok, encoded = cv2.imencode(extension, image, list(parameters))
    if not ok:
        raise ValueError(f"{extension}로 바꾸지 못했다")
    return int(encoded.size)


def format_memory() -> str:
    lines = ["본문 19절: 배열 크기 = 가로 × 세로 × 채널 × 1바이트(uint8)",
             f"{'해상도':>10} {'컬러 MiB':>9} {'흑백 MiB':>9} {'컬러 nbytes':>12}"]
    for width, height in LECTURE_RESOLUTIONS:
        color = np.zeros((height, width, 3), dtype=np.uint8)
        lines.append(f"{f'{width}x{height}':>10} {color.nbytes / MEBIBYTE:>9.2f} {color.nbytes / 3 / MEBIBYTE:>9.2f} {color.nbytes:>12,}")

    image = scene_at(Resolution(1280, 720))
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    smoothed = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(smoothed, 85, 170)
    sobel = cv2.Sobel(smoothed, cv2.CV_16S, 1, 0)
    as_float = image.astype(np.float32) / 255
    intermediates = {"원본 BGR uint8": image, "흑백 uint8": gray, "블러 uint8": smoothed, "Canny uint8": edges,
                     "Sobel int16": sobel, "원본 float32 (0~1로 정규화)": as_float}
    lines += ["", "1280x720 한 장을 처리할 때 생기는 배열 (모두 동시에 살아 있으면 합만큼 필요하다)"]
    lines += [f"  {name:<28} {array.nbytes / MEBIBYTE:>6.2f} MiB" for name, array in intermediates.items()]
    lines.append(f"  {'합계':<28} {sum(array.nbytes for array in intermediates.values()) / MEBIBYTE:>6.2f} MiB")

    lines += ["", "파일로 저장하면 (압축은 내용에 따라 달라진다: 합성 장면은 단순해서 잘 줄어든다)"]
    lines.append(f"  배열 {image.nbytes:,} 바이트 → PNG {encoded_bytes(image, '.png'):,} 바이트, "
                 f"JPEG(품질 {JPEG_QUALITY}) {encoded_bytes(image, '.jpg', (cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY)):,} 바이트")
    random_image = np.random.default_rng(scene.SEED).integers(0, 256, image.shape, dtype=np.uint8)
    lines.append(f"  무작위 픽셀: PNG {encoded_bytes(random_image, '.png'):,} 바이트 (압축할 규칙이 없다)")
    lines.append("  파일이 작아도 cv2.imread로 읽으면 다시 가로 × 세로 × 3 바이트가 된다")
    return "\n".join(lines)


# --- 2. 시간 ---
STEPS: dict[str, Callable[[np.ndarray, np.ndarray], np.ndarray]] = {
    "cvtColor gray": lambda image, gray: cv2.cvtColor(image, cv2.COLOR_BGR2GRAY),
    "Gaussian 5x5": lambda image, gray: cv2.GaussianBlur(gray, (5, 5), 0),
    "median 5": lambda image, gray: cv2.medianBlur(gray, 5),
    "bilateral 9": lambda image, gray: cv2.bilateralFilter(gray, 9, 70, 70),
    "Canny 85/170": lambda image, gray: cv2.Canny(gray, 85, 170),
}


@dataclass(frozen=True)
class StepTiming:
    resolution: Resolution
    step: str
    milliseconds: float     # repeats회의 중앙값

    @property
    def nanoseconds_per_pixel(self) -> float:
        return self.milliseconds * 1e6 / self.resolution.pixels


def time_steps(resolutions: Sequence[Resolution], repeats: int) -> list[StepTiming]:
    if not REPEAT_RANGE[0] <= repeats <= REPEAT_RANGE[1]:
        raise ValueError(f"repeats는 {REPEAT_RANGE[0]}~{REPEAT_RANGE[1]}")
    timings = []
    for resolution in resolutions:
        image = scene_at(resolution)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        for name, step in STEPS.items():
            step(image, gray)                     # 첫 호출(준비 비용)은 재지 않는다
            durations = []
            for _ in range(repeats):
                start = time.perf_counter()
                step(image, gray)
                durations.append(time.perf_counter() - start)
            timings.append(StepTiming(resolution, name, statistics.median(durations) * 1e3))
    return timings


def format_timing(resolutions: Sequence[Resolution], repeats: int, threads: int | None) -> str:
    if threads is not None and not THREAD_RANGE[0] <= threads <= THREAD_RANGE[1]:
        raise ValueError(f"threads는 {THREAD_RANGE[0]}~{THREAD_RANGE[1]}")
    previous_threads = cv2.getNumThreads()
    if threads is not None:
        cv2.setNumThreads(threads)
    try:
        timings = time_steps(resolutions, repeats)
        used_threads = cv2.getNumThreads()
    finally:
        cv2.setNumThreads(previous_threads)       # 다른 실험에 영향을 남기지 않는다
    lines = [f"OpenCV {cv2.__version__}, 스레드 {used_threads}, {repeats}회의 중앙값 (첫 호출 제외)",
             f"{'해상도':>10} {'단계':<14} {'ms':>8} {'ns/픽셀':>8}"]
    for timing in timings:
        lines.append(f"{str(timing.resolution):>10} {timing.step:<14} {timing.milliseconds:>8.3f} {timing.nanoseconds_per_pixel:>8.2f}")
    first, last = resolutions[0], resolutions[-1]
    if len(resolutions) > 1:
        by_key = {(timing.resolution, timing.step): timing.milliseconds for timing in timings}
        lines += ["", f"{first} → {last}: 픽셀 {last.pixels / first.pixels:.2f}배일 때 시간은"]
        for name in STEPS:
            lines.append(f"  {name:<14} {by_key[(last, name)] / by_key[(first, name)]:>6.2f}배")
        lines.append("픽셀 배수와 시간 배수가 다르면: 캐시, 스레드 분할, 고정 비용 때문이다. 짐작하지 말고 이렇게 잰다")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="이미지 처리 비용 측정")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("memory")
    timing = commands.add_parser("timing")
    timing.add_argument("--sizes", default="640x480,1280x720,1920x1080")
    timing.add_argument("--repeats", type=int, default=20)
    timing.add_argument("--threads", type=int)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "memory":
            report = format_memory()
        else:
            report = format_timing(parse_sizes(options.sizes), options.repeats, options.threads)
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
