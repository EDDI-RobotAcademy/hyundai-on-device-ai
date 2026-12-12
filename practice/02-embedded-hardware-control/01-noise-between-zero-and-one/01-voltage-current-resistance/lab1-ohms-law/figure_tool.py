"""이번 차시 그림 도구의 공통 부분 (Lab 1~4가 함께 쓴다): 그림 목록, 이름 고르기, PNG 저장.

- pyplot을 쓰지 않고 Figure 객체에 직접 그린다. 화면 창이 뜨지 않으므로 모니터 없는 장비에서도 실행된다.
- 그림 함수는 Figure를 채우고, 그림을 숫자로 확인할 수 있는 문장 목록(facts)을 돌려준다.
  그림을 보지 못하는 환경에서도 화면 출력만으로 같은 내용을 확인할 수 있게 하려는 것이다.
- 그림 안의 글자는 영어로 적는다 (한글 글꼴이 없는 장비가 많다). 설명은 화면 출력(한국어)에 있다.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

from matplotlib.figure import Figure

FIGURE_DPI = 100


@dataclass(frozen=True)
class FigureEntry:
    lecture_section: str
    question: str
    draw: Callable[[Figure], list[str]]
    size_inches: tuple[float, float] = (10, 4)
    origin_note: str = "calculated from ideal models, not measured"   # 그림 맨 위에 붙는 '이 숫자는 어디서 왔나'


def format_list(entries: Mapping[str, FigureEntry]) -> str:
    width = max(len(name) for name in entries) + 1
    lines = [f"  {name:<{width}} (본문 {entry.lecture_section}절) {entry.question}" for name, entry in entries.items()]
    return "\n".join(["그림 목록 (draw 이름 [이름 ...] [--output 폴더], 전부는 draw all):", *lines])


def selected_names(names: Sequence[str], entries: Mapping[str, FigureEntry]) -> list[str]:
    if list(names) == ["all"]:
        return list(entries)
    unknown = [name for name in names if name not in entries]
    if unknown:
        raise ValueError(f"없는 그림: {', '.join(unknown)} (list로 목록을 본다)")
    return list(dict.fromkeys(names))


def render_figure(name: str, entries: Mapping[str, FigureEntry]) -> tuple[Figure, list[str]]:
    entry = entries[name]
    figure = Figure(figsize=entry.size_inches, dpi=FIGURE_DPI, layout="constrained")
    facts = entry.draw(figure)
    figure.suptitle(f"{name} ({entry.origin_note})")
    return figure, facts


def save_figures(names: Sequence[str], output: Path, entries: Mapping[str, FigureEntry]) -> str:
    selected = selected_names(names, entries)   # 잘못된 이름이면 폴더를 만들기 전에 거절한다
    output.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for name in selected:
        figure, facts = render_figure(name, entries)
        path = output / f"{name}.png"
        figure.savefig(path)
        entry = entries[name]
        lines.append(f"[{name}] 본문 {entry.lecture_section}절 — {entry.question}")
        lines += [f"  저장: {path}"] + [f"  - {fact}" for fact in facts]
    return "\n".join(lines)


def add_figure_commands(commands: argparse._SubParsersAction, default_output: Path) -> None:
    """list, draw 명령을 붙인다."""
    commands.add_parser("list", help="그림 목록과 질문")
    draw = commands.add_parser("draw", help="그림을 PNG로 저장하고 확인용 숫자를 출력")
    draw.add_argument("names", nargs="+")
    draw.add_argument("--output", type=Path, default=default_output)


def run_figure_command(options: argparse.Namespace, entries: Mapping[str, FigureEntry]) -> str:
    if options.command_name == "list":
        return format_list(entries)
    return save_figures(options.names, options.output, entries)


def number_text(value: float) -> str:
    """유효 숫자 4자리. 3.3 / 330 = 0.009999999999999998도 0.01로 보인다.
    1000 이상은 지수 표기(1e+04) 대신 10000처럼 보이도록 자리를 늘리고, 100만 이상은 정수로 쓴다 (10000000)."""
    if abs(value) >= 1_000_000:
        return f"{value:.0f}"
    return f"{value:.6g}" if abs(value) >= 1000 else f"{value:.4g}"
