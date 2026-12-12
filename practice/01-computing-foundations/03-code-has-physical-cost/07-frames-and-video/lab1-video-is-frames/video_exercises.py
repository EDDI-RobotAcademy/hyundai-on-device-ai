"""Lab 1 연습 문제: 프레임 간격, 비압축 데이터량, 영상 끝까지 읽기 (본문 02, 06~08, 11절).

capture는 cv2.VideoCapture 또는 같은 메서드(isOpened, read, release)를 가진 객체다.
점검기는 실제 영상 대신 fake_capture.FakeCapture를 넘겨 "끝", "끊김", "ok인데 프레임 없음"을 재현한다.
capture를 읽는 함수는 **끝날 때 반드시 capture.release()를 호출한다** (try/finally, 본문 07절).

확인: python3 check_video.py
"""

import numpy as np


def frame_interval_ms(fps: float) -> float:
    """이상적인 프레임 간격(ms)을 소수 셋째 자리로 반올림해 돌려준다. 12 → 83.333.

    fps가 0 이하이면 ValueError.
    """
    raise NotImplementedError


def raw_rate_mib_per_second(width: int, height: int, fps: float) -> float:
    """비압축 BGR(3채널, uint8) 프레임을 fps로 보낼 때의 초당 데이터량(MiB/s), 소수 첫째 자리로 반올림 (본문 11절).

    1 MiB = 1024 × 1024 바이트. width, height, fps 중 하나라도 0 이하이면 ValueError.
    """
    raise NotImplementedError


def count_frames(capture, max_frames: int) -> int:
    """read()가 실패할 때까지, 또는 max_frames장을 읽을 때까지 읽은 프레임 수.

    - max_frames가 1보다 작으면 ValueError
    - capture가 열리지 않았으면(isOpened()가 False) ValueError
    - read()가 ok=True인데 프레임이 None이면 RuntimeError (성공이라고 했지만 받은 것이 없다, 본문 20절)
    - 어느 경우든 끝날 때 capture.release()
    """
    raise NotImplementedError


def keep_every_nth(capture, step: int, max_kept: int) -> list[np.ndarray]:
    """0번, step번, 2×step번, … 프레임만 모아 돌려준다. max_kept장을 모으면 멈춘다.

    건너뛸 프레임도 read()로 읽어서 버린다 (영상 파일과 카메라 모두에서 같은 방식으로 동작한다).
    - step 또는 max_kept가 1보다 작으면 ValueError
    - capture가 열리지 않았으면 ValueError
    - 끝날 때 capture.release()
    """
    raise NotImplementedError
