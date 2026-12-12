"""Lab 1: NumPy 배열을 예측하고 확인한다 — 모양, 인덱스, 연산, axis, Boolean Mask, 브로드캐스팅, dtype (본문 02~11절).

명령:
  predict [--section N]   : 짧은 코드만 보여 준다. 마지막 줄(?)의 값이나 오류 이름을 worksheet에 먼저 적는다
  reveal [--section N]    : 같은 코드의 실제 값, 자료형(배열이면 shape와 dtype), 오류를 보여 준다

코드는 이 파일의 함수에 미리 적어 둔 것만 실행한다. 화면에 보이는 코드는 그 함수의 본문을 그대로 읽은 것이다.
온도 값은 본문과 같은 설명용 가상 데이터다.
"""

from __future__ import annotations

import argparse
import inspect
import sys
import textwrap
from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np

EXPECTED_ERRORS = (IndexError, OverflowError, TypeError, ValueError)


# --- 1. 배열의 모양: ndim, shape, size, dtype (본문 03, 04절) ---
def shape_of_table():
    values = np.array([[12, 15, 18], [22, 25, 28]])
    return values.shape


def ndim_of_table():
    values = np.array([[12, 15, 18], [22, 25, 28]])
    return values.ndim


def size_of_table():
    values = np.array([[12, 15, 18], [22, 25, 28]])
    return values.size


def shape_of_one_row():
    temperatures = np.zeros(10)
    return temperatures.shape


def shape_of_color_image():
    image = np.zeros((480, 640, 3), dtype=np.uint8)
    return image.shape, image.size


def dtype_of_decimals():
    temperatures = np.array([23.4, 24.1, 25.0])
    return temperatures.dtype


def ragged_rows():
    values = np.array([[1, 2, 3], [4, 5]])
    return values.shape


def text_mixed_in():
    readings = np.array([24, "오류", 25])
    return readings


# --- 2. 인덱스와 슬라이스 (본문 05절) ---
def first_item():
    a = np.array([10, 20, 30, 40, 50])
    return a[0]


def slice_items():
    a = np.array([10, 20, 30, 40, 50])
    return a[1:4]


def row_and_column():
    matrix = np.array([[12, 15, 18], [22, 25, 28]])
    return matrix[1, 2]


def whole_row():
    matrix = np.array([[12, 15, 18], [22, 25, 28]])
    return matrix[1]


def whole_column():
    matrix = np.array([[12, 15, 18], [22, 25, 28]])
    return matrix[:, 1]


def index_out_of_range():
    a = np.array([10, 20, 30, 40, 50])
    return a[5]


def slice_shares_memory():
    a = np.array([10, 20, 30, 40, 50])
    part = a[1:4]
    part[0] = 99
    return a


def copy_does_not_share():
    a = np.array([10, 20, 30, 40, 50])
    part = a[1:4].copy()
    part[0] = 99
    return a


# --- 3. 리스트와 배열의 연산 (본문 02, 06절) ---
def list_times_two():
    numbers = [20, 21, 22]
    return numbers * 2


def array_times_two():
    numbers = np.array([20, 21, 22])
    return numbers * 2


def list_plus_list():
    return [20, 21] + [1, 2]


def array_plus_array():
    return np.array([20, 21]) + np.array([1, 2])


def text_plus_text():
    return "24.1" + "25.3"


def text_array_plus_number():
    readings = np.array(["24.1", "25.3"])
    return readings + 1


def convert_then_average():
    readings = np.array(["24.1", "25.3"])
    return readings.astype(float).mean()


def divide_integers():
    return np.array([1, 2, 3]) / 2


# --- 4. 요약과 axis (본문 07, 08절) ---
def mean_of_readings():
    readings = np.array([20.0, 22.0, 24.0, 26.0])
    return readings.mean()


def same_mean_different_spread():
    steady = np.array([24, 24, 24])
    swinging = np.array([14, 24, 34])
    return steady.mean(), swinging.mean(), steady.std(), swinging.std()


def mean_along_axis_zero():
    readings = np.array([[22, 24, 26], [30, 32, 34]])
    return readings.mean(axis=0)


def mean_along_axis_one():
    readings = np.array([[22, 24, 26], [30, 32, 34]])
    return readings.mean(axis=1)


def shape_after_reduce():
    readings = np.zeros((4, 100))
    return readings.mean(axis=1).shape


def mean_with_missing():
    readings = np.array([24.1, np.nan, 25.3])
    return readings.mean()


def nanmean_skips_missing():
    readings = np.array([24.1, np.nan, 25.3])
    return round(float(np.nanmean(readings)), 1)


# --- 5. Boolean Mask (본문 09절) ---
def make_mask():
    readings = np.array([24, 31, 26, 38, 29])
    return readings >= 30


def apply_mask():
    readings = np.array([24, 31, 26, 38, 29])
    return readings[readings >= 30]


def count_with_mask():
    readings = np.array([24, 31, 26, 38, 29])
    return (readings >= 30).sum()


def two_conditions():
    readings = np.array([24, 31, 26, 38, 29])
    return readings[(readings >= 25) & (readings < 30)]


def two_conditions_with_and():
    readings = np.array([24, 31, 26, 38, 29])
    return readings[readings >= 25 and readings < 30]


def compare_missing():
    readings = np.array([24, np.nan, 38])
    return readings >= 30


