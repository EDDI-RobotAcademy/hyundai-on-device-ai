"""Lab 1 연습 문제: 반복문 대신 배열 연산으로 센서 값과 영상 값을 다룬다 (본문 04~11, 22절).

각 함수의 `raise NotImplementedError` 줄을 지우고 작성한다. 함수 이름과 괄호 안의 이름은 바꾸지 않는다.
점검: python3 check_arrays.py

센서 배열은 **행이 센서, 열이 측정 순서**다. 예: 센서 2개가 3번씩 잰 값 → shape (2, 3).
온도는 본문과 같은 설명용 가상 데이터다.

점검기는 반환값의 **모양(shape)과 자료형(dtype)** 까지 본다. 받은 배열을 바꾸면 안 되는 문제도 있다.
"""

import numpy as np


def frame_bytes(height: int, width: int, channels: int, dtype_name: str) -> int:
    """영상 한 장(height × width × channels)의 픽셀 데이터가 차지하는 바이트 수를 Python int로 돌려준다 (본문 11, 22절).

    예: frame_bytes(480, 640, 3, "uint8") → 921600
        frame_bytes(480, 640, 3, "float32") → 3686400
    힌트: np.dtype("float32").itemsize는 원소 하나의 바이트 수다. NumPy 계산 결과는 np.int64일 수 있다.
    """
    raise NotImplementedError


def sensor_means(readings: np.ndarray) -> np.ndarray:
    """센서마다(행마다) 평균을 1차원 배열로 돌려준다 (본문 08절).

    예: sensor_means(np.array([[22, 24, 26], [30, 32, 34]])) → array([24., 32.])
    결과의 길이는 센서 수와 같아야 한다.
    """
    raise NotImplementedError


def readings_at_or_above(readings: np.ndarray, limit: float) -> np.ndarray:
    """1차원 배열에서 limit 이상인 값만 원래 순서대로 돌려준다 (본문 09절). 없으면 빈 배열.

    예: readings_at_or_above(np.array([24, 31, 26, 38, 29]), 30) → array([31, 38])
    """
    raise NotImplementedError


def count_at_or_above(readings: np.ndarray, limit: float) -> np.ndarray:
    """센서마다(행마다) limit 이상인 값이 몇 개인지 1차원 정수 배열로 돌려준다 (본문 08, 09절).

    예: count_at_or_above(np.array([[24, 31, 38], [29, 30, 22]]), 30) → array([2, 1])
    """
    raise NotImplementedError


def apply_offsets(readings: np.ndarray, offsets: np.ndarray) -> np.ndarray:
    """센서마다 보정값을 더한 **새 배열**을 돌려준다. offsets[i]는 i번째 센서(행)의 보정값이다 (본문 10절).
    받은 readings는 바꾸지 않는다.

    예: apply_offsets(np.array([[10, 20, 30], [40, 50, 60]]), np.array([1, 2]))
        → array([[11, 21, 31], [42, 52, 62]])
    주의: 행이 3개, 열이 3개인 배열에서는 방향이 틀려도 오류 없이 계산된다 (array_lab.py 6구역).
    """
    raise NotImplementedError


def normalize_pixels(image: np.ndarray) -> np.ndarray:
    """0~255 uint8 영상을 0.0~1.0 **float32** 배열로 바꿔 돌려준다. 모양은 그대로다 (본문 11, 22절).

    예: normalize_pixels(np.array([[0, 255]], dtype=np.uint8)) → array([[0., 1.]], dtype=float32)
    많은 AI 모델이 float32 입력을 받는다. float64로 만들면 메모리가 두 배다.
    """
    raise NotImplementedError
