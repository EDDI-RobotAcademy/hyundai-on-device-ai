"""Lab 1: 같은 부품, 다른 연결 — 노드 전압, KCL, KVL을 숫자와 그림으로 본다 (본문 01~09, 12, 14, 21, 22, 24절).

명령:
  solve 이름 [--volts V]   본문 회로를 노드 해석으로 풀고 노드 전압, 저항마다 전압·전류·전력, KCL·KVL 검산을 출력한다
                          이름: series (1k+2k, 5V), parallel (1k∥2k, 5V), mixed (1k+(2k∥2k), 5V), divider (10k+10k, 3.3V)
  list                    그림 목록과 질문
  draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

풀이는 node_solver.py의 노드 해석(연립방정식)이다. 연습 문제의 '묶어서 줄이기'와 다른 방법이므로 두 결과를 비교해 볼 수 있다.
이상적인 저항·전원·도선으로 계산한 이론값이다. 측정값이 아니다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-voltage-current-resistance" / "lab1-ohms-law"))
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from network_model import (LECTURE_DIVIDER, LECTURE_MIXED, LECTURE_PARALLEL, LECTURE_SERIES,  # noqa: E402
                           Network, describe, resistor_list)
from node_solver import (GROUND, SOURCE, Branch, Solution, kcl_residuals_amperes, loops_through_source,  # noqa: E402
                         solve, to_branches)

DEFAULT_OUTPUT = HERE / "figures"
MILLI_PER_BASE = 1000.0


@dataclass(frozen=True)
class LectureCircuit:
    network: Network
    supply_volts: float
    lecture_section: str


CIRCUITS: dict[str, LectureCircuit] = {
    "series": LectureCircuit(LECTURE_SERIES, 5.0, "03, 04"),
    "parallel": LectureCircuit(LECTURE_PARALLEL, 5.0, "05, 06"),
    "mixed": LectureCircuit(LECTURE_MIXED, 5.0, "14"),
    "divider": LectureCircuit(LECTURE_DIVIDER, 3.3, "10"),
}


def solved(name: str, supply_volts: float | None = None) -> tuple[list[Branch], Solution]:
    circuit = CIRCUITS[name]
    branches = to_branches(circuit.network)
    return branches, solve(branches, circuit.supply_volts if supply_volts is None else supply_volts)


def solve_report(name: str, supply_volts: float | None = None) -> list[str]:
    if name not in CIRCUITS:
        raise ValueError(f"없는 회로: {name} (series, parallel, mixed, divider)")
    circuit = CIRCUITS[name]
    branches, solution = solved(name, supply_volts)
    volts = solution.node_volts[SOURCE]
    lines = [f"[{name}] {describe(circuit.network)} 에 {number_text(volts)} V (본문 {circuit.lecture_section}절)",
             f"전원 전류 {number_text(solution.supply_amperes * MILLI_PER_BASE)} mA → 전원이 보는 합성 저항"
             f" {number_text(volts / solution.supply_amperes) if solution.supply_amperes else '-'} Ω",
             "노드 전압 (GND 기준): " + ", ".join(f"{node} {number_text(value)} V"
                                              for node, value in sorted(solution.node_volts.items(), key=lambda item: -item[1]))]
    for branch in branches:
        current = solution.branch_amperes[branch.label]
        drop = solution.node_volts[branch.from_node] - solution.node_volts[branch.to_node]
        lines.append(f"  {branch.label} {number_text(branch.resistance_ohms)} Ω ({branch.from_node}→{branch.to_node}):"
                     f" 전압 {number_text(drop)} V, 전류 {number_text(current * MILLI_PER_BASE)} mA,"
                     f" 전력 {number_text(drop * current * MILLI_PER_BASE)} mW")
    lines.append("KCL (들어옴 = 나감):")
    for node, (entering, leaving) in kcl_residuals_amperes(branches, solution).items():
        lines.append(f"  {node}: {number_text(entering * MILLI_PER_BASE)} mA = {number_text(leaving * MILLI_PER_BASE)} mA"
                     f" (차이 {abs(entering - leaving) * MILLI_PER_BASE:.1e} mA)")
    lines.append("KVL (전원 상승 - 경로의 강하 = 0):")
    for loop in loops_through_source(branches):
        drops = [solution.node_volts[step.from_node] - solution.node_volts[step.to_node] for step in loop]
        terms = " ".join(f"- {number_text(drop)} ({step.label})" for drop, step in zip(drops, loop))
        lines.append(f"  +{number_text(volts)} {terms} = {volts - sum(drops):.1e} V")
    return lines


# --- 그림 ---
def _element_bars(axes: Axes, labels: list[str], values: list[float], color: str, unit: str) -> None:
    bars = axes.bar(labels, values, color=color)
    axes.bar_label(bars, labels=[f"{number_text(value)} {unit}" for value in values])
    axes.set_ylim(0, max(values) * 1.25 if max(values) > 0 else 1)


def draw_same_parts_two_ways(figure: Figure) -> list[str]:
    panels = figure.subplots(2, 2)
    facts = []
    for column, name in enumerate(("series", "parallel")):
        branches, solution = solved(name)
        labels = [f"{branch.label} {number_text(branch.resistance_ohms / 1000)} kΩ" for branch in branches]
        drops = [solution.node_volts[branch.from_node] - solution.node_volts[branch.to_node] for branch in branches]
        currents = [solution.branch_amperes[branch.label] * MILLI_PER_BASE for branch in branches]
        _element_bars(panels[0][column], labels, drops, "tab:orange", "V")
        _element_bars(panels[1][column], labels, currents, "tab:blue", "mA")
        panels[0][column].set_ylabel("Voltage across (V)")
        panels[1][column].set_ylabel("Current through (mA)")
        supply = solution.supply_amperes * MILLI_PER_BASE
        panels[0][column].set_title(f"{name}: supply current {number_text(supply)} mA")
        facts.append(f"{name}: 전압 {' / '.join(number_text(drop) for drop in drops)} V, 전류 "
                     f"{' / '.join(number_text(current) for current in currents)} mA, 전원 전류 {number_text(supply)} mA")
    for row in panels:
        row[1].set_ylim(0, max(row[0].get_ylim()[1], row[1].get_ylim()[1]))
        row[0].set_ylim(row[1].get_ylim())
    return facts + ["직렬: 전류 막대가 같고 전압 막대가 다르다. 병렬: 전압 막대가 같고 전류 막대가 다르다",
                    "같은 두 저항인데 전원이 내야 할 전류가 4.5배 다르다 (본문 21절)"]


def _waterfall(axes: Axes, volts: float, steps: list[tuple[str, float]]) -> None:
    level = 0.0
    axes.bar("source", volts, bottom=0, color="tab:green")
    axes.text(0, volts + 0.1, f"+{number_text(volts)}", ha="center")
    level = volts
    for position, (label, drop) in enumerate(steps, start=1):
        axes.bar(label, -drop, bottom=level, color="tab:red")
        axes.text(position, level + 0.1, f"-{number_text(drop)}", ha="center")
        level -= drop
    axes.bar("sum", level, color="black")
    axes.text(len(steps) + 1, max(level, 0) + 0.1, f"{level:.1e}", ha="center", fontsize=8)
    axes.axhline(0, color="gray", linewidth=0.8)
    axes.set_ylabel("Potential after each step (V, GND = 0)")
    axes.set_ylim(-0.5, volts * 1.2)


def draw_kvl_walk(figure: Figure) -> list[str]:
    facts = []
    for axes, name in zip(figure.subplots(1, 2), ("series", "mixed")):
        branches, solution = solved(name)
        loop = loops_through_source(branches)[0]
        steps = [(step.label, solution.node_volts[step.from_node] - solution.node_volts[step.to_node]) for step in loop]
        _waterfall(axes, solution.node_volts[SOURCE], steps)
        axes.set_title(f"{name}: walk once around the loop")
        facts.append(f"{name}: +{number_text(solution.node_volts[SOURCE])} "
                     + " ".join(f"-{number_text(drop)}({label})" for label, drop in steps) + " = 0")
    return facts + ["초록은 전원의 상승, 빨강은 저항의 강하다. 한 바퀴를 돌면 0으로 돌아온다 (KVL, 본문 09절)",
                    "mixed는 R2를 지나는 경로다. R3를 지나는 경로도 같은 2.5V가 떨어진다 (병렬은 같은 전압)"]


def _split_bars(axes: Axes, node: str, entering: list[tuple[str, float]], leaving: list[tuple[str, float]]) -> None:
    for column, flows in ((0, entering), (1, leaving)):
        bottom = 0.0
        for label, value in flows:
            axes.bar(column, value, bottom=bottom, edgecolor="white", width=0.6)
            axes.text(column, bottom + value / 2, f"{label}\n{number_text(value)} mA", ha="center", va="center", fontsize=8)
            bottom += value
    axes.set_xticks([0, 1], labels=[f"into {node}", f"out of {node}"])
    axes.set_ylabel("Current (mA)")


def _flows_at(node: str, branches: list[Branch], solution: Solution) -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
    entering, leaving = [], []
    if node == SOURCE:
        entering.append(("supply", solution.supply_amperes * MILLI_PER_BASE))
    for branch in branches:
        current = solution.branch_amperes[branch.label] * MILLI_PER_BASE
        if branch.to_node == node:
            entering.append((branch.label, current))
        if branch.from_node == node:
            leaving.append((branch.label, current))
    return entering, leaving


def draw_kcl_split(figure: Figure) -> list[str]:
    facts = []
    for axes, (name, node) in zip(figure.subplots(1, 2), (("parallel", SOURCE), ("mixed", "N1"))):
        branches, solution = solved(name)
        entering, leaving = _flows_at(node, branches, solution)
        _split_bars(axes, node, entering, leaving)
        axes.set_title(f"{name}: node {node}")
        facts.append(f"{name} 노드 {node}: 들어옴 {' + '.join(number_text(value) for _, value in entering)} mA"
                     f" = 나감 {' + '.join(number_text(value) for _, value in leaving)} mA")
    return facts + ["두 막대의 높이가 같다: 분기점에서 전류가 사라지거나 생기지 않는다 (KCL, 본문 08절)"]


def draw_parallel_below_minimum(figure: Figure) -> list[str]:
    axes = figure.subplots()
    fixed_ohms = 1000.0
    others = np.logspace(2, 5, 300)
    combined = fixed_ohms * others / (fixed_ohms + others)
    axes.plot(others, combined, linewidth=2.5, label="1 kΩ ∥ R2")
    axes.plot(others, np.minimum(others, fixed_ohms), linestyle="--", color="gray", label="smaller of the two")
    axes.plot(others, fixed_ohms + others, linestyle=":", color="tab:red", label="1 kΩ + R2 (series)")
    lecture = fixed_ohms * 2000 / 3000
    axes.plot([2000], [lecture], marker="o", color="black")
    axes.annotate(f"R2 = 2 kΩ → {number_text(lecture)} Ω", (2000, lecture), textcoords="offset points", xytext=(8, -16))
    axes.set_xscale("log")
    axes.set_yscale("log")
    axes.set_xlabel("R2 (Ω, log scale)")
    axes.set_ylabel("Combined resistance (Ω, log scale)")
    axes.set_title("Parallel is always below the smaller resistor, series always above the larger")
    axes.grid(alpha=0.3, which="both")
    axes.legend()
    samples = (100.0, 1000.0, 2000.0, 100000.0)
    return ([f"R2 {number_text(r)}Ω: 병렬 {number_text(fixed_ohms * r / (fixed_ohms + r))}Ω, 직렬 {number_text(fixed_ohms + r)}Ω"
             for r in samples]
            + ["R2가 아주 크면 병렬 결과는 1kΩ에 다가가고, 아주 작으면 R2에 다가간다. 어느 쪽도 넘지 않는다 (본문 06절)"])


def _box(axes: Axes, x: float, y: float, text: str, color: str) -> None:
    axes.add_patch(FancyBboxPatch((x - 1.1, y - 0.45), 2.2, 0.9, boxstyle="round,pad=0.08", facecolor=color,
                                  edgecolor="black"))
    axes.text(x, y, text, ha="center", va="center", fontsize=9)


def draw_reduction_steps(figure: Figure) -> list[str]:
    top, bottom = figure.subplots(2, 1, gridspec_kw={"height_ratios": [1, 1.3]})
    branches, solution = solved("mixed")
    steps = (("R1 + (R2 ∥ R3)\n1k + (2k ∥ 2k)", "#fde2c8"), ("R1 + 1k\n(2k∥2k = 1k)", "#fdf1c8"),
             ("2 kΩ\nI = 5 V / 2 kΩ = 2.5 mA", "#d8f0d0"), ("expand back:\nR1 2.5 V, branch 2.5 V", "#d0e4f5"))
    for position, (text, color) in enumerate(steps):
        _box(top, position * 3.0, 0, text, color)
        if position:
            top.add_patch(FancyArrowPatch(((position - 1) * 3.0 + 1.2, 0), (position * 3.0 - 1.2, 0),
                                          arrowstyle="-|>", mutation_scale=14))
    top.set_xlim(-1.4, 10.4)
    top.set_ylim(-0.8, 0.8)
    top.axis("off")
    top.set_title("① connections → ② reduce → ③ total current → ④ expand (lecture section 22)")
    labels = [branch.label for branch in branches]
    drops = [solution.node_volts[branch.from_node] - solution.node_volts[branch.to_node] for branch in branches]
    currents = [solution.branch_amperes[label] * MILLI_PER_BASE for label in labels]
    positions = np.arange(len(labels))
    voltage_bars = bottom.bar(positions - 0.2, drops, width=0.4, color="tab:orange", label="voltage (V)")
    current_bars = bottom.bar(positions + 0.2, currents, width=0.4, color="tab:blue", label="current (mA)")
    bottom.bar_label(voltage_bars, labels=[f"{number_text(value)} V" for value in drops])
    bottom.bar_label(current_bars, labels=[f"{number_text(value)} mA" for value in currents])
    bottom.set_xticks(positions, labels=[f"{label} {number_text(branch.resistance_ohms / 1000)} kΩ"
                                         for label, branch in zip(labels, branches)])
    bottom.set_ylim(0, 3.2)
    bottom.legend()
    bottom.set_title("Result per resistor (node analysis gives the same numbers)")
    return [f"{label}: {number_text(drop)} V, {number_text(current)} mA" for label, drop, current in zip(labels, drops, currents)] + [
        f"KCL: R1 {number_text(currents[0])} mA = R2 {number_text(currents[1])} + R3 {number_text(currents[2])} mA",
        f"KVL: 5 = R1 {number_text(drops[0])} + 병렬 묶음 {number_text(drops[1])} V"]


def draw_node_potentials(figure: Figure) -> list[str]:
    facts = []
    branches, solution = solved("mixed")
    nodes = sorted(solution.node_volts, key=lambda node: -solution.node_volts[node])
    for axes, reference in zip(figure.subplots(1, 2, sharey=True), (GROUND, "N1")):
        values = [solution.node_volts[node] - solution.node_volts[reference] for node in nodes]
        bars = axes.bar(nodes, values, color=["tab:red" if value < 0 else "tab:green" for value in values])
        axes.bar_label(bars, labels=[f"{value:+.2f} V" for value in values])
        axes.axhline(0, color="black", linewidth=0.8)
        axes.set_title(f"Black probe on {reference} (reference = 0 V)")
        axes.set_ylabel("Reading of the red probe (V)")
        axes.set_ylim(-3.5, 6)
        facts.append(f"기준 {reference}: " + ", ".join(f"{node} {value:+.2f}V" for node, value in zip(nodes, values)))
    return facts + ["같은 회로, 같은 노드인데 검정 리드를 어디에 대느냐에 따라 숫자가 바뀐다 (본문 12절)",
                    "VIN과 N1 사이의 전압 2.5V는 어느 기준에서 봐도 같다: 전압은 두 점의 차이다"]


FIGURES: dict[str, FigureEntry] = {
    "same-parts-two-ways": FigureEntry("01, 03~07, 21", "같은 1kΩ·2kΩ을 직렬과 병렬로 이으면 무엇이 같고 무엇이 다른가?",
                                       draw_same_parts_two_ways, (10, 7)),
    "kvl-walk": FigureEntry("09", "닫힌 회로를 한 바퀴 돌며 전압을 더하면 어떻게 되는가?", draw_kvl_walk, (11, 4.5)),
    "kcl-split": FigureEntry("08, 14", "분기점에 들어온 전류와 나간 전류는 같은가?", draw_kcl_split, (10, 4.5)),
    "parallel-below-minimum": FigureEntry("06, 24", "1kΩ에 어떤 저항을 병렬로 붙여도 결과가 1kΩ보다 작은가?",
                                          draw_parallel_below_minimum, (8, 5)),
    "reduction-steps": FigureEntry("14, 22", "혼합 회로를 네 단계로 줄이고 펼치면 저항마다 얼마인가?",
                                   draw_reduction_steps, (11, 6.5)),
    "node-potentials": FigureEntry("02, 12", "기준점을 바꾸면 노드 전압의 숫자는 어떻게 바뀌는가?", draw_node_potentials, (10, 4.5)),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="노드 해석, KCL, KVL: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    solve_command = commands.add_parser("solve", help="본문 회로를 풀고 검산")
    solve_command.add_argument("name")
    solve_command.add_argument("--volts", type=float)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "solve":
            print("\n".join(solve_report(options.name, options.volts)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
