"""실습용 합성 장면: 본문의 사진과 같은 741×500 크기의 BGR 이미지를 코드로 만든다 (모든 Lab이 쓴다).

본문은 실제 사진(scikit-image의 오토바이·우주인 예제)을 썼지만 이 저장소에는 사진을 두지 않는다.
대신 무엇이 어디에 있는지 아는 장면을 만들어, 연산 결과를 숫자로 확인할 수 있게 한다.
실제 카메라 사진이 아니며, 어떤 물체를 인식한 결과도 아니다.

장면의 구성 (좌표는 x=가로, y=세로, 왼쪽 위가 (0, 0)):
  하늘      y 0~299, 위가 밝은 파랑 계열의 세로 그라데이션
  땅        y 300~499, 회색
  빨간 차체  x 300~619, y 180~329, BGR (40, 40, 200)
  창문      x 330~409, y 200~249, 어두운 색
  바퀴      중심 (360, 340), (560, 340), 반지름 45, 가운데 밝은 원
  초록 표지  x 80~199, y 120~259, BGR (40, 122, 40) — 흑백으로 바꾸면 빨간 차체와 밝기가 거의 같다
  작은 점   x 100~102, y 420~422, 흰색 3×3 — 멀리 있는 작은 물체
  가는 선   y 470, x 40~239, 검정 1픽셀 — 글자의 획처럼 가는 세부
"""

from __future__ import annotations

import cv2
import numpy as np

SCENE_WIDTH = 741
SCENE_HEIGHT = 500
SEED = 2026
DEFAULT_NOISE_SIGMA = 4.0

HORIZON_Y = 300
BODY_BGR = (40, 40, 200)
SIGN_BGR = (40, 122, 40)
BODY_BOX = (300, 180, 620, 330)      # x1, y1, x2, y2 (x2, y2는 포함하지 않는다)
WINDOW_BOX = (330, 200, 410, 250)
SIGN_BOX = (80, 120, 200, 260)
DOT_BOX = (100, 420, 103, 423)
LINE_Y = 470
LINE_X_RANGE = (40, 240)
WHEEL_CENTERS = ((360, 340), (560, 340))
WHEEL_RADIUS = 45
HUB_RADIUS = 12


def _fill(image: np.ndarray, box: tuple[int, int, int, int], bgr: tuple[int, int, int]) -> None:
    x1, y1, x2, y2 = box
    image[y1:y2, x1:x2] = bgr


def clean_scene(width: int = SCENE_WIDTH, height: int = SCENE_HEIGHT) -> np.ndarray:
    """잡음이 없는 장면. 기본 크기는 741×500 (shape (500, 741, 3), uint8, BGR)."""
    if (width, height) != (SCENE_WIDTH, SCENE_HEIGHT):
        return cv2.resize(clean_scene(), (width, height), interpolation=cv2.INTER_AREA)
    image = np.empty((SCENE_HEIGHT, SCENE_WIDTH, 3), dtype=np.uint8)
    rows = np.arange(HORIZON_Y)[:, np.newaxis]
    sky = np.array([235, 205, 175]) - rows * np.array([35, 35, 35]) / HORIZON_Y   # B, G, R
    image[:HORIZON_Y] = np.round(sky).astype(np.uint8)[:, np.newaxis, :]
    image[HORIZON_Y:] = (105, 105, 105)
    _fill(image, SIGN_BOX, SIGN_BGR)
    _fill(image, BODY_BOX, BODY_BGR)
    _fill(image, WINDOW_BOX, (60, 50, 40))
    for center in WHEEL_CENTERS:
        cv2.circle(image, center, WHEEL_RADIUS, (30, 30, 30), thickness=-1)
        cv2.circle(image, center, HUB_RADIUS, (180, 180, 180), thickness=-1)
    _fill(image, DOT_BOX, (255, 255, 255))
    image[LINE_Y, LINE_X_RANGE[0]:LINE_X_RANGE[1]] = (0, 0, 0)
    return image


def noisy_scene(noise_sigma: float = DEFAULT_NOISE_SIGMA, seed: int = SEED) -> np.ndarray:
    """센서 잡음처럼 모든 픽셀에 작은 정규분포 잡음을 더한 장면 (같은 seed면 같은 결과)."""
    if noise_sigma < 0:
        raise ValueError("noise_sigma는 0 이상이어야 한다")
    generator = np.random.default_rng(seed)
    noise = generator.normal(0.0, noise_sigma, size=(SCENE_HEIGHT, SCENE_WIDTH, 3))
    return np.clip(clean_scene().astype(np.int16) + np.round(noise).astype(np.int16), 0, 255).astype(np.uint8)


def add_salt_and_pepper(image: np.ndarray, fraction: float, seed: int = SEED) -> np.ndarray:
    """픽셀의 fraction만큼을 검정(0) 또는 흰색(255)으로 바꾼 새 배열 (본문 13절의 인공 잡음). 원본은 바꾸지 않는다."""
    if not 0 <= fraction <= 0.5:
        raise ValueError("fraction은 0~0.5")
    generator = np.random.default_rng(seed)
    noisy = image.copy()
    chosen = generator.random(image.shape[:2]) < fraction
    values = np.where(generator.random(int(chosen.sum())) < 0.5, 0, 255).astype(np.uint8)
    noisy[chosen] = values[:, np.newaxis] if image.ndim == 3 else values   # 컬러면 세 채널을 함께
    return noisy
