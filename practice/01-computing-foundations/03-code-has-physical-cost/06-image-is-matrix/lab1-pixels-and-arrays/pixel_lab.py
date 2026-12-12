"""Lab 1: 이미지 배열을 예측하고 확인한다 — shape, 좌표, ROI, BGR, 흑백, 크기, uint8 연산, 히스토그램, 이진화 (본문 02~10절).

명령:
  predict [--section N]   : 짧은 코드만 보여 준다. 마지막 줄(?)의 값이나 오류 이름을 worksheet에 먼저 적는다
  reveal [--section N]    : 같은 코드의 실제 값, 자료형, 오류를 보여 준다
  save [--output 폴더]     : 실습 장면을 PNG로 저장한다 (눈으로 보며 좌표를 확인할 때)

코드는 이 파일의 함수에 미리 적어 둔 것만 실행한다. 화면에 보이는 코드는 그 함수의 본문을 그대로 읽은 것이다.
image = clean_scene()은 synthetic_scene.py가 만드는 741×500 합성 장면이다 (본문의 사진과 크기만 같다).
"""

from __future__ import annotations

import argparse
import inspect
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import cv2
import numpy as np

from synthetic_scene import clean_scene, noisy_scene

HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = HERE / "outputs"
EXPECTED_ERRORS = (KeyError, IndexError, TypeError, ValueError, cv2.error)


# --- 1. 이미지는 NumPy 배열이다 (본문 02, 03절) ---
def image_type():
    image = clean_scene()
    return type(image).__name__


def image_shape():
    image = clean_scene()
    return image.shape


def image_dtype():
    image = clean_scene()
    return str(image.dtype)


def number_count():
    image = clean_scene()
    return image.size, image.shape[0] * image.shape[1]


def full_hd_pixels():
    width, height = 1920, 1080
    return width * height, width * height * 3


# --- 2. 좌표와 ROI (본문 05절) ---
def one_pixel():
    image = clean_scene()
    return image[100, 200].tolist()


def x_and_y_swapped():
    image = clean_scene()
    return image[600, 100].tolist()


def roi_shape():
    image = clean_scene()
    roi = image[75:390, 260:660]
    return roi.shape


def roi_shares_memory():
    image = clean_scene()
    roi = image[75:390, 260:660]
    roi[:] = 0
    return image[200, 450].tolist()


def roi_copy():
    image = clean_scene()
    roi = image[75:390, 260:660].copy()
    roi[:] = 0
    return image[200, 450].tolist()


# --- 3. BGR과 RGB (본문 04절) — 빨간 차체의 한 픽셀 ---
def red_body_in_bgr():
    image = clean_scene()
    return image[250, 450].tolist()


def converted_to_rgb():
    image = clean_scene()
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    return rgb[250, 450].tolist()


def reversed_channels():
    image = clean_scene()
    rgb = image[:, :, ::-1]
    return rgb[250, 450].tolist(), np.shares_memory(image, rgb)


def blue_looking_red():
    image = clean_scene()
    shown_as_rgb = image[250, 450]
    return {"R": int(shown_as_rgb[0]), "G": int(shown_as_rgb[1]), "B": int(shown_as_rgb[2])}


# --- 4. 흑백은 밝기 계산이다 (본문 07절) ---
def gray_shape():
    image = clean_scene()
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return gray.shape


def gray_of_pure_colors():
    pure = np.array([[[0, 0, 255], [0, 255, 0], [255, 0, 0]]], dtype=np.uint8)
    return cv2.cvtColor(pure, cv2.COLOR_BGR2GRAY).tolist()


def red_and_green_in_gray():
    image = clean_scene()
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return int(gray[250, 450]), int(gray[190, 140])


def channel_average_is_different():
    image = clean_scene()
    return round(float(image[250, 450].mean()), 1), round(float(image[190, 140].mean()), 1)


# --- 5. 크기를 바꾸면 (본문 06절) ---
def lecture_resize():
    image = clean_scene()
    small = cv2.resize(image, (370, 250), interpolation=cv2.INTER_AREA)
    return small.shape


def resize_argument_order():
    image = clean_scene()
    small = cv2.resize(image, (250, 370), interpolation=cv2.INTER_AREA)
    return small.shape


