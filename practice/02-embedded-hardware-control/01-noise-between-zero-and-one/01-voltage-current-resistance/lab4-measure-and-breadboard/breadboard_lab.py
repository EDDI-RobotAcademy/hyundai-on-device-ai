"""Lab 4-B: 브레드보드는 보이는 구멍이 전부 연결되어 있지 않다 (본문 02, 11, 15, 19절).

명령:
  list                          배치 예 목록과 질문
  diagnose 이름 [이름 ...]      배치를 연결 그룹(net)으로 바꾸고, 전원 +에서 -까지 닫힌 경로가 있는지 판단한다 (diagnose all)
  draw 이름 [이름 ...] [--output 폴더]   브레드보드 그림 (draw all)

브레드보드 모델 (흔한 830구멍 제품을 줄인 것)
- 줄(row) 1~30, 열 a~j. 같은 줄의 a~e가 한 그룹, f~j가 또 한 그룹이다. 가운데 홈이 둘을 나눈다
- 위 레일 T+, T-와 아래 레일 B+, B-는 각각 1~30이 한 그룹이다. rails_split이면 15와 16 사이가 끊겨 있다
- 구멍 이름: "c8"(8번 줄 c열), "T+3"(위 + 레일 3번 자리)
- 전원(3.3V)은 T+1에, GND는 T-1에 연결되어 있다고 본다
실제 제품은 레일 위치·끊김·번호가 다를 수 있다. 자기 브레드보드는 사진이나 제품 설명, 멀티미터 통전 확인으로 확인한다.
LED는 Lab 3의 고정 Vf 모델(2.0V 가정)로 계산한다. 이 파일은 그림과 계산만 한다. 실제 회로에 전원을 넣지 않는다.
"""

from __future__ import annotations

import argparse
import enum
import functools
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-ohms-law"))
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI_PER_BASE = 1000.0
SUPPLY_VOLTS = 3.3
ASSUMED_FORWARD_VOLTS = 2.0
ROW_COUNT = 30
RAIL_SPLIT_AFTER_ROW = 15
LEFT_COLUMNS = "abcde"
RIGHT_COLUMNS = "fghij"
SUPPLY_POSITIVE_HOLE = "T+1"
SUPPLY_NEGATIVE_HOLE = "T-1"
STRIP_HOLE = re.compile(r"([a-j])(\d{1,2})")
RAIL_HOLE = re.compile(r"([TB])([+-])(\d{1,2})")


class PartKind(enum.Enum):
    WIRE = "점퍼선"
    RESISTOR = "저항"
    LED = "LED"


@dataclass(frozen=True)
class Part:
    kind: PartKind
    label: str
    first_hole: str                    # LED는 애노드(+, 긴 다리)
    second_hole: str                   # LED는 캐소드(-, 짧은 다리)
    resistance_ohms: float | None = None


@dataclass(frozen=True)
class Layout:
    description: str
    question: str
    parts: tuple[Part, ...]
    rails_split: bool = False


class Verdict(enum.Enum):
    LED_ON = "LED ON"
    OPEN_CIRCUIT = "OPEN CIRCUIT: LED off"
    LED_REVERSED = "LED REVERSED: LED off"
    LED_BYPASSED = "LED BYPASSED: current flows, LED off"
    NO_CURRENT_LIMIT = "NO SERIES RESISTOR: LED at risk"
    SUPPLY_SHORT = "SUPPLY SHORT: + and - connected"


@dataclass(frozen=True)
class Diagnosis:
    verdict: Verdict
    path_labels: tuple[str, ...]          # 전원 +에서 -까지 지나는 부품 (경로가 없으면 빈 튜플)
    findings: tuple[str, ...]
    model_current_amperes: float | None   # LED_ON, LED_BYPASSED일 때 모델 전류


# --- 구멍 → 연결 그룹 ---
def _row_number(text: str, hole: str) -> int:
    row = int(text)
    if not 1 <= row <= ROW_COUNT:
        raise ValueError(f"줄 번호는 1~{ROW_COUNT}: {hole}")
    return row


