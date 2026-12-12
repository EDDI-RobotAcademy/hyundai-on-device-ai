"""Lab 2: 직렬과 병렬을 숫자와 그림으로 본다 (본문 04, 09, 10절).

명령:
  calc series 저항Ω [저항Ω ...] --volts 전원V    직렬: 합성 저항, 전류, 저항마다의 전압
  calc parallel 저항Ω [저항Ω ...] --volts 전원V  병렬: 합성 저항, 가지마다의 전류, 전원 전류
        예: calc series 220 330 --volts 3.3,  calc parallel 1000 1000 --volts 3.3
  list  그림 목록과 질문
  draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

그림은 창을 띄우지 않고 PNG로 저장한다. 기본 폴더는 이 파일 옆의 figures/ (저장소에 올리지 않는다).
전원은 내부 저항이 없는 이상적인 전압원, 저항은 이상적인 저항으로 계산한다. 측정값이 아니다.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Sequence

import numpy as np
from matplotlib.figure import Figure

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-ohms-law"))
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI_PER_BASE = 1000.0
LECTURE_SUPPLY_VOLTS = 3.3
LECTURE_SERIES_OHMS = (220.0, 330.0)        # 본문 09절
LECTURE_PARALLEL_OHMS = (1000.0, 1000.0)    # 본문 10절
MAXIMUM_RESISTOR_COUNT = 50


def validated_resistances(resistances_ohms: Sequence[float]) -> tuple[float, ...]:
    if not 1 <= len(resistances_ohms) <= MAXIMUM_RESISTOR_COUNT:
        raise ValueError(f"저항은 1~{MAXIMUM_RESISTOR_COUNT}개를 준다")
    for resistance_ohms in resistances_ohms:
        if not math.isfinite(resistance_ohms) or resistance_ohms <= 0:
            raise ValueError(f"저항은 0보다 큰 유한한 숫자여야 한다: {resistance_ohms}")
    return tuple(float(resistance_ohms) for resistance_ohms in resistances_ohms)


def validated_supply(supply_volts: float) -> float:
    if not math.isfinite(supply_volts):
        raise ValueError(f"전원 전압이 유한한 숫자가 아니다: {supply_volts}")
    return supply_volts


def series_report(supply_volts: float, resistances_ohms: Sequence[float]) -> list[str]:
    resistances = validated_resistances(resistances_ohms)
    supply = validated_supply(supply_volts)
    total_ohms = sum(resistances)
    current_amperes = supply / total_ohms
    drops = [current_amperes * resistance for resistance in resistances]
    lines = [f"합성 저항 = {' + '.join(number_text(resistance) for resistance in resistances)} = {number_text(total_ohms)} Ω",
             f"회로 전류 = {number_text(supply)} ÷ {number_text(total_ohms)} = {number_text(current_amperes)} A"
             f" = {number_text(current_amperes * MILLI_PER_BASE)} mA (모든 저항에 같은 전류)"]
    lines += [f"R{position} {number_text(resistance)} Ω의 전압 = {number_text(current_amperes)} × {number_text(resistance)}"
              f" = {number_text(drop)} V ({drop / supply * 100:.1f}%)" if supply else
              f"R{position} {number_text(resistance)} Ω의 전압 = 0 V"
              for position, (resistance, drop) in enumerate(zip(resistances, drops), start=1)]
    lines.append(f"전압의 합 = {' + '.join(number_text(drop) for drop in drops)} = {number_text(sum(drops))} V"
                 f" (전원 {number_text(supply)} V와 같다)")
    return lines


def parallel_report(supply_volts: float, resistances_ohms: Sequence[float]) -> list[str]:
    resistances = validated_resistances(resistances_ohms)
    supply = validated_supply(supply_volts)
    total_ohms = 1.0 / sum(1.0 / resistance for resistance in resistances)
    currents = [supply / resistance for resistance in resistances]
    lines = [f"합성 저항 = 1 ÷ ({' + '.join(f'1/{number_text(resistance)}' for resistance in resistances)})"
             f" = {number_text(total_ohms)} Ω (가장 작은 저항 {number_text(min(resistances))} Ω보다 작다)"]
    lines += [f"가지 {position}: {number_text(supply)} V ÷ {number_text(resistance)} Ω = {number_text(current * MILLI_PER_BASE)} mA"
              for position, (resistance, current) in enumerate(zip(resistances, currents), start=1)]
    lines.append(f"전원 전류 = 가지 전류의 합 = {number_text(sum(currents) * MILLI_PER_BASE)} mA"
                 f" = {number_text(supply)} ÷ {number_text(total_ohms)} (모든 가지에 같은 {number_text(supply)} V)")
    return lines


# --- 그림 ---
def draw_series_ladder(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2, gridspec_kw={"width_ratios": [3, 2]})
    first_ohms, second_ohms = LECTURE_SERIES_OHMS
    current_amperes = LECTURE_SUPPLY_VOLTS / (first_ohms + second_ohms)
    middle_volts = LECTURE_SUPPLY_VOLTS - current_amperes * first_ohms
    positions = [0, 1, 2, 3, 4, 5]
    potentials = [LECTURE_SUPPLY_VOLTS, LECTURE_SUPPLY_VOLTS, middle_volts, middle_volts, 0.0, 0.0]
    left.plot(positions, potentials, marker="o")
    for start, label, drop in ((1, f"R1 {first_ohms:g} Ω", LECTURE_SUPPLY_VOLTS - middle_volts),
                               (3, f"R2 {second_ohms:g} Ω", middle_volts)):
        left.axvspan(start, start + 1, color="tab:orange", alpha=0.15)
        left.text(start + 0.5, LECTURE_SUPPLY_VOLTS + 0.15, f"{label}\ndrop {drop:.2f} V", ha="center")
    left.set_xticks(positions, labels=["+3.3V", "R1 in", "R1 out", "R2 in", "R2 out", "GND"])
    left.set_ylabel("Potential vs GND (V)")
    left.set_ylim(-0.2, 4.2)
    left.set_title("Potential falls only across resistors")
    left.grid(alpha=0.3)
    measuring_points = ["A (before R1)", "B (between)", "C (after R2)"]
    currents = [current_amperes * MILLI_PER_BASE] * 3
    bars = right.bar(measuring_points, currents, color="tab:green")
    right.bar_label(bars, labels=[f"{current:.1f} mA" for current in currents])
    right.set_ylabel("Current (mA)")
    right.set_ylim(0, 8)
    right.set_title("Same current at every point of one path")
    return [f"전류 {current_amperes * 1000:.1f}mA, R1 양단 {LECTURE_SUPPLY_VOLTS - middle_volts:.2f}V, "
            f"R2 양단 {middle_volts:.2f}V, 합 {LECTURE_SUPPLY_VOLTS:.2f}V",
            f"두 저항 사이 점의 전압(GND 기준) = {middle_volts:.2f}V — 다음 차시의 분압",
            "도선 구간(평평한 선)에서는 전압이 떨어지지 않는다고 본다 (이상적인 도선)"]


DROP_SHARE_NETWORKS = ((220.0, 330.0), (1000.0, 1000.0), (100.0, 1000.0, 10000.0))


def draw_drop_share(figure: Figure) -> list[str]:
    axes = figure.subplots()
    facts = []
    for row, network in enumerate(DROP_SHARE_NETWORKS):
        current_amperes = LECTURE_SUPPLY_VOLTS / sum(network)
        start = 0.0
        for resistance in network:
            drop = current_amperes * resistance
            axes.barh(row, drop, left=start, edgecolor="white")
            if drop > 0.15:
                axes.text(start + drop / 2, row, f"{resistance:g} Ω\n{drop:.2f} V", ha="center", va="center", fontsize=8)
            start += drop
        facts.append(" + ".join(f"{resistance:g}Ω {current_amperes * resistance:.3f}V" for resistance in network)
                     + f" = {LECTURE_SUPPLY_VOLTS}V (전류 {current_amperes * 1000:.3f}mA)")
    axes.set_yticks(range(len(DROP_SHARE_NETWORKS)), labels=[" + ".join(f"{r:g}" for r in network) + " Ω"
                                                             for network in DROP_SHARE_NETWORKS])
    axes.invert_yaxis()
    axes.set_xlim(0, LECTURE_SUPPLY_VOLTS)
    axes.set_xlabel("Share of the 3.3 V supply (V)")
    axes.set_title("Series: each resistor takes a share proportional to its resistance")
    return facts + ["직렬에서는 큰 저항이 큰 전압을 가져간다. 100Ω에는 거의 전압이 걸리지 않는다"]


def draw_parallel_branches(figure: Figure) -> list[str]:
    facts = []
    for axes, network in zip(figure.subplots(1, 2, sharey=True), (LECTURE_PARALLEL_OHMS, (330.0, 1000.0))):
        currents = [LECTURE_SUPPLY_VOLTS / resistance * MILLI_PER_BASE for resistance in network]
        labels = [f"branch {position}\n{resistance:g} Ω" for position, resistance in enumerate(network, start=1)]
        bars = axes.bar(labels, currents, color="tab:blue")
        axes.bar_label(bars, labels=[f"{current:.1f}" for current in currents])
        bottom = 0.0
        for current in currents:
            axes.bar("supply", current, bottom=bottom, edgecolor="white", color="tab:purple", alpha=0.6)
            bottom += current
        axes.text(len(network), bottom + 0.2, f"{bottom:.1f}", ha="center")
        axes.set_ylabel("Current (mA)")
        axes.set_title(f"3.3 V across {' || '.join(f'{r:g}' for r in network)} Ω")
        facts.append(f"{' || '.join(f'{r:g}Ω' for r in network)}: 가지 {', '.join(f'{c:.1f}mA' for c in currents)}"
                     f" → 전원 {bottom:.1f}mA")
        axes.set_ylim(0, max(axes.get_ylim()[1], bottom * 1.15))   # 맨 위 숫자가 잘리지 않게 (두 칸이 세로축을 공유한다)
    return facts + ["병렬로 경로를 늘리면 전원이 내야 할 전류가 늘어난다 (전원 부담이 줄지 않는다)"]


def draw_add_resistors(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2)
    counts = np.arange(1, 7)
    unit_ohms = 1000.0
    series_ohms = counts * unit_ohms
    parallel_ohms = unit_ohms / counts
    left.plot(counts, series_ohms, marker="o", label="series")
    left.plot(counts, parallel_ohms, marker="s", label="parallel")
    left.set_yscale("log")
    left.set_xlabel("Number of 1 kΩ resistors")
    left.set_ylabel("Total resistance (Ω, log scale)")
    left.set_title("Adding resistors: series grows, parallel shrinks")
    left.legend()
    left.grid(alpha=0.3)
    right.plot(counts, LECTURE_SUPPLY_VOLTS / series_ohms * MILLI_PER_BASE, marker="o", label="series")
    right.plot(counts, LECTURE_SUPPLY_VOLTS / parallel_ohms * MILLI_PER_BASE, marker="s", label="parallel")
    right.set_xlabel("Number of 1 kΩ resistors")
    right.set_ylabel("Current from the 3.3 V supply (mA)")
    right.set_title("The supply must deliver the parallel total")
    right.legend()
    right.grid(alpha=0.3)
    return [f"{count}개: 직렬 {count * unit_ohms:g}Ω → {LECTURE_SUPPLY_VOLTS / (count * unit_ohms) * 1000:.2f}mA, "
            f"병렬 {unit_ohms / count:.1f}Ω → {LECTURE_SUPPLY_VOLTS * count / unit_ohms * 1000:.1f}mA"
            for count in (1, 2, 6)]


FIGURES: dict[str, FigureEntry] = {
    "series-ladder": FigureEntry("04, 09", "직렬 경로에서 전압은 어디서 떨어지고, 전류는 어디서나 같은가?",
                                 draw_series_ladder, (11, 4.5)),
    "drop-share": FigureEntry("09", "직렬 저항들은 전원 전압을 어떤 비율로 나눠 가지는가?", draw_drop_share, (9, 3.5)),
    "parallel-branches": FigureEntry("10", "병렬 가지의 전류는 어떻게 나뉘고, 전원은 얼마를 내야 하는가?",
                                     draw_parallel_branches, (10, 4)),
    "add-resistors": FigureEntry("09, 10", "같은 저항을 하나씩 더하면 직렬과 병렬에서 전원 전류는 어떻게 바뀌는가?",
                                 draw_add_resistors, (11, 4)),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="직렬·병렬: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    calc = commands.add_parser("calc", help="직렬 또는 병렬 회로를 계산")
    calc.add_argument("connection", choices=("series", "parallel"))
    calc.add_argument("resistances_ohms", nargs="+", type=float, metavar="저항Ω")
    calc.add_argument("--volts", type=float, required=True, help="전원 전압 (V)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "calc":
            report = series_report if options.connection == "series" else parallel_report
            print("\n".join(report(options.volts, options.resistances_ohms)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