def pixel_ratio():
    image = clean_scene()
    small = cv2.resize(image, (370, 250), interpolation=cv2.INTER_AREA)
    return round(small.shape[0] * small.shape[1] / (image.shape[0] * image.shape[1]), 4)


def small_dot_after_resize():
    image = clean_scene()
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (185, 125), interpolation=cv2.INTER_AREA)
    return int(gray[415:430, 95:110].max()), int(small[103:108, 23:28].max())


def thin_line_after_resize():
    image = clean_scene()
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (185, 125), interpolation=cv2.INTER_AREA)
    return int(gray[470, 100]), int(small[115:120, 25].min())


# --- 6. uint8 덧셈과 뺄셈 (본문 09절) ---
def numpy_wraps():
    pixel = np.array([[250]], dtype=np.uint8)
    return (pixel + np.uint8(10)).tolist()


def opencv_saturates():
    pixel = np.array([[250]], dtype=np.uint8)
    return cv2.add(pixel, np.array([[10]], dtype=np.uint8)).tolist()


def numpy_subtract_wraps():
    pixel = np.array([[5]], dtype=np.uint8)
    return (pixel - np.uint8(10)).tolist()


def opencv_subtract_saturates():
    pixel = np.array([[5]], dtype=np.uint8)
    return cv2.subtract(pixel, np.array([[10]], dtype=np.uint8)).tolist()


def wider_type_then_clip():
    pixel = np.array([[250]], dtype=np.uint8)
    brighter = np.clip(pixel.astype(np.int16) + 10, 0, 255).astype(np.uint8)
    return brighter.tolist(), str(brighter.dtype)


def python_int_to_uint8_array():
    pixel = np.array([[250]], dtype=np.uint8)
    return (pixel + 10).tolist()


# --- 7. 히스토그램과 이진화 (본문 08, 10절) ---
def histogram_shape():
    image = clean_scene()
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
    return hist.shape, str(hist.dtype)


def histogram_total():
    image = clean_scene()
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
    return int(hist.sum()), gray.size


def histogram_has_no_position():
    left_dark = np.array([[0, 0, 255, 255]], dtype=np.uint8)
    right_dark = np.array([[255, 255, 0, 0]], dtype=np.uint8)
    same = np.array_equal(cv2.calcHist([left_dark], [0], None, [256], [0, 256]),
                          cv2.calcHist([right_dark], [0], None, [256], [0, 256]))
    return same, np.array_equal(left_dark, right_dark)


def threshold_is_strict():
    gray = np.array([[124, 125, 126]], dtype=np.uint8)
    _, binary = cv2.threshold(gray, 125, 255, cv2.THRESH_BINARY)
    return binary.tolist()


def threshold_on_color_image():
    image = clean_scene()
    _, binary = cv2.threshold(image, 125, 255, cv2.THRESH_BINARY)
    return binary.shape, binary[250, 450].tolist()


def noisy_pixel_differs():
    clean, noisy = clean_scene(), noisy_scene()
    return clean[250, 450].tolist(), noisy[250, 450].tolist()


@dataclass(frozen=True)
class Snippet:
    run: Callable[[], object]

    @property
    def body_lines(self) -> list[str]:
        """함수의 본문을 그대로 읽어 보여 준다. 마지막 `return X`는 `? X`로 바꿔 '이 값은?'이라는 뜻으로 쓴다."""
        source_lines = inspect.getsource(self.run).splitlines()
        body = textwrap.dedent("\n".join(source_lines[1:])).splitlines()
        body[-1] = "? " + body[-1].removeprefix("return ")
        return body


