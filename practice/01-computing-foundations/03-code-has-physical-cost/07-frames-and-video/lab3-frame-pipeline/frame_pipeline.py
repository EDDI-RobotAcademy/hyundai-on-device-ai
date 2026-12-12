"""Lab 3: 매 프레임에 이미지 연산을 반복하고, 이웃 프레임을 비교한다 (본문 13, 14, 16, 20절).

명령:
  process [--video 경로] [--resize 320x180] [--output 폴더]
        : 프레임마다 흑백 → 블러 9×9 → Canny 80/160 (본문 13절). 첫 프레임의 원본·흑백·에지 PNG와 에지 영상을 저장하고,
          저장한 영상을 다시 열어 프레임 수가 맞는지 확인한다 (VideoWriter는 실패해도 오류를 내지 않는다, 본문 20절)
  difference [--threshold 25] [--codec mp4v|MJPG] [--output 폴더]
        : Lab 1의 세 영상(pan, object, lighting)에서 이웃 프레임의 차이(absdiff)를 비교한다 (본문 14절)
          '바뀐 픽셀'이 많다고 물체가 움직인 것은 아니다

결과 파일은 outputs/에 저장한다. 영상은 먼저 Lab 1에서 python3 sample_video.py로 만든다.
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

DEFAULT_OUTPUT = HERE / "outputs"
MAX_FRAMES = 10_000
SIDE_RANGE = (16, 3840)
THRESHOLD_RANGE = (1, 254)
BLUR_SIZE = (9, 9)
CANNY_LOW, CANNY_HIGH = 80, 160


def parse_size(text: str) -> tuple[int, int]:
    pieces = text.lower().split("x")
    if len(pieces) != 2 or not all(piece.isdigit() for piece in pieces):
        raise ValueError(f"크기는 '가로x세로' 형식 (받은 값 {text!r})")
    width, height = int(pieces[0]), int(pieces[1])
    if not (SIDE_RANGE[0] <= width <= SIDE_RANGE[1] and SIDE_RANGE[0] <= height <= SIDE_RANGE[1]):
        raise ValueError(f"가로·세로는 {SIDE_RANGE[0]}~{SIDE_RANGE[1]}")
    return width, height


def read_frames(path: Path) -> tuple[float, list[np.ndarray]]:
    """영상의 (파일 FPS, 모든 프레임). 열리지 않거나, 프레임이 없거나, ok인데 프레임이 없으면 ValueError."""
    sample_video.require_video(path)
    capture = cv2.VideoCapture(str(path))
    try:
        if not capture.isOpened():
            raise ValueError(f"영상을 열지 못했다: {path}")
        fps = capture.get(cv2.CAP_PROP_FPS)
        frames = []
        while len(frames) < MAX_FRAMES:
            ok, frame = capture.read()
            if not ok:
                break
            if frame is None:
                raise ValueError(f"{len(frames)}번 프레임: read()가 성공했지만 프레임이 없다")
            frames.append(frame)
    finally:
        capture.release()
    if not frames:
        raise ValueError(f"읽은 프레임이 없다: {path}")
    return fps, frames


def save_png(path: Path, image: np.ndarray) -> None:
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise ValueError(f"PNG로 바꾸지 못했다: {path}")
    encoded.tofile(path)


def count_readable_frames(path: Path) -> int:
    """저장한 영상을 다시 열어 실제로 읽히는 프레임 수 (열리지 않으면 0)."""
    capture = cv2.VideoCapture(str(path))
    count = 0
    try:
        while capture.isOpened() and count < MAX_FRAMES:
            ok, _ = capture.read()
            if not ok:
                break
            count += 1
    finally:
        capture.release()
    return count


# --- 1. 프레임마다 처리 (본문 13, 16절) ---
@dataclass(frozen=True)
class StageTimes:
    gray_ms: list[float]
    blur_ms: list[float]
    canny_ms: list[float]


def edge_frames(frames: Sequence[np.ndarray], size: tuple[int, int] | None) -> tuple[list[np.ndarray], list[np.ndarray], StageTimes]:
    """(흑백 프레임들, 에지 프레임들, 단계별 시간)."""
    grays, edges = [], []
    times = StageTimes([], [], [])
    for frame in frames:
        if size is not None:
            frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
        start = time.perf_counter()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        after_gray = time.perf_counter()
        blurred = cv2.GaussianBlur(gray, BLUR_SIZE, 0)
        after_blur = time.perf_counter()
        edge = cv2.Canny(blurred, CANNY_LOW, CANNY_HIGH)
        after_canny = time.perf_counter()
        times.gray_ms.append((after_gray - start) * 1e3)
        times.blur_ms.append((after_blur - after_gray) * 1e3)
        times.canny_ms.append((after_canny - after_blur) * 1e3)
        grays.append(gray)
        edges.append(edge)
    return grays, edges, times


def write_gray_video(path: Path, frames: Sequence[np.ndarray], fps: float) -> int:
    """흑백 프레임을 isColor=False로 저장하고, 다시 열어 읽힌 프레임 수를 돌려준다."""
    height, width = frames[0].shape
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height), isColor=False)
    if not writer.isOpened():
        writer.release()
        raise ValueError(f"VideoWriter를 열지 못했다: {path}")
    try:
        for frame in frames:
            writer.write(frame)
    finally:
        writer.release()
    return count_readable_frames(path)


def format_process(path: Path, size: tuple[int, int] | None, output: Path) -> str:
    fps, frames = read_frames(path)
    grays, edges, times = edge_frames(frames, size)
    output.mkdir(parents=True, exist_ok=True)
    first = frames[0] if size is None else cv2.resize(frames[0], size, interpolation=cv2.INTER_AREA)
    for name, image in (("frame_original.png", first), ("frame_gray.png", grays[0]), ("frame_edges.png", edges[0])):
        save_png(output / name, image)
    video = output / "edges.mp4"
    readable = write_gray_video(video, edges, fps)
    edge_fractions = [np.count_nonzero(edge) / edge.size for edge in edges]
    total_ms = [g + b + c for g, b, c in zip(times.gray_ms, times.blur_ms, times.canny_ms)]
    lines = [f"영상 {path.name}: {len(frames)}프레임, 파일 FPS {fps:g}, 처리 크기 {edges[0].shape[1]}x{edges[0].shape[0]}",
             "단계별 한 장 시간 (중앙값): "
             f"흑백 {statistics.median(times.gray_ms):.3f} ms, 블러 {statistics.median(times.blur_ms):.3f} ms, "
             f"Canny {statistics.median(times.canny_ms):.3f} ms, 합 {statistics.median(total_ms):.3f} ms (최대 {max(total_ms):.3f} ms)",
             f"에지 픽셀 비율: 처음 {edge_fractions[0]:.2%}, 최소 {min(edge_fractions):.2%}, 최대 {max(edge_fractions):.2%}",
             f"저장: {output} 에 frame_original.png, frame_gray.png, frame_edges.png, edges.mp4",
             f"edges.mp4를 다시 열어 읽은 프레임: {readable} / {len(edges)}"]
    if readable != len(edges):
        lines.append("  → 저장한 영상이 기대와 다르다: 코덱, 크기, isColor를 확인한다 (본문 20절)")
    lines.append("에지는 밝기가 급하게 바뀌는 곳일 뿐, 차·사람을 찾은 결과가 아니다 (본문 13절)")
    return "\n".join(lines)


# --- 2. 프레임 차분 (본문 14절) ---
@dataclass(frozen=True)
class DifferenceSummary:
    kind: str
    mean_differences: list[float]      # 이웃 프레임 쌍마다 |차이|의 평균
    changed_fractions: list[float]     # 이웃 프레임 쌍마다 threshold보다 크게 바뀐 픽셀 비율
    changed_box: tuple[int, int, int, int] | None   # 첫 쌍에서 바뀐 픽셀을 모두 감싸는 (x1, y1, x2, y2), 없으면 None


def frame_differences(frames: Sequence[np.ndarray], threshold: int) -> tuple[list[float], list[float], list[np.ndarray]]:
    if not THRESHOLD_RANGE[0] <= threshold <= THRESHOLD_RANGE[1]:
        raise ValueError(f"threshold는 {THRESHOLD_RANGE[0]}~{THRESHOLD_RANGE[1]}")
    if len(frames) < 2:
        raise ValueError("비교하려면 프레임이 2장 이상 필요하다")
    grays = [cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) for frame in frames]
    means, fractions, masks = [], [], []
    for before, after in zip(grays, grays[1:]):
        difference = cv2.absdiff(before, after)
        _, mask = cv2.threshold(difference, threshold, 255, cv2.THRESH_BINARY)
        means.append(float(difference.mean()))
        fractions.append(float(np.count_nonzero(mask) / mask.size))
        masks.append(mask)
    return means, fractions, masks


def changed_box(mask: np.ndarray) -> tuple[int, int, int, int] | None:
    rows, columns = np.nonzero(mask)
    if rows.size == 0:
        return None
    return int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1


def summarize_differences(kind: str, folder: Path, threshold: int, output: Path | None,
                            codec: str = "mp4v") -> DifferenceSummary:
    _, frames = read_frames(sample_video.video_path(kind, folder, codec))
    means, fractions, masks = frame_differences(frames, threshold)
    if output is not None:
        output.mkdir(parents=True, exist_ok=True)
        save_png(output / f"difference_{kind}_00_01.png", masks[0])
    return DifferenceSummary(kind, means, fractions, changed_box(masks[0]))


def format_difference(folder: Path, threshold: int, output: Path | None, codec: str = "mp4v") -> str:
    lines = [f"이웃 프레임의 흑백 차이 (absdiff), '바뀐 픽셀' = 차이 > {threshold}",
             f"{'영상':<9} {'평균 차이 중앙값':>14} {'바뀐 픽셀 중앙값':>15} {'바뀐 픽셀 최대':>13} {'최대인 쌍':>9}  첫 쌍에서 바뀐 영역"]
    for kind in sample_video.KINDS:
        summary = summarize_differences(kind, folder, threshold, output, codec)
        worst = int(np.argmax(summary.changed_fractions))
        box = "없음" if summary.changed_box is None else f"x {summary.changed_box[0]}~{summary.changed_box[2]}, y {summary.changed_box[1]}~{summary.changed_box[3]}"
        lines.append(f"{kind:<9} {statistics.median(summary.mean_differences):>14.2f} {statistics.median(summary.changed_fractions):>15.2%} "
                     f"{max(summary.changed_fractions):>13.2%} {f'{worst}-{worst + 1}':>9}  {box}")
    lines += ["pan: 물체는 하나도 움직이지 않았다. 카메라가 움직이면 경계마다 차이가 생긴다",
              "object: 바뀐 영역이 상자 근처로 모인다. lighting: 노출이 바뀐 한 쌍에서만 화면 전체가 바뀐다",
              "센서 잡음과 압축 때문에 아무것도 바뀌지 않아도 차이는 0이 아니다. 그래서 threshold가 필요하다"]
    if output is not None:
        lines.append(f"저장: {output} 에 difference_<영상>_00_01.png (첫 두 프레임의 바뀐 픽셀)")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="프레임 처리 파이프라인")
    commands = parser.add_subparsers(dest="command_name", required=True)
    process = commands.add_parser("process")
    process.add_argument("--video", type=Path, default=sample_video.video_path("pan"))
    process.add_argument("--resize")
    process.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    difference = commands.add_parser("difference")
    difference.add_argument("--videos", type=Path, default=sample_video.DEFAULT_OUTPUT, help="sample_*.mp4가 있는 폴더")
    difference.add_argument("--codec", choices=tuple(sample_video.CODEC_EXTENSIONS), default="mp4v",
                            help="sample_video.py에서 고른 코덱 (MJPG면 .avi 파일을 찾는다)")
    difference.add_argument("--threshold", type=int, default=25)
    difference.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "process":
            size = None if options.resize is None else parse_size(options.resize)
            report = format_process(options.video, size, options.output)
        else:
            if not THRESHOLD_RANGE[0] <= options.threshold <= THRESHOLD_RANGE[1]:
                raise ValueError(f"threshold는 {THRESHOLD_RANGE[0]}~{THRESHOLD_RANGE[1]}")
            report = format_difference(options.videos, options.threshold, options.output, options.codec)
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
