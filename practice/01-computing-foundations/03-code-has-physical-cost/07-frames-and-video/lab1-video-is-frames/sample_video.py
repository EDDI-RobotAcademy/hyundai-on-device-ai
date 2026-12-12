"""실습용 합성 영상: 앞 차시의 합성 장면으로 640×360, 12 FPS, 48프레임 영상 세 개를 만든다 (본문 03, 07, 08절과 같은 크기).

  pan      : 카메라가 오른쪽으로 움직인다. 장면 안의 물체는 하나도 움직이지 않는다 (본문 01절의 '교육용 모의 영상'과 같은 방식)
  object   : 카메라는 고정, 검정 상자 하나가 하늘을 가로질러 오른쪽으로 움직인다
  lighting : 카메라와 장면 모두 고정, 24번 프레임부터 노출이 바뀌어 전체가 어두워진다

세 영상 모두 프레임마다 작은 센서 잡음(시드 고정)을 넣는다. 실제 카메라처럼 아무것도 바뀌지 않아도 픽셀 값은 조금씩 다르다.
실제 촬영 영상이 아니다. 움직임의 속도·방향을 측정하는 근거로 쓰지 않는다.

사용: python3 sample_video.py [--output assets] [--codec mp4v|MJPG]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "06-image-is-matrix" / "lab1-pixels-and-arrays"))
import synthetic_scene as scene  # noqa: E402  (모듈 3 · 6차시 Lab 1의 합성 장면)

FRAME_WIDTH, FRAME_HEIGHT = 640, 360
FRAME_COUNT = 48
VIDEO_FPS = 12.0
DEFAULT_OUTPUT = HERE / "assets"
KINDS = ("pan", "object", "lighting")
CODEC_EXTENSIONS = {"mp4v": ".mp4", "MJPG": ".avi"}   # 이 PC의 opencv-python에서 쓰고 읽기를 확인한 두 가지

SCENE_SCALE = 1.5               # 741×500 장면을 1112×750으로 키워 640×360 창을 움직인다
VIEW_TOP = 200                  # 창의 위쪽 y (키운 장면 기준): 차체와 땅이 보인다
PAN_STEP_PIXELS = 10            # pan: 프레임마다 창이 오른쪽으로 움직이는 픽셀
FIXED_VIEW_LEFT = 200           # object, lighting: 고정된 창의 왼쪽 x
OBJECT_SIZE = 40
OBJECT_TOP = 15                 # 프레임 안에서 상자의 위쪽 y (하늘: 다른 물체와 겹치지 않는다)
OBJECT_START_LEFT, OBJECT_STEP_PIXELS = 110, 10
LIGHTING_CHANGE_FRAME = 24
LIGHTING_SCALE_AFTER = 0.75
SENSOR_NOISE_SIGMA = 2.0
SEED = 2026


def _enlarged_scene() -> np.ndarray:
    return cv2.resize(scene.clean_scene(), None, fx=SCENE_SCALE, fy=SCENE_SCALE, interpolation=cv2.INTER_LINEAR)


def _view(enlarged: np.ndarray, left: int) -> np.ndarray:
    return enlarged[VIEW_TOP:VIEW_TOP + FRAME_HEIGHT, left:left + FRAME_WIDTH].copy()


def _with_sensor_noise(frames: list[np.ndarray]) -> list[np.ndarray]:
    generator = np.random.default_rng(SEED)
    noisy = []
    for frame in frames:
        noise = generator.normal(0.0, SENSOR_NOISE_SIGMA, frame.shape)
        noisy.append(np.clip(frame.astype(np.float32) + noise, 0, 255).astype(np.uint8))
    return noisy


def clean_frames(kind: str) -> list[np.ndarray]:
    """잡음 없는 프레임 48장 (BGR uint8, (360, 640, 3))."""
    enlarged = _enlarged_scene()
    if kind == "pan":
        return [_view(enlarged, index * PAN_STEP_PIXELS) for index in range(FRAME_COUNT)]
    fixed = _view(enlarged, FIXED_VIEW_LEFT)
    if kind == "object":
        frames = []
        for index in range(FRAME_COUNT):
            frame = fixed.copy()
            left = OBJECT_START_LEFT + index * OBJECT_STEP_PIXELS
            frame[OBJECT_TOP:OBJECT_TOP + OBJECT_SIZE, left:left + OBJECT_SIZE] = 20
            frames.append(frame)
        return frames
    if kind == "lighting":
        darker = np.clip(np.round(fixed.astype(np.float32) * LIGHTING_SCALE_AFTER), 0, 255).astype(np.uint8)
        return [fixed.copy() if index < LIGHTING_CHANGE_FRAME else darker.copy() for index in range(FRAME_COUNT)]
    raise ValueError(f"kind는 {', '.join(KINDS)} 중 하나")


def sample_frames(kind: str) -> list[np.ndarray]:
    """영상에 기록하는 프레임: 잡음 없는 프레임 + 센서 잡음."""
    return _with_sensor_noise(clean_frames(kind))


def write_video(path: Path, frames: Sequence[np.ndarray], fps: float, codec: str) -> int:
    """프레임을 영상 파일로 쓴다. 쓴 프레임 수를 돌려준다.

    VideoWriter는 크기·채널이 다른 프레임을 오류 없이 건너뛴다(이 PC에서 확인). 그래서 쓰기 전에 직접 확인한다.
    """
    if codec not in CODEC_EXTENSIONS:
        raise ValueError(f"codec은 {', '.join(CODEC_EXTENSIONS)} 중 하나")
    if not frames:
        raise ValueError("쓸 프레임이 없다")
    height, width = frames[0].shape[:2]
    for index, frame in enumerate(frames):
        if frame.shape != (height, width, 3) or frame.dtype != np.uint8:
            raise ValueError(f"{index}번 프레임의 shape {frame.shape} / dtype {frame.dtype}: 모두 ({height}, {width}, 3) uint8이어야 한다")
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec), fps, (width, height))
    if not writer.isOpened():
        writer.release()
        raise ValueError(f"VideoWriter를 열지 못했다 (코덱 {codec}, 경로 {path})")
    try:
        for frame in frames:
            writer.write(frame)
    finally:
        writer.release()
    return len(frames)


def video_path(kind: str, folder: Path = DEFAULT_OUTPUT, codec: str = "mp4v") -> Path:
    return folder / f"sample_{kind}{CODEC_EXTENSIONS[codec]}"


def require_video(path: Path) -> Path:
    """다른 Lab이 쓰는 영상 파일이 있는지 확인한다. 없으면 만드는 방법을 알려 준다."""
    if not path.is_file():
        raise ValueError(f"영상 파일이 없다: {path}\n먼저 lab1-video-is-frames 폴더에서 python3 sample_video.py 를 실행한다")
    return path


def make_videos(folder: Path, codec: str) -> list[tuple[Path, int]]:
    if codec not in CODEC_EXTENSIONS:
        raise ValueError(f"codec은 {', '.join(CODEC_EXTENSIONS)} 중 하나")
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for kind in KINDS:
        path = video_path(kind, folder, codec)
        write_video(path, sample_frames(kind), VIDEO_FPS, codec)
        made.append((path, path.stat().st_size))
    return made


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="실습용 합성 영상 만들기")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--codec", choices=tuple(CODEC_EXTENSIONS), default="mp4v")
    options = parser.parse_args(arguments)
    try:
        made = make_videos(options.output, options.codec)
    except ValueError as error:
        print(f"오류: {error}", file=sys.stderr)
        return 2
    raw_bytes = FRAME_COUNT * FRAME_WIDTH * FRAME_HEIGHT * 3
    print(f"{FRAME_WIDTH}×{FRAME_HEIGHT}, {VIDEO_FPS:g} FPS, {FRAME_COUNT}프레임, 코덱 {options.codec}")
    for path, size in made:
        print(f"  {path}  {size:,} 바이트 (프레임 배열로는 {raw_bytes:,} 바이트)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
