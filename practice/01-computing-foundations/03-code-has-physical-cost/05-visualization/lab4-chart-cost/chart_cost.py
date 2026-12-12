"""Lab 4: 그림에도 비용이 있다 — 해상도, 점의 개수, 줄여 그리기 (본문 20, 22절과 모듈 3 · 4차시 Lab 4).

명령:
  canvas [--dpi 50 100 150 300]           : 본문 20절의 9×4인치 그림을 dpi마다 그린다 — 픽셀 수, RGBA 버퍼 바이트, 그리기·저장 시간, PNG 크기
  points [--sizes 1000 100000 1000000]    : 점 N개의 선 그래프 — 그리기 시간, 가로 픽셀 하나에 들어가는 점의 수
  downsample [--points 1000000] [--buckets 900]
                                          : 급등 하나가 있는 긴 기록을 그대로 / 구간 평균으로 / 구간 최솟값·최댓값으로 그릴 때
                                            그리기 시간과 그림에 남은 최댓값

그림은 화면에 띄우지 않고 메모리 안에서 그린다(Agg). 파일을 남기지 않는다.
측정값은 이 장비, 이 순간의 값이다. 다른 장비와 비교할 때는 같은 명령과 함께 장비·버전을 적는다.
기록은 난수로 만든 가상 신호다 (seed 고정).
"""

from __future__ import annotations

import argparse
import io
import platform
import statistics
import sys
import time
from dataclasses import dataclass
from typing import Callable, Sequence

import matplotlib
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

FIGURE_SIZE_INCHES = (9, 4)        # 본문 20절
DPI_RANGE = (50, 300)
MAX_POINTS = 2_000_000
BUCKET_RANGE = (10, 5_000)
MAX_VALUES_PER_OPTION = 6
REPEATS = 3
SEED = 2026
BASE_CELSIUS = 24.0
SPIKE_CELSIUS = 38.7               # 본문의 급등값과 같은 크기
SPIKE_POSITION = 0.7               # 기록 길이의 70% 위치에 한 번


def median_seconds(action: Callable[[], object], repeats: int = REPEATS) -> float:
    durations = []
    for _ in range(repeats):
        start = time.perf_counter()
        action()
        durations.append(time.perf_counter() - start)
    return statistics.median(durations)


def new_canvas(dpi: int) -> tuple[Figure, FigureCanvasAgg]:
    figure = Figure(figsize=FIGURE_SIZE_INCHES, dpi=dpi)
    return figure, FigureCanvasAgg(figure)


def synthetic_signal(points: int) -> np.ndarray:
    """24℃ 근처에서 조금씩 흔들리고, 70% 위치에 한 점만 38.7℃인 기록."""
    generator = np.random.default_rng(SEED)
    signal = BASE_CELSIUS + generator.normal(0.0, 0.1, points)
    signal[int(points * SPIKE_POSITION)] = SPIKE_CELSIUS
    return signal


# --- 1. 해상도 ---
@dataclass(frozen=True)
class CanvasCost:
    dpi: int
    width_pixels: int
    height_pixels: int
    buffer_bytes: int
    draw_seconds: float
    save_seconds: float
    png_bytes: int


def measure_canvas(dpi: int) -> CanvasCost:
    figure, canvas = new_canvas(dpi)
    axes = figure.subplots()
    axes.plot(np.arange(12), synthetic_signal(12), marker="o")
    axes.set_xlabel("Minute")
    axes.set_ylabel("Temperature (C)")
    draw_seconds = median_seconds(canvas.draw)
    buffer = np.asarray(canvas.buffer_rgba())
    png = io.BytesIO()
    save_seconds = median_seconds(lambda: figure.savefig(io.BytesIO(), format="png"))
    figure.savefig(png, format="png")
    return CanvasCost(dpi, buffer.shape[1], buffer.shape[0], buffer.nbytes, draw_seconds, save_seconds, len(png.getvalue()))


# --- 2. 점의 개수 ---
@dataclass(frozen=True)
class PointsCost:
    points: int
    draw_seconds: float
    points_per_pixel_column: float


def measure_points(points: int, dpi: int = 100) -> PointsCost:
    figure, canvas = new_canvas(dpi)
    axes = figure.subplots()
    axes.plot(np.arange(points), synthetic_signal(points), linewidth=0.8)
    width_pixels = int(round(axes.get_window_extent().width))
    return PointsCost(points, median_seconds(canvas.draw), points / width_pixels)


# --- 3. 줄여 그리기 ---
def bucket_edges(points: int, buckets: int) -> np.ndarray:
    return np.linspace(0, points, buckets + 1).astype(int)[:-1]


def downsample_mean(signal: np.ndarray, buckets: int) -> tuple[np.ndarray, np.ndarray]:
    """구간마다 평균 하나: 흔들림과 함께 급등도 줄어든다 (본문 17절의 이동평균과 같은 이유)."""
    edges = bucket_edges(len(signal), buckets)
    counts = np.diff(np.append(edges, len(signal)))
    return edges, np.add.reduceat(signal, edges) / counts


