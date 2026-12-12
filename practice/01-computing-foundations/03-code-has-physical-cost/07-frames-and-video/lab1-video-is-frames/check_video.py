"""Lab 1 연습 문제 점검기.

사용: python3 check_video.py [--file video_exercises.py]
capture를 읽는 함수는 반환값과 함께, 호출 뒤 가짜 입력의 모습(몇 번까지 읽었는가, release했는가)도 확인한다.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import Case, ExpectedError, FunctionSpecification, run_checker  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)

from fake_capture import FakeCapture, capture_after, numbered_frames  # noqa: E402

HERE = Path(__file__).resolve().parent
DEFAULT_FILE = HERE / "video_exercises.py"


def refused(arguments: tuple, note: str, error_type: type[BaseException] = ValueError) -> Case:
    return Case(arguments, ExpectedError(error_type), note)


def read_case(frames: tuple, capture: FakeCapture, other_arguments: tuple, expected: object,
              position_after: int, note: str) -> Case:
    """capture를 읽는 사례: 끝난 뒤 position_after번까지 읽었고 release했어야 한다."""
    return Case((capture, *other_arguments), expected, note,
                arguments_after=(capture_after(frames, position_after, released=True), *other_arguments))


def specifications() -> tuple[FunctionSpecification, ...]:
    five = numbered_frames(5)
    ten = numbered_frames(10)
    return (
        FunctionSpecification("frame_interval_ms", (
            Case((12,), 83.333, "본문 02절: 12 FPS"),
            Case((30.0,), 33.333, "본문 08절: 30 FPS"),
            Case((10,), 100.0, "결과는 float"),
            refused((0,), "0 FPS: 0으로 나눌 수 없다"),
            refused((-30,), "음수 FPS"),
        )),
        FunctionSpecification("raw_rate_mib_per_second", (
            Case((640, 480, 30), 26.4, "본문 11절 표 첫 줄"),
            Case((1280, 720, 30), 79.1, "본문 11절"),
            Case((1920, 1080, 30), 178.0, "본문 11절: 177.98 → 178.0"),
            Case((640, 360, 12.0), 7.9, "이 실습의 영상"),
            refused((640, 0, 30), "높이 0"),
            refused((640, 480, 0), "0 FPS"),
        )),
        FunctionSpecification("count_frames", (
            read_case(five, FakeCapture(five), (100,), 5, 5, "끝까지 읽고 release"),
            read_case(ten, FakeCapture(ten), (3,), 3, 3, "max_frames에서 멈춘다 (4번째를 읽지 않는다)"),
            read_case(ten, FakeCapture(ten, disconnected_at=4), (100,), 4, 4, "4번 프레임에서 연결이 끊김"),
            read_case((), FakeCapture(()), (100,), 0, 0, "프레임이 하나도 없는 영상"),
            refused((FakeCapture(five, opened=False), 100), "열리지 않은 입력"),
            refused((FakeCapture(five, empty_at=2), 100), "ok=True인데 프레임이 None", RuntimeError),
            refused((FakeCapture(five), 0), "max_frames 0"),
        )),
        FunctionSpecification("keep_every_nth", (
            read_case(ten, FakeCapture(ten), (3, 100), [ten[0], ten[3], ten[6], ten[9]], 10, "0, 3, 6, 9번 (첫 프레임부터)"),
            read_case(ten, FakeCapture(ten), (4, 2), [ten[0], ten[4]], 5, "2장을 모으면 멈춘다 (5번 이후는 읽지 않는다)"),
            read_case(five, FakeCapture(five), (1, 100), list(five), 5, "step 1은 모든 프레임"),
            read_case(ten, FakeCapture(ten, disconnected_at=5), (2, 100), [ten[0], ten[2], ten[4]], 5, "중간에 끊기면 그때까지"),
            refused((FakeCapture(five), 0, 3), "step 0"),
            refused((FakeCapture(five), 2, 0), "max_kept 0"),
            refused((FakeCapture(five, opened=False), 2, 3), "열리지 않은 입력"),
        )),
    )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="영상 입력 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    options = parser.parse_args(arguments)
    return run_checker(options.file, specifications())


if __name__ == "__main__":
    sys.exit(main())
