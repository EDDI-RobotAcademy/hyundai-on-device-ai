"""Lab 1: 영상을 읽으며 예측하고 확인한다 — 프레임 배열, isOpened/read/release, FPS 정보, 코덱, VideoWriter (본문 03, 05~08, 16, 20절).

명령:
  predict [--section N]   : 짧은 코드만 보여 준다. 마지막 줄(?)의 값이나 오류 이름을 worksheet에 먼저 적는다
  reveal [--section N]    : 같은 코드의 실제 값, 자료형, 오류를 보여 준다 (먼저 python3 sample_video.py로 영상을 만든다)

코드는 이 파일의 함수에 미리 적어 둔 것만 실행한다. 화면에 보이는 코드는 그 함수의 본문을 그대로 읽은 것이다.
PAN_VIDEO는 sample_video.py가 만든 assets/sample_pan.mp4 (640×360, 12 FPS, 48프레임)다.
6구역은 OUTPUT 폴더(outputs/)에 작은 영상 파일을 쓴다. OpenCV(FFmpeg)가 경고를 터미널에 출력할 수 있다: 그 경고도 관찰 대상이다.
"""

from __future__ import annotations

import argparse
import inspect
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import cv2
import numpy as np

import sample_video
from sample_video import sample_frames

HERE = Path(__file__).resolve().parent
PAN_VIDEO = sample_video.video_path("pan")
OUTPUT = HERE / "outputs"
EXPECTED_ERRORS = (KeyError, IndexError, TypeError, ValueError, cv2.error)


# --- 1. 영상 프레임도 NumPy 배열이다 (본문 03절) ---
def first_frame_type():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    ok, frame = cap.read()
    cap.release()
    return type(frame).__name__


def first_frame_shape():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    ok, frame = cap.read()
    cap.release()
    return frame.shape


def first_frame_dtype():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    ok, frame = cap.read()
    cap.release()
    return str(frame.dtype)


def no_time_axis():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    ok, frame = cap.read()
    cap.release()
    return frame.ndim


def stacked_frames_shape():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    return np.stack(frames).shape


def stacked_frames_bytes():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    return np.stack(frames).nbytes


# --- 2. isOpened, read, release (본문 05~07절) ---
def missing_file_is_not_opened():
    cap = cv2.VideoCapture(str(HERE / "assets" / "no_such_video.mp4"))
    return cap.isOpened()


def missing_file_read():
    cap = cv2.VideoCapture(str(HERE / "assets" / "no_such_video.mp4"))
    return cap.read()


def count_until_end():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    count = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        count += 1
    cap.release()
    return count


def read_after_end():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    while cap.read()[0]:
        pass
    ok, frame = cap.read()
    cap.release()
    return ok, frame


def read_after_release():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    cap.release()
    ok, frame = cap.read()
    return ok, frame, cap.isOpened()


def position_after_first_read():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    cap.read()
    position = cap.get(cv2.CAP_PROP_POS_FRAMES)
    cap.release()
    return position


# --- 3. FPS는 파일이 알려 주는 정보다 (본문 02, 08절) ---
def file_fps():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    return fps


def frame_count_property():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    cap.release()
    return count


def theoretical_duration_seconds():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    return count / fps


def ideal_interval_ms():
    fps = 12.0
    return round(1000 / fps, 1)


def timestamp_of_frame_11():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    for _ in range(12):          # 0번부터 11번까지 읽는다
        cap.read()
    timestamp_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
    cap.release()
    return round(timestamp_ms, 1)


def thirty_fps_interval_ms():
    fps = 30.0
    return round(1000 / fps, 1)


# --- 4. 읽을 때마다 새 배열이다 (본문 07, 13절) ---
def frames_are_separate_arrays():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    ok, first = cap.read()
    ok, second = cap.read()
    cap.release()
    return np.shares_memory(first, second)


def keep_reference_without_copy():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    ok, first = cap.read()
    saved = first
    first[:] = 0
    cap.release()
    return int(saved.max())


