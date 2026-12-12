"""Lab 1: 그래프를 그리기 전의 전처리를 예측하고 확인한다 — 원본 보존, 결측, 보간, 시간 점검, 대표값, 이동평균, 히스토그램 구간 (본문 05~09, 13, 14, 17절).

명령:
  predict [--section N]   : 짧은 코드만 보여 준다. 마지막 줄(?)의 값이나 오류 이름을 worksheet에 먼저 적는다
  reveal [--section N]    : 같은 코드의 실제 값, 자료형, 오류를 보여 준다

코드는 이 파일의 함수에 미리 적어 둔 것만 실행한다. 화면에 보이는 코드는 그 함수의 본문을 그대로 읽은 것이다.
측정값은 본문과 같은 설명용 가상 데이터다.
"""

from __future__ import annotations

import argparse
import inspect
import sys
import textwrap
from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np
import pandas as pd

EXPECTED_ERRORS = (KeyError, IndexError, TypeError, ValueError)

LECTURE_RAW_TEMP = ("23.4", "23.6", "오류", "23.8", "24.1", "24.0",
                    "24.2", "38.7", "24.3", "24.1", "24.0", "23.9")   # 본문 01, 20절 (10:00부터 1분 간격)


def lecture_record() -> pd.DataFrame:
    """본문 20절의 표: timestamp와 temp_raw (원본 글자)."""
    return pd.DataFrame({
        "timestamp": pd.date_range("2026-12-01 10:00", periods=len(LECTURE_RAW_TEMP), freq="min"),
        "temp_raw": list(LECTURE_RAW_TEMP),
    })


# --- 1. 원본과 계산용 열 (본문 05, 07절) ---
def raw_column_is_numeric():
    raw = pd.Series(["23.4", "23.6", "오류", "23.8"])
    return pd.api.types.is_numeric_dtype(raw)


def coerce_to_numbers():
    raw = pd.Series(["23.4", "23.6", "오류", "23.8"])
    return pd.to_numeric(raw, errors="coerce").tolist()


def numbers_without_coerce():
    raw = pd.Series(["23.4", "23.6", "오류", "23.8"])
    return pd.to_numeric(raw).tolist()


def text_error_is_not_missing():
    raw = pd.Series(["23.4", "23.6", "오류", "23.8"])
    return int(raw.isna().sum())


def original_is_kept():
    df = pd.DataFrame({"temp_raw": ["23.4", "23.6", "오류", "23.8"]})
    df["temp_C"] = pd.to_numeric(df["temp_raw"], errors="coerce")
    return df.loc[2].tolist()


# --- 2. 결측값은 0이 아니다 (본문 08절) ---
def fill_zero_list():
    s = pd.Series([23.4, 23.6, None, 23.8])
    return s.fillna(0).tolist()


def minimum_after_fill_zero():
    s = pd.Series([23.4, 23.6, None, 23.8])
    return s.min(), s.fillna(0).min()


def mean_after_fill_zero():
    s = pd.Series([23.4, 23.6, None, 23.8])
    return round(s.mean(), 2), round(s.fillna(0).mean(), 2)


# --- 3. 보간은 추정이다 (본문 09절) ---
def lecture_interpolate():
    s = pd.Series([23.4, 23.6, None, 23.8])
    return s.interpolate(limit=1, limit_area="inside").round(2).tolist()


def limit_on_a_longer_gap():
    s = pd.Series([23.0, None, None, 24.0])
    return s.interpolate(limit=1, limit_area="inside").round(2).tolist()


def interpolate_at_the_end():
    s = pd.Series([None, 23.0, None, 24.0, None])
    return s.interpolate().tolist()


def interpolate_inside_only():
    s = pd.Series([None, 23.0, None, 24.0, None])
    return s.interpolate(limit_area="inside").tolist()


def interpolate_by_position():
    times = pd.to_datetime(["10:00", "10:01", "10:09", "10:10"], format="%H:%M")
    s = pd.Series([23.0, None, 25.0, 25.0], index=times)
    return s.interpolate().round(2).tolist()


def interpolate_by_time():
    times = pd.to_datetime(["10:00", "10:01", "10:09", "10:10"], format="%H:%M")
    s = pd.Series([23.0, None, 25.0, 25.0], index=times)
    return s.interpolate(method="time").round(2).tolist()


# --- 4. 시간 점검: 중복, 거꾸로, 간격 (본문 06, 11절) ---
def duplicated_times():
    times = pd.Series(pd.to_datetime(["10:00", "10:01", "10:01", "10:04", "10:03"], format="%H:%M"))
    return times.duplicated().tolist()


def minutes_between_records():
    times = pd.Series(pd.to_datetime(["10:00", "10:01", "10:01", "10:04", "10:03"], format="%H:%M"))
    return (times.diff().dt.total_seconds() / 60).tolist()


def sorted_times_index():
    times = pd.Series(pd.to_datetime(["10:00", "10:01", "10:01", "10:04", "10:03"], format="%H:%M"))
    return times.sort_values().index.tolist()


