"""시간을 느리게 돌려 보는 'animate' 명령의 공통 부분 (이번 차시 Lab 1~3이 함께 쓴다).

- 나노초·마이크로초에 일어나는 일을 사람이 볼 수 있게 수백만 배 느리게 그린다. 화면 속도는 실제 속도가 아니다.
- 화면 창이 있으면 애니메이션 창을 띄운다. 창을 닫으면 끝난다.
- 창을 띄울 수 없으면(모니터 없는 SSH, Agg 백엔드) 조용히 넘어가지 않고 ExplorerUnavailable로 알린다.
  그때는 `animate --save 파일.gif`로 같은 장면을 GIF로 저장한다 (Matplotlib에 딸린 Pillow를 쓴다. 새 패키지 없음).
- Lab 도구는 시작값 목록(ControlSpecification, 5차시 슬라이더 도구와 같은 형식)과 장면 함수만 정한다.
  장면 함수 build(figure, values)는 축을 배치하고 (update, 프레임 수)를 돌려준다.
  update(frame)는 그 프레임을 그리고, 아래쪽 상태 줄에 보일 문장(영어) 목록을 돌려준다.
- 그림 안의 글자는 영어다. 계산은 이상적 모델이며 GPIO·장비에 접근하지 않는다. 'LED'는 화면 속 그림이다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.text import Text

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "05-pwm-duty-signal-analysis" / "lab1-period-and-duty"))
from explorer_tool import NON_INTERACTIVE_BACKENDS, ControlSpecification, ExplorerUnavailable, require_within  # noqa: E402

ANIMATION_SIZE_INCHES = (12.0, 7.0)
ANIMATION_DPI = 80
FRAME_MILLISECONDS = 80
GIF_FRAMES_PER_SECOND = 12
STATUS_HEIGHT = 0.12

SceneUpdate = Callable[[int], list[str]]
SceneBuilder = Callable[[Figure, Mapping[str, float]], tuple[SceneUpdate, int]]

__all__ = ["ControlSpecification", "ExplorerUnavailable", "Scene", "add_animate_command", "build_scene",
           "run_animate_command", "snapshot_scene"]


@dataclass
class Scene:
    figure: Figure
    update: SceneUpdate
    frame_count: int
    status: Text

    def show_frame(self, frame: int) -> list[str]:
        """frame번 장면을 그리고 상태 줄을 돌려준다 (0 ≤ frame < frame_count)."""
        if not 0 <= frame < self.frame_count:
            raise ValueError(f"frame은 0 ~ {self.frame_count - 1}: {frame}")
        lines = self.update(frame)
        self.status.set_text("\n".join(lines))
        return lines

    def draw_for_animation(self, frame: int) -> list:
        """FuncAnimation이 부르는 함수. blit을 쓰지 않으므로 바뀐 그림 목록은 돌려주지 않는다."""
        self.show_frame(frame)
        return []


def build_scene(figure: Figure, title: str, controls: Sequence[ControlSpecification], build: SceneBuilder,
                initial: Mapping[str, float] | None = None) -> Scene:
    values = dict(initial or {})
    for control in controls:
        require_within(control, values.setdefault(control.name, control.initial))
    figure.suptitle(title)
    status = figure.text(0.02, 0.015, "", family="monospace", fontsize=9, va="bottom")
    update, frame_count = build(figure, values)
    if frame_count < 1:
        raise ValueError("장면의 프레임 수는 1 이상")
    scene = Scene(figure, update, frame_count, status)
    scene.show_frame(0)
    return scene


def snapshot_scene(title: str, controls: Sequence[ControlSpecification], build: SceneBuilder,
                   initial: Mapping[str, float] | None = None) -> Scene:
    """창 없이 장면을 만든다 (GIF 저장, 테스트)."""
    figure = Figure(figsize=ANIMATION_SIZE_INCHES, dpi=ANIMATION_DPI)
    FigureCanvasAgg(figure)
    return build_scene(figure, title, controls, build, initial)


def add_animate_command(commands: argparse._SubParsersAction, controls: Sequence[ControlSpecification], help_text: str) -> None:
    animate = commands.add_parser("animate", help=help_text)
    for control in controls:
        animate.add_argument(f"--{control.name}", dest=control.name.replace("-", "_"), type=float, default=control.initial,
                             help=f"값 ({control.minimum:g} ~ {control.maximum:g}, 기본 {control.initial:g})")
    animate.add_argument("--save", type=Path, help="창을 띄우지 않고 이 GIF 파일로 저장한다")


def run_animate_command(options: argparse.Namespace, title: str, controls: Sequence[ControlSpecification],
                        build: SceneBuilder) -> str:
    initial = {control.name: getattr(options, control.name.replace("-", "_")) for control in controls}
    for control in controls:
        require_within(control, initial[control.name])
    if options.save is not None:
        if options.save.suffix.lower() != ".gif":
            raise ValueError(f"--save는 .gif 파일이어야 한다: {options.save}")
        scene = snapshot_scene(title, controls, build, initial)
        options.save.parent.mkdir(parents=True, exist_ok=True)
        animation = FuncAnimation(scene.figure, scene.draw_for_animation, frames=scene.frame_count,
                                  interval=FRAME_MILLISECONDS, blit=False, repeat=False)
        animation.save(options.save, writer=PillowWriter(fps=GIF_FRAMES_PER_SECOND))
        return "\n".join([f"저장: {options.save} ({scene.frame_count}프레임)", *scene.show_frame(scene.frame_count - 1)])
    open_window(title, controls, build, initial)
    return "창을 닫았다."


def open_window(title: str, controls: Sequence[ControlSpecification], build: SceneBuilder, initial: Mapping[str, float]) -> None:
    import matplotlib.pyplot as pyplot   # 창이 필요할 때만 불러온다

    backend = pyplot.get_backend().lower()
    if backend in NON_INTERACTIVE_BACKENDS or "inline" in backend:
        raise ExplorerUnavailable(f"화면 창을 띄울 수 없는 환경이다 (Matplotlib 백엔드 {backend}). "
                                  "animate --save 파일.gif 로 저장한다")
    figure = pyplot.figure(figsize=ANIMATION_SIZE_INCHES, dpi=ANIMATION_DPI)
    scene = build_scene(figure, title, controls, build, initial)
    animation = FuncAnimation(figure, scene.draw_for_animation, frames=scene.frame_count,
                              interval=FRAME_MILLISECONDS, blit=False, repeat=True)
    pyplot.show()          # 창을 닫을 때까지 기다린다. animation 변수가 살아 있어야 움직인다
    del animation
    pyplot.close(figure)