SECTIONS: dict[int, tuple[str, tuple[Snippet, ...]]] = {
    1: ("이미지는 NumPy 배열이다 (본문 02, 03절)", tuple(map(Snippet, (
        image_type, image_shape, image_dtype, number_count, full_hd_pixels)))),
    2: ("좌표와 ROI: image[y, x] (본문 05절)", tuple(map(Snippet, (
        one_pixel, x_and_y_swapped, roi_shape, roi_shares_memory, roi_copy)))),
    3: ("BGR과 RGB (본문 04절) — image[250, 450] (x=450, y=250)은 빨간 차체 안이다", tuple(map(Snippet, (
        red_body_in_bgr, converted_to_rgb, reversed_channels, blue_looking_red)))),
    4: ("흑백은 밝기 계산이다 (본문 07절) — image[190, 140] (x=140, y=190)은 초록 표지 안이다", tuple(map(Snippet, (
        gray_shape, gray_of_pure_colors, red_and_green_in_gray, channel_average_is_different)))),
    5: ("크기를 바꾸면 (본문 06절) — 흰 점은 x 100~102, y 420~422, 가는 선은 y=470", tuple(map(Snippet, (
        lecture_resize, resize_argument_order, pixel_ratio, small_dot_after_resize, thin_line_after_resize)))),
    6: ("uint8 덧셈과 뺄셈 (본문 09절)", tuple(map(Snippet, (
        numpy_wraps, opencv_saturates, numpy_subtract_wraps, opencv_subtract_saturates, wider_type_then_clip,
        python_int_to_uint8_array)))),
    7: ("히스토그램과 이진화 (본문 08, 10절)", tuple(map(Snippet, (
        histogram_shape, histogram_total, histogram_has_no_position, threshold_is_strict, threshold_on_color_image,
        noisy_pixel_differs)))),
}


@dataclass(frozen=True)
class Outcome:
    value_text: str      # 결과의 repr, 오류면 빈 문자열
    type_name: str       # 결과의 자료형 이름, 오류면 오류 이름
    error_message: str   # 오류가 없으면 빈 문자열

    @property
    def is_error(self) -> bool:
        return bool(self.error_message)


def _public_error_name(error: BaseException) -> str:
    """OpenCV의 오류는 cv2.error로, 라이브러리 내부 예외는 학습자가 아는 Python 기본 예외 이름으로 보여 준다."""
    if isinstance(error, cv2.error):
        return "cv2.error"
    return next(kind.__name__ for kind in type(error).__mro__ if kind.__module__ == "builtins")


def run_snippet(snippet: Snippet) -> Outcome:
    try:
        value = snippet.run()
    except EXPECTED_ERRORS as error:
        first_line = (str(error).strip().splitlines() or [type(error).__name__])[-1]
        return Outcome("", _public_error_name(error), first_line)
    return Outcome(repr(value), type(value).__name__, "")


def _selected(section: int | None) -> list[int]:
    if section is None:
        return sorted(SECTIONS)
    if section not in SECTIONS:
        raise ValueError(f"구역은 {min(SECTIONS)}~{max(SECTIONS)}만 있다")
    return [section]


def format_predict(section: int | None) -> str:
    lines = []
    for number in _selected(section):
        title, snippets = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, snippet in enumerate(snippets, 1):
            body = snippet.body_lines
            lines.append(f"  {number}-{index:<3} {body[0]}")
            lines += [f"        {line}" for line in body[1:]]
    lines.append("\n? 줄의 값(또는 오류 이름)을 먼저 적은 뒤 reveal을 실행한다.")
    return "\n".join(lines)


def format_reveal(section: int | None) -> str:
    lines = []
    for number in _selected(section):
        title, snippets = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, snippet in enumerate(snippets, 1):
            outcome = run_snippet(snippet)
            result = (f"오류 {outcome.type_name}: {outcome.error_message}" if outcome.is_error
                      else f"{outcome.value_text}  ({outcome.type_name})")
            lines.append(f"  {number}-{index:<3} {snippet.body_lines[-1]}\n        → {result}")
    return "\n".join(lines)


def save_scenes(output: Path) -> str:
    output.mkdir(parents=True, exist_ok=True)
    saved = []
    for name, image in (("scene_clean.png", clean_scene()), ("scene_noisy.png", noisy_scene()),
                        ("scene_shown_as_rgb_by_mistake.png", clean_scene()[:, :, ::-1])):
        path = output / name
        if not cv2.imwrite(str(path), image):
            raise ValueError(f"저장하지 못했다: {path}")
        saved.append(f"  저장: {path}")
    return "\n".join(["장면 (cv2.imwrite는 배열을 BGR로 해석한다):", *saved,
                      "scene_shown_as_rgb_by_mistake.png는 BGR 배열을 RGB로 착각했을 때 보이는 색이다"])


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="이미지 배열 예측과 확인")
    commands = parser.add_subparsers(dest="command_name", required=True)
    for name in ("predict", "reveal"):
        commands.add_parser(name).add_argument("--section", type=int)
    commands.add_parser("save").add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "save":
            print(save_scenes(options.output))
        elif options.command_name == "predict":
            print(format_predict(options.section))
        else:
            print(format_reveal(options.section))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