def hole_group(hole: str, rails_split: bool) -> str:
    """구멍이 속한 연결 그룹의 이름. 같은 이름이면 보드 안에서 이미 이어져 있다."""
    strip = STRIP_HOLE.fullmatch(hole)
    if strip:
        column, row = strip.group(1), _row_number(strip.group(2), hole)
        return f"row {row} a-e" if column in LEFT_COLUMNS else f"row {row} f-j"
    rail = RAIL_HOLE.fullmatch(hole)
    if rail:
        side, sign, position = rail.group(1), rail.group(2), _row_number(rail.group(3), hole)
        if not rails_split:
            return f"rail {side}{sign}"
        half = f"1-{RAIL_SPLIT_AFTER_ROW}" if position <= RAIL_SPLIT_AFTER_ROW else f"{RAIL_SPLIT_AFTER_ROW + 1}-{ROW_COUNT}"
        return f"rail {side}{sign} {half}"
    raise ValueError(f"구멍 이름을 알 수 없다: {hole!r} (예: c8, T+3)")


# --- 연결 그룹 → net, 경로 찾기 ---
class _NetBuilder:
    """점퍼선으로 이어진 그룹을 하나의 net으로 묶는다 (union-find)."""

    def __init__(self) -> None:
        self._parent: dict[str, str] = {}

    def find(self, group: str) -> str:
        self._parent.setdefault(group, group)
        while self._parent[group] != group:
            self._parent[group] = self._parent[self._parent[group]]
            group = self._parent[group]
        return group

    def join(self, first: str, second: str) -> None:
        first_root, second_root = self.find(first), self.find(second)
        if first_root != second_root:
            self._parent[max(first_root, second_root)] = min(first_root, second_root)


def _find_path(start: str, goal: str, edges: Sequence[tuple[str, str, Part, bool]]) -> list[Part] | None:
    """start net에서 goal net까지 부품을 한 번씩만 지나는 경로. edges: (net, net, 부품, 양방향인가)."""
    def search(net: str, visited: frozenset[str], used: tuple[Part, ...]) -> list[Part] | None:
        if net == goal:
            return list(used)
        for first, second, part, both_ways in edges:
            if part in used:
                continue
            for source, target in ((first, second), (second, first)) if both_ways else ((first, second),):
                if source == net and target not in visited:
                    found = search(target, visited | {target}, used + (part,))
                    if found is not None:
                        return found
        return None
    return search(start, frozenset({start}), ())