def downsample_envelope(signal: np.ndarray, buckets: int) -> tuple[np.ndarray, np.ndarray]:
    """구간마다 최솟값과 최댓값 두 점: 점은 줄지만 급등은 그대로 남는다."""
    edges = bucket_edges(len(signal), buckets)
    lows = np.minimum.reduceat(signal, edges)
    highs = np.maximum.reduceat(signal, edges)
    return np.repeat(edges, 2), np.column_stack([lows, highs]).ravel()


@dataclass(frozen=True)
class DownsampleCost:
    method: str
    plotted_points: int
    draw_seconds: float
    largest_plotted_celsius: float


def measure_downsample(points: int, buckets: int, dpi: int = 100) -> list[DownsampleCost]:
    signal = synthetic_signal(points)
    methods = {
        "every point": (np.arange(points), signal),
        "bucket mean": downsample_mean(signal, buckets),
        "bucket min/max": downsample_envelope(signal, buckets),
    }
    results = []
    for method, (x_values, y_values) in methods.items():
        figure, canvas = new_canvas(dpi)
        figure.subplots().plot(x_values, y_values, linewidth=0.8)
        results.append(DownsampleCost(method, len(y_values), median_seconds(canvas.draw), float(np.max(y_values))))
    return results


# --- 입력 검증과 출력 ---
def _require_count(values: Sequence[int], option: str) -> None:
    if not 1 <= len(values) <= MAX_VALUES_PER_OPTION:
        raise ValueError(f"{option}는 1~{MAX_VALUES_PER_OPTION}개")


def _require_range(value: int, value_range: tuple[int, int], name: str) -> None:
    low, high = value_range
    if not low <= value <= high:
        raise ValueError(f"{name}는 {low:,}~{high:,} (받은 값 {value:,})")


def environment_line() -> str:
    return (f"환경: {platform.system()} {platform.machine()}, Python {platform.python_version()}, "
            f"NumPy {np.__version__}, Matplotlib {matplotlib.__version__}, 반복 {REPEATS}회의 중앙값")


def format_canvas(dpis: Sequence[int]) -> str:
    _require_count(dpis, "--dpi")
    for dpi in dpis:
        _require_range(dpi, DPI_RANGE, "dpi")
    lines = [f"그림 크기 {FIGURE_SIZE_INCHES[0]}×{FIGURE_SIZE_INCHES[1]}인치",
             f"{'dpi':>5} {'픽셀':>11} {'RGBA 버퍼':>12} {'그리기':>9} {'PNG 저장':>9} {'PNG 크기':>10}"]
    for cost in map(measure_canvas, dpis):
        lines.append(f"{cost.dpi:>5} {cost.width_pixels:>5}×{cost.height_pixels:<5} {cost.buffer_bytes / 1e6:>9.2f} MB "
                     f"{cost.draw_seconds * 1e3:>6.1f} ms {cost.save_seconds * 1e3:>6.1f} ms {cost.png_bytes / 1e3:>7.1f} KB")
    lines.append("RGBA 버퍼 = 가로 픽셀 × 세로 픽셀 × 4바이트 (모듈 3 · 4차시 frame_bytes와 같은 계산)")
    return "\n".join(lines)


def format_points(sizes: Sequence[int]) -> str:
    _require_count(sizes, "--sizes")
    for size in sizes:
        _require_range(size, (2, MAX_POINTS), "점의 수")
    lines = [f"{'점의 수':>10} {'그리기':>10} {'가로 픽셀 하나당 점':>18}"]
    for cost in map(measure_points, sizes):
        lines.append(f"{cost.points:>10,} {cost.draw_seconds * 1e3:>7.1f} ms {cost.points_per_pixel_column:>18,.1f}")
    lines.append("가로 픽셀보다 점이 많으면, 여러 점이 같은 픽셀 열에 겹쳐 그려진다")
    return "\n".join(lines)


def format_downsample(points: int, buckets: int) -> str:
    _require_range(points, (BUCKET_RANGE[1], MAX_POINTS), "--points")
    _require_range(buckets, BUCKET_RANGE, "--buckets")
    lines = [f"기록 {points:,}점, 급등 {SPIKE_CELSIUS}℃ 한 점, 구간 {buckets}개",
             f"{'방법':<16} {'그린 점':>10} {'그리기':>10} {'그림의 최댓값':>12}"]
    for cost in measure_downsample(points, buckets):
        lines.append(f"{cost.method:<16} {cost.plotted_points:>10,} {cost.draw_seconds * 1e3:>7.1f} ms "
                     f"{cost.largest_plotted_celsius:>10.2f}℃")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="그림의 비용 측정")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("canvas").add_argument("--dpi", type=int, nargs="+", default=[50, 100, 150, 300])
    commands.add_parser("points").add_argument("--sizes", type=int, nargs="+", default=[1_000, 100_000, 1_000_000])
    downsample = commands.add_parser("downsample")
    downsample.add_argument("--points", type=int, default=1_000_000)
    downsample.add_argument("--buckets", type=int, default=900)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "canvas":
            report = format_canvas(options.dpi)
        elif options.command_name == "points":
            report = format_points(options.sizes)
        else:
            report = format_downsample(options.points, options.buckets)
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    print(environment_line())
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
