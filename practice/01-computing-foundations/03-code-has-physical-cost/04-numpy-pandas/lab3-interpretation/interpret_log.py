"""Lab 3: 한 시간치 센서 기록에서 무엇이 사실이고 무엇이 아직 모르는 것인지 가른다 (본문 15~19, 21절).

명령 (모두 factory_log.csv와 sensors.csv를 읽는다. --log, --sensors로 다른 파일을 줄 수 있다):
  quality                          : 센서마다 행 수, 숫자로 쓸 수 있는 값, 빈 칸, 변환 실패, 기록 사이의 가장 긴 간격
  summary [--celsius]              : 전체를 섞은 평균과 센서별 개수·평균·중앙값·최댓값·50 이상 개수
                                     --celsius: sensors.csv의 단위를 보고 화씨를 섭씨로 바꾼 뒤 계산
  missing                          : 결측을 빼고 / 0으로 채우고 / 앞의 값으로 채운 평균 비교
  outlier --sensor B [--distance 10]: 중앙값에서 distance 이상 떨어진 값과 그 앞뒤 값
  rolling --sensor A [--window 3] [--start 09:40] [--end 09:59]
                                   : 원래 값, 최근 N개 관측의 이동평균, 최근 N분의 이동평균, 앞 기록과의 간격
  generate [--output 경로]          : factory_log.csv를 다시 만든다 (같은 seed면 같은 내용)

factory_log.csv는 프로그래밍 교육을 위한 **가상 기록**이다. 50℃는 '확인 대상' 조건일 뿐 실제 설비의 안전 기준이 아니다.
"""

from __future__ import annotations

import argparse
import csv
import io
import random
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Sequence

import pandas as pd

HERE = Path(__file__).resolve().parent
DEFAULT_LOG = HERE / "factory_log.csv"
DEFAULT_SENSORS = HERE / "sensors.csv"

CHECK_LIMIT_CELSIUS = 50.0          # 본문 21절의 '확인 대상' 조건 (안전 기준이 아니다)
LOG_COLUMNS = ("time", "sensor", "raw_temp")
SENSOR_COLUMNS = ("sensor", "location", "unit")
UNITS = ("celsius", "fahrenheit")
MAX_LOG_BYTES = 5_000_000
WINDOW_RANGE = (2, 30)

# --- 가상 기록 만들기 ---
SEED = 2026
START = datetime(2026, 3, 2, 9, 0)
MINUTES = 60
A_TEXT_ERRORS = (12, 13, 37)        # "오류"가 기록된 분
A_BLANKS = (20, 51)                 # 값이 비어 있는 분
B_SPIKE_MINUTE = 30                 # 한 번만 튄 값
B_SPIKE_VALUE = "73.2"
B_GAP = range(40, 50)               # 기록 자체가 없는 분 (전송 끊김)
A_RISE_FROM = 45                    # 이 분부터 1분에 0.5℃씩 오른다


def generate_rows(seed: int = SEED) -> list[tuple[str, str, str]]:
    """A(1라인, 섭씨), B(2라인, 섭씨), C(1라인, 화씨: A와 같은 곳)의 1분 간격 기록. random.Random만 써서 버전이 달라도 같다."""
    generator = random.Random(seed)
    rows = []
    for minute in range(MINUTES):
        time_text = (START + timedelta(minutes=minute)).strftime("%Y-%m-%d %H:%M")
        line_one_celsius = 24.3 + max(0, minute - A_RISE_FROM + 1) * 0.5
        a_value = line_one_celsius + generator.uniform(-0.3, 0.3)
        a_text = "오류" if minute in A_TEXT_ERRORS else "" if minute in A_BLANKS else f"{a_value:.1f}"
        rows.append((time_text, "A", a_text))
        b_value = 27.2 + generator.uniform(-0.3, 0.3)
        if minute not in B_GAP:
            rows.append((time_text, "B", B_SPIKE_VALUE if minute == B_SPIKE_MINUTE else f"{b_value:.1f}"))
        c_fahrenheit = (line_one_celsius + generator.uniform(-0.3, 0.3)) * 9 / 5 + 32
        rows.append((time_text, "C", f"{c_fahrenheit:.1f}"))
    return rows


def generated_csv_text(seed: int = SEED) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(LOG_COLUMNS)
    writer.writerows(generate_rows(seed))
    return buffer.getvalue()


