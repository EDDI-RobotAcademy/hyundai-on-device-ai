"""Lab 2: 필터는 무엇을 줄이고 무엇을 잃는가 (본문 11~13절).

명령:
  kernel                                  : 본문 11절의 3×3 예시를 평균·OpenCV blur·중앙값·Gaussian으로 계산
  compare [--noise gaussian|salt-pepper] [--save 폴더]
                                          : 합성 장면(흑백)에 잡음을 넣고 필터 다섯 가지를 비교한다
                                            잡음 오차, 경계 폭, 작은 점·가는 선이 남았는지, 걸린 시간

장면은 Lab 1의 synthetic_scene.py가 만든다. 잡음이 없는 원본을 알고 있으므로 "얼마나 되돌렸나"를 숫자로 잴 수 있다.
실제 카메라 영상이 아니다. 시간은 이 장비, 이 순간의 값이다.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-pixels-and-arrays"))
import synthetic_scene as scene  # noqa: E402  (Lab 1의 합성 장면)

DEFAULT_OUTPUT = HERE / "outputs"
LECTURE_KERNEL_VALUES = np.array([[30, 35, 45], [40, 240, 50], [50, 45, 40]], dtype=np.uint8)   # 본문 11절
SALT_AND_PEPPER_FRACTION = 0.05
EDGE_ROW = 250                      # 하늘과 빨간 차체의 왼쪽 경계가 만나는 줄
EDGE_COLUMNS = slice(290, 311)      # 경계 x=300의 앞뒤 10픽셀
DOT_CENTER = (421, 101)             # 흰 3×3 점의 가운데 (y, x)
LINE_PIXELS = (470, slice(60, 220))  # 가는 검정 선 위의 픽셀들
TIMING_REPEATS = 5


def gray_scene(noise: str) -> tuple[np.ndarray, np.ndarray]:
    """(잡음 없는 흑백, 잡음을 넣은 흑백)."""
    clean = cv2.cvtColor(scene.clean_scene(), cv2.COLOR_BGR2GRAY)
    if noise == "gaussian":
        return clean, cv2.cvtColor(scene.noisy_scene(noise_sigma=12.0), cv2.COLOR_BGR2GRAY)
    if noise == "salt-pepper":
        return clean, scene.add_salt_and_pepper(clean, SALT_AND_PEPPER_FRACTION)
    raise ValueError("noise는 gaussian 또는 salt-pepper")


FILTERS: dict[str, Callable[[np.ndarray], np.ndarray]] = {
    "none": lambda gray: gray.copy(),
    "blur 3x3 (mean)": lambda gray: cv2.blur(gray, (3, 3)),
    "Gaussian 7x7 s=1.5": lambda gray: cv2.GaussianBlur(gray, (7, 7), sigmaX=1.5),
    "median 5": lambda gray: cv2.medianBlur(gray, 5),
    "bilateral 9/70/70": lambda gray: cv2.bilateralFilter(gray, d=9, sigmaColor=70, sigmaSpace=70),
}


@dataclass(frozen=True)
class FilterResult:
    name: str
    filtered: np.ndarray
    mean_error: float            # 잡음 없는 원본과의 평균 절대 차이
    edge_width_pixels: int       # 경계 근처에서 '중간 밝기'인 픽셀 수 (0이면 날카로운 경계)
    dot_center: int              # 흰 3×3 점 가운데의 값 (원본 255, 주변 땅은 105)
    line_level: int              # 가는 검정 선 위 픽셀들의 중앙값 (원본 0)
    milliseconds: float


def edge_width(row: np.ndarray, low: int, high: int) -> int:
    """low와 high 사이 10%~90% 밝기인 픽셀 수: 경계가 몇 픽셀에 걸쳐 번졌는가."""
    span = high - low
    values = row.astype(np.int16)
    return int(np.sum((values > low + 0.1 * span) & (values < high - 0.1 * span)))


def measure_filter(name: str, clean: np.ndarray, noisy: np.ndarray) -> FilterResult:
    apply = FILTERS[name]
    durations = []
    for _ in range(TIMING_REPEATS):
        start = time.perf_counter()
        filtered = apply(noisy)
        durations.append(time.perf_counter() - start)
    edge_row = clean[EDGE_ROW, EDGE_COLUMNS]
    low, high = int(edge_row.min()), int(edge_row.max())
    return FilterResult(
        name, filtered,
        float(np.mean(np.abs(filtered.astype(np.int16) - clean.astype(np.int16)))),
        edge_width(filtered[EDGE_ROW, EDGE_COLUMNS], low, high),
        int(filtered[DOT_CENTER]),
        int(np.median(filtered[LINE_PIXELS])),   # 중앙값: 소금·후추 점 몇 개에 흔들리지 않게
        statistics.median(durations) * 1e3,
    )


def format_kernel() -> str:
    values = LECTURE_KERNEL_VALUES
    blurred = cv2.blur(values, (3, 3))
    median = cv2.medianBlur(values, 3)
    gaussian = cv2.GaussianBlur(values, (3, 3), 0)
    return "\n".join([
        f"3×3 값: {values.ravel().tolist()}",
        f"합 {int(values.sum())}, 평균 {values.mean():.2f} (본문 11절의 약 63.9)",
        f"cv2.blur 중앙 결과 {int(blurred[1, 1])} (uint8로 반올림)",
        f"cv2.GaussianBlur 3×3 중앙 결과 {int(gaussian[1, 1])} (가운데 240에 더 큰 가중치)",
        f"cv2.medianBlur 3 중앙 결과 {int(median[1, 1])} (정렬한 9개 중 다섯 번째: {sorted(values.ravel().tolist())})",
        "240이 오류인지, 정말 밝은 작은 물체인지는 이 9개 숫자만으로 알 수 없다",
    ])


def compare_filters(noise: str) -> list[FilterResult]:
    clean, noisy = gray_scene(noise)
    return [measure_filter(name, clean, noisy) for name in FILTERS]


def comparison_image(results: Sequence[FilterResult]) -> np.ndarray:
    """필터 결과를 차체 주변만 잘라 가로로 이어 붙인 그림 (글자는 영어)."""
    tiles = []
    for result in results:
        tile = cv2.cvtColor(result.filtered[380:500, 20:380], cv2.COLOR_GRAY2BGR)
        cv2.putText(tile, result.name, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1, cv2.LINE_AA)
        tiles.append(tile)
    return cv2.vconcat(tiles)


def format_compare(noise: str, save: Path | None) -> str:
    results = compare_filters(noise)
    lines = [f"잡음: {noise} (원본 흑백과 비교), 시간은 {TIMING_REPEATS}회의 중앙값",
             f"{'필터':<20} {'평균 오차':>8} {'경계 폭':>7} {'흰 점':>6} {'검정 선':>7} {'시간':>9}"]
    for result in results:
        lines.append(f"{result.name:<20} {result.mean_error:>8.2f} {result.edge_width_pixels:>5}px "
                     f"{result.dot_center:>6} {result.line_level:>7} {result.milliseconds:>6.2f} ms")
    lines += ["경계 폭: 원본 경계(x=300) 앞뒤 21픽셀 중 중간 밝기인 픽셀 수. 원본은 0",
              "흰 점: 점 가운데 값 (원본 255). 검정 선: 선 위 픽셀들의 중앙값 (원본 0). 주변 땅(약 105)에 가까울수록 세부가 사라진 것이다"]
    if save is not None:
        save.mkdir(parents=True, exist_ok=True)
        path = save / f"filters-{noise}.png"
        if not cv2.imwrite(str(path), comparison_image(results)):
            raise ValueError(f"저장하지 못했다: {path}")
        lines.append(f"저장: {path} (땅의 왼쪽 아래: 흰 점과 가는 선이 있는 곳)")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="필터 비교")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("kernel")
    compare = commands.add_parser("compare")
    compare.add_argument("--noise", choices=("gaussian", "salt-pepper"), default="salt-pepper")
    compare.add_argument("--save", type=Path, nargs="?", const=DEFAULT_OUTPUT)
    options = parser.parse_args(arguments)
    try:
        print(format_kernel() if options.command_name == "kernel" else format_compare(options.noise, options.save))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
