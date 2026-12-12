"""Lab 4 (2): 실제 카메라가 무엇을, 얼마나 자주 주는지 잰다 (본문 04, 05, 08, 17, 20절).

사용 (카메라가 연결된 장비에서, 강사의 안내에 따라):
  python3 camera_probe.py --source usb --index 0 [--width 640 --height 480] [--frames 60]
  python3 camera_probe.py --source picamera2 [--width 640 --height 480] [--frames 60]    # Raspberry Pi CSI 카메라

하는 일: 열기 → 요청한 크기와 실제 크기 → 장치가 보고한 FPS → frames장을 읽으며 간격을 잰다 → 해제.
하지 않는 일: 프레임을 파일로 저장하거나 네트워크로 보내지 않는다. 숫자만 출력한다.
주의: 카메라는 주변을 촬영한다. 다른 사람이 화면에 들어오지 않게 하고, 이 도구를 공용 장소에서 켜 두지 않는다.
드라이버에 따라 read()가 오래 멈출 수 있다 (이 도구는 시간 제한을 걸지 않는다). 멈추면 Ctrl+C로 끝낸다.

picamera2 입력은 Raspberry Pi OS의 Picamera2 문서에 따라 작성했다 (format "RGB888": 배열의 채널 순서는 B, G, R).
이 실습 저장소를 만든 PC에서는 USB·CSI 카메라 모두 실행하지 않았다.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from dataclasses import dataclass, field
from typing import Callable, Protocol, Sequence

import cv2
import numpy as np

FRAME_RANGE = (2, 600)
INDEX_RANGE = (0, 9)
SIDE_RANGE = (16, 3840)


class FrameSource(Protocol):
    """cv2.VideoCapture와 같은 세 메서드 (Lab 1의 FakeCapture도 같다)."""
    def isOpened(self) -> bool: ...  # noqa: N802
    def read(self) -> tuple[bool, np.ndarray | None]: ...
    def release(self) -> None: ...


class CameraUnavailable(Exception):
    """카메라를 열지 못했다 (장치 없음, 권한, 드라이버, 라이브러리 없음)."""


class UsbCamera:
    """cv2.VideoCapture(index)로 여는 USB 웹캠. 요청한 크기는 장치가 받아들이지 않을 수 있다."""

    def __init__(self, index: int, width: int, height: int) -> None:
        self._capture = cv2.VideoCapture(index)
        if self._capture.isOpened():
            self._capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self._capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

    def isOpened(self) -> bool:  # noqa: N802
        return self._capture.isOpened()

    def read(self) -> tuple[bool, np.ndarray | None]:
        return self._capture.read()

    def release(self) -> None:
        self._capture.release()

    def reported_fps(self) -> float:
        return self._capture.get(cv2.CAP_PROP_FPS)


class Picamera2Camera:
    """Raspberry Pi의 CSI 카메라 (Picamera2). capture_array()를 read() 모양으로 감싼다."""

    def __init__(self, width: int, height: int) -> None:
        try:
            from picamera2 import Picamera2   # Raspberry Pi OS에서만 설치되어 있다
        except ImportError as error:
            raise CameraUnavailable("picamera2를 불러오지 못했다 (Raspberry Pi OS의 python3-picamera2 필요)") from error
        self._camera = None
        try:
            self._camera = Picamera2()
            configuration = self._camera.create_video_configuration(main={"size": (width, height), "format": "RGB888"})
            self._camera.configure(configuration)
            self._camera.start()
        except Exception as error:   # 장치·드라이버마다 예외 종류가 다르다: 원인을 이어 붙여 하나로 알린다
            self.release()
            raise CameraUnavailable(f"CSI 카메라를 시작하지 못했다: {type(error).__name__}: {error}") from error

    def isOpened(self) -> bool:  # noqa: N802
        return self._camera is not None

    def read(self) -> tuple[bool, np.ndarray | None]:
        if self._camera is None:
            return False, None
        return True, self._camera.capture_array()

    def release(self) -> None:
        if self._camera is not None:
            camera, self._camera = self._camera, None
            try:
                camera.stop()
            finally:
                camera.close()

    def reported_fps(self) -> float:
        return 0.0   # 이 도구에서는 설정을 읽지 않는다: 측정값으로만 본다


@dataclass
class ProbeResult:
    opened: bool
    reported_fps: float = 0.0
    shape: tuple[int, ...] | None = None
    dtype: str = ""
    read_times_s: list[float] = field(default_factory=list)   # 성공한 read()가 끝난 시각
    failed_reads: int = 0
    empty_frames: int = 0
    changing_shape: bool = False

    @property
    def successful_reads(self) -> int:
        return len(self.read_times_s)

    @property
    def intervals_ms(self) -> list[float]:
        return [(after - before) * 1e3 for before, after in zip(self.read_times_s, self.read_times_s[1:])]

    @property
    def measured_fps(self) -> float | None:
        if self.successful_reads < 2:
            return None
        return (self.successful_reads - 1) / (self.read_times_s[-1] - self.read_times_s[0])


def probe(source: FrameSource, frames: int, clock: Callable[[], float] = time.perf_counter,
          reported_fps: float = 0.0) -> ProbeResult:
    """source에서 frames번 read()한다. 끝나면 항상 release한다."""
    if not FRAME_RANGE[0] <= frames <= FRAME_RANGE[1]:
        source.release()
        raise ValueError(f"frames는 {FRAME_RANGE[0]}~{FRAME_RANGE[1]}")
    try:
        if not source.isOpened():
            return ProbeResult(opened=False)
        result = ProbeResult(opened=True, reported_fps=reported_fps)
        for _ in range(frames):
            ok, frame = source.read()
            finished = clock()
            if not ok:
                result.failed_reads += 1
                continue
            if frame is None or frame.size == 0:
                result.empty_frames += 1
                continue
            if result.shape is None:
                result.shape, result.dtype = frame.shape, str(frame.dtype)
            elif frame.shape != result.shape:
                result.changing_shape = True
            result.read_times_s.append(finished)
        return result
    finally:
        source.release()


def diagnosis(result: ProbeResult) -> list[str]:
    """본문 20절의 표: 어느 단계에서 실패했는가."""
    if not result.opened:
        return ["isOpened() == False: 장치 번호, 연결, 접근 권한, 다른 프로그램이 쓰고 있는지, OpenCV 백엔드를 확인한다",
                "Raspberry Pi CSI 카메라는 --source picamera2로 연다 (VideoCapture(0)이 잡는다고 가정하지 않는다, 본문 17절)"]
    notes = []
    if result.failed_reads:
        notes.append(f"read() 실패 {result.failed_reads}번: 연결, 전원, 드라이버, 대역폭(해상도를 낮춰 본다)을 확인한다")
    if result.empty_frames:
        notes.append(f"ok인데 빈 프레임 {result.empty_frames}번: 프레임을 쓰기 전에 항상 확인한다")
    if result.changing_shape:
        notes.append("프레임 크기가 중간에 바뀌었다: 다음 단계(리사이즈, VideoWriter)가 깨질 수 있다")
    if result.shape is not None and (len(result.shape) != 3 or result.shape[2] != 3):
        notes.append(f"채널이 3개가 아니다 {result.shape}: 픽셀 포맷을 확인하고 색 변환을 맞춘다 (본문 17절)")
    return notes or ["문제 없음 (이번 측정에서)"]


def format_probe(result: ProbeResult, requested: tuple[int, int], frames: int) -> str:
    lines = [f"요청: {requested[0]}x{requested[1]}, {frames}번 read()", f"열림: {result.opened}"]
    if result.opened:
        lines.append(f"장치가 보고한 FPS: {result.reported_fps:g}" if result.reported_fps > 0 else "장치가 보고한 FPS: 없음 (0)")
        lines.append(f"성공 {result.successful_reads}, 실패 {result.failed_reads}, 빈 프레임 {result.empty_frames}")
        if result.shape is not None:
            lines.append(f"프레임: shape {result.shape}, dtype {result.dtype}  (요청한 크기와 다를 수 있다)")
        intervals = result.intervals_ms
        if intervals:
            lines.append(f"read() 간격: 중앙값 {statistics.median(intervals):.1f} ms, 최소 {min(intervals):.1f} ms, "
                         f"최대 {max(intervals):.1f} ms → 측정 FPS {result.measured_fps:.1f}")
            lines.append("첫 몇 장은 간격이 짧을 수 있다: 드라이버 버퍼에 쌓여 있던 오래된 프레임일 수 있다 (본문 10절)")
    lines += ["진단:", *[f"  {note}" for note in diagnosis(result)]]
    return "\n".join(lines)


def open_camera(source: str, index: int, width: int, height: int) -> tuple[FrameSource, float]:
    if source == "usb":
        camera = UsbCamera(index, width, height)
        return camera, camera.reported_fps() if camera.isOpened() else 0.0
    if source == "picamera2":
        camera = Picamera2Camera(width, height)
        return camera, camera.reported_fps()
    raise ValueError("source는 usb 또는 picamera2")


def main(arguments: Sequence[str] | None = None,
         opener: Callable[[str, int, int, int], tuple[FrameSource, float]] = open_camera) -> int:
    parser = argparse.ArgumentParser(description="카메라 입력 점검 (프레임을 저장하지 않는다)")
    parser.add_argument("--source", choices=("usb", "picamera2"), required=True)
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--frames", type=int, default=60)
    options = parser.parse_args(arguments)
    try:
        if not INDEX_RANGE[0] <= options.index <= INDEX_RANGE[1]:
            raise ValueError(f"index는 {INDEX_RANGE[0]}~{INDEX_RANGE[1]}")
        if not (SIDE_RANGE[0] <= options.width <= SIDE_RANGE[1] and SIDE_RANGE[0] <= options.height <= SIDE_RANGE[1]):
            raise ValueError(f"가로·세로는 {SIDE_RANGE[0]}~{SIDE_RANGE[1]}")
        if not FRAME_RANGE[0] <= options.frames <= FRAME_RANGE[1]:
            raise ValueError(f"frames는 {FRAME_RANGE[0]}~{FRAME_RANGE[1]}")
        source, reported_fps = opener(options.source, options.index, options.width, options.height)
        result = probe(source, options.frames, reported_fps=reported_fps)
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    except CameraUnavailable as error:
        print(f"카메라 오류: {error}", file=sys.stderr)
        return 3
    print(format_probe(result, (options.width, options.height), options.frames))
    return 0 if result.opened and result.successful_reads > 0 else 3


if __name__ == "__main__":
    sys.exit(main())
