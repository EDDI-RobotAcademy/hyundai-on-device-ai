"""Lab 1 연습 문제: 이미지 배열 다루기 (본문 04, 05, 09, 10절).

각 함수의 `raise NotImplementedError` 줄을 지우고 작성한다. 확인: python3 check_pixels.py
규칙: 받은 배열은 바꾸지 않는다. 새 배열을 만들어 돌려준다.
"""

import numpy as np


def crop_region(image: np.ndarray, x: int, y: int, width: int, height: int) -> np.ndarray:
    """왼쪽 위가 (x, y)이고 크기가 width×height인 영역 (본문 05절의 ROI).

    - x는 가로(열), y는 세로(행)다. 배열에서는 image[y, x] 순서로 쓴다.
    - 흑백(2차원)과 컬러(3차원) 모두 받는다. 결과의 shape은 (height, width) 또는 (height, width, 채널)
    - width나 height가 1보다 작거나, 영역이 이미지 밖으로 나가면 ValueError (잘린 결과를 조용히 돌려주지 않는다)
    """
    raise NotImplementedError


def swap_red_blue(image: np.ndarray) -> np.ndarray:
    """BGR 배열을 RGB로 (또는 RGB를 BGR로) 바꾼 새 배열 (본문 04절).

    - 첫 번째와 세 번째 채널을 맞바꾼다. shape과 dtype은 그대로
    - 3차원이고 채널이 3개가 아니면 ValueError
    """
    raise NotImplementedError


def brighten(image: np.ndarray, amount: int) -> np.ndarray:
    """모든 값에 amount를 더한 새 uint8 배열. 0보다 작으면 0, 255보다 크면 255 (포화, 본문 09절).

    - amount는 음수일 수 있다 (어둡게)
    - 255를 넘은 값이 작은 값으로 돌아가면(순환) 안 된다
    - image의 dtype이 uint8이 아니면 ValueError
    """
    raise NotImplementedError


def bright_mask(gray: np.ndarray, threshold: int) -> np.ndarray:
    """threshold보다 **큰** 픽셀은 255, 나머지는 0인 uint8 배열 (본문 10절의 cv2.THRESH_BINARY와 같다).

    - gray는 2차원(흑백)이어야 한다. 컬러 배열이면 ValueError (먼저 흑백으로 바꾼다)
    - threshold가 0~255 밖이면 ValueError
    """
    raise NotImplementedError