def edges_of_one_frame():
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    ok, frame = cap.read()
    cap.release()
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (9, 9), 0), 80, 160)
    return edges.shape, edges.dtype.name


# --- 5. 영상 파일은 압축되어 있다 (본문 11, 16절) ---
def file_size_vs_arrays():
    raw_bytes = 48 * 360 * 640 * 3
    return PAN_VIDEO.stat().st_size, raw_bytes


def codec_changes_pixels():
    written = sample_frames("pan")[0]
    cap = cv2.VideoCapture(str(PAN_VIDEO))
    ok, read_back = cap.read()
    cap.release()
    difference = np.abs(read_back.astype(np.int16) - written.astype(np.int16))
    return int(difference.max()), round(float(difference.mean()), 2)


def same_frame_read_twice():
    first = cv2.VideoCapture(str(PAN_VIDEO)).read()[1]
    again = cv2.VideoCapture(str(PAN_VIDEO)).read()[1]
    return np.array_equal(first, again)


# --- 6. VideoWriter의 함정 (본문 16, 20절) ---
def writer_is_opened():
    OUTPUT.mkdir(exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(OUTPUT / "copy.mp4"), fourcc, 12.0, (640, 360))
    opened = writer.isOpened()
    writer.release()
    return opened


def wrong_frame_size():
    OUTPUT.mkdir(exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(OUTPUT / "wrong_size.mp4"), fourcc, 12.0, (640, 360))
    for _ in range(10):
        writer.write(np.zeros((180, 320, 3), dtype=np.uint8))   # 320×180 프레임
    writer.release()
    return cv2.VideoCapture(str(OUTPUT / "wrong_size.mp4")).isOpened()


def width_and_height_swapped():
    OUTPUT.mkdir(exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(OUTPUT / "swapped.mp4"), fourcc, 12.0, (360, 640))
    for _ in range(10):
        writer.write(np.zeros((360, 640, 3), dtype=np.uint8))
    writer.release()
    return cv2.VideoCapture(str(OUTPUT / "swapped.mp4")).isOpened()


def gray_frames_into_color_writer():
    OUTPUT.mkdir(exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(OUTPUT / "gray.mp4"), fourcc, 12.0, (640, 360))
    for _ in range(10):
        writer.write(np.zeros((360, 640), dtype=np.uint8))       # 흑백 (채널 없음)
    writer.release()
    return cv2.VideoCapture(str(OUTPUT / "gray.mp4")).isOpened()


def gray_writer_with_is_color_false():
    OUTPUT.mkdir(exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(OUTPUT / "gray_ok.mp4"), fourcc, 12.0, (640, 360), isColor=False)
    for _ in range(10):
        writer.write(np.zeros((360, 640), dtype=np.uint8))
    writer.release()
    cap = cv2.VideoCapture(str(OUTPUT / "gray_ok.mp4"))
    count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    cap.release()
    return count


@dataclass(frozen=True)
class Snippet:
    run: Callable[[], object]

    @property
    def body_lines(self) -> list[str]:
        """함수의 본문을 그대로 읽어 보여 준다. 마지막 `return X`는 `? X`로 바꿔 '이 값은?'이라는 뜻으로 쓴다."""
        source_lines = inspect.getsource(self.run).splitlines()
        body = textwrap.dedent("\n".join(source_lines[1:])).splitlines()
        body[-1] = "? " + body[-1].removeprefix("return ")
        return body


