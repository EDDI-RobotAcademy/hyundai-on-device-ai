"""Lab 2: 같은 숫자를 두 가지로 그려 비교한다 — 무엇을 보여 주고, 무엇을 숨기는가 (본문 08~18절).

명령:
  list                                 : 비교 그림 목록과 질문
  draw 이름 [이름 ...] [--output 폴더]  : 그림을 PNG로 저장하고, 그림을 확인할 수 있는 숫자를 함께 출력한다
  draw all [--output 폴더]              : 모든 비교 그림

그림은 화면 창을 띄우지 않고 파일로만 저장한다 (Raspberry Pi에 화면이 없어도 된다).
기본 저장 폴더는 이 파일 옆의 figures/ 이다 (저장소에 올리지 않는다).
측정값은 본문과 같은 설명용 가상 데이터다. 30℃는 예제의 '확인 대상' 조건일 뿐 안전 기준이 아니다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.dates import DateFormatter
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = HERE / "figures"
FIGURE_DPI = 100

LECTURE_RAW_TEMP = ("23.4", "23.6", "오류", "23.8", "24.1", "24.0",
                    "24.2", "38.7", "24.3", "24.1", "24.0", "23.9")   # 본문 01, 20절 (10:00부터 1분 간격)
REVIEW_ABOVE_CELSIUS = 30.0                                          # 본문 20절의 예제 조건
SENSOR_MEANS = pd.Series([23.7, 24.5, 25.0], index=["A", "B", "C"])  # 본문 12절
HISTOGRAM_VALUES = (22.9, 23.1, 23.4, 23.6, 23.8, 24.0, 24.1, 24.5)   # 본문 13절
SCATTER_TEMPERATURE = (21, 23, 24, 27, 30)                           # 본문 15절
SCATTER_HUMIDITY = (44, 48, 43, 55, 53)
TEMPERATURE_LABEL = "Temperature (C)"


def lecture_record() -> pd.DataFrame:
    """본문 20절의 처리: 원본 보존 → 숫자로 변환 → 한 칸 보간 → 점검 표시."""
    record = pd.DataFrame({
        "timestamp": pd.date_range("2026-12-01 10:00", periods=len(LECTURE_RAW_TEMP), freq="min"),
        "temp_raw": list(LECTURE_RAW_TEMP),
    })
    record["temp_C"] = pd.to_numeric(record["temp_raw"], errors="coerce")
    record["temp_plot"] = record["temp_C"].interpolate(limit=1, limit_area="inside")
    record["needs_review"] = record["temp_C"] > REVIEW_ABOVE_CELSIUS
    return record


def _label_time_axis(axes: Axes) -> None:
    axes.set_xlabel("Time")
    axes.set_ylabel(TEMPERATURE_LABEL)
    axes.xaxis.set_major_formatter(DateFormatter("%H:%M"))


def _range_text(axes: Axes) -> str:
    low, high = axes.get_ylim()
    return f"{low:.1f}~{high:.1f}"


# --- 비교 그림: figure를 채우고, 그림을 확인할 수 있는 숫자를 돌려준다 ---
def draw_fill_zero(figure: Figure) -> list[str]:
    record = lecture_record()
    left, right = figure.subplots(1, 2, sharex=True)
    left.plot(record["timestamp"], record["temp_C"], marker="o")
    left.set_title("Missing kept as NaN")
    filled = record["temp_C"].fillna(0)
    right.plot(record["timestamp"], filled, marker="o")
    right.set_title("Missing filled with 0")
    for axes in (left, right):
        _label_time_axis(axes)
    return [f"왼쪽 최솟값 {record['temp_C'].min():.1f}, 세로축 {_range_text(left)} — 10:02는 선이 끊긴다",
            f"오른쪽 최솟값 {filled.min():.1f}, 세로축 {_range_text(right)} — 측정하지 않은 0이 급락처럼 보인다",
            f"평균: 결측 제외 {record['temp_C'].mean():.2f}, 0으로 채움 {filled.mean():.2f}"]


def draw_interpolated(figure: Figure) -> list[str]:
    record = lecture_record()
    left, right = figure.subplots(1, 2, sharey=True)
    left.plot(record["timestamp"], record["temp_plot"], marker="o")
    left.set_title("All points look measured")
    is_estimate = record["temp_C"].isna() & record["temp_plot"].notna()
    right.plot(record["timestamp"], record["temp_plot"], color="tab:blue", linewidth=1)
    right.plot(record["timestamp"], record["temp_C"], linestyle="none", marker="o", color="tab:blue", label="Measured")
    right.plot(record.loc[is_estimate, "timestamp"], record.loc[is_estimate, "temp_plot"], linestyle="none",
               marker="o", markerfacecolor="white", color="tab:orange", markersize=9, label="Interpolated")
    right.set_title("Estimates marked differently")
    right.legend()
    for axes in (left, right):
        _label_time_axis(axes)
    rows = record.loc[is_estimate]
    return [f"보간한 점: {', '.join(f'{time:%H:%M} {value:.2f}' for time, value in zip(rows['timestamp'], rows['temp_plot']))}"
            " — 센서가 보낸 값이 아니다",
            f"원본 기록: {', '.join(rows['temp_raw'])}"]


def draw_spike(figure: Figure) -> list[str]:
    record = lecture_record()
    left, right = figure.subplots(1, 2)
    left.plot(record["timestamp"], record["temp_plot"], marker="o")
    left.set_title("Spike kept")
    kept = record[record["temp_C"] < REVIEW_ABOVE_CELSIUS]
    right.plot(kept["timestamp"], kept["temp_plot"], marker="o")
    right.set_title("Spike deleted")
    for axes in (left, right):
        _label_time_axis(axes)
    return [f"남김: 평균 {record['temp_C'].mean():.2f}, 중앙값 {record['temp_C'].median():.2f}, 세로축 {_range_text(left)}",
            f"지움: 평균 {kept['temp_C'].mean():.2f}, 중앙값 {kept['temp_C'].median():.2f}, 세로축 {_range_text(right)}",
            "오른쪽 그림에는 10:07에 무엇이 있었는지 흔적이 없다 (10:06과 10:08이 바로 이어진다)"]


def draw_bar_axis(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2)
    for axes in (left, right):
        axes.bar(SENSOR_MEANS.index, SENSOR_MEANS.to_numpy())
        axes.set_xlabel("Sensor")
        axes.set_ylabel("Mean temperature (C)")
    left.set_title("Axis from 0")
    low = 23.5
    right.set_ylim(low, 25.1)
    right.set_title(f"Axis from {low}")
    actual_ratio = SENSOR_MEANS["C"] / SENSOR_MEANS["A"]
    visible_ratio = (SENSOR_MEANS["C"] - low) / (SENSOR_MEANS["A"] - low)
    return [f"실제 값의 비 C÷A = {actual_ratio:.3f} (약 {actual_ratio * 100 - 100:.1f}% 차이)",
            f"오른쪽 그림에서 보이는 막대 높이의 비 = ({SENSOR_MEANS['C']}-{low})÷({SENSOR_MEANS['A']}-{low}) = {visible_ratio:.1f}배"]


def draw_bins(figure: Figure) -> list[str]:
    facts = []
    for axes, bins in zip(figure.subplots(1, 3, sharey=True), (3, 4, 8)):
        counts, edges, _ = axes.hist(HISTOGRAM_VALUES, bins=bins, edgecolor="black")
        axes.set_title(f"bins={bins}")
        axes.set_xlabel(TEMPERATURE_LABEL)
        axes.set_ylabel("Count")
        facts.append(f"bins={bins}: 개수 {[int(count) for count in counts]}, 경계 {[round(float(edge), 2) for edge in edges]}")
    return facts + ["같은 8개 값이다. 구간을 바꾸면 '어디에 몰렸는가'의 답이 달라진다"]


def draw_rolling(figure: Figure) -> list[str]:
    record = lecture_record()
    axes = figure.subplots()
    axes.plot(record["timestamp"], record["temp_plot"], marker="o", label="Raw (interpolated gap)")
    facts = [f"원본 최댓값 {record['temp_plot'].max():.2f} ({record.loc[record['temp_plot'].idxmax(), 'timestamp']:%H:%M})"]
    for window in (3, 5):
        rolled = record["temp_plot"].rolling(window=window).mean()
        peak_times = record.loc[rolled == rolled.max(), "timestamp"]
        axes.plot(record["timestamp"], rolled, label=f"Rolling mean ({window})")
        facts.append(f"window={window}: 최댓값 {rolled.max():.2f}, 최댓값 시각 {', '.join(f'{time:%H:%M}' for time in peak_times)}")
    axes.set_title("Rolling mean smooths and delays the spike")
    axes.legend()
    _label_time_axis(axes)
    return facts


def draw_real_time(figure: Figure) -> list[str]:
    minutes = [0, 1, 2, 3, 4, 5, 15, 16, 17, 18, 19, 20]
    timestamps = pd.Timestamp("2026-12-01 10:00") + pd.to_timedelta(minutes, unit="min")
    values = [23.4, 23.6, 23.7, 23.8, 24.1, 24.0, 26.0, 26.1, 26.0, 26.2, 26.1, 26.0]
    left, right = figure.subplots(1, 2, sharey=True)
    left.plot(range(len(values)), values, marker="o")
    left.set_title("x = row position")
    left.set_xlabel("Row")
    left.set_ylabel(TEMPERATURE_LABEL)
    right.plot(timestamps, values, marker="o")
    right.set_title("x = recorded time")
    _label_time_axis(right)
    gaps = pd.Series(timestamps).diff().dt.total_seconds() / 60
    return [f"행 간격은 모두 1칸이지만, 실제 가장 긴 기록 간격은 {gaps.max():.0f}분 (10:05 → 10:15)",
            "두 그림 모두 그 사이를 선으로 잇는다. 선이 있다고 그 10분을 관측한 것은 아니다"]


def draw_scatter(figure: Figure) -> list[str]:
    axes = figure.subplots()
    axes.scatter(SCATTER_TEMPERATURE, SCATTER_HUMIDITY)
    axes.set_xlabel(TEMPERATURE_LABEL)
    axes.set_ylabel("Humidity (%)")
    axes.set_title("Temperature vs humidity (5 points)")
    correlation = float(np.corrcoef(SCATTER_TEMPERATURE, SCATTER_HUMIDITY)[0, 1])
    return [f"상관계수 {correlation:.2f} (점 {len(SCATTER_TEMPERATURE)}개)",
            "같이 움직이는 경향은 원인과 결과를 말하지 않는다. 점 5개로는 경향도 불안정하다"]


def draw_boxplot(figure: Figure) -> list[str]:
    record = lecture_record()
    left, right = figure.subplots(1, 2, sharey=True)
    numbers = record["temp_C"].dropna()
    left.boxplot([numbers.to_numpy()], tick_labels=["temp_C (dropna)"])
    left.set_ylabel(TEMPERATURE_LABEL)
    left.set_title("Missing removed first")
    with np.errstate(invalid="ignore"):
        right.boxplot([record["temp_C"].to_numpy()], tick_labels=["temp_C (with NaN)"])
    right.set_title("NaN left in")
    first, third = numbers.quantile([0.25, 0.75])
    upper_whisker = third + 1.5 * (third - first)
    outside = numbers[(numbers > upper_whisker) | (numbers < first - 1.5 * (third - first))]
    return [f"중앙값 {numbers.median():.2f}, 사분위수 {first:.2f}~{third:.2f}, 상자 밖 점 {outside.round(2).tolist()}",
            "상자 밖 점은 '일반적인 규칙에서 벗어났다'는 뜻일 뿐 센서 오류라는 뜻이 아니다",
            "NaN이 섞인 오른쪽은 상자가 그려지지 않는다 (오류도 나지 않는다)"]


def draw_heatmap(figure: Figure) -> list[str]:
    record = lecture_record()
    calm = record["temp_plot"].mask(record["needs_review"], 24.2)   # 급등이 없는 센서들
    table = pd.DataFrame({"A": calm - 0.3, "B": calm + 3.0, "C": record["temp_plot"] + 0.2}).T
    table.columns = [f"{time:%H:%M}" for time in record["timestamp"]]
    left, right = figure.subplots(2, 1)
    per_row = table.sub(table.min(axis=1), axis=0).div(table.max(axis=1) - table.min(axis=1), axis=0)
    images = (left.imshow(per_row.to_numpy(), aspect="auto", cmap="viridis"),
              right.imshow(table.to_numpy(), aspect="auto", cmap="viridis"))
    figure.colorbar(images[0], ax=left, label="Row-relative (0-1)")
    figure.colorbar(images[1], ax=right, label=TEMPERATURE_LABEL)
    left.set_title("Each sensor scaled to its own range")
    right.set_title("One shared scale (C)")
    for axes in (left, right):
        axes.set_yticks(range(len(table.index)), labels=table.index)
        axes.set_xticks(range(len(table.columns)), labels=table.columns, fontsize=7)
    return [f"센서별 범위: {', '.join(f'{sensor} {row.min():.1f}~{row.max():.1f}' for sensor, row in table.iterrows())}",
            "위 그림은 센서마다 자기 최솟값~최댓값을 0~1로 바꿨다 — A와 B가 똑같아 보이고, B가 늘 3℃ 높다는 사실이 사라진다",
            "아래 그림은 한 색 막대를 쓴다 — 10:07의 C와, B가 늘 높다는 것이 함께 보인다"]


@dataclass(frozen=True)
class Comparison:
    lecture_section: str
    question: str
    draw: Callable[[Figure], list[str]]
    size_inches: tuple[float, float] = (11, 4)


COMPARISONS: dict[str, Comparison] = {
    "fill-zero": Comparison("08", "측정하지 못한 칸을 0으로 채우면 그림에 무엇이 생기는가?", draw_fill_zero),
    "interpolated": Comparison("09", "추정한 점과 측정한 점을 그림에서 구분할 수 있는가?", draw_interpolated),
    "spike": Comparison("10", "급등값을 지우면 그림과 대표값은 어떻게 바뀌고, 무엇을 잃는가?", draw_spike),
    "bar-axis": Comparison("12, 18", "세로축을 자르면 막대의 차이가 몇 배로 보이는가?", draw_bar_axis),
    "bins": Comparison("13", "구간 수만 바꾸면 히스토그램의 모양은 어떻게 달라지는가?", draw_bins, (12, 3.5)),
    "rolling": Comparison("17", "이동평균은 급등을 얼마나 줄이고, 언제로 옮기는가?", draw_rolling, (9, 4)),
    "real-time": Comparison("11", "가로축이 행 번호일 때와 기록 시각일 때 무엇이 다른가?", draw_real_time),
    "scatter": Comparison("15", "점이 기울어 보이면 무엇을 말할 수 있고, 무엇은 말할 수 없는가?", draw_scatter, (6, 4)),
    "boxplot": Comparison("14", "상자 밖의 점은 무엇을 뜻하고, NaN이 섞이면 어떻게 되는가?", draw_boxplot, (8, 4)),
    "heatmap": Comparison("16", "색의 기준을 센서마다 따로 잡으면 무엇이 사라지는가?", draw_heatmap, (11, 5)),
}


def format_list() -> str:
    lines = [f"  {name:<13} (본문 {comparison.lecture_section}절) {comparison.question}"
             for name, comparison in COMPARISONS.items()]
    return "\n".join(["비교 그림 (draw 이름 --output 폴더):", *lines])


def selected_names(names: Sequence[str]) -> list[str]:
    if list(names) == ["all"]:
        return list(COMPARISONS)
    unknown = [name for name in names if name not in COMPARISONS]
    if unknown:
        raise ValueError(f"없는 그림: {', '.join(unknown)} (list로 목록을 본다)")
    return list(dict.fromkeys(names))


def render_comparison(name: str) -> tuple[Figure, list[str]]:
    """그림 하나를 그린 Figure와 확인용 숫자. pyplot을 쓰지 않으므로 화면 창이나 전역 상태가 없다."""
    comparison = COMPARISONS[name]
    figure = Figure(figsize=comparison.size_inches, dpi=FIGURE_DPI, layout="constrained")
    facts = comparison.draw(figure)
    figure.suptitle(f"{name} (synthetic data)")
    return figure, facts


def save_comparisons(names: Sequence[str], output: Path) -> str:
    selected = selected_names(names)   # 잘못된 이름이면 폴더를 만들기 전에 거절한다
    output.mkdir(parents=True, exist_ok=True)
    lines = []
    for name in selected:
        figure, facts = render_comparison(name)
        path = output / f"{name}.png"
        figure.savefig(path)
        lines.append(f"[{name}] 본문 {COMPARISONS[name].lecture_section}절 — {COMPARISONS[name].question}")
        lines += [f"  저장: {path}"] + [f"  - {fact}" for fact in facts]
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="같은 숫자, 다른 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("list")
    draw = commands.add_parser("draw")
    draw.add_argument("names", nargs="+")
    draw.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    options = parser.parse_args(arguments)
    try:
        print(format_list() if options.command_name == "list" else save_comparisons(options.names, options.output))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
