"""연습·점검·테스트 전용 가짜 영상 입력. cv2.VideoCapture의 isOpened(), read(), release()만 흉내 낸다.

실제 카메라나 영상 파일이 없어도 "끝까지 읽기", "중간에 끊김", "ok인데 프레임이 없음", "열리지 않음"을 정확히 같은 모양으로 재현한다.
운영 코드에서 쓰는 입력이 아니다.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np


def numbered_frames(count: int, height: int = 2, width: int = 3) -> tuple[np.ndarray, ...]:
    """i번 프레임의 모든 값이 i인 작은 컬러 프레임들 (값으로 몇 번 프레임인지 알아볼 수 있다)."""
    if not 0 <= count <= 255:
        raise ValueError("count는 0~255")
    return tuple(np.full((height, width, 3), index, dtype=np.uint8) for index in range(count))


class FakeCapture:
    """cv2.VideoCapture처럼 동작하는 가짜 입력.

    opened=False      : isOpened()가 False (경로가 틀렸거나 장치가 없을 때)
    disconnected_at=k : k번 프레임부터 read()가 (False, None) — 카메라 연결이 끊긴 것처럼
    empty_at=k        : k번 프레임에서 read()가 (True, None) — 성공했다고 하지만 프레임이 없다
    """

    def __init__(self, frames: Sequence[np.ndarray], *, opened: bool = True,
                 disconnected_at: int | None = None, empty_at: int | None = None) -> None:
        self.frames = tuple(frames)
        self.opened = opened
        self.disconnected_at = disconnected_at
        self.empty_at = empty_at
        self.position = 0        # 다음에 읽을 프레임 번호
        self.released = False

    def isOpened(self) -> bool:  # noqa: N802  (cv2.VideoCapture와 같은 이름)
        return self.opened and not self.released

    def read(self) -> tuple[bool, np.ndarray | None]:
        if not self.isOpened() or self.position >= len(self.frames):
            return False, None
        if self.disconnected_at is not None and self.position >= self.disconnected_at:
            return False, None
        index = self.position
        self.position += 1
        if index == self.empty_at:
            return True, None
        return True, self.frames[index].copy()

    def release(self) -> None:
        self.released = True

    def __eq__(self, other: object) -> bool:
        """점검기가 '호출 뒤 입력의 모습'을 비교할 때 쓴다: 몇 번까지 읽었고, 해제했는가."""
        if not isinstance(other, FakeCapture):
            return NotImplemented
        return (len(self.frames), self.opened, self.position, self.released) == \
            (len(other.frames), other.opened, other.position, other.released)

    __hash__ = None  # type: ignore[assignment]  (값이 바뀌는 객체)

    def __repr__(self) -> str:
        return (f"FakeCapture(프레임 {len(self.frames)}장, 다음 읽을 번호 {self.position}, "
                f"{'release함' if self.released else 'release 안 함'})")


def capture_after(frames: Sequence[np.ndarray], position: int, *, released: bool, opened: bool = True) -> FakeCapture:
    """점검 사례의 '호출 뒤 기대 모습'을 만든다."""
    expected = FakeCapture(frames, opened=opened)
    expected.position = position
    expected.released = released
    return expected
