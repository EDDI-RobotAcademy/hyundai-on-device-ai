"""Lab 3: 읽기 → 흑백 → 잡음 완화 → 에지 → 저장. 단계마다 무엇이 남고 무엇이 사라지는가 (본문 07, 10, 14~18절).

명령 (--image를 주지 않으면 Lab 1의 합성 장면에 작은 잡음을 넣어 쓴다):
  run [--image 경로] [--blur 5] [--low 85] [--high 170] [--output 폴더]
                     : 본문 18절의 파이프라인. 단계마다 shape·dtype·바이트, 에지 픽셀 수, 결과 PNG 4장
  sweep [--image 경로] : 블러 크기 × Canny 기준값 조합마다 에지 픽셀 수
  lighting           : 장면을 어둡게·밝게 바꿨을 때 고정 기준 125와 Otsu 기준의 이진화 결과, Canny 에지 수
  color              : 빨간 차체와 초록 표지 — 컬러에서는 다르고 흑백에서는 같다
  morphology [--kernel 5]
                     : 빨간색 마스크에 점 잡음을 넣고 Opening·Closing 뒤 흰 픽셀 수와 덩어리 수

이미지 파일은 사용자가 준 입력이다: 크기(바이트, 가로·세로)를 제한하고, 읽지 못하면 거절한다.
OpenCV의 cv2.imread는 Windows에서 한글이 들어간 경로를 읽지 못할 수 있어, 바이트로 읽은 뒤 cv2.imdecode를 쓴다.
Canny 결과는 밝기 경계일 뿐 물체를 찾은 결과가 아니다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-pixels-and-arrays"))
import synthetic_scene as scene  # noqa: E402  (Lab 1의 합성 장면)

DEFAULT_OUTPUT = HERE / "outputs"
MAX_IMAGE_BYTES = 20_000_000
MAX_SIDE_PIXELS = 4096
BLUR_SIZES = (3, 5, 7, 9, 11, 13, 15)          # 홀수만 (GaussianBlur의 요구)
CANNY_RANGE = (1, 1000)
FIXED_THRESHOLD = 125                          # 본문 10절
LIGHTING_SCALES = (0.6, 1.0, 1.4)
SWEEP_BLURS = (0, 3, 5, 9)                     # 0은 블러 없음
SWEEP_THRESHOLDS = ((50, 100), (85, 170), (150, 300))
RED_LOW, RED_HIGH = (0, 0, 150), (100, 100, 255)   # BGR: 빨간 차체를 고르는 범위
MASK_NOISE_FRACTION = 0.02
MORPHOLOGY_KERNELS = (3, 5, 7, 9)


# --- 입력과 출력 ---
def load_image(path: Path) -> np.ndarray:
    """사용자가 준 이미지 파일을 BGR uint8 배열로 읽는다. 크기와 형식을 확인한 뒤에만 쓴다."""
    if not path.is_file():
        raise ValueError(f"파일이 없다: {path}")
    if path.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError(f"파일이 너무 크다 (최대 {MAX_IMAGE_BYTES:,}바이트): {path}")
    encoded = np.fromfile(path, dtype=np.uint8)
    image = cv2.imdecode(encoded, cv2.IMREAD_COLOR) if encoded.size else None
    if image is None:
        raise ValueError(f"이미지로 읽지 못했다 (PNG, JPEG 등): {path}")
    if max(image.shape[:2]) > MAX_SIDE_PIXELS:
        raise ValueError(f"가로·세로는 {MAX_SIDE_PIXELS}픽셀 이하 (받은 크기 {image.shape[1]}×{image.shape[0]})")
    return image


def source_image(path: Path | None) -> np.ndarray:
    return scene.noisy_scene() if path is None else load_image(path)


def save_png(path: Path, image: np.ndarray) -> None:
    """cv2.imwrite 대신 imencode + tofile: Windows의 한글 경로에서도 저장된다."""
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise ValueError(f"PNG로 바꾸지 못했다: {path}")
    encoded.tofile(path)


def _require_blur(blur: int) -> None:
    if blur not in BLUR_SIZES:
        raise ValueError(f"blur는 {', '.join(map(str, BLUR_SIZES))} 중 하나 (홀수)")


def _require_canny(low: int, high: int) -> None:
    if not CANNY_RANGE[0] <= low < high <= CANNY_RANGE[1]:
        raise ValueError(f"Canny 기준은 {CANNY_RANGE[0]} ≤ low < high ≤ {CANNY_RANGE[1]}")


# --- 1. 파이프라인 (본문 17, 18절) ---
@dataclass(frozen=True)
class PipelineResult:
    gray: np.ndarray
    smoothed: np.ndarray
    edges: np.ndarray

    @property
    def edge_pixels(self) -> int:
        return int(np.count_nonzero(self.edges))


def run_pipeline(image: np.ndarray, blur: int, low: int, high: int) -> PipelineResult:
    _require_blur(blur)
    _require_canny(low, high)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    smoothed = cv2.GaussianBlur(gray, (blur, blur), 0)
    return PipelineResult(gray, smoothed, cv2.Canny(smoothed, low, high))


def _describe(name: str, array: np.ndarray) -> str:
    return f"  {name:<10} shape {str(array.shape):<15} dtype {str(array.dtype):<6} {array.nbytes:>10,} 바이트"


def format_run(path: Path | None, blur: int, low: int, high: int, output: Path) -> str:
    image = source_image(path)
    result = run_pipeline(image, blur, low, high)
    height, width, channels = image.shape
    files = {"00_source.png": image, "01_gray.png": result.gray, "02_smooth.png": result.smoothed, "03_edges.png": result.edges}
    output.mkdir(parents=True, exist_ok=True)
    for name, array in files.items():
        save_png(output / name, array)
    arrays = {"source": image, "gray": result.gray, "smoothed": result.smoothed, "edges": result.edges}
    return "\n".join([
        f"입력: {'합성 장면 (잡음 sigma 4)' if path is None else path}",
        f"크기: {width} x {height}, 채널: {channels}",
        *[_describe(name, array) for name, array in arrays.items()],
        f"  배열 4개 합계 {sum(array.nbytes for array in arrays.values()):,} 바이트",
        f"에지 픽셀 {result.edge_pixels:,}개 ({result.edge_pixels / result.edges.size:.2%}), 값의 종류 {np.unique(result.edges).tolist()}",
        f"저장: {output} 에 {len(files)}개 ({', '.join(files)})",
    ])


# --- 2. 블러와 기준값 (본문 14절) ---
def edge_counts(image: np.ndarray) -> dict[tuple[int, tuple[int, int]], int]:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    counts = {}
    for blur in SWEEP_BLURS:
        smoothed = gray if blur == 0 else cv2.GaussianBlur(gray, (blur, blur), 0)
        for low, high in SWEEP_THRESHOLDS:
            counts[(blur, (low, high))] = int(np.count_nonzero(cv2.Canny(smoothed, low, high)))
    return counts


def format_sweep(path: Path | None) -> str:
    counts = edge_counts(source_image(path))
    header = f"{'블러':>6} " + " ".join(f"{f'{low}/{high}':>10}" for low, high in SWEEP_THRESHOLDS)
    lines = ["Canny 에지 픽셀 수 (가로: low/high 기준, 세로: GaussianBlur 크기, 0은 블러 없음)", header]
    for blur in SWEEP_BLURS:
        lines.append(f"{blur:>6} " + " ".join(f"{counts[(blur, pair)]:>10,}" for pair in SWEEP_THRESHOLDS))
    lines.append("에지가 많다고 좋은 것이 아니다: 잡음도 경계로 잡힌다. 적다고 좋은 것도 아니다: 가는 선과 작은 점도 사라진다")
    return "\n".join(lines)


# --- 3. 조명과 이진화 (본문 10절) ---
@dataclass(frozen=True)
class LightingResult:
    scale: float
    sky_gray: int
    ground_gray: int
    fixed_white_fraction: float
    fixed_split: tuple[bool, bool]     # (하늘이 흰색인가, 땅이 흰색인가) — 기준 125
    otsu_threshold: int
    otsu_split: tuple[bool, bool]      # 같은 질문, Otsu가 고른 기준
    edge_pixels: int


SKY_PIXEL = (150, 600)       # (y, x)
GROUND_PIXEL = (450, 600)


def relit(image: np.ndarray, scale: float) -> np.ndarray:
    """모든 픽셀의 밝기에 scale을 곱한 장면 (조명이 바뀐 것처럼). uint8 범위로 자른다."""
    return np.clip(np.round(image.astype(np.float32) * scale), 0, 255).astype(np.uint8)


def lighting_results() -> list[LightingResult]:
    results = []
    for scale in LIGHTING_SCALES:
        gray = cv2.cvtColor(relit(scene.noisy_scene(), scale), cv2.COLOR_BGR2GRAY)
        _, fixed = cv2.threshold(gray, FIXED_THRESHOLD, 255, cv2.THRESH_BINARY)
        otsu_value, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 85, 170)
        results.append(LightingResult(
            scale, int(gray[SKY_PIXEL]), int(gray[GROUND_PIXEL]), float(np.count_nonzero(fixed) / fixed.size),
            (bool(fixed[SKY_PIXEL]), bool(fixed[GROUND_PIXEL])), int(otsu_value),
            (bool(otsu[SKY_PIXEL]), bool(otsu[GROUND_PIXEL])), int(np.count_nonzero(edges))))
    return results


def _split_text(split: tuple[bool, bool]) -> str:
    sky, ground = ("흰" if is_white else "검" for is_white in split)
    return f"하늘 {sky}·땅 {ground}"


def format_lighting() -> str:
    lines = [f"{'배율':>4} {'하늘':>4} {'땅':>4} {'125 흰 비율':>10} {'125 결과':>12} {'Otsu':>5} {'Otsu 결과':>12} {'Canny 에지':>10}"]
    for result in lighting_results():
        lines.append(f"{result.scale:>4.1f} {result.sky_gray:>4} {result.ground_gray:>4} {result.fixed_white_fraction:>10.1%} "
                     f"{_split_text(result.fixed_split):>12} {result.otsu_threshold:>5} {_split_text(result.otsu_split):>12} "
                     f"{result.edge_pixels:>10,}")
    lines.append("같은 장면이다. 기준 125는 어두우면 하늘까지 검정, 밝으면 땅까지 흰색으로 만든다")
    lines.append("Otsu는 히스토그램을 보고 기준을 다시 고른다. Canny의 85/170도 고정값이라 어두우면 약한 경계가 사라진다")
    return "\n".join(lines)

# --- 4. 흑백은 색을 잃는다 (본문 07절) ---
def format_color() -> str:
    image = scene.clean_scene()
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    body, sign = image[250, 450].astype(int), image[190, 140].astype(int)
    color_distance = float(np.linalg.norm(body - sign))
    return "\n".join([
        f"빨간 차체 BGR {body.tolist()}, 초록 표지 BGR {sign.tolist()}: 색 거리 {color_distance:.1f}",
        f"흑백: 차체 {int(gray[250, 450])}, 표지 {int(gray[190, 140])}: 차이 {abs(int(gray[250, 450]) - int(gray[190, 140]))}",
        "흑백에서는 어떤 기준값으로 이진화해도 둘을 다른 그룹으로 나눌 수 없다",
        f"색으로는 나눌 수 있다: inRange{RED_LOW}~{RED_HIGH} — 차체 {int(cv2.inRange(image, RED_LOW, RED_HIGH)[250, 450])}, "
        f"표지 {int(cv2.inRange(image, RED_LOW, RED_HIGH)[190, 140])}",
    ])


# --- 5. 형태학 연산 (본문 15절) ---
@dataclass(frozen=True)
class MaskSummary:
    name: str
    white_pixels: int
    regions: int           # 흰 덩어리 수 (8방향 연결)
    missing_pixels: int    # 원래 마스크에서는 흰색인데 검정이 된 픽셀 (차체에 난 구멍)
    extra_pixels: int      # 원래 마스크에서는 검정인데 흰색이 된 픽셀 (바깥의 흰 점)


def summarize_mask(name: str, mask: np.ndarray, clean_mask: np.ndarray) -> MaskSummary:
    regions, _ = cv2.connectedComponents(mask, connectivity=8)
    is_white, was_white = mask > 0, clean_mask > 0
    return MaskSummary(name, int(is_white.sum()), regions - 1,
                       int((was_white & ~is_white).sum()), int((~was_white & is_white).sum()))


def morphology_summaries(kernel_size: int) -> list[MaskSummary]:
    if kernel_size not in MORPHOLOGY_KERNELS:
        raise ValueError(f"kernel은 {', '.join(map(str, MORPHOLOGY_KERNELS))} 중 하나")
    clean_mask = cv2.inRange(scene.clean_scene(), RED_LOW, RED_HIGH)
    noisy_mask = scene.add_salt_and_pepper(clean_mask, MASK_NOISE_FRACTION)
    kernel = np.ones((kernel_size, kernel_size), dtype=np.uint8)
    opened = cv2.morphologyEx(noisy_mask, cv2.MORPH_OPEN, kernel)
    masks = {"clean mask": clean_mask, "noisy mask": noisy_mask, "opening": opened,
             "closing": cv2.morphologyEx(noisy_mask, cv2.MORPH_CLOSE, kernel),
             "opening→closing": cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)}
    return [summarize_mask(name, mask, clean_mask) for name, mask in masks.items()]

def format_morphology(kernel_size: int) -> str:
    lines = [f"빨간색 마스크(inRange)에 점 잡음 {MASK_NOISE_FRACTION:.0%}, 커널 {kernel_size}×{kernel_size}",
             f"{'마스크':<16} {'흰 픽셀':>8} {'흰 덩어리':>8} {'생긴 구멍':>8} {'바깥 흰 점':>9}"]
    for summary in morphology_summaries(kernel_size):
        lines.append(f"{summary.name:<16} {summary.white_pixels:>8,} {summary.regions:>8,} {summary.missing_pixels:>8,} {summary.extra_pixels:>9,}")
    lines.append("Opening은 바깥의 흰 점을, Closing은 안쪽의 검정 구멍을 줄인다. 커널을 키우면 작은 진짜 물체도 함께 사라진다")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="이미지 처리 파이프라인")
    commands = parser.add_subparsers(dest="command_name", required=True)
    run = commands.add_parser("run")
    run.add_argument("--image", type=Path)
    run.add_argument("--blur", type=int, default=5)
    run.add_argument("--low", type=int, default=85)
    run.add_argument("--high", type=int, default=170)
    run.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    commands.add_parser("sweep").add_argument("--image", type=Path)
    commands.add_parser("lighting")
    commands.add_parser("color")
    commands.add_parser("morphology").add_argument("--kernel", type=int, default=5)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "run":
            report = format_run(options.image, options.blur, options.low, options.high, options.output)
        elif options.command_name == "sweep":
            report = format_sweep(options.image)
        elif options.command_name == "lighting":
            report = format_lighting()
        elif options.command_name == "color":
            report = format_color()
        else:
            report = format_morphology(options.kernel)
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
