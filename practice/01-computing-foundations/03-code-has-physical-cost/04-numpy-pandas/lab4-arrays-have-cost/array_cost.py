"""Lab 4: 배열 연산의 비용을 잰다 — 벡터화, dtype, 복사, pandas 반복 (본문 06, 11, 22절).

명령:
  vectorize [--sizes 10,1000,1000000] : 같은 계산(값×2+1)을 Python list 반복과 NumPy 배열 연산으로 할 때, 원소 하나에 드는 시간
  dtype                               : 640×480 컬러 영상 한 장을 uint8, float32, float64로 둘 때의 바이트 수와 0~1로 바꾸는 시간
  copies [--size 1000000]             : 슬라이스(뷰), copy(), Boolean Mask가 메모리를 공유하는지와 걸리는 시간
  rows [--rows 100000]                : DataFrame에서 '50 이상인 행 수'를 행 반복(itertuples)과 열 연산으로 셀 때의 시간

측정값은 이 장비, 이 NumPy/pandas 버전에서의 값이다. 다른 장비와는 '몇 배'를 비교한다.
측정용 값은 정해진 seed로 만든 가상 데이터다.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np
import pandas as pd

MEASUREMENT_BUDGET_SECONDS = 0.2
REPEATS = 3
MAX_ELEMENTS = 10_000_000
MAX_ROWS = 1_000_000
FRAME_SHAPE = (480, 640, 3)   # 본문 22절
SEED = 4


def seconds_per_call(action: Callable[[], object], budget_seconds: float = MEASUREMENT_BUDGET_SECONDS) -> float:
    """action을 여러 번 실행해 한 번에 걸린 시간(초). 세 번 재어 가장 짧은 값을 쓴다."""
    calls = 1
    while True:
        started = time.perf_counter()
        for _ in range(calls):
            action()
        elapsed = time.perf_counter() - started
        if elapsed >= budget_seconds / REPEATS or calls >= 1_000_000:
            break
        calls *= 10 if elapsed < budget_seconds / REPEATS / 20 else 2
    best = elapsed / calls
    for _ in range(REPEATS - 1):
        started = time.perf_counter()
        for _ in range(calls):
            action()
        best = min(best, (time.perf_counter() - started) / calls)
    return best


def _time_text(seconds: float) -> str:
    if seconds < 1e-6:
        return f"{seconds * 1e9:.1f} ns"
    if seconds < 1e-3:
        return f"{seconds * 1e6:.1f} µs"
    return f"{seconds * 1e3:.2f} ms"


def _bytes_text(size: int) -> str:
    return f"{size:,} B ({size / 1e6:.2f} MB)"


# --- vectorize ---
@dataclass(frozen=True)
class VectorizeRow:
    size: int
    list_seconds: float
    array_seconds: float
    conversion_seconds: float   # list → 배열로 바꾸는 시간 (이미 배열이 아니라면 내야 하는 비용)


def measure_vectorize(sizes: Sequence[int]) -> list[VectorizeRow]:
    rows = []
    for size in sizes:
        if not 1 <= size <= MAX_ELEMENTS:
            raise ValueError(f"크기는 1~{MAX_ELEMENTS:,}")
        values = [float(number % 100) for number in range(size)]
        array = np.array(values)
        rows.append(VectorizeRow(
            size,
            seconds_per_call(lambda: [value * 2 + 1 for value in values]),
            seconds_per_call(lambda: array * 2 + 1),
            seconds_per_call(lambda: np.array(values)),
        ))
    return rows


def format_vectorize(rows: Sequence[VectorizeRow]) -> str:
    lines = ["같은 계산 (값×2+1), 원소 하나에 드는 시간",
             f"  {'원소 수':>10}{'list 반복':>14}{'NumPy 배열':>14}{'배열÷list':>11}{'list→배열 변환':>16}"]
    for row in rows:
        lines.append(f"  {row.size:>10,}{_time_text(row.list_seconds / row.size):>14}"
                     f"{_time_text(row.array_seconds / row.size):>14}{row.array_seconds / row.list_seconds:>11.2f}"
                     f"{_time_text(row.conversion_seconds / row.size):>16}")
    lines.append("\n'배열÷list'가 1보다 작으면 NumPy가 빠르다. 원소가 적으면 한 번 호출하는 고정 비용이 더 크다 (본문 06절)."
                 "\nlist를 받아 매번 배열로 바꾸면 그 변환 비용도 낸다.")
    return "\n".join(lines)


# --- dtype ---
@dataclass(frozen=True)
class DtypeRow:
    description: str
    data_bytes: int
    seconds: float


def measure_dtype() -> list[DtypeRow]:
    frame = np.random.default_rng(SEED).integers(0, 256, size=FRAME_SHAPE, dtype=np.uint8)
    normalized_float32 = frame.astype(np.float32) / np.float32(255)
    normalized_float64 = frame / 255
    return [
        DtypeRow("uint8 원본 (그대로 둠)", frame.nbytes, 0.0),
        DtypeRow("float32로 바꿔 0~1 (astype 후 나눗셈)", normalized_float32.nbytes,
                 seconds_per_call(lambda: frame.astype(np.float32) / np.float32(255))),
        DtypeRow("float64로 0~1 (frame / 255)", normalized_float64.nbytes, seconds_per_call(lambda: frame / 255)),
        DtypeRow("uint8 평균 (frame.mean())", frame.nbytes, seconds_per_call(frame.mean)),
        DtypeRow("float32 평균", normalized_float32.nbytes, seconds_per_call(normalized_float32.mean)),
    ]


def format_dtype(rows: Sequence[DtypeRow]) -> str:
    lines = [f"영상 한 장 {FRAME_SHAPE} ({np.prod(FRAME_SHAPE):,}개 원소)",
             f"  {'작업':<36}{'결과 데이터 크기':>24}{'시간':>12}"]
    for row in rows:
        lines.append(f"  {row.description:<36}{_bytes_text(row.data_bytes):>24}{_time_text(row.seconds) if row.seconds else '-':>12}")
    lines.append("\n같은 영상이 자료형에 따라 1배, 4배, 8배의 메모리를 쓴다. 30 FPS라면 1초에 이것을 30번 한다 (본문 22절)."
                 "\n크기는 원소 데이터만이다 (배열 객체와 중간 배열은 따로).")
    return "\n".join(lines)


# --- copies ---
@dataclass(frozen=True)
class CopyRow:
    description: str
    shares_memory: bool
    seconds: float


def measure_copies(size: int) -> list[CopyRow]:
    if not 10 <= size <= MAX_ELEMENTS:
        raise ValueError(f"크기는 10~{MAX_ELEMENTS:,}")
    values = np.random.default_rng(SEED).uniform(20.0, 40.0, size)
    half = size // 2
    mask = values >= 30
    return [
        CopyRow("values[:절반] (슬라이스)", np.shares_memory(values, values[:half]), seconds_per_call(lambda: values[:half])),
        CopyRow("values[:절반].copy()", np.shares_memory(values, values[:half].copy()),
                seconds_per_call(lambda: values[:half].copy())),
        CopyRow("values[values >= 30] (Boolean Mask)", np.shares_memory(values, values[mask]),
                seconds_per_call(lambda: values[values >= 30])),
        CopyRow("values * 2 + 1 (중간 배열 2개)", False, seconds_per_call(lambda: values * 2 + 1)),
    ]


def format_copies(rows: Sequence[CopyRow], size: int) -> str:
    lines = [f"float64 {size:,}개 ({_bytes_text(size * 8)})",
             f"  {'작업':<36}{'원본과 메모리 공유':>18}{'시간':>12}"]
    for row in rows:
        lines.append(f"  {row.description:<36}{'예' if row.shares_memory else '아니오':>18}{_time_text(row.seconds):>12}")
    lines.append("\n슬라이스는 복사하지 않고 원본을 가리킨다: 빠르지만, 고치면 원본도 바뀐다 (Lab 1 2구역)."
                 "\nBoolean Mask와 연산 결과는 새 배열이다: 원소 수에 비례하는 시간과 메모리가 든다.")
    return "\n".join(lines)


# --- rows ---
@dataclass(frozen=True)
class RowsCost:
    rows: int
    loop_seconds: float
    column_seconds: float
    loop_count: int
    column_count: int


def make_table(rows: int) -> pd.DataFrame:
    generator = np.random.default_rng(SEED)
    return pd.DataFrame({"sensor": generator.choice(["A", "B", "C"], size=rows),
                         "temp_c": generator.uniform(20.0, 60.0, size=rows)})


def count_by_loop(table: pd.DataFrame) -> int:
    count = 0
    for row in table.itertuples(index=False):
        if row.temp_c >= 50:
            count += 1
    return count


def count_by_column(table: pd.DataFrame) -> int:
    return int((table["temp_c"] >= 50).sum())


def measure_rows(rows: int) -> RowsCost:
    if not 1 <= rows <= MAX_ROWS:
        raise ValueError(f"행 수는 1~{MAX_ROWS:,}")
    table = make_table(rows)
    return RowsCost(rows, seconds_per_call(lambda: count_by_loop(table)), seconds_per_call(lambda: count_by_column(table)),
                    count_by_loop(table), count_by_column(table))


def format_rows(cost: RowsCost) -> str:
    return "\n".join([
        f"가상 기록 {cost.rows:,}행에서 temp_c ≥ 50인 행 수",
        f"  행마다 반복 (itertuples)    {_time_text(cost.loop_seconds):>12}   결과 {cost.loop_count:,}",
        f"  열 연산 ((df.temp_c >= 50).sum())  {_time_text(cost.column_seconds):>12}   결과 {cost.column_count:,}",
        f"  열 연산이 {cost.loop_seconds / cost.column_seconds:,.0f}배 빠르다",
        "\n결과는 같다. 열 전체에 한 번 연산하면 반복은 NumPy 안에서 일어난다 (본문 06, 20절).",
    ])


def _parse_sizes(text: str) -> list[int]:
    try:
        sizes = [int(part) for part in text.split(",") if part.strip()]
    except ValueError as error:
        raise ValueError(f"크기는 쉼표로 구분한 정수: {text!r}") from error
    if not sizes or len(sizes) > 6:
        raise ValueError("크기는 1~6개")
    return sizes


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="배열 연산의 비용 측정")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("vectorize").add_argument("--sizes", default="10,1000,1000000")
    commands.add_parser("dtype")
    commands.add_parser("copies").add_argument("--size", type=int, default=1_000_000)
    commands.add_parser("rows").add_argument("--rows", type=int, default=100_000)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "vectorize":
            print(format_vectorize(measure_vectorize(_parse_sizes(options.sizes))))
        elif options.command_name == "dtype":
            print(format_dtype(measure_dtype()))
        elif options.command_name == "copies":
            print(format_copies(measure_copies(options.size), options.size))
        else:
            print(format_rows(measure_rows(options.rows)))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