# --- 5. 평균과 중앙값 (본문 14절) — df = 본문 20절의 12행 ---
def count_and_length():
    df = lecture_record()
    df["temp_C"] = pd.to_numeric(df["temp_raw"], errors="coerce")
    return df["temp_C"].count(), len(df)


def lecture_mean_and_median():
    df = lecture_record()
    df["temp_C"] = pd.to_numeric(df["temp_raw"], errors="coerce")
    return round(df["temp_C"].mean(), 2), df["temp_C"].median()


def without_the_spike():
    df = lecture_record()
    df["temp_C"] = pd.to_numeric(df["temp_raw"], errors="coerce")
    kept = df["temp_C"][df["temp_C"] < 30]
    return round(kept.mean(), 2), kept.median()


def numpy_max_with_missing():
    df = lecture_record()
    df["temp_C"] = pd.to_numeric(df["temp_raw"], errors="coerce")
    return df["temp_C"].max(), np.max(df["temp_C"].to_numpy())


# --- 6. 이동평균은 급등을 줄이고 늦춘다 (본문 17절) ---
def lecture_rolling():
    s = pd.Series([23, 24, 22, 25, 24])
    return s.rolling(window=3, min_periods=1).mean().round(2).tolist()


def rolling_without_min_periods():
    s = pd.Series([23, 24, 22, 25, 24])
    return s.rolling(window=3).mean().round(2).tolist()


def spike_after_rolling():
    s = pd.Series([24.0, 24.0, 24.0, 38.7, 24.0, 24.0, 24.0])
    rolled = s.rolling(window=3).mean()
    return s.max(), round(rolled.max(), 2)


def where_the_peak_moves():
    s = pd.Series([24.0, 24.0, 24.0, 38.7, 24.0, 24.0, 24.0])
    rolled = s.rolling(window=3).mean()
    return int(s.idxmax()), rolled[rolled == rolled.max()].index.tolist()


def centered_rolling_peak():
    s = pd.Series([24.0, 24.0, 24.0, 38.7, 24.0, 24.0, 24.0])
    rolled = s.rolling(window=3, center=True).mean()
    return rolled[rolled == rolled.max()].index.tolist()


# --- 7. 히스토그램은 구간을 어떻게 나누느냐에 달렸다 (본문 13절) ---
def lecture_bins():
    temperature = [22.9, 23.1, 23.4, 23.6, 23.8, 24.0, 24.1, 24.5]
    counts, edges = np.histogram(temperature, bins=4)
    return counts.tolist()


def lecture_bin_edges():
    temperature = [22.9, 23.1, 23.4, 23.6, 23.8, 24.0, 24.1, 24.5]
    counts, edges = np.histogram(temperature, bins=4)
    return edges.round(2).tolist()


def whole_degree_bins():
    temperature = [22.9, 23.1, 23.4, 23.6, 23.8, 24.0, 24.1, 24.5]
    counts, edges = np.histogram(temperature, bins=[22, 23, 24, 25])
    return counts.tolist()


def histogram_with_missing():
    temperature = [22.9, 23.1, float("nan"), 23.6]
    counts, edges = np.histogram(temperature, bins=2)
    return counts.tolist()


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
    1: ("원본과 계산용 열 (본문 05, 07절)", tuple(map(Snippet, (
        raw_column_is_numeric, coerce_to_numbers, numbers_without_coerce, text_error_is_not_missing, original_is_kept)))),
    2: ("결측값은 0이 아니다 (본문 08절)", tuple(map(Snippet, (
        fill_zero_list, minimum_after_fill_zero, mean_after_fill_zero)))),
    3: ("보간은 추정이다 (본문 09절)", tuple(map(Snippet, (
        lecture_interpolate, limit_on_a_longer_gap, interpolate_at_the_end, interpolate_inside_only,
        interpolate_by_position, interpolate_by_time)))),
    4: ("시간 점검: 중복, 거꾸로, 간격 (본문 06, 11절)", tuple(map(Snippet, (
        duplicated_times, minutes_between_records, sorted_times_index)))),
    5: ("평균과 중앙값 (본문 14절) — lecture_record() = 본문 20절의 12행 (timestamp, temp_raw)", tuple(map(Snippet, (
        count_and_length, lecture_mean_and_median, without_the_spike, numpy_max_with_missing)))),
    6: ("이동평균은 급등을 줄이고 늦춘다 (본문 17절)", tuple(map(Snippet, (
        lecture_rolling, rolling_without_min_periods, spike_after_rolling, where_the_peak_moves, centered_rolling_peak)))),
    7: ("히스토그램은 구간을 어떻게 나누느냐에 달렸다 (본문 13절)", tuple(map(Snippet, (
        lecture_bins, lecture_bin_edges, whole_degree_bins, histogram_with_missing)))),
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
    """라이브러리 내부 예외는 학습자가 아는 Python 기본 예외 이름으로 보여 준다."""
    return next(kind.__name__ for kind in type(error).__mro__ if kind.__module__ == "builtins")


def run_snippet(snippet: Snippet) -> Outcome:
    try:
        value = snippet.run()
    except EXPECTED_ERRORS as error:
        return Outcome("", _public_error_name(error), str(error) or type(error).__name__)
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


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="전처리 예측과 확인")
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