def diagnose(layout: Layout) -> Diagnosis:
    nets = _NetBuilder()
    group_of = functools.partial(hole_group, rails_split=layout.rails_split)
    for part in layout.parts:
        first, second = group_of(part.first_hole), group_of(part.second_hole)
        if part.kind is PartKind.WIRE:
            nets.join(first, second)
        else:
            nets.find(first)
            nets.find(second)
    positive, negative = nets.find(group_of(SUPPLY_POSITIVE_HOLE)), nets.find(group_of(SUPPLY_NEGATIVE_HOLE))
    findings: list[str] = []
    if positive == negative:
        return Diagnosis(Verdict.SUPPLY_SHORT, (), ("전원 +와 -가 점퍼선만으로 이어졌다: 단락. 전원과 배선이 손상될 수 있다 (본문 02절)",), None)

    components = [part for part in layout.parts if part.kind is not PartKind.WIRE]
    for part in components:
        if part.kind is PartKind.LED and nets.find(group_of(part.first_hole)) == nets.find(group_of(part.second_hole)):
            findings.append(f"{part.label}의 두 다리({part.first_hole}, {part.second_hole})가 같은 연결 그룹"
                            f" '{group_of(part.first_hole)}'에 있다: 양 끝이 이미 이어져 LED로 전류가 지나가지 않는다")
    if layout.rails_split:
        split_rails = sorted({group_of(hole) for part in layout.parts for hole in (part.first_hole, part.second_hole)
                              if hole.startswith(("T", "B")) and nets.find(group_of(hole)) not in (positive, negative)})
        findings += [f"'{rail}'은 전원과 이어져 있지 않다: 이 브레드보드는 레일이 {RAIL_SPLIT_AFTER_ROW}번과"
                     f" {RAIL_SPLIT_AFTER_ROW + 1}번 사이에서 끊겨 있다" for rail in split_rails]

    def edges(respect_polarity: bool) -> list[tuple[str, str, Part, bool]]:
        return [(nets.find(group_of(part.first_hole)), nets.find(group_of(part.second_hole)), part,
                 part.kind is not PartKind.LED or not respect_polarity) for part in components]

    path = _find_path(positive, negative, edges(respect_polarity=True))
    if path is None:
        if _find_path(positive, negative, edges(respect_polarity=False)) is not None:
            return Diagnosis(Verdict.LED_REVERSED, (), tuple(findings + [
                "경로는 있지만 LED가 반대 방향이다: 애노드(긴 다리)가 전원 + 쪽이어야 한다 (본문 11, 19절)"]), None)
        touched = [nets.find(group_of(hole)) for part in components for hole in (part.first_hole, part.second_hole)]
        dangling = sorted({net for net in touched if touched.count(net) == 1 and net not in (positive, negative)})
        all_groups = {group_of(hole) for part in layout.parts for hole in (part.first_hole, part.second_hole)}
        members = {net: " + ".join(sorted(group for group in all_groups if nets.find(group) == net)) for net in dangling}
        return Diagnosis(Verdict.OPEN_CIRCUIT, (), tuple(findings + [
            "전원 +에서 -까지 닫힌 경로가 없다 (본문 02절)"]
            + [f"부품 다리가 하나만 닿아 끝이 열린 곳: {members[net]}" for net in dangling]), None)

    labels = tuple(part.label for part in path)
    total_ohms = sum(part.resistance_ohms or 0.0 for part in path if part.kind is PartKind.RESISTOR)
    led_count = sum(part.kind is PartKind.LED for part in path)
    if total_ohms == 0:
        return Diagnosis(Verdict.NO_CURRENT_LIMIT, labels, tuple(findings + [
            "경로에 저항이 없다: 이 모델로는 전류를 정할 수 없고 LED나 GPIO가 손상될 수 있다 (본문 11, 17절)"]), None)
    headroom_volts = max(SUPPLY_VOLTS - led_count * ASSUMED_FORWARD_VOLTS, 0.0)
    current_amperes = headroom_volts / total_ohms
    if led_count == 0:
        return Diagnosis(Verdict.LED_BYPASSED, labels, tuple(findings + [
            f"회로는 닫혀 저항으로 {number_text(current_amperes * MILLI_PER_BASE)} mA가 흐르지만 LED는 경로에 없다"]),
            current_amperes)
    return Diagnosis(Verdict.LED_ON, labels, tuple(findings + [
        f"모델 전류 ({number_text(SUPPLY_VOLTS)} - {number_text(ASSUMED_FORWARD_VOLTS)}) ÷ {number_text(total_ohms)}"
        f" = {number_text(current_amperes * MILLI_PER_BASE)} mA (Vf 2.0V 가정, Lab 3)"]), current_amperes)


# --- 배치 예 ---
def wire(label: str, first_hole: str, second_hole: str) -> Part:
    return Part(PartKind.WIRE, label, first_hole, second_hole)


def resistor(label: str, first_hole: str, second_hole: str, resistance_ohms: float) -> Part:
    return Part(PartKind.RESISTOR, label, first_hole, second_hole, resistance_ohms)


def led(label: str, anode_hole: str, cathode_hole: str) -> Part:
    return Part(PartKind.LED, label, anode_hole, cathode_hole)


def _led_circuit(start_row: int, led_part: Part, with_resistor: bool = True) -> tuple[Part, ...]:
    """T+ → (start) → 저항 → (start+5) → LED → (start+7) → T-. led_part만 바꿔 끼운다."""
    resistor_row, led_end_row = start_row + 5, start_row + 7
    head = (wire("W1", f"T+{start_row}", f"a{start_row}"), resistor("R1", f"b{start_row}", f"b{resistor_row}", 470.0)) \
        if with_resistor else (wire("W1", f"T+{start_row}", f"a{resistor_row}"),)
    return head + (led_part, wire("W2", f"a{led_end_row}", f"T-{led_end_row}"))


