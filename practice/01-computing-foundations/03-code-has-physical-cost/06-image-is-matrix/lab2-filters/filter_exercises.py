"""Lab 2 연습 문제: 필터를 NumPy로 직접 계산한다 (본문 11, 13~15절).

OpenCV 함수를 쓰지 않고 NumPy로 작성한다. 가장자리(바깥 한 줄)는 주변 9칸이 다 없으므로 결과에서 뺀다:
높이 h, 너비 w인 흑백 배열이면 결과는 (h-2, w-2)다. (OpenCV는 가장자리를 반사해 채우므로 결과 크기가 같다.)
도움: np.lib.stride_tricks.sliding_window_view(gray, (3, 3))는 shape (h-2, w-2, 3, 3)의 '9칸 묶음'을 준다.

모든 함수: 2차원이 아니거나 높이·너비가 3보다 작으면 ValueError. 받은 배열은 바꾸지 않는다.
확인: python3 check_filters.py
"""

import numpy as np


def mean_filter_3x3(gray: np.ndarray) -> np.ndarray:
    """주변 9칸의 평균 (본문 11절). 반올림하지 않은 float64로 돌려준다."""
    raise NotImplementedError


def median_filter_3x3(gray: np.ndarray) -> np.ndarray:
    """주변 9칸의 중앙값 (본문 13절). uint8로 돌려준다 (9개의 중앙값은 그중 하나이므로 정수다)."""
    raise NotImplementedError


def horizontal_gradient(gray: np.ndarray) -> np.ndarray:
    """오른쪽 이웃 − 왼쪽 이웃 (Sobel의 가로 방향을 단순하게 한 것, 본문 14절).

    결과는 shape (h, w-2)의 int16. 어두워지는 경계는 음수다.
    uint8끼리 빼면 순환하므로(본문 09절) 먼저 넓은 자료형으로 바꾼다.
    """
    raise NotImplementedError


def erode_3x3(mask: np.ndarray) -> np.ndarray:
    """침식 (본문 15절): 주변 9칸이 모두 255일 때만 255, 아니면 0인 uint8.

    mask에는 0과 255만 있어야 한다. 다른 값이 있으면 ValueError (먼저 이진화한다).
    """
    raise NotImplementedError