# --- 읽기와 검증 ---
def _read_csv_text(path: Path) -> str:
    if not path.is_file():
        raise ValueError(f"파일이 없다: {path}")
    if path.stat().st_size > MAX_LOG_BYTES:
        raise ValueError(f"파일이 너무 크다 (최대 {MAX_LOG_BYTES:,}바이트): {path}")
    return path.read_text(encoding="utf-8")


def _require_columns(table: pd.DataFrame, columns: tuple[str, ...], path: Path) -> None:
    missing = [column for column in columns if column not in table.columns]
    if missing:
        raise ValueError(f"{path.name}에 열이 없다: {', '.join(missing)} (필요한 열: {', '.join(columns)})")


def load_log(path: Path = DEFAULT_LOG) -> pd.DataFrame:
    """time, sensor, raw_temp를 글자로 읽고, timestamp와 temp_value(숫자, 변환 실패는 NaN)를 더한다. 원래 열은 그대로 둔다."""
    log = pd.read_csv(io.StringIO(_read_csv_text(path)), dtype=str)
    _require_columns(log, LOG_COLUMNS, path)
    timestamps = pd.to_datetime(log["time"], format="%Y-%m-%d %H:%M", errors="coerce")
    if timestamps.isna().any():
        first_bad = log.loc[timestamps.isna(), "time"].iloc[0]
        raise ValueError(f"{path.name}: 시간 형식이 'YYYY-MM-DD HH:MM'이 아니다: {first_bad!r}")
    return log.assign(timestamp=timestamps, temp_value=pd.to_numeric(log["raw_temp"], errors="coerce"))


def load_units(path: Path = DEFAULT_SENSORS) -> dict[str, str]:
    sensors = pd.read_csv(io.StringIO(_read_csv_text(path)), dtype=str)
    _require_columns(sensors, SENSOR_COLUMNS, path)
    unknown = sorted(set(sensors["unit"]) - set(UNITS))
    if unknown:
        raise ValueError(f"{path.name}: 알 수 없는 단위 {unknown} (가능: {', '.join(UNITS)})")
    return dict(zip(sensors["sensor"], sensors["unit"]))


def to_celsius(log: pd.DataFrame, units: dict[str, str]) -> pd.DataFrame:
    """temp_value를 센서 단위에 맞춰 섭씨로 바꾼 새 표. 단위를 모르는 센서가 있으면 추측하지 않고 거절한다."""
    unknown = sorted(set(log["sensor"]) - set(units))
    if unknown:
        raise ValueError(f"sensors.csv에 단위가 없는 센서: {unknown}")
    is_fahrenheit = log["sensor"].map(units) == "fahrenheit"
    converted = log["temp_value"].where(~is_fahrenheit, (log["temp_value"] - 32) * 5 / 9)
    return log.assign(temp_value=converted)


# --- 분석 ---
def quality_table(log: pd.DataFrame) -> pd.DataFrame:
    is_blank = log["raw_temp"].isna()
    is_unparsed = ~is_blank & log["temp_value"].isna()
    gaps = log.groupby("sensor")["timestamp"].diff().dt.total_seconds() / 60
    return pd.DataFrame({
        "rows": log.groupby("sensor").size(),
        "numeric": log.groupby("sensor")["temp_value"].count(),
        "blank": is_blank.groupby(log["sensor"]).sum(),
        "unparsed": is_unparsed.groupby(log["sensor"]).sum(),
        "largest_gap_minutes": gaps.groupby(log["sensor"]).max(),
    })


def unparsed_examples(log: pd.DataFrame) -> pd.DataFrame:
    return log.loc[log["raw_temp"].notna() & log["temp_value"].isna(), ["time", "sensor", "raw_temp"]]


@dataclass(frozen=True)
class OverallSummary:
    count: int
    mean: float
    median: float


def overall_summary(log: pd.DataFrame) -> OverallSummary:
    values = log["temp_value"]
    return OverallSummary(int(values.count()), float(values.mean()), float(values.median()))


def summary_table(log: pd.DataFrame) -> pd.DataFrame:
    grouped = log.groupby("sensor")["temp_value"]
    table = grouped.agg(["count", "mean", "median", "max"])
    table["at_or_above_limit"] = (log["temp_value"] >= CHECK_LIMIT_CELSIUS).groupby(log["sensor"]).sum()
    return table