SECTIONS: dict[int, tuple[str, tuple[Snippet, ...]]] = {
    1: ("영상 프레임도 NumPy 배열이다 (본문 03절)", tuple(map(Snippet, (
        first_frame_type, first_frame_shape, first_frame_dtype, no_time_axis, stacked_frames_shape, stacked_frames_bytes)))),
    2: ("isOpened, read, release (본문 05~07절)", tuple(map(Snippet, (
        missing_file_is_not_opened, missing_file_read, count_until_end, read_after_end, read_after_release,
        position_after_first_read)))),
    3: ("FPS는 파일이 알려 주는 정보다 (본문 02, 08절)", tuple(map(Snippet, (
        file_fps, frame_count_property, theoretical_duration_seconds, ideal_interval_ms, timestamp_of_frame_11,
        thirty_fps_interval_ms)))),
    4: ("읽을 때마다 새 배열이다 (본문 07, 13절)", tuple(map(Snippet, (
        frames_are_separate_arrays, keep_reference_without_copy, edges_of_one_frame)))),
    5: ("영상 파일은 압축되어 있다 (본문 11, 16절)", tuple(map(Snippet, (
        file_size_vs_arrays, codec_changes_pixels, same_frame_read_twice)))),
    6: ("VideoWriter의 함정 (본문 16, 20절) — outputs/에 작은 파일을 쓴다", tuple(map(Snippet, (
        writer_is_opened, wrong_frame_size, width_and_height_swapped, gray_frames_into_color_writer,
        gray_writer_with_is_color_false)))),
}

SECTIONS_NEEDING_VIDEO = (1, 2, 3, 4, 5)


@dataclass(frozen=True)
class Outcome:
    value_text: str      # 결과의 repr, 오류면 빈 문자열
    type_name: str       # 결과의 자료형 이름, 오류면 오류 이름
    error_message: str   # 오류가 없으면 빈 문자열

    @property
    def is_error(self) -> bool:
        return bool(self.error_message)


def _public_error_name(error: BaseException) -> str:
    """OpenCV의 오류는 cv2.error로, 라이브러리 내부 예외는 학습자가 아는 Python 기본 예외 이름으로 보여 준다."""
    if isinstance(error, cv2.error):
        return "cv2.error"
    return next(kind.__name__ for kind in type(error).__mro__ if kind.__module__ == "builtins")


def run_snippet(snippet: Snippet) -> Outcome:
    try:
        value = snippet.run()
    except EXPECTED_ERRORS as error:
        first_line = (str(error).strip().splitlines() or [type(error).__name__])[-1]
        return Outcome("", _public_error_name(error), first_line)
    return Outcome(repr(value), type(value).__name__, "")


def _selected(section: int | None) -> list[int]:
    if section is None:
        return sorted(SECTIONS)
    if section not in SECTIONS:
        raise ValueError(f"구역은 {min(SECTIONS)}~{max(SECTIONS)}만 있다")
    return [section]


def format_predict(section: int | None) -> str:
    lines = []
    for number in _selected(section):
        title, snippets = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, snippet in enumerate(snippets, 1):
            body = snippet.body_lines
            lines.append(f"  {number}-{index:<3} {body[0]}")
            lines += [f"        {line}" for line in body[1:]]
    lines.append("\n? 줄의 값(또는 오류 이름)을 먼저 적은 뒤 reveal을 실행한다.")
    return "\n".join(lines)


def format_reveal(section: int | None) -> str:
    numbers = _selected(section)
    if any(number in SECTIONS_NEEDING_VIDEO for number in numbers):
        sample_video.require_video(PAN_VIDEO)
    lines = []
    for number in numbers:
        title, snippets = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, snippet in enumerate(snippets, 1):
            outcome = run_snippet(snippet)
            result = (f"오류 {outcome.type_name}: {outcome.error_message}" if outcome.is_error
                      else f"{outcome.value_text}  ({outcome.type_name})")
            lines.append(f"  {number}-{index:<3} {snippet.body_lines[-1]}\n        → {result}")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="영상 입력 예측과 확인")
    commands = parser.add_subparsers(dest="command_name", required=True)
    for name in ("predict", "reveal"):
        commands.add_parser(name).add_argument("--section", type=int)
    options = parser.parse_args(arguments)
    try:
        print(format_predict(options.section) if options.command_name == "predict" else format_reveal(options.section))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
