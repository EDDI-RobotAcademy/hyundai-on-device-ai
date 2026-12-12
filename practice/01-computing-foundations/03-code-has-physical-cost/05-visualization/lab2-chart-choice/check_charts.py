"""Lab 2 연습 문제 점검기: 그린 그림을 들여다보고 요구 사항을 확인한다.

사용: python3 check_charts.py [--file chart_exercises.py] [--save 폴더]
- 사례마다 새 그림(Figure)의 axes 하나를 넘기고, 함수가 돌아온 뒤 axes 안의 선·점·막대·이미지·글자를 확인한다.
- 그림이 '예쁜가'는 보지 않는다. 질문에 답하는 데 필요한 것(실제 시각, 단위, 0부터 시작하는 축, 색 기준)이 있는지 본다.
- --save를 주면 사례마다 그린 그림을 PNG로 저장한다. 눈으로도 확인한다.
- 학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
- 함수가 받은 표를 바꾸면 "인자 다름"이다.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import enum
import io
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.collections import PathCollection
from matplotlib.colors import to_rgba_array
from matplotlib.dates import date2num
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import ModuleLoadError, load_exercise_module, same_value  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)

HERE = Path(__file__).resolve().parent
DEFAULT_FILE = HERE / "chart_exercises.py"
NAN = float("nan")
NO_LINE_STYLES = ("None", "none", "", " ")


class ChartStatus(enum.Enum):
    PASS = "통과"
    FAIL = "다름"
    NOT_WRITTEN = "아직"
    ERROR = "오류"
    ARGUMENT_CHANGED = "인자 다름"


@dataclass(frozen=True)
class Requirement:
    description: str
    is_met: Callable[[Axes], bool]


@dataclass(frozen=True)
class ChartCase:
    arguments: tuple                                 # axes 뒤에 넘길 인자
    note: str
    requirements: tuple[Requirement, ...] = ()
    expected_error: type[BaseException] | None = None   # 있으면 이 예외로 거절해야 통과


@dataclass(frozen=True)
class ChartSpecification:
    name: str
    cases: tuple[ChartCase, ...]


@dataclass(frozen=True)
class ChartResult:
    case: ChartCase
    status: ChartStatus
    details: tuple[str, ...]
    figure: Figure


# --- 그림 안을 들여다보는 도구 ---
def same_numbers(actual: object, expected: object) -> bool:
    """두 숫자 목록이 같은가 (NaN끼리는 같다고 본다)."""
    actual_array = np.asarray(actual, dtype=float).ravel()
    expected_array = np.asarray(expected, dtype=float).ravel()
    return actual_array.shape == expected_array.shape and bool(np.allclose(actual_array, expected_array, equal_nan=True))


def time_numbers(timestamps: pd.Series) -> np.ndarray:
    """matplotlib이 날짜를 가로축에 놓는 숫자 (1970-01-01부터의 날 수)."""
    return np.asarray(date2num(timestamps.to_numpy()), dtype=float)


def drawn_lines(axes: Axes) -> list[Line2D]:
    return list(axes.get_lines())


def connected_line(axes: Axes, x_values: np.ndarray, y_values: object) -> Line2D | None:
    """점을 선으로 이은 Line2D 중 (x, y)가 같은 것."""
    for line in drawn_lines(axes):
        xy = line.get_xydata()
        if line.get_linestyle() not in NO_LINE_STYLES and same_numbers(xy[:, 0], x_values) and same_numbers(xy[:, 1], y_values):
            return line
    return None


def is_red(colors: object) -> bool:
    rgba = to_rgba_array(colors)
    return len(rgba) > 0 and bool(np.all((rgba[:, 0] >= 0.6) & (rgba[:, 1] <= 0.4) & (rgba[:, 2] <= 0.4)))


def bar_patches(axes: Axes) -> list[Rectangle]:
    return [patch for container in axes.containers for patch in container.patches if isinstance(patch, Rectangle)]


def tick_texts(labels: list) -> list[str]:
    return [label.get_text() for label in labels]


def has_drawing(axes: Axes) -> bool:
    return bool(axes.get_lines() or axes.collections or axes.patches or axes.images)


# --- draw_temperature_line ---
def temperature_line_requirements(record: pd.DataFrame) -> tuple[Requirement, ...]:
    x_values = time_numbers(record["timestamp"])
    interpolated = record["is_interpolated"].to_numpy()
    review = record["needs_review"].to_numpy()

    def main_line(axes: Axes) -> Line2D | None:
        return connected_line(axes, x_values, record["temp_plot"])

    def marks_interpolated(axes: Axes) -> bool:
        for line in drawn_lines(axes):
            xy = line.get_xydata()
            if (line.get_linestyle() in NO_LINE_STYLES and line.get_marker() not in ("o", "None", "", " ", None)
                    and same_numbers(xy[:, 0], x_values[interpolated])
                    and same_numbers(xy[:, 1], record["temp_plot"].to_numpy()[interpolated])):
                return True
        return False

    def marks_review(axes: Axes) -> bool:
        expected = np.column_stack([x_values[review], record["temp_C"].to_numpy()[review]])
        return any(isinstance(collection, PathCollection) and same_numbers(collection.get_offsets(), expected)
                   and is_red(collection.get_facecolor()) for collection in axes.collections)

    requirements = [
        Requirement("선: 가로 timestamp(실제 기록 시각), 세로 temp_plot. 행 번호나 다른 열이 아니다",
                    lambda axes: main_line(axes) is not None),
        Requirement('선의 측정한 점에 marker="o"',
                    lambda axes: main_line(axes) is not None and main_line(axes).get_marker() == "o"),
    ]
    if interpolated.any():
        requirements.append(Requirement('보간한 점만 plot(..., linestyle="none", marker="o"가 아닌 모양)으로 겹쳐 그림',
                                        marks_interpolated))
    if review.any():
        requirements.append(Requirement("점검 대상(needs_review)만 temp_C 위치에 빨간 scatter 점", marks_review))
    requirements += [
        Requirement("가로축 이름", lambda axes: bool(axes.get_xlabel().strip())),
        Requirement('세로축 이름에 단위 "(C)"', lambda axes: "(C)" in axes.get_ylabel()),
        Requirement("범례(legend)", lambda axes: axes.get_legend() is not None),
    ]
    return tuple(requirements)


# --- draw_sensor_means ---
def sensor_means_requirements(means: pd.Series) -> tuple[Requirement, ...]:
    value_texts = [f"{value:.2f}" for value in means]
    return (
        Requirement(f"막대 {len(means)}개, 높이가 means의 값과 순서대로 같다",
                    lambda axes: same_numbers([patch.get_height() for patch in bar_patches(axes)], means.to_numpy())),
        Requirement(f"가로축 눈금 글자 {list(means.index)}",
                    lambda axes: tick_texts(axes.get_xticklabels()) == list(means.index)),
        Requirement("세로축이 0에서 시작한다", lambda axes: axes.get_ylim()[0] == 0),
        Requirement(f"막대 위의 값 {value_texts}",
                    lambda axes: set(value_texts) <= {text.get_text() for text in axes.texts}),
        Requirement("가로축 이름", lambda axes: bool(axes.get_xlabel().strip())),
        Requirement('세로축 이름에 단위 "(C)"', lambda axes: "(C)" in axes.get_ylabel()),
    )


# --- draw_distribution ---
def distribution_requirements(values: pd.Series, bins: int) -> tuple[Requirement, ...]:
    numbers = values.dropna().to_numpy()
    expected_counts, _ = np.histogram(numbers, bins=bins)

    def heights(axes: Axes) -> list[float]:
        return [patch.get_height() for patch in bar_patches(axes)]

    return (
        Requirement(f"구간(막대) {bins}개", lambda axes: len(heights(axes)) == bins),
        Requirement(f"결측을 뺀 값의 개수 {expected_counts.tolist()} (합계 {len(numbers)})",
                    lambda axes: same_numbers(heights(axes), expected_counts)),
        Requirement('가로축 이름에 단위 "(C)"', lambda axes: "(C)" in axes.get_xlabel()),
        Requirement('세로축 이름에 "Count"', lambda axes: "Count" in axes.get_ylabel()),
    )


# --- draw_sensor_heatmap ---
def heatmap_requirements(table: pd.DataFrame) -> tuple[Requirement, ...]:
    values = table.to_numpy(dtype=float)
    color_range = (float(np.nanmin(values)), float(np.nanmax(values)))

    def image(axes: Axes):
        return axes.images[0] if len(axes.images) == 1 else None

    def colorbar_label(axes: Axes) -> str:
        colorbar = image(axes).colorbar if image(axes) is not None else None
        return "" if colorbar is None else colorbar.ax.get_ylabel() + colorbar.ax.get_xlabel()

    return (
        Requirement("imshow 이미지 하나, 값이 표와 같다 (행: 센서, 열: 시각)",
                    lambda axes: image(axes) is not None
                    and same_numbers(np.ma.filled(np.ma.asarray(image(axes).get_array(), dtype=float), NAN), values)),
        Requirement(f"색 기준이 표 전체의 최솟값~최댓값 하나 {color_range}",
                    lambda axes: image(axes) is not None and same_numbers(image(axes).get_clim(), color_range)),
        Requirement('색 막대(colorbar), 이름에 단위 "(C)"', lambda axes: "(C)" in colorbar_label(axes)),
        Requirement(f"세로축 눈금 글자 {list(table.index)}",
                    lambda axes: tick_texts(axes.get_yticklabels()) == list(table.index)),
        Requirement("가로축 눈금 글자가 표의 시각 글자", lambda axes: tick_texts(axes.get_xticklabels()) == list(table.columns)),
    )


# --- 사례 ---
def record(minutes: list[int], raw_texts: list[str | None], temp_c: list[float], temp_plot: list[float],
           interpolated_rows: list[int], review_rows: list[int], first_label: int = 0) -> pd.DataFrame:
    """Lab 1 preprocessing_record가 돌려주는 모양의 표."""
    index = pd.RangeIndex(first_label, first_label + len(minutes))
    return pd.DataFrame({
        "timestamp": pd.Timestamp("2026-12-01 10:00") + pd.to_timedelta(minutes, unit="min"),
        "temp_raw": raw_texts,
        "temp_C": temp_c,
        "temp_plot": temp_plot,
        "is_interpolated": [row in interpolated_rows for row in range(len(minutes))],
        "needs_review": [row in review_rows for row in range(len(minutes))],
    }, index=index)


def specifications() -> tuple[ChartSpecification, ...]:
    lecture_c = [23.4, 23.6, NAN, 23.8, 24.1, 24.0, 24.2, 38.7, 24.3, 24.1, 24.0, 23.9]
    lecture = record(list(range(12)), ["23.4", "23.6", "오류", "23.8", "24.1", "24.0", "24.2", "38.7", "24.3", "24.1", "24.0", "23.9"],
                     lecture_c, lecture_c[:2] + [23.7] + lecture_c[3:], [2], [7])
    gap_c = [24.0, NAN, NAN, 24.4, 31.5, 24.2, NAN, 24.6, 24.5, 33.0]
    with_gaps = record([0, 1, 2, 3, 4, 5, 15, 16, 17, 18], ["24.0", None, None, "24.4", "31.5", "24.2", "err", "24.6", "24.5", "33.0"],
                       gap_c, gap_c[:6] + [24.4] + gap_c[7:], [6], [4, 9], first_label=50)
    lecture_means = pd.Series([23.7, 24.5, 25.0], index=["A", "B", "C"])     # 본문 12절
    other_means = pd.Series([26.12, 24.0, 22.5, 30.25], index=["D", "B", "A", "C"])
    histogram_values = pd.Series([22.9, 23.1, 23.4, 23.6, 23.8, 24.0, 24.1, 24.5])   # 본문 13절
    calm = [23.4, 23.6, 23.7, 23.8, 24.1, 24.0, 24.2, 24.2, 24.3, 24.1, 24.0, 23.9]
    times = [f"10:{minute:02d}" for minute in range(12)]
    sensor_table = pd.DataFrame([[value - 0.3 for value in calm], [value + 3.0 for value in calm],
                                 [38.9 if minute == 7 else value + 0.2 for minute, value in enumerate(calm)]],
                                index=["A", "B", "C"], columns=times)
    small_table = pd.DataFrame([[24.0, NAN, 24.5], [27.1, 27.3, 27.0]], index=["line-1", "line-2"],
                               columns=["09:40", "09:41", "09:42"])
    return (
        ChartSpecification("draw_temperature_line", (
            ChartCase((lecture,), "본문 20절의 12행", temperature_line_requirements(lecture)),
            ChartCase((with_gaps,), "10분 끊김, 채우지 않은 두 칸, 점검 대상 2개, 인덱스 50부터",
                      temperature_line_requirements(with_gaps)),
        )),
        ChartSpecification("draw_sensor_means", (
            ChartCase((lecture_means,), "본문 12절", sensor_means_requirements(lecture_means)),
            ChartCase((other_means,), "순서는 means 그대로, 24.0은 24.00으로", sensor_means_requirements(other_means)),
        )),
        ChartSpecification("draw_distribution", (
            ChartCase((histogram_values, 4), "본문 13절", distribution_requirements(histogram_values, 4)),
            ChartCase((pd.Series(lecture_c), 5), "NaN이 하나 섞인 본문 20절 값", distribution_requirements(pd.Series(lecture_c), 5)),
            ChartCase((pd.Series([NAN, NAN]), 4), "숫자가 없으면 ValueError", expected_error=ValueError),
        )),
        ChartSpecification("draw_sensor_heatmap", (
            ChartCase((sensor_table,), "센서 3개 × 12분, 10:07의 C", heatmap_requirements(sensor_table)),
            ChartCase((small_table,), "NaN 한 칸, 다른 센서 이름과 시각", heatmap_requirements(small_table)),
        )),
    )


# --- 실행과 보고 ---
def run_chart_case(function: Callable, case: ChartCase) -> ChartResult:
    figure = Figure(figsize=(8, 4), layout="constrained")
    axes = figure.subplots()
    arguments = copy.deepcopy(case.arguments)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            function(axes, *arguments)
    except NotImplementedError:
        return ChartResult(case, ChartStatus.NOT_WRITTEN, (), figure)
    except Exception as error:  # 학습자 코드의 오류를 사례별로 보여 주는 것이 목적이다
        if case.expected_error is not None and isinstance(error, case.expected_error):
            return ChartResult(case, ChartStatus.PASS, (), figure)
        return ChartResult(case, ChartStatus.ERROR, (f"{type(error).__name__}: {error}",), figure)
    if case.expected_error is not None:
        return ChartResult(case, ChartStatus.FAIL,
                           (f"{case.expected_error.__name__}로 거절해야 할 입력에 그림을 그렸다",), figure)
    missing = tuple(requirement.description for requirement in case.requirements
                    if not _is_met_safely(requirement, axes))
    if missing:
        hint = () if has_drawing(axes) else ("axes에 아무것도 그려지지 않았다 (plt.이 아니라 받은 axes.에 그린다)",)
        return ChartResult(case, ChartStatus.FAIL, hint + missing, figure)
    if not same_value(arguments, case.arguments):
        return ChartResult(case, ChartStatus.ARGUMENT_CHANGED, ("받은 표를 바꿨다 (새 값을 만들어 그린다)",), figure)
    return ChartResult(case, ChartStatus.PASS, (), figure)


def _is_met_safely(requirement: Requirement, axes: Axes) -> bool:
    try:
        return bool(requirement.is_met(axes))
    except (ValueError, TypeError, IndexError, AttributeError):   # 예상과 다른 그림이면 '없음'으로 본다
        return False


def check_charts(module: object, chart_specifications: Sequence[ChartSpecification]) -> dict[str, list[ChartResult] | str]:
    report: dict[str, list[ChartResult] | str] = {}
    for specification in chart_specifications:
        function = getattr(module, specification.name, None)
        if not callable(function):
            report[specification.name] = "함수가 없다 (이름을 바꾸지 않았는지 확인)"
            continue
        report[specification.name] = [run_chart_case(function, case) for case in specification.cases]
    return report


def format_report(report: dict[str, list[ChartResult] | str]) -> str:
    lines = []
    for name, results in report.items():
        if isinstance(results, str):
            lines.append(f"■ {name}: {results}")
            continue
        passed = sum(result.status is ChartStatus.PASS for result in results)
        lines.append(f"■ {name}: {passed}/{len(results)} 통과")
        if all(result.status is ChartStatus.NOT_WRITTEN for result in results):
            lines.append("    아직 작성하지 않았다 (raise NotImplementedError 줄을 지우고 작성한다)")
            continue
        for number, result in enumerate(results, 1):
            if result.status is ChartStatus.PASS:
                continue
            lines.append(f"    [{result.status.value}] 사례 {number} ({result.case.note})")
            lines += [f"        - {detail}" for detail in result.details]
    return "\n".join(lines)


def all_passed(report: dict[str, list[ChartResult] | str]) -> bool:
    return all(not isinstance(results, str) and all(result.status is ChartStatus.PASS for result in results)
               for results in report.values())


def save_figures(report: dict[str, list[ChartResult] | str], folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    saved = []
    for name, results in report.items():
        if isinstance(results, str):
            continue
        for number, result in enumerate(results, 1):
            if result.status is not ChartStatus.NOT_WRITTEN:
                path = folder / f"{name}-{number}.png"
                result.figure.savefig(path)
                saved.append(path)
    return saved


def main(arguments: Sequence[str] | None = None) -> int:
    """종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함."""
    parser = argparse.ArgumentParser(description="그림 연습 문제 점검")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--save", type=Path, help="사례마다 그린 그림을 저장할 폴더")
    options = parser.parse_args(arguments)
    try:
        module = load_exercise_module(options.file)
    except ModuleLoadError as error:
        print(f"불러오기 실패 — {error}")
        return 2
    report = check_charts(module, specifications())
    print(format_report(report))
    if options.save is not None:
        saved = save_figures(report, options.save)
        print(f"그림 {len(saved)}개 저장: {options.save}")
    return 0 if all_passed(report) else 1


if __name__ == "__main__":
    sys.exit(main())
