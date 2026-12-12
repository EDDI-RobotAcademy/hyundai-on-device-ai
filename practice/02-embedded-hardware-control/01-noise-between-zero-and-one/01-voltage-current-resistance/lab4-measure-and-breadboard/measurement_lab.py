"""Lab 4-A: 계산값과 측정값은 왜 다른가, 멀티미터는 어떻게 연결하는가 (본문 13, 14, 19~21절).

명령:
  compare --volts V --nominal-ohms Ω --tolerance-percent % --measured-milliamperes mA
        허용오차만으로 설명되는 전류 범위를 계산하고, 측정값이 그 안에 있는지, 밖이면 무엇부터 확인할지 출력한다
        예: compare --volts 3.3 --nominal-ohms 330 --tolerance-percent 5 --measured-milliamperes 9.7
  list  그림 목록과 질문
  draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

측정값은 학습자가 직접 잰 값을 넣는다. 이 파일은 계측기나 장비에 접근하지 않는다.
그림의 저항 묶음과 전원 내부 저항은 설명용 **합성 값**이다. 실제 부품의 분포나 특정 전원의 값이 아니다.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-ohms-law"))
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI_PER_BASE = 1000.0
LECTURE_SUPPLY_VOLTS = 3.3
LECTURE_NOMINAL_OHMS = 330.0
SYNTHETIC_RESISTOR_COUNT = 2000
SYNTHETIC_SEED = 2026                       # 같은 그림이 다시 나오도록 고정한다
ILLUSTRATIVE_INTERNAL_OHMS = (0.0, 1.0, 5.0, 20.0)   # 설명용 전원 내부 저항 (측정값 아님)
MISMATCH_CHECKS = (   # 본문 21절의 요인을 확인 순서로
    "계측기 모드(DC mA)·단자·범위가 맞는가, 프로브 접촉이 확실한가 (본문 14절)",
    "저항 양단 전압을 직접 재어 보았는가: 전원 전압이 부하 때문에 떨어졌을 수 있다",
    "저항을 전원을 끄고 따로 재어 보았는가: 표시값과 다를 수 있다",
    "회로에 다른 부품(LED, 병렬 가지)이 함께 있는가: 계산식이 그 회로와 맞는가",
)


def expected_current_range_amperes(supply_volts: float, nominal_ohms: float, tolerance_percent: float) -> tuple[float, float]:
    for name, value in (("전압", supply_volts), ("저항", nominal_ohms), ("허용오차", tolerance_percent)):
        if not math.isfinite(value):
            raise ValueError(f"{name}이(가) 유한한 숫자가 아니다: {value}")
    if supply_volts < 0 or nominal_ohms <= 0 or not 0 <= tolerance_percent < 100:
        raise ValueError("전압 ≥ 0, 저항 > 0, 0 ≤ 허용오차 < 100 이어야 한다")
    high_ohms = nominal_ohms * (1 + tolerance_percent / 100)
    low_ohms = nominal_ohms * (1 - tolerance_percent / 100)
    return supply_volts / high_ohms, supply_volts / low_ohms


def compare_report(supply_volts: float, nominal_ohms: float, tolerance_percent: float, measured_milliamperes: float) -> list[str]:
    if not math.isfinite(measured_milliamperes):
        raise ValueError("측정값이 유한한 숫자가 아니다")
    low, high = expected_current_range_amperes(supply_volts, nominal_ohms, tolerance_percent)
    nominal_milliamperes = supply_volts / nominal_ohms * MILLI_PER_BASE
    low_milliamperes, high_milliamperes = low * MILLI_PER_BASE, high * MILLI_PER_BASE
    difference_percent = (measured_milliamperes - nominal_milliamperes) / nominal_milliamperes * 100 if nominal_milliamperes else 0.0
    lines = [f"계산값: {number_text(supply_volts)} V ÷ {number_text(nominal_ohms)} Ω = {number_text(nominal_milliamperes)} mA",
             f"허용오차 ±{tolerance_percent:g}%만으로 설명되는 범위: {number_text(low_milliamperes)} ~ {number_text(high_milliamperes)} mA",
             f"측정값: {number_text(measured_milliamperes)} mA (계산값과 {difference_percent:+.1f}%)"]
    if low_milliamperes <= measured_milliamperes <= high_milliamperes:
        return lines + ["판단: 범위 안이다. 저항의 허용오차만으로 설명할 수 있다 (그래도 다른 요인이 없다는 증명은 아니다)"]
    return lines + ["판단: 범위 밖이다. 어느 한쪽이 '틀렸다'고 정하기 전에 조건과 측정 방법을 확인한다 (본문 21절)"] + [
        f"  {position}. {check}" for position, check in enumerate(MISMATCH_CHECKS, start=1)]


# --- 그림 ---
def synthetic_resistors_ohms(nominal_ohms: float, tolerance_percent: float) -> np.ndarray:
    """허용오차 범위 안에 고르게 퍼진 합성 저항값. 실제 생산 분포는 제조사·묶음마다 다르다."""
    generator = np.random.default_rng(SYNTHETIC_SEED)
    spread = nominal_ohms * tolerance_percent / 100
    return generator.uniform(nominal_ohms - spread, nominal_ohms + spread, SYNTHETIC_RESISTOR_COUNT)


def draw_tolerance_spread(figure: Figure) -> list[str]:
    facts = []
    axes_list = figure.subplots(1, 2, sharex=True)
    for axes, tolerance_percent in zip(axes_list, (5.0, 1.0)):
        currents = LECTURE_SUPPLY_VOLTS / synthetic_resistors_ohms(LECTURE_NOMINAL_OHMS, tolerance_percent) * MILLI_PER_BASE
        low, high = expected_current_range_amperes(LECTURE_SUPPLY_VOLTS, LECTURE_NOMINAL_OHMS, tolerance_percent)
        axes.hist(currents, bins=40, color="tab:blue", alpha=0.8)
        axes.axvline(LECTURE_SUPPLY_VOLTS / LECTURE_NOMINAL_OHMS * MILLI_PER_BASE, color="black", label="calculated 10 mA")
        axes.axvspan(low * MILLI_PER_BASE, high * MILLI_PER_BASE, color="tab:orange", alpha=0.15,
                     label="range from tolerance")
        axes.set_xlabel("Current through 330 Ω at 3.3 V (mA)")
        axes.set_ylabel(f"Count of {SYNTHETIC_RESISTOR_COUNT} synthetic resistors")
        axes.set_title(f"330 Ω ±{tolerance_percent:g}%")
        axes.legend(loc="upper right", fontsize=8)
        facts.append(f"±{tolerance_percent:g}%: 계산 범위 {low * 1000:.3f}~{high * 1000:.3f}mA, "
                     f"합성 표본 {currents.min():.3f}~{currents.max():.3f}mA")
    return facts + ["같은 '330Ω' 2000개에 같은 3.3V를 걸어도 전류는 한 값이 아니다",
                    "합성 표본은 범위 안에 고르게 퍼졌다고 가정했다. 실제 부품의 분포는 이 그림으로 알 수 없다"]


def draw_supply_sag(figure: Figure) -> list[str]:
    left, right = figure.subplots(1, 2)
    loads_ohms = np.logspace(1, 3, 200)
    facts = []
    for internal_ohms in ILLUSTRATIVE_INTERNAL_OHMS:
        current_amperes = LECTURE_SUPPLY_VOLTS / (internal_ohms + loads_ohms)
        label = f"internal {internal_ohms:g} Ω"
        left.plot(loads_ohms, LECTURE_SUPPLY_VOLTS - current_amperes * internal_ohms, label=label)
        right.plot(loads_ohms, current_amperes * MILLI_PER_BASE, label=label)
        at_330 = LECTURE_SUPPLY_VOLTS / (internal_ohms + LECTURE_NOMINAL_OHMS)
        at_10 = LECTURE_SUPPLY_VOLTS / (internal_ohms + 10.0)
        facts.append(f"내부 저항 {internal_ohms:g}Ω: 330Ω 부하 → 단자 {LECTURE_SUPPLY_VOLTS - at_330 * internal_ohms:.3f}V, "
                     f"{at_330 * 1000:.2f}mA / 10Ω 부하 → 단자 {LECTURE_SUPPLY_VOLTS - at_10 * internal_ohms:.2f}V")
    for axes in (left, right):
        axes.set_xscale("log")
        axes.set_xlabel("Load resistance (Ω, log scale)")
        axes.axvline(LECTURE_NOMINAL_OHMS, color="gray", linestyle=":", linewidth=1)
        axes.grid(alpha=0.3, which="both")
        axes.legend(fontsize=8)
    left.set_ylabel("Voltage at the supply terminals (V)")
    left.set_title("A heavier load (smaller R) pulls the supply down")
    right.set_ylabel("Current (mA)")
    right.set_yscale("log")
    right.set_title("Current is less than 3.3 V / R_load")
    return facts + ["내부 저항 값은 설명용이다. 실제 전원의 값은 부하를 걸고 단자 전압을 재어 확인한다",
                    "330Ω처럼 가벼운 부하에서는 차이가 작고, 부하가 무거울수록(저항이 작을수록) 커진다"]


def _wire(axes: Axes, points: Sequence[tuple[float, float]], color: str = "black") -> None:
    axes.plot([x for x, _ in points], [y for _, y in points], color=color, linewidth=1.6)


def _battery(axes: Axes, x: float, y: float) -> None:
    axes.plot([x - 0.35, x + 0.35], [y + 0.1, y + 0.1], color="black", linewidth=2.5)   # 긴 판 (+)
    axes.plot([x - 0.18, x + 0.18], [y - 0.1, y - 0.1], color="black", linewidth=2.5)   # 짧은 판 (-)
    axes.text(x + 0.45, y + 0.15, "+", fontsize=11)


def _resistor(axes: Axes, x: float, bottom: float, top: float) -> None:
    ys = np.linspace(bottom, top, 9)
    xs = [x] + [x + (0.18 if index % 2 else -0.18) for index in range(1, 8)] + [x]
    axes.plot(xs, ys, color="black", linewidth=1.6)


def _meter(axes: Axes, x: float, y: float, letter: str, color: str) -> None:
    axes.add_patch(Circle((x, y), 0.38, facecolor="white", edgecolor=color, linewidth=2, zorder=3))
    axes.text(x, y, letter, ha="center", va="center", fontsize=12, color=color, zorder=4)


def _loop(axes: Axes, top_gap: tuple[float, float] | None = None, left_gap: tuple[float, float] | None = None) -> None:
    """전지(왼쪽)와 저항(오른쪽)으로 된 사각 회로. gap은 끊어 둔 구간."""
    _battery(axes, 0.0, 1.5)
    _resistor(axes, 4.0, 1.0, 2.0)
    _wire(axes, [(0, 1.6), (0, 3.0)] if left_gap is None else [(0, 1.6), (0, left_gap[0])])
    if left_gap is not None:
        _wire(axes, [(0, left_gap[1]), (0, 3.0)])
    if top_gap is None:
        _wire(axes, [(0, 3.0), (4, 3.0)])
    else:
        _wire(axes, [(0, 3.0), (top_gap[0], 3.0)])
        _wire(axes, [(top_gap[1], 3.0), (4, 3.0)])
    _wire(axes, [(4, 3.0), (4, 2.0)])
    _wire(axes, [(4, 1.0), (4, 0.0), (0, 0.0), (0, 1.4)])


def _panel(axes: Axes, title: str, color: str) -> None:
    axes.set_xlim(-2.2, 6.4)
    axes.set_ylim(-0.6, 3.8)
    axes.set_aspect("equal")
    axes.axis("off")
    axes.set_title(title, color=color, fontsize=10)


def draw_meter_connections(figure: Figure) -> list[str]:
    panels = figure.subplots(2, 3)
    good, bad = "tab:green", "tab:red"
    # 위: 올바른 연결
    _loop(panels[0][0])
    _wire(panels[0][0], [(4, 2.3), (5.5, 2.3), (5.5, 1.88)], good)
    _wire(panels[0][0], [(4, 0.7), (5.5, 0.7), (5.5, 1.12)], good)
    _meter(panels[0][0], 5.5, 1.5, "V", good)
    _panel(panels[0][0], "Voltage: across the part (parallel)", good)
    _loop(panels[0][1], top_gap=(1.6, 2.4))
    _meter(panels[0][1], 2.0, 3.0, "A", good)
    _panel(panels[0][1], "Current: open the path, meter in series", good)
    _loop(panels[0][2], left_gap=(2.0, 2.6))
    panels[0][2].text(0.2, 2.25, "OFF", color=good, fontsize=9)
    _wire(panels[0][2], [(4, 2.3), (5.5, 2.3), (5.5, 1.88)], good)
    _wire(panels[0][2], [(4, 0.7), (5.5, 0.7), (5.5, 1.12)], good)
    _meter(panels[0][2], 5.5, 1.5, "Ω", good)
    _panel(panels[0][2], "Resistance: power OFF (part removed if possible)", good)
    # 아래: 잘못된 연결
    _loop(panels[1][0], top_gap=(1.6, 2.4))
    _meter(panels[1][0], 2.0, 3.0, "V", bad)
    _panel(panels[1][0], "Voltmeter in series: circuit stops,\nreading ≈ supply", bad)
    _loop(panels[1][1])
    _wire(panels[1][1], [(0, 2.4), (-1.5, 2.4), (-1.5, 1.88)], bad)
    _wire(panels[1][1], [(0, 0.6), (-1.5, 0.6), (-1.5, 1.12)], bad)
    _meter(panels[1][1], -1.5, 1.5, "A", bad)
    _panel(panels[1][1], "Ammeter across the supply:\nSHORT CIRCUIT RISK", bad)
    _loop(panels[1][2])
    _wire(panels[1][2], [(4, 2.3), (5.5, 2.3), (5.5, 1.88)], bad)
    _wire(panels[1][2], [(4, 0.7), (5.5, 0.7), (5.5, 1.12)], bad)
    _meter(panels[1][2], 5.5, 1.5, "Ω", bad)
    _panel(panels[1][2], "Ohmmeter with power ON:\ndo not measure", bad)
    return ["위 줄(초록): 전압은 병렬, 전류는 직렬, 저항은 전원을 끄고 (본문 14절 표)",
            "아래 줄(빨강): 전압계를 직렬로 넣으면 회로가 사실상 끊기고, 전류계를 전원 양 끝에 대면 단락,"
            " 저항 모드를 통전 회로에 대면 측정값을 믿을 수 없고 계측기가 상할 수 있다",
            "Lab 4 연습 문제 judge_meter_setup이 이 여섯 경우와 전원이 꺼진 경우까지 12가지를 판단한다"]


FIGURES: dict[str, FigureEntry] = {
    "tolerance-spread": FigureEntry("13, 21", "같은 표시값의 저항에 같은 전압을 걸면 전류는 얼마나 퍼지는가? ±5%와 ±1%는?",
                                    draw_tolerance_spread, (11, 4), "synthetic resistor values, not measured"),
    "supply-sag": FigureEntry("19, 21", "전원에 내부 저항이 있으면 부하가 무거워질 때 단자 전압과 전류는 어떻게 되는가?",
                              draw_supply_sag, (11, 4), "illustrative internal resistance, not measured"),
    "meter-connections": FigureEntry("14, 20", "전압·전류·저항을 잴 때 멀티미터는 어디에 어떻게 연결하는가?",
                                     draw_meter_connections, (12, 6), "connection diagrams"),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="계산값과 측정값, 멀티미터 연결")
    commands = parser.add_subparsers(dest="command_name", required=True)
    compare = commands.add_parser("compare", help="측정값이 허용오차로 설명되는 범위 안인지 확인")
    compare.add_argument("--volts", type=float, required=True, help="저항 양단 전압 (V)")
    compare.add_argument("--nominal-ohms", type=float, required=True, help="저항의 표시값 (Ω)")
    compare.add_argument("--tolerance-percent", type=float, required=True, help="허용오차 (%%)")
    compare.add_argument("--measured-milliamperes", type=float, required=True, help="직접 잰 전류 (mA)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "compare":
            print("\n".join(compare_report(options.volts, options.nominal_ohms, options.tolerance_percent,
                                           options.measured_milliamperes)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