def missing_policies(log: pd.DataFrame) -> pd.DataFrame:
    """결측을 다루는 세 방법의 센서별 평균. 앞의 값으로 채우기는 시간 순서로 같은 센서 안에서만 한다."""
    grouped = log.groupby("sensor")["temp_value"]
    return pd.DataFrame({
        "skip_missing": grouped.mean(),
        "fill_zero": log["temp_value"].fillna(0).groupby(log["sensor"]).mean(),
        "fill_previous": grouped.ffill().groupby(log["sensor"]).mean(),
    })


def sensor_rows(log: pd.DataFrame, sensor: str) -> pd.DataFrame:
    if sensor not in set(log["sensor"]):
        raise ValueError(f"센서 {sensor!r}가 기록에 없다 (있는 센서: {', '.join(sorted(set(log['sensor'])))})")
    return log[log["sensor"] == sensor].sort_values("timestamp")


def outlier_rows(log: pd.DataFrame, sensor: str, distance: float) -> pd.DataFrame:
    """중앙값에서 distance 이상 떨어진 값과, 같은 센서의 바로 앞·뒤 값."""
    if distance <= 0:
        raise ValueError("distance는 0보다 커야 한다")
    rows = sensor_rows(log, sensor)
    values = rows["temp_value"]
    table = pd.DataFrame({"time": rows["time"], "previous": values.shift(1), "temp_value": values, "next": values.shift(-1)})
    return table[(values - values.median()).abs() >= distance]


def without_rows(log: pd.DataFrame, sensor: str, removed: pd.Index) -> tuple[float, float, float, float]:
    values = sensor_rows(log, sensor)["temp_value"]
    kept = values.drop(removed)
    return float(values.mean()), float(values.median()), float(kept.mean()), float(kept.median())


def rolling_table(log: pd.DataFrame, sensor: str, window: int) -> pd.DataFrame:
    low, high = WINDOW_RANGE
    if not low <= window <= high:
        raise ValueError(f"window는 {low}~{high}")
    rows = sensor_rows(log, sensor).set_index("timestamp")
    values = rows["temp_value"]
    return pd.DataFrame({
        "time": rows["time"],
        "temp_value": values,
        "by_observations": values.rolling(window=window).mean(),
        "by_minutes": values.rolling(window=f"{window}min").mean(),
        "minutes_since_previous": values.index.to_series().diff().dt.total_seconds() / 60,
    })


# --- 출력 ---
def _number(value: float, digits: int = 2) -> str:
    return "NaN" if pd.isna(value) else f"{value:.{digits}f}"


def format_quality(log: pd.DataFrame) -> str:
    table = quality_table(log)
    lines = [f"{'센서':<6}{'행':>5}{'숫자':>6}{'빈 칸':>7}{'변환 실패':>9}{'가장 긴 간격(분)':>16}"]
    for sensor, row in table.iterrows():
        lines.append(f"{sensor:<6}{int(row['rows']):>5}{int(row['numeric']):>6}{int(row['blank']):>7}{int(row['unparsed']):>9}"
                     f"{_number(row['largest_gap_minutes'], 0):>16}")
    lines.append("\n변환 실패 기록 (원래 행 번호, 시간, 센서, 적힌 글자):")
    for index, row in unparsed_examples(log).iterrows():
        lines.append(f"  {index:>4}  {row['time']}  {row['sensor']}  {row['raw_temp']!r}")
    lines.append("\n기록은 1분 간격이어야 한다. 간격이 1분보다 길면 그동안의 기록이 아예 없다 (빈 칸과 다르다).")
    return "\n".join(lines)


def format_summary(log: pd.DataFrame, converted: bool) -> str:
    overall = overall_summary(log)
    unit_note = "단위를 섭씨로 맞춘 뒤" if converted else "sensors.csv의 단위를 보지 않고 적힌 숫자 그대로"
    lines = [f"[{unit_note}]",
             f"전체를 섞은 값: 개수 {overall.count}, 평균 {_number(overall.mean)}, 중앙값 {_number(overall.median)}",
             f"\n{'센서':<6}{'개수':>6}{'평균':>9}{'중앙값':>9}{'최댓값':>9}{f'{CHECK_LIMIT_CELSIUS:.0f} 이상':>9}"]
    for sensor, row in summary_table(log).iterrows():
        lines.append(f"{sensor:<6}{int(row['count']):>6}{_number(row['mean']):>9}{_number(row['median']):>9}"
                     f"{_number(row['max'], 1):>9}{int(row['at_or_above_limit']):>9}")
    lines.append(f"\n'{CHECK_LIMIT_CELSIUS:.0f} 이상'은 확인 대상의 개수다. 위험 판정이 아니다 (본문 21절).")
    return "\n".join(lines)