LAYOUTS: dict[str, Layout] = {
    "working": Layout("3.3V → 470Ω → LED → GND, 부품마다 다른 줄", "LED 전류는 얼마인가? (Lab 3의 2.77mA와 같은가)",
                      _led_circuit(3, led("D1", "c8", "c10"))),
    "led-same-strip": Layout("LED를 한 줄(8번) 안에 눕혀 꽂았다", "LED 두 다리가 같은 그룹이면 무엇이 일어나는가?",
                             _led_circuit(3, led("D1", "c8", "e8"))),
    "reversed-led": Layout("LED의 긴 다리를 10번 줄에 꽂았다", "경로는 이어졌는데 LED가 켜지지 않는 이유는?",
                           _led_circuit(3, led("D1", "c10", "c8"))),
    "no-resistor": Layout("저항 없이 T+에서 LED로 바로", "전류 제한 저항이 없으면 도구는 무엇을 경고하는가?",
                          _led_circuit(3, led("D1", "c8", "c10"), with_resistor=False)),
    "split-rail": Layout("working과 같은 회로를 20번 줄 이후에, 레일이 가운데서 끊긴 보드", "외형은 맞는데 왜 켜지지 않는가?",
                         _led_circuit(20, led("D1", "c25", "c27")), rails_split=True),
    "split-rail-bridged": Layout("split-rail에 레일 이음선 두 개(15 → 16)를 더했다", "끊긴 레일을 이으면 다시 켜지는가?",
                                 _led_circuit(20, led("D1", "c25", "c27"))
                                 + (wire("J1", "T+15", "T+16"), wire("J2", "T-15", "T-16")), rails_split=True),
}


def diagnosis_report(name: str) -> list[str]:
    layout = LAYOUTS[name]
    result = diagnose(layout)
    lines = [f"[{name}] {layout.description}", f"  질문: {layout.question}",
             "  부품: " + ", ".join(f"{part.label} {part.kind.value} {part.first_hole}→{part.second_hole}" for part in layout.parts),
             f"  판정: {result.verdict.value}"]
    if result.path_labels:
        lines.append(f"  경로: + → {' → '.join(result.path_labels)} → -")
    return lines + [f"  - {finding}" for finding in result.findings]


# --- 그림 ---
ROW_Y = {**{column: 10 - index for index, column in enumerate(LEFT_COLUMNS)},
         **{column: 4 - index for index, column in enumerate(RIGHT_COLUMNS)}}
RAIL_Y = {"T-": 11.6, "T+": 12.4, "B-": -1.6, "B+": -2.4}
RAIL_COLORS = {"+": "tab:red", "-": "tab:blue"}
PART_STYLES = {PartKind.WIRE: ("#1f77b4", 2.5), PartKind.RESISTOR: ("#b5651d", 6.0), PartKind.LED: ("#d62728", 4.0)}


def hole_position(hole: str) -> tuple[float, float]:
    strip = STRIP_HOLE.fullmatch(hole)
    if strip:
        return float(_row_number(strip.group(2), hole)), float(ROW_Y[strip.group(1)])
    rail = RAIL_HOLE.fullmatch(hole)
    if rail:
        return float(_row_number(rail.group(3), hole)), RAIL_Y[rail.group(1) + rail.group(2)]
    raise ValueError(f"구멍 이름을 알 수 없다: {hole!r}")


def _draw_board(axes: Axes, rails_split: bool, path_groups: set[str]) -> None:
    axes.add_patch(FancyBboxPatch((0.2, -3.0), ROW_COUNT + 0.6, 16.0, boxstyle="round,pad=0.1", facecolor="#f4f1ea",
                                  edgecolor="#bbbbbb"))
    for row in range(1, ROW_COUNT + 1):
        for columns, bottom in ((LEFT_COLUMNS, 5.6), (RIGHT_COLUMNS, -0.4)):
            group = hole_group(f"{columns[0]}{row}", rails_split)
            color = "#b9e4b0" if group in path_groups else "#e3e0d8"
            axes.add_patch(FancyBboxPatch((row - 0.3, bottom), 0.6, 4.8, boxstyle="round,pad=0.02", facecolor=color,
                                          edgecolor="none"))
        for column, y in ROW_Y.items():
            axes.plot(row, y, marker="s", markersize=3, color="#777777")
    axes.add_patch(FancyBboxPatch((0.5, 4.75), ROW_COUNT, 0.5, boxstyle="square,pad=0", facecolor="#d8d4ca",
                                  edgecolor="none"))   # 가운데 홈
    for rail, y in RAIL_Y.items():
        segments = ([(1, RAIL_SPLIT_AFTER_ROW), (RAIL_SPLIT_AFTER_ROW + 1, ROW_COUNT)] if rails_split else [(1, ROW_COUNT)])
        for start, end in segments:
            on_path = hole_group(f"{rail}{start}", rails_split) in path_groups
            axes.plot([start - 0.3, end + 0.3], [y, y], color=RAIL_COLORS[rail[1]], linewidth=4 if on_path else 1.2,
                      alpha=0.9 if on_path else 0.6)
            axes.plot(range(start, end + 1), [y] * (end - start + 1), linestyle="none", marker="s", markersize=3,
                      color="#777777")
        axes.text(-0.4, y, rail, va="center", ha="right", fontsize=8, color=RAIL_COLORS[rail[1]])
    for column, y in ROW_Y.items():
        axes.text(0.1, y, column, va="center", ha="right", fontsize=7, color="#555555")
    for row in (1, 5, 10, 15, 20, 25, 30):
        axes.text(row, 13.1, str(row), ha="center", fontsize=7, color="#555555")
    if rails_split:
        axes.text(RAIL_SPLIT_AFTER_ROW + 0.5, 11.0, "rail break", ha="center", fontsize=7, color="black")


