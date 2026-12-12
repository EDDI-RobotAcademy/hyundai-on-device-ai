"""슬라이더로 값을 바꾸며 그림을 보는 'explore' 명령의 공통 부분 (이번 차시 Lab 1~4가 함께 쓴다).

- 화면 창(GUI)이 있는 PC·Raspberry Pi 데스크톱에서 `explore`를 실행하면 슬라이더 창이 뜬다.
  슬라이더를 움직이면 그림과 오른쪽 숫자가 바로 바뀐다. 창을 닫으면 명령이 끝난다.
- 창을 띄울 수 없는 환경(모니터 없는 SSH, Agg 백엔드)에서는 조용히 넘어가지 않고 오류로 알린다.
  그때는 `explore --snapshot 파일.png`로 같은 화면을 PNG로 저장하거나 `draw`를 쓴다.
- Lab 도구는 슬라이더 목록(ControlSpecification)과 다시 그리는 함수(redraw)만 정한다.
  redraw(plot_axes, values)는 축을 새로 그리고, 오른쪽에 보일 숫자 문장(영어) 목록을 돌려준다.
- 창 안의 글자는 영어다 (한글 글꼴이 없는 장비가 많다). 계산은 모두 이상적 모델이며 장비에 접근하지 않는다.
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.text import Text
from matplotlib.widgets import Slider

EXPLORER_SIZE_INCHES = (12.0, 7.0)
EXPLORER_DPI = 100
NON_INTERACTIVE_BACKENDS = frozenset({"agg", "pdf", "ps", "svg", "pgf", "cairo", "template"})
PLOT_LEFT = 0.07
PLOT_RIGHT = 0.70
PLOT_TOP = 0.90
SLIDER_ROW_HEIGHT = 0.05
PLOT_GAP = 0.07

Redraw = Callable[[list[Axes], Mapping[str, float]], list[str]]


class ExplorerUnavailable(RuntimeError):
    """화면 창을 띄울 수 없는 환경이다."""


@dataclass(frozen=True)
class ControlSpecification:
    name: str            # 명령줄 옵션 이름 (--name) 이자 redraw가 받는 키
    label: str           # 슬라이더 옆 글자 (영어, 단위 포함)
    minimum: float
    maximum: float
    initial: float
    step: float

    def __post_init__(self) -> None:
        if not (math.isfinite(self.minimum) and math.isfinite(self.maximum) and self.minimum < self.maximum):
            raise ValueError(f"{self.name}: 범위가 잘못되었다")
        if not self.step > 0:
            raise ValueError(f"{self.name}: step은 0보다 커야 한다")
        require_within(self, self.initial)


def require_within(control: ControlSpecification, value: float) -> None:
    if not math.isfinite(value) or not control.minimum <= value <= control.maximum:
        raise ValueError(f"--{control.name}은(는) {control.minimum:g} ~ {control.maximum:g} 사이여야 한다: {value}")


@dataclass
class Explorer:
    """만들어진 화면. 슬라이더 객체를 들고 있어야 창이 열려 있는 동안 반응한다."""
    figure: Figure
    plot_axes: list[Axes]
    sliders: dict[str, Slider]
    readout: Text

    def values(self) -> dict[str, float]:
        return {name: float(slider.val) for name, slider in self.sliders.items()}

    def readout_lines(self) -> list[str]:
        return self.readout.get_text().split("\n")


def build_explorer(figure: Figure, title: str, plot_count: int, controls: Sequence[ControlSpecification],
                   redraw: Redraw, initial: Mapping[str, float] | None = None) -> Explorer:
    """그림 축(plot_count개, 위에서 아래로), 오른쪽 숫자 칸, 아래 슬라이더를 배치하고 연결한다."""
    if plot_count < 1:
        raise ValueError("plot_count는 1 이상")
    start = dict(initial or {})
    for control in controls:
        require_within(control, start.setdefault(control.name, control.initial))
    slider_band = SLIDER_ROW_HEIGHT * len(controls) + 0.06
    plot_bottom = slider_band + 0.08
    height = (PLOT_TOP - plot_bottom - PLOT_GAP * (plot_count - 1)) / plot_count
    plot_axes = [figure.add_axes((PLOT_LEFT, PLOT_TOP - (index + 1) * height - index * PLOT_GAP,
                                  PLOT_RIGHT - PLOT_LEFT, height)) for index in range(plot_count)]
    readout_axes = figure.add_axes((PLOT_RIGHT + 0.03, plot_bottom, 0.98 - PLOT_RIGHT - 0.03, PLOT_TOP - plot_bottom))
    readout_axes.set_axis_off()
    readout = readout_axes.text(0.0, 1.0, "", va="top", ha="left", family="monospace", fontsize=9, wrap=True)
    sliders: dict[str, Slider] = {}
    for row, control in enumerate(controls):
        slider_axes = figure.add_axes((0.25, slider_band - (row + 1) * SLIDER_ROW_HEIGHT, 0.55, SLIDER_ROW_HEIGHT * 0.6))
        sliders[control.name] = Slider(slider_axes, control.label, control.minimum, control.maximum,
                                       valinit=start[control.name], valstep=control.step)
    figure.suptitle(title)

    def refresh(_: float | None = None) -> None:
        values = {name: float(slider.val) for name, slider in sliders.items()}
        for axes in plot_axes:
            axes.clear()
        readout.set_text("\n".join(redraw(plot_axes, values)))
        figure.canvas.draw_idle()

    for slider in sliders.values():
        slider.on_changed(refresh)
    refresh()
    return Explorer(figure, plot_axes, sliders, readout)


def add_explore_command(commands: argparse._SubParsersAction, controls: Sequence[ControlSpecification]) -> None:
    """explore 명령: 슬라이더 시작값 옵션(--이름)과 --snapshot을 붙인다."""
    explore = commands.add_parser("explore", help="슬라이더 창으로 값을 바꾸며 본다 (--snapshot이면 PNG로 저장)")
    for control in controls:
        explore.add_argument(f"--{control.name}", dest=control.name.replace("-", "_"), type=float, default=control.initial,
                             help=f"시작값 ({control.minimum:g} ~ {control.maximum:g}, 기본 {control.initial:g})")
    explore.add_argument("--snapshot", type=Path, help="창을 띄우지 않고 이 PNG 파일로 저장한다")


def run_explore_command(options: argparse.Namespace, title: str, plot_count: int,
                        controls: Sequence[ControlSpecification], redraw: Redraw) -> str:
    initial = {control.name: getattr(options, control.name.replace("-", "_")) for control in controls}
    for control in controls:
        require_within(control, initial[control.name])
    if options.snapshot is not None:
        explorer = snapshot_explorer(title, plot_count, controls, redraw, initial)
        options.snapshot.parent.mkdir(parents=True, exist_ok=True)
        explorer.figure.savefig(options.snapshot)
        return "\n".join([f"저장: {options.snapshot}", *explorer.readout_lines()])
    open_window(title, plot_count, controls, redraw, initial)
    return "창을 닫았다."


def snapshot_explorer(title: str, plot_count: int, controls: Sequence[ControlSpecification], redraw: Redraw,
                      initial: Mapping[str, float] | None = None) -> Explorer:
    """창 없이 같은 화면을 만든다 (PNG 저장, 테스트). 슬라이더의 set_val로 값을 바꿔 볼 수 있다."""
    figure = Figure(figsize=EXPLORER_SIZE_INCHES, dpi=EXPLORER_DPI)
    FigureCanvasAgg(figure)
    return build_explorer(figure, title, plot_count, controls, redraw, initial)


def open_window(title: str, plot_count: int, controls: Sequence[ControlSpecification], redraw: Redraw,
                initial: Mapping[str, float]) -> None:
    import matplotlib.pyplot as pyplot   # 창이 필요할 때만 불러온다 (import 시점에 화면을 건드리지 않는다)

    backend = pyplot.get_backend().lower()
    if backend in NON_INTERACTIVE_BACKENDS or "inline" in backend:
        raise ExplorerUnavailable(f"화면 창을 띄울 수 없는 환경이다 (Matplotlib 백엔드 {backend}). "
                                  "explore --snapshot 파일.png 로 저장하거나 draw 명령을 쓴다")
    figure = pyplot.figure(figsize=EXPLORER_SIZE_INCHES, dpi=EXPLORER_DPI)
    explorer = build_explorer(figure, title, plot_count, controls, redraw, initial)
    pyplot.show()          # 창을 닫을 때까지 기다린다
    pyplot.close(explorer.figure)