# --- 6. 브로드캐스팅 (본문 10절) ---
def add_row_to_matrix():
    matrix = np.array([[10, 20, 30], [40, 50, 60]])
    return matrix + np.array([1, 2, 3])


def add_wrong_length():
    matrix = np.array([[10, 20, 30], [40, 50, 60]])
    return matrix + np.array([1, 2])


def add_column_to_matrix():
    matrix = np.array([[10, 20, 30], [40, 50, 60]])
    per_row = np.array([1, 2])
    return matrix + per_row[:, np.newaxis]


def square_matrix_trap():
    square = np.array([[10, 20, 30], [40, 50, 60], [70, 80, 90]])
    per_row = np.array([1, 2, 3])
    return square + per_row


# --- 7. dtype: 저장 방식도 비용이다 (본문 11, 22절) ---
def bytes_of_int32():
    values = np.array([1, 2, 3], dtype=np.int32)
    return values.nbytes


def bytes_of_default_int():
    values = np.array([1, 2, 3])
    return values.dtype, values.nbytes


def bytes_of_frame():
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    return frame.nbytes, frame.astype(np.float32).nbytes


def uint8_wraps_around():
    pixels = np.array([200], dtype=np.uint8)
    return pixels + pixels


def uint8_out_of_range():
    return np.array([300], dtype=np.uint8)


def integer_array_drops_decimals():
    counts = np.array([1, 2, 3])
    counts[0] = 2.7
    return counts


def float32_precision():
    return float(np.float32(0.1)), float(np.float32(16_777_217.0))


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
    1: ("배열의 모양: ndim, shape, size, dtype (본문 03, 04절)", tuple(map(Snippet, (
        shape_of_table, ndim_of_table, size_of_table, shape_of_one_row, shape_of_color_image, dtype_of_decimals,
        ragged_rows, text_mixed_in)))),
    2: ("인덱스와 슬라이스 (본문 05절)", tuple(map(Snippet, (
        first_item, slice_items, row_and_column, whole_row, whole_column, index_out_of_range, slice_shares_memory,
        copy_does_not_share)))),
    3: ("리스트와 배열의 연산 (본문 02, 06절)", tuple(map(Snippet, (
        list_times_two, array_times_two, list_plus_list, array_plus_array, text_plus_text, text_array_plus_number,
        convert_then_average, divide_integers)))),
    4: ("요약과 axis (본문 07, 08절)", tuple(map(Snippet, (
        mean_of_readings, same_mean_different_spread, mean_along_axis_zero, mean_along_axis_one, shape_after_reduce,
        mean_with_missing, nanmean_skips_missing)))),
    5: ("Boolean Mask (본문 09절)", tuple(map(Snippet, (
        make_mask, apply_mask, count_with_mask, two_conditions, two_conditions_with_and, compare_missing)))),
    6: ("브로드캐스팅 (본문 10절)", tuple(map(Snippet, (
        add_row_to_matrix, add_wrong_length, add_column_to_matrix, square_matrix_trap)))),
    7: ("dtype: 저장 방식도 비용이다 (본문 11, 22절)", tuple(map(Snippet, (
        bytes_of_int32, bytes_of_default_int, bytes_of_frame, uint8_wraps_around, uint8_out_of_range,
        integer_array_drops_decimals, float32_precision)))),
}


@dataclass(frozen=True)
class Outcome:
    value_text: str      # 결과의 repr, 오류면 빈 문자열
    type_text: str       # 자료형 이름(배열이면 shape, dtype 포함), 오류면 오류 이름
    error_message: str   # 오류가 없으면 빈 문자열

    @property
    def is_error(self) -> bool:
        return bool(self.error_message)


def _public_error_name(error: BaseException) -> str:
    """NumPy 내부 예외(UFuncTypeError 등)는 학습자가 아는 Python 기본 예외 이름으로 보여 준다."""
    return next(kind.__name__ for kind in type(error).__mro__ if kind.__module__ == "builtins")


def _type_text(value: object) -> str:
    if isinstance(value, np.ndarray):
        return f"ndarray, shape {value.shape}, dtype {value.dtype}"
    return type(value).__name__


def run_snippet(snippet: Snippet) -> Outcome:
    try:
        value = snippet.run()
    except EXPECTED_ERRORS as error:
        return Outcome("", _public_error_name(error), str(error) or type(error).__name__)
    return Outcome(" ".join(repr(value).split()), _type_text(value), "")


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
    lines.append("\n? 줄의 값(또는 오류 이름)을 먼저 적은 뒤 reveal을 실행한다. 배열이면 모양(shape)도 적는다.")
    return "\n".join(lines)


def format_reveal(section: int | None) -> str:
    lines = []
    for number in _selected(section):
        title, snippets = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, snippet in enumerate(snippets, 1):
            outcome = run_snippet(snippet)
            if outcome.is_error:
                lines.append(f"  {number}-{index:<3} {snippet.body_lines[-1]}\n        → 오류 {outcome.type_text}: {outcome.error_message}")
            else:
                lines.append(f"  {number}-{index:<3} {snippet.body_lines[-1]}\n        → {outcome.value_text}  ({outcome.type_text})")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NumPy 배열 예측과 확인")
    commands = parser.add_subparsers(dest="command_name", required=True)
    for name in ("predict", "reveal"):
        commands.add_parser(name).add_argument("--section", type=int)
    options = parser.parse_args(arguments)
    try:
        print(format_predict(options.section) if options.command_name == "predict" else format_reveal(options.section))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