def _draw_part(axes: Axes, part: Part) -> None:
    color, width = PART_STYLES[part.kind]
    (x1, y1), (x2, y2) = hole_position(part.first_hole), hole_position(part.second_hole)
    axes.plot([x1, x2], [y1, y2], color=color, linewidth=width, solid_capstyle="round", zorder=4)
    middle_x, middle_y = (x1 + x2) / 2, (y1 + y2) / 2
    if part.kind is PartKind.LED:
        axes.annotate("", (x2, y2), (middle_x, middle_y), zorder=5,
                      arrowprops={"arrowstyle": "-|>", "color": color, "lw": 2, "mutation_scale": 18})
        axes.plot([x1], [y1], marker="o", markersize=9, markerfacecolor="white", markeredgecolor=color, zorder=6)
        axes.text(x1, y1 + 0.55, "+", ha="center", fontsize=10, color=color, zorder=6)
    text = f"{part.label} {part.resistance_ohms:g} Ω" if part.kind is PartKind.RESISTOR else part.label
    axes.text(middle_x + 0.35, middle_y + 0.35, text, fontsize=8, zorder=6,
              bbox={"boxstyle": "round,pad=0.15", "facecolor": "white", "edgecolor": color, "alpha": 0.9})


def draw_layout(name: str, figure: Figure) -> list[str]:
    layout = LAYOUTS[name]
    result = diagnose(layout)
    path_groups: set[str] = set()
    if result.path_labels:
        on_path = [part for part in layout.parts if part.label in result.path_labels or part.kind is PartKind.WIRE]
        path_groups = {hole_group(hole, layout.rails_split) for part in on_path for hole in (part.first_hole, part.second_hole)}
    axes = figure.subplots()
    _draw_board(axes, layout.rails_split, path_groups)
    for part in layout.parts:
        _draw_part(axes, part)
    for hole, text, text_y in ((SUPPLY_POSITIVE_HOLE, "3.3 V", 13.4), (SUPPLY_NEGATIVE_HOLE, "GND", 10.5)):
        axes.annotate(text, hole_position(hole), (-4.2, text_y), fontsize=8, arrowprops={"arrowstyle": "->", "color": "black"})
    current_text = (f" {number_text(result.model_current_amperes * MILLI_PER_BASE)} mA (model)"
                    if result.model_current_amperes is not None else "")
    axes.set_title(f"{result.verdict.value}{current_text}  —  green strips: groups on the closed path",
                   color="tab:green" if result.verdict is Verdict.LED_ON else "tab:red")
    axes.set_xlim(-4.4, ROW_COUNT + 1.2)
    axes.set_ylim(-3.3, 13.6)
    axes.set_aspect("equal")
    axes.axis("off")
    return [line.strip() for line in diagnosis_report(name)[1:]]


FIGURES: dict[str, FigureEntry] = {
    name: FigureEntry("15" if "rail" in name else "11, 15, 19", layout.question,
                      functools.partial(draw_layout, name), (12, 6.4), "typical breadboard model, not your board")
    for name, layout in LAYOUTS.items()
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="브레드보드 연결 그룹과 닫힌 경로")
    commands = parser.add_subparsers(dest="command_name", required=True)
    diagnose_command = commands.add_parser("diagnose", help="배치를 판정")
    diagnose_command.add_argument("names", nargs="+")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "diagnose":
            names = list(LAYOUTS) if options.names == ["all"] else options.names
            unknown = [name for name in names if name not in LAYOUTS]
            if unknown:
                raise ValueError(f"없는 배치: {', '.join(unknown)} (list로 목록을 본다)")
            print("\n".join(line for name in names for line in diagnosis_report(name)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