def format_missing(log: pd.DataFrame) -> str:
    lines = [f"{'센서':<6}{'결측 제외':>10}{'0으로 채움':>12}{'앞 값으로 채움':>14}"]
    for sensor, row in missing_policies(log).iterrows():
        lines.append(f"{sensor:<6}{_number(row['skip_missing']):>10}{_number(row['fill_zero']):>12}"
                     f"{_number(row['fill_previous']):>14}")
    lines.append("\n'오류'와 빈 칸은 모두 숫자가 없는 칸(NaN)이 되었다. 기록 자체가 없는 시간(간격)은 이 표에 나타나지 않는다.")
    return "\n".join(lines)


def format_outlier(log: pd.DataFrame, sensor: str, distance: float) -> str:
    rows = outlier_rows(log, sensor, distance)
    lines = [f"센서 {sensor}: 중앙값에서 {distance:g} 이상 떨어진 값 {len(rows)}개",
             f"  {'행':>4}  {'시간':<17}{'앞 값':>8}{'이 값':>8}{'뒤 값':>8}"]
    for index, row in rows.iterrows():
        lines.append(f"  {index:>4}  {row['time']:<17}{_number(row['previous'], 1):>8}"
                     f"{_number(row['temp_value'], 1):>8}{_number(row['next'], 1):>8}")
    if len(rows):
        mean, median, kept_mean, kept_median = without_rows(log, sensor, rows.index)
        lines.append(f"\n  모두 포함: 평균 {_number(mean)}, 중앙값 {_number(median)}")
        lines.append(f"  위 값을 빼면: 평균 {_number(kept_mean)}, 중앙값 {_number(kept_median)}")
    lines.append("\n앞뒤 값과 비교해 본다. 한 번만 튀었는가, 계속 높은가? 빼도 되는지는 현장 확인 뒤에 정한다 (본문 16절).")
    return "\n".join(lines)


def format_rolling(log: pd.DataFrame, sensor: str, window: int, start: str | None, end: str | None) -> str:
    table = rolling_table(log, sensor, window)
    clock = table["time"].str[-5:]
    if start:
        table = table[clock >= start]
        clock = clock[clock >= start]
    if end:
        table = table[clock <= end]
    lines = [f"센서 {sensor}, window {window}",
             f"  {'시간':<7}{'값':>7}{f'최근 {window}개':>10}{f'최근 {window}분':>10}{'앞 기록과 간격(분)':>18}"]
    for _, row in table.iterrows():
        gap = row["minutes_since_previous"]
        mark = "  ← 기록 끊김" if not pd.isna(gap) and gap > 1 else ""
        lines.append(f"  {row['time'][-5:]:<7}{_number(row['temp_value'], 1):>7}{_number(row['by_observations']):>10}"
                     f"{_number(row['by_minutes']):>10}{_number(gap, 0):>18}{mark}")
    lines.append(f"\n'최근 {window}개'는 관측 개수로, '최근 {window}분'은 시간으로 묶는다. 기록이 끊기면 두 값이 달라진다 (본문 18절).")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="가상 센서 기록 해석")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--sensors", type=Path, default=DEFAULT_SENSORS)
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("quality")
    commands.add_parser("summary").add_argument("--celsius", action="store_true")
    commands.add_parser("missing")
    outlier = commands.add_parser("outlier")
    outlier.add_argument("--sensor", required=True)
    outlier.add_argument("--distance", type=float, default=10.0)
    rolling = commands.add_parser("rolling")
    rolling.add_argument("--sensor", required=True)
    rolling.add_argument("--window", type=int, default=3)
    rolling.add_argument("--start")
    rolling.add_argument("--end")
    commands.add_parser("generate").add_argument("--output", type=Path, default=DEFAULT_LOG)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "generate":
            options.output.write_text(generated_csv_text(), encoding="utf-8", newline="")
            print(f"{options.output} 작성 ({len(generate_rows())}행)")
            return 0
        log = load_log(options.log)
        if options.command_name == "quality":
            print(format_quality(log))
        elif options.command_name == "summary":
            print(format_summary(to_celsius(log, load_units(options.sensors)) if options.celsius else log, options.celsius))
        elif options.command_name == "missing":
            print(format_missing(log))
        elif options.command_name == "outlier":
            print(format_outlier(log, options.sensor, options.distance))
        else:
            print(format_rolling(log, options.sensor, options.window, options.start, options.end))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
