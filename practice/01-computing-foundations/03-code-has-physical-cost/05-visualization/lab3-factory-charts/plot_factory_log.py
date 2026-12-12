"""Lab 3: 앞 차시의 한 시간치 기록을 그림으로 다시 본다 — 표에서 놓친 것과 그림이 만드는 착시 (본문 11, 14~17, 21절).

기록은 모듈 3 · 4차시 Lab 3의 factory_log.csv와 sensors.csv다 (읽기와 검증, 단위 변환은 그 차시의 interpret_log.py를 쓴다).

명령 (그림을 PNG로 저장하고, 그림을 확인할 수 있는 숫자를 함께 출력한다):
  timeline [--celsius]               : 세 센서의 시간에 따른 값. --celsius면 sensors.csv의 단위로 화씨를 섭씨로 바꾼다
  gaps [--sensor B]                  : 가로축이 행 번호 / 기록 시각 / 빠진 분을 비운 기록 시각일 때
  distribution                       : 센서별 상자그림과 히스토그램 (섭씨로 바꾼 값)
  heatmap [--celsius]                : 센서 × 분. 기록이 없거나 숫자가 아닌 칸은 회색
  rolling [--sensor A] [--window 5]  : 원래 값과 최근 N분 이동평균
  relation                           : 같은 분의 A와 C (섭씨) 산점도
  all                                : 위 그림 전부 (timeline과 heatmap은 --celsius로)
공통: --output 폴더 (기본: 이 파일 옆의 figures/), --log, --sensors

그림은 화면 창을 띄우지 않고 파일로만 저장한다. 기록은 프로그래밍 교육을 위한 가상 기록이다.
50℃는 '확인 대상' 조건일 뿐 실제 설비의 안전 기준이 아니다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import numpy as np
import pandas as pd
from matplotlib import colormaps
from matplotlib.axes import Axes
from matplotlib.dates import DateFormatter
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent
INTERPRETATION_FOLDER = HERE.parents[1] / "04-numpy-pandas" / "lab3-interpretation"
sys.path.insert(0, str(INTERPRETATION_FOLDER))
import interpret_log  # noqa: E402  (모듈 3 · 4차시 Lab 3: 기록 읽기·검증·단위 변환)

DEFAULT_OUTPUT = HERE / "figures"
FIGURE_DPI = 100
CHECK_LIMIT_CELSIUS = interpret_log.CHECK_LIMIT_CELSIUS
SENSOR_COLORS = {"A": "tab:blue", "B": "tab:green", "C": "tab:purple"}


@dataclass(frozen=True)
class ChartRequest:
    sensor: str | None          # None이면 그림마다 정한 센서
    window_minutes: int
    celsius: bool


def _value_label(celsius: bool) -> str:
    return "Temperature (C)" if celsius else "Recorded value (unit differs by sensor)"


def _format_time_axis(axes: Axes) -> None:
    axes.set_xlabel("Time")
    axes.xaxis.set_major_formatter(DateFormatter("%H:%M"))


def _minute_grid(log: pd.DataFrame) -> pd.DatetimeIndex:
    return pd.date_range(log["timestamp"].min(), log["timestamp"].max(), freq="min")


def sensor_table(log: pd.DataFrame) -> pd.DataFrame:
    """행: 센서, 열: 분. 기록이 없는 분과 숫자가 아닌 칸은 NaN."""
    table = log.pivot_table(index="sensor", columns="timestamp", values="temp_value", aggfunc="first", dropna=False)
    return table.reindex(columns=_minute_grid(log))


def draw_timeline(figure: Figure, log: pd.DataFrame, request: ChartRequest) -> list[str]:
    axes = figure.subplots()
    facts = []
    for sensor, rows in log.groupby("sensor"):
        axes.plot(rows["timestamp"], rows["temp_value"], marker=".", color=SENSOR_COLORS.get(sensor), label=sensor)
        facts.append(f"{sensor}: {rows['temp_value'].min():.1f}~{rows['temp_value'].max():.1f}")
    if request.celsius:
        axes.axhline(CHECK_LIMIT_CELSIUS, color="gray", linestyle="--", linewidth=1, label="50 C check condition")
    axes.set_ylabel(_value_label(request.celsius))
    axes.set_title("All sensors over time" + (" (converted to C)" if request.celsius else " (as recorded)"))
    axes.legend()
    _format_time_axis(axes)
    low, high = axes.get_ylim()
    return [f"세로축 {low:.1f}~{high:.1f}. 센서별 범위 — {', '.join(facts)}"]


def draw_gaps(figure: Figure, log: pd.DataFrame, request: ChartRequest) -> list[str]:
    rows = interpret_log.sensor_rows(log, request.sensor)
    by_position, by_time, with_holes = figure.subplots(3, 1, sharey=True)
    by_position.plot(range(len(rows)), rows["temp_value"], marker=".")
    by_position.set_xlabel("Row number")
    by_position.set_title("x = row number")
    by_time.plot(rows["timestamp"], rows["temp_value"], marker=".")
    by_time.set_title("x = recorded time (line drawn across the gap)")
    _format_time_axis(by_time)
    every_minute = rows.set_index("timestamp")["temp_value"].reindex(_minute_grid(log))
    with_holes.plot(every_minute.index, every_minute.to_numpy(), marker=".")
    with_holes.set_title("x = recorded time, missing minutes left empty")
    _format_time_axis(with_holes)
    for axes in (by_position, by_time, with_holes):
        axes.set_ylabel("Value")
    no_record = every_minute.index.difference(rows["timestamp"])
    gaps = rows["timestamp"].diff().dt.total_seconds() / 60
    return [f"{request.sensor}: {len(rows)}행, 기대한 분 {len(every_minute)}개, 기록이 없는 분 {len(no_record)}개"
            + (f" ({no_record.min():%H:%M}~{no_record.max():%H:%M})" if len(no_record) else ""),
            f"가장 긴 기록 간격 {gaps.max():.0f}분. 숫자가 아닌 행(빈 칸·글자) {int(rows['temp_value'].isna().sum())}개"]


def points_outside_box(values: pd.Series) -> pd.Series:
    """상자그림의 일반적인 규칙: 사분위수 범위(IQR)의 1.5배보다 상자에서 멀리 떨어진 값. 센서 오류라는 뜻이 아니다."""
    first, third = values.quantile([0.25, 0.75])
    spread = third - first
    return values[(values < first - 1.5 * spread) | (values > third + 1.5 * spread)]


def draw_distribution(figure: Figure, log: pd.DataFrame, request: ChartRequest) -> list[str]:
    box_axes, histogram_axes = figure.subplots(1, 2)
    sensors = sorted(log["sensor"].unique())
    numbers = {sensor: log.loc[log["sensor"] == sensor, "temp_value"].dropna() for sensor in sensors}
    box_axes.boxplot([numbers[sensor].to_numpy() for sensor in sensors], tick_labels=sensors)
    box_axes.set_ylabel("Temperature (C)")
    box_axes.set_title("Boxplot per sensor")
    edges = np.arange(23.0, 33.5, 0.5)
    for sensor in sensors:
        histogram_axes.hist(numbers[sensor].clip(upper=edges[-1]), bins=edges, histtype="step", linewidth=1.5,
                            color=SENSOR_COLORS.get(sensor), label=sensor)
    histogram_axes.set_xlabel("Temperature (C), values above 33 counted in the last bin")
    histogram_axes.set_ylabel("Count")
    histogram_axes.set_title("Histogram (0.5 C bins)")
    histogram_axes.legend()
    facts = []
    for sensor in sensors:
        values = numbers[sensor]
        first, third = values.quantile([0.25, 0.75])
        outside = points_outside_box(values)
        facts.append(f"{sensor}: 중앙값 {values.median():.2f}, 사분위수 {first:.2f}~{third:.2f}, 상자 밖 점 {len(outside)}개"
                     + (f" ({outside.min():.1f}~{outside.max():.1f})" if len(outside) else ""))
    return facts


def draw_heatmap(figure: Figure, log: pd.DataFrame, request: ChartRequest) -> list[str]:
    axes = figure.subplots()
    table = sensor_table(log)
    colormap = colormaps["viridis"].with_extremes(bad="lightgray")
    image = axes.imshow(np.ma.masked_invalid(table.to_numpy(dtype=float)), aspect="auto", cmap=colormap)
    figure.colorbar(image, ax=axes, label=_value_label(request.celsius))
    axes.set_yticks(range(len(table.index)), labels=table.index)
    tick_positions = range(0, len(table.columns), 10)
    axes.set_xticks(tick_positions, labels=[f"{table.columns[position]:%H:%M}" for position in tick_positions])
    axes.set_xlabel("Time")
    axes.set_ylabel("Sensor")
    axes.set_title("Sensor x minute (gray = no number)")
    low, high = image.get_clim()
    empty = table.isna().sum(axis=1)
    return [f"색 범위 {low:.1f}~{high:.1f} (한 색 막대)",
            f"회색 칸: {', '.join(f'{sensor} {count}개' for sensor, count in empty.items())}"]


def draw_rolling(figure: Figure, log: pd.DataFrame, request: ChartRequest) -> list[str]:
    rolled = interpret_log.rolling_table(log, request.sensor, request.window_minutes)
    axes = figure.subplots()
    axes.plot(rolled.index, rolled["temp_value"], marker=".", linewidth=1, label="Recorded")
    axes.plot(rolled.index, rolled["by_minutes"], linewidth=2, label=f"Rolling mean ({request.window_minutes} min)")
    axes.set_ylabel(_value_label(request.celsius))
    axes.set_title(f"Sensor {request.sensor}: recorded vs rolling mean")
    axes.legend()
    _format_time_axis(axes)
    last = rolled[rolled.index >= rolled.index.max() - pd.Timedelta(minutes=14)]
    first_rise = rolled.index.min() + pd.Timedelta(minutes=interpret_log.A_RISE_FROM)
    return [f"마지막 15분: 기록 {last['temp_value'].iloc[0]:.1f} → {last['temp_value'].iloc[-1]:.1f}, "
            f"이동평균 {last['by_minutes'].iloc[0]:.2f} → {last['by_minutes'].iloc[-1]:.2f}",
            f"기록 최댓값 {rolled['temp_value'].max():.1f}, 이동평균 최댓값 {rolled['by_minutes'].max():.2f}",
            f"(생성 규칙상 오름은 {first_rise:%H:%M}에 시작한다 — 그림에서 어디부터 보이는지 비교한다)"]


def draw_relation(figure: Figure, log: pd.DataFrame, request: ChartRequest) -> list[str]:
    table = sensor_table(log).T
    pairs = table[["A", "C"]].dropna()
    axes = figure.subplots()
    axes.scatter(pairs["A"], pairs["C"], s=18)
    axes.set_xlabel("Sensor A temperature (C)")
    axes.set_ylabel("Sensor C temperature (C)")
    axes.set_title("Same minute, A vs C (line-1)")
    correlation = float(np.corrcoef(pairs["A"], pairs["C"])[0, 1])
    return [f"같은 분에 둘 다 숫자인 쌍 {len(pairs)}개, 상관계수 {correlation:.2f}",
            "같은 위치의 두 센서가 함께 오른다는 것은 '한 센서만의 고장'이라는 설명을 약하게 한다. 원인은 여전히 모른다"]


@dataclass(frozen=True)
class Chart:
    question: str
    draw: Callable[[Figure, pd.DataFrame, ChartRequest], list[str]]
    needs_celsius: bool                  # True면 항상 섭씨로 바꾼 기록을 쓴다
    size_inches: tuple[float, float] = (10, 4.5)
    default_sensor: str = "A"


CHARTS: dict[str, Chart] = {
    "timeline": Chart("세 센서를 한 그림에 그리면 무엇이 먼저 보이는가?", draw_timeline, needs_celsius=False),
    "gaps": Chart("기록이 끊긴 10분은 어느 그림에서 보이는가?", draw_gaps, needs_celsius=False, size_inches=(10, 8),
                  default_sensor="B"),
    "distribution": Chart("어느 센서가 넓게 퍼졌고, 상자 밖 점은 무엇인가?", draw_distribution, needs_celsius=True),
    "heatmap": Chart("어느 시각의 어느 센서가 다르고, 어디가 비었는가?", draw_heatmap, needs_celsius=False, size_inches=(10, 3.5)),
    "rolling": Chart("서서히 오르는 변화는 언제부터 보이는가?", draw_rolling, needs_celsius=True),
    "relation": Chart("같은 위치의 A와 C는 함께 움직이는가?", draw_relation, needs_celsius=True, size_inches=(6, 5)),
}


def prepared_log(log_path: Path, sensors_path: Path, celsius: bool) -> pd.DataFrame:
    log = interpret_log.load_log(log_path)
    return interpret_log.to_celsius(log, interpret_log.load_units(sensors_path)) if celsius else log


def render_chart(name: str, log: pd.DataFrame, request: ChartRequest) -> tuple[Figure, list[str]]:
    """그림 하나와 확인용 숫자. log는 이미 필요한 단위로 맞춘 기록이다."""
    chart = CHARTS[name]
    figure = Figure(figsize=chart.size_inches, dpi=FIGURE_DPI, layout="constrained")
    facts = chart.draw(figure, log, request)
    return figure, facts


def save_charts(names: Sequence[str], request: ChartRequest, log_path: Path, sensors_path: Path, output: Path) -> str:
    """그림을 모두 그린 뒤에 저장한다. 기록이나 요청이 잘못되면 폴더와 파일을 만들기 전에 거절된다."""
    as_recorded = prepared_log(log_path, sensors_path, celsius=False)
    converted = prepared_log(log_path, sensors_path, celsius=True)
    lines = []
    rendered: list[tuple[Figure, Path]] = []
    for name in names:
        use_celsius = request.celsius or CHARTS[name].needs_celsius
        chart_request = ChartRequest(request.sensor or CHARTS[name].default_sensor, request.window_minutes, use_celsius)
        figure, facts = render_chart(name, converted if use_celsius else as_recorded, chart_request)
        path = output / f"{name}{'-celsius' if use_celsius and not CHARTS[name].needs_celsius else ''}.png"
        rendered.append((figure, path))
        lines.append(f"[{name}] {CHARTS[name].question}")
        lines += [f"  저장: {path}"] + [f"  - {fact}" for fact in facts]
    output.mkdir(parents=True, exist_ok=True)
    for figure, path in rendered:
        figure.savefig(path)
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="한 시간치 기록을 그림으로")
    parser.add_argument("command_name", choices=[*CHARTS, "all"])
    parser.add_argument("--celsius", action="store_true")
    parser.add_argument("--sensor")
    parser.add_argument("--window", type=int, default=5)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--log", type=Path, default=interpret_log.DEFAULT_LOG)
    parser.add_argument("--sensors", type=Path, default=interpret_log.DEFAULT_SENSORS)
    options = parser.parse_args(arguments)
    is_all = options.command_name == "all"
    request = ChartRequest(options.sensor, options.window, options.celsius or is_all)
    names = list(CHARTS) if is_all else [options.command_name]
    try:
        print(save_charts(names, request, options.log, options.sensors, options.output))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
