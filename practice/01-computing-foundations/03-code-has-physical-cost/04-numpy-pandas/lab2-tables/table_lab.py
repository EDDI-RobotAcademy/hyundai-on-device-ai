"""Lab 2: pandas 표를 예측하고 확인한다 — DataFrame, CSV, loc/iloc, 결측값, 평균과 중앙값, groupby, 이동평균 (본문 12~19절).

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
from io import StringIO
from typing import Callable, Sequence

import pandas as pd

EXPECTED_ERRORS = (KeyError, IndexError, TypeError, ValueError)

LECTURE_CSV = """time,sensor,temp_c
09:00,A,24.1
09:01,A,
09:02,B,오류
09:03,B,27.0
"""   # 본문 13절


def lecture_table() -> pd.DataFrame:
    """본문 14절의 표."""
    return pd.DataFrame({"sensor": ["A", "A", "B", "B"], "temp_c": [24, 35, 27, 43], "vibration": [0.2, 0.7, 0.3, 0.9]})


# --- 1. DataFrame과 Series (본문 12절) ---
def table_shape():
    df = lecture_table()
    return df.shape


def column_names():
    df = lecture_table()
    return df.columns.tolist()


def one_column_type():
    df = lecture_table()
    return type(df["temp_c"]).__name__


def two_columns_type():
    df = lecture_table()
    return type(df[["sensor", "temp_c"]]).__name__


def column_as_list():
    df = lecture_table()
    return df["temp_c"].tolist()


# --- 2. CSV를 읽었다고 계산할 수 있는 것은 아니다 (본문 13절) ---
def csv_values():
    df = pd.read_csv(StringIO(LECTURE_CSV))
    return df["temp_c"].tolist()


def csv_column_is_text():
    df = pd.read_csv(StringIO(LECTURE_CSV))
    return pd.api.types.is_numeric_dtype(df["temp_c"])


def csv_mean_of_text():
    df = pd.read_csv(StringIO(LECTURE_CSV))
    return df["temp_c"].mean()


def csv_missing_count():
    df = pd.read_csv(StringIO(LECTURE_CSV))
    return int(df["temp_c"].isna().sum())


def csv_without_error_text():
    clean = LECTURE_CSV.replace("오류", "26.5")
    df = pd.read_csv(StringIO(clean))
    return df["temp_c"].tolist()


# --- 3. loc와 iloc (본문 14절) ---
def iloc_by_position():
    df = lecture_table()
    return df.iloc[0, 1]


def loc_with_condition():
    df = lecture_table()
    return df.loc[df["temp_c"] >= 30, ["sensor", "temp_c"]].to_dict("list")


def filtered_index():
    df = lecture_table()
    hot = df[df["temp_c"] >= 30]
    return hot.index.tolist()


def loc_after_filter():
    df = lecture_table()
    hot = df[df["temp_c"] >= 30]
    return hot.loc[1, "temp_c"]


def iloc_after_filter():
    df = lecture_table()
    hot = df[df["temp_c"] >= 30]
    return hot.iloc[1]["temp_c"]


def loc_missing_label():
    df = lecture_table()
    hot = df[df["temp_c"] >= 30]
    return hot.loc[0, "temp_c"]


# --- 4. 결측값: 없는 값은 0이 아니다 (본문 15절) ---
def coerce_to_numbers():
    raw = pd.Series(["24.1", "오류", "25.3"])
    return pd.to_numeric(raw, errors="coerce").tolist()


def raise_on_text():
    raw = pd.Series(["24.1", "오류", "25.3"])
    return pd.to_numeric(raw).tolist()


def mean_skips_missing():
    values = pd.to_numeric(pd.Series(["24.1", "오류", "25.3"]), errors="coerce")
    return round(values.mean(), 2)


def mean_after_fill_zero():
    values = pd.to_numeric(pd.Series(["24.1", "오류", "25.3"]), errors="coerce")
    return round(values.fillna(0).mean(), 2)


def count_versus_length():
    values = pd.to_numeric(pd.Series(["24.1", "오류", "25.3"]), errors="coerce")
    return values.count(), len(values)


def missing_is_not_high():
    values = pd.to_numeric(pd.Series(["24.1", "오류", "73.2"]), errors="coerce")
    return (values >= 50).tolist()


# --- 5. 평균과 중앙값, 이상값 (본문 16, 19절) ---
def mean_and_median():
    values = pd.Series([27.0, 27.1, 27.4, 73.2])
    return round(values.mean(), 3), values.median()


def drop_the_largest():
    values = pd.Series([27.0, 27.1, 27.4, 73.2])
    kept = values[values < values.max()]
    return round(kept.mean(), 2), kept.median()


def median_of_even_count():
    values = pd.Series([1, 2, 3, 100])
    return values.median()


# --- 6. groupby: 서로 다른 센서를 섞지 않는다 (본문 17절) ---
def overall_mean():
    df = pd.DataFrame({"sensor": ["A", "A", "B", "B"], "temp_c": [24, 26, 30, 34]})
    return df["temp_c"].mean()


def mean_per_sensor():
    df = pd.DataFrame({"sensor": ["A", "A", "B", "B"], "temp_c": [24, 26, 30, 34]})
    return df.groupby("sensor")["temp_c"].mean().to_dict()


def size_versus_count():
    df = pd.DataFrame({"sensor": ["A", "A", "B"], "temp_c": [24.0, None, 30.0]})
    grouped = df.groupby("sensor")["temp_c"]
    return grouped.size().to_dict(), grouped.count().to_dict()


def unequal_groups():
    df = pd.DataFrame({"sensor": ["A", "A", "A", "B"], "temp_c": [20, 20, 20, 40]})
    return df["temp_c"].mean(), df.groupby("sensor")["temp_c"].mean().mean()


# --- 7. 시간에 따라: 이동평균 (본문 18절) ---
def rolling_mean():
    values = pd.Series([22, 23, 24, 42, 24, 23, 22])
    return values.rolling(window=3).mean().round(2).tolist()


def rolling_with_min_periods():
    values = pd.Series([22, 23, 24, 42, 24, 23, 22])
    return values.rolling(window=3, min_periods=1).mean().round(2).tolist()


def rolling_peak():
    values = pd.Series([22, 23, 24, 42, 24, 23, 22])
    return values.max(), values.rolling(window=3).mean().max().round(2)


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
    1: ("DataFrame과 Series (본문 12절) — df = 본문 14절의 표 (sensor, temp_c, vibration 4행)", tuple(map(Snippet, (
        table_shape, column_names, one_column_type, two_columns_type, column_as_list)))),
    2: ("CSV를 읽었다고 계산할 수 있는 것은 아니다 (본문 13절) — LECTURE_CSV = 본문 13절의 CSV", tuple(map(Snippet, (
        csv_values, csv_column_is_text, csv_mean_of_text, csv_missing_count, csv_without_error_text)))),
    3: ("loc와 iloc (본문 14절) — df = 본문 14절의 표", tuple(map(Snippet, (
        iloc_by_position, loc_with_condition, filtered_index, loc_after_filter, iloc_after_filter, loc_missing_label)))),
    4: ("결측값: 없는 값은 0이 아니다 (본문 15절)", tuple(map(Snippet, (
        coerce_to_numbers, raise_on_text, mean_skips_missing, mean_after_fill_zero, count_versus_length,
        missing_is_not_high)))),
    5: ("평균과 중앙값, 이상값 (본문 16, 19절)", tuple(map(Snippet, (
        mean_and_median, drop_the_largest, median_of_even_count)))),
    6: ("groupby: 서로 다른 센서를 섞지 않는다 (본문 17절)", tuple(map(Snippet, (
        overall_mean, mean_per_sensor, size_versus_count, unequal_groups)))),
    7: ("시간에 따라: 이동평균 (본문 18절)", tuple(map(Snippet, (
        rolling_mean, rolling_with_min_periods, rolling_peak)))),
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
    parser = argparse.ArgumentParser(description="pandas 표 예측과 확인")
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
