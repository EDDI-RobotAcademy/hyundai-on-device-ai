"""Lab 4: 계산값은 '예상 범위'가 되고, 측정값은 그 범위와 비교된다 (본문 16, 17, 20, 22, 23절).

명령:
  diagnose --measured-volts M --input-volts V --top-ohms R1 --bottom-ohms R2 [--tolerance-percent 5]
        예상값, 허용오차 범위, 판정, 먼저 의심할 원인 (본문 20절 표)
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

측정값은 사용자가 입력한 숫자다. 이 파일은 측정기·전원·GPIO에 접근하지 않는다.
그림의 저항 묶음은 합성 값(난수 seed 고정), 측정기 입력 저항 10MΩ·1MΩ은 설명용 가정값이다 (실제 값은 측정기 사양서).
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
LESSON = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(LESSON / "lab1-reduce-and-solve"))
sys.path.insert(2, str(LESSON.parent / "01-voltage-current-resistance" / "lab1-ohms-law"))
from circuit_lab import CIRCUITS  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, number_text, run_figure_command  # noqa: E402
from node_solver import solve, to_branches  # noqa: E402
from reading_model import NEAR_RAIL_FRACTION, SUSPECTED_CAUSES, ReadingVerdict  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
SYNTHETIC_SEED = 2026
SYNTHETIC_COUNT = 2000
EXAMPLE_INPUT_VOLTS = 3.3
EXAMPLE_TOP_OHMS = 10000.0
EXAMPLE_BOTTOM_OHMS = 4700.0
RATING_WATTS = 0.25                       # 본문 17절의 예
ASSUMED_METER_INPUT_OHMS = (10_000_000.0, 1_000_000.0)


def output_range(input_volts: float, top_ohms: float, bottom_ohms: float, tolerance_percent: float) -> tuple[float, float]:
    for name, value in (("input_volts", input_volts), ("tolerance_percent", tolerance_percent)):
        if not math.isfinite(value):
            raise ValueError(f"{name}이(가) 유한한 숫자가 아니다: {value}")
    for name, value in (("top_ohms", top_ohms), ("bottom_ohms", bottom_ohms)):
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name}은(는) 0보다 큰 유한한 숫자여야 한다: {value}")
    if input_volts < 0 or not 0 <= tolerance_percent < 100:
        raise ValueError("전원은 0V 이상, 허용오차는 0 이상 100 미만이어야 한다")
    low, high = 1 - tolerance_percent / 100, 1 + tolerance_percent / 100
    return (input_volts * bottom_ohms * low / (top_ohms * high + bottom_ohms * low),
            input_volts * bottom_ohms * high / (top_ohms * low + bottom_ohms * high))


def classify(measured_volts: float, input_volts: float, top_ohms: float, bottom_ohms: float,
             tolerance_percent: float) -> ReadingVerdict:
    if not math.isfinite(measured_volts) or measured_volts < 0:
        raise ValueError(f"측정값은 0 이상의 유한한 숫자여야 한다 (음수면 리드를 바꿔 꼈다): {measured_volts}")
    if input_volts <= 0:
        raise ValueError("전원 전압은 0보다 커야 한다")
    minimum, maximum = output_range(input_volts, top_ohms, bottom_ohms, tolerance_percent)
    if minimum <= measured_volts <= maximum:
        return ReadingVerdict.WITHIN_TOLERANCE
    if measured_volts <= input_volts * NEAR_RAIL_FRACTION:
        return ReadingVerdict.NEAR_ZERO
    if measured_volts >= input_volts * (1 - NEAR_RAIL_FRACTION):
        return ReadingVerdict.NEAR_SUPPLY
    return ReadingVerdict.LOWER_THAN_EXPECTED if measured_volts < minimum else ReadingVerdict.HIGHER_THAN_EXPECTED


def diagnose_report(measured_volts: float, input_volts: float, top_ohms: float, bottom_ohms: float,
                    tolerance_percent: float = 5.0) -> list[str]:
    verdict = classify(measured_volts, input_volts, top_ohms, bottom_ohms, tolerance_percent)
    minimum, maximum = output_range(input_volts, top_ohms, bottom_ohms, tolerance_percent)
    expected = input_volts * bottom_ohms / (top_ohms + bottom_ohms)
    lines = [f"예상값 (이상적인 계산): {number_text(expected)} V",
             f"허용오차 ±{number_text(tolerance_percent)}% 범위: {minimum:.4f} ~ {maximum:.4f} V",
             f"측정값: {number_text(measured_volts)} V (예상값과 {measured_volts - expected:+.4f} V)",
             f"판정: {verdict.value}"]
    return lines + [f"  - {cause}" for cause in SUSPECTED_CAUSES[verdict]]


# --- 그림 ---
def _synthetic_outputs(tolerance_percent: float, generator: np.random.Generator) -> np.ndarray:
    spread = tolerance_percent / 100
    tops = EXAMPLE_TOP_OHMS * generator.uniform(1 - spread, 1 + spread, SYNTHETIC_COUNT)
    bottoms = EXAMPLE_BOTTOM_OHMS * generator.uniform(1 - spread, 1 + spread, SYNTHETIC_COUNT)
    return EXAMPLE_INPUT_VOLTS * bottoms / (tops + bottoms)


def draw_tolerance_spread(figure: Figure) -> list[str]:
    axes = figure.subplots()
    generator = np.random.default_rng(SYNTHETIC_SEED)
    facts = []
    for tolerance, color in ((5.0, "tab:orange"), (1.0, "tab:blue")):
        outputs = _synthetic_outputs(tolerance, generator)
        minimum, maximum = output_range(EXAMPLE_INPUT_VOLTS, EXAMPLE_TOP_OHMS, EXAMPLE_BOTTOM_OHMS, tolerance)
        axes.hist(outputs, bins=60, alpha=0.6, color=color, label=f"±{tolerance:g}% resistors ({SYNTHETIC_COUNT} synthetic)")
        for bound in (minimum, maximum):
            axes.axvline(bound, color=color, linestyle="--")
        facts.append(f"±{tolerance:g}%: 합성 {SYNTHETIC_COUNT}개 {outputs.min():.4f} ~ {outputs.max():.4f}V,"
                     f" 최악 범위 {minimum:.4f} ~ {maximum:.4f}V (모두 범위 안: {bool(np.all((outputs >= minimum) & (outputs <= maximum)))})")
    expected = EXAMPLE_INPUT_VOLTS * EXAMPLE_BOTTOM_OHMS / (EXAMPLE_TOP_OHMS + EXAMPLE_BOTTOM_OHMS)
    axes.axvline(expected, color="black", linewidth=2, label=f"ideal {expected:.4f} V")
    axes.set_xlabel("Vout of a 10 kΩ / 4.7 kΩ divider at 3.3 V (V)")
    axes.set_ylabel("Count")
    axes.set_title("Calculation gives a range, not a single decimal (dashed: worst case)")
    axes.legend(fontsize=8)
    return facts + ["이론값과 측정값이 소수점까지 같을 필요는 없다. 범위 안이면 계산과 맞다고 본다 (본문 16, 23절)"]


def draw_meter_loading(figure: Figure) -> list[str]:
    axes = figure.subplots()
    each_ohms = np.logspace(2, 7, 300)
    ideal = EXAMPLE_INPUT_VOLTS / 2
    facts = []
    for meter_ohms in ASSUMED_METER_INPUT_OHMS:
        bottom = each_ohms * meter_ohms / (each_ohms + meter_ohms)
        reading = EXAMPLE_INPUT_VOLTS * bottom / (each_ohms + bottom)
        axes.plot(each_ohms, (ideal - reading) / ideal * 100, linewidth=2.5,
                  label=f"meter input {number_text(meter_ohms / 1e6)} MΩ (assumed)")
        for sample in (10000.0, 1_000_000.0):
            sample_bottom = sample * meter_ohms / (sample + meter_ohms)
            sample_reading = EXAMPLE_INPUT_VOLTS * sample_bottom / (sample + sample_bottom)
            facts.append(f"측정기 {number_text(meter_ohms / 1e6)}MΩ, {number_text(sample / 1000)}k/{number_text(sample / 1000)}k 분압:"
                         f" {sample_reading:.4f}V 표시 ({(ideal - sample_reading) / ideal:.2%} 낮게)")
    axes.axhline(1, color="gray", linestyle=":")
    axes.text(150, 1.3, "1 % low", fontsize=8, color="gray")
    axes.set_xscale("log")
    axes.set_yscale("log")
    axes.set_ylim(1e-4, 100)
    axes.set_xlabel("Each resistor of an equal divider at 3.3 V (Ω, log scale)")
    axes.set_ylabel("Reading lower than ideal 1.65 V (%, log)")
    axes.set_title("The meter is also a load: high-resistance dividers read low")
    axes.grid(alpha=0.3, which="both")
    axes.legend()
    return facts + ["측정기도 출력에 붙는 부하다. 분압 저항이 측정기 입력 저항에 가까울수록 표시가 낮아진다 (본문 13, 16절)"]


def symptom_scenarios() -> list[tuple[str, float]]:
    """10kΩ/4.7kΩ, 3.3V 분압에서 흔한 상황별 Vout (본문 20절)."""
    def divider(top: float, bottom: float) -> float:
        return EXAMPLE_INPUT_VOLTS * bottom / (top + bottom)

    def parallel(first: float, second: float) -> float:
        return first * second / (first + second)

    return [("as designed", divider(EXAMPLE_TOP_OHMS, EXAMPLE_BOTTOM_OHMS)),
            ("10 MΩ meter attached", divider(EXAMPLE_TOP_OHMS, parallel(EXAMPLE_BOTTOM_OHMS, 10_000_000.0))),
            ("10 kΩ load on output", divider(EXAMPLE_TOP_OHMS, parallel(EXAMPLE_BOTTOM_OHMS, 10000.0))),
            ("resistors swapped", divider(EXAMPLE_BOTTOM_OHMS, EXAMPLE_TOP_OHMS)),
            ("top read as 1 kΩ (band slip)", divider(1000.0, EXAMPLE_BOTTOM_OHMS)),
            ("bottom not reaching GND", EXAMPLE_INPUT_VOLTS),
            ("top in a different row", 0.0)]


def draw_symptom_ladder(figure: Figure) -> list[str]:
    axes = figure.subplots()
    minimum, maximum = output_range(EXAMPLE_INPUT_VOLTS, EXAMPLE_TOP_OHMS, EXAMPLE_BOTTOM_OHMS, 5.0)
    axes.axvspan(minimum, maximum, color="tab:green", alpha=0.2, label="±5% expected range")
    colors = {ReadingVerdict.WITHIN_TOLERANCE: "tab:green", ReadingVerdict.LOWER_THAN_EXPECTED: "tab:blue",
              ReadingVerdict.HIGHER_THAN_EXPECTED: "tab:red", ReadingVerdict.NEAR_ZERO: "black",
              ReadingVerdict.NEAR_SUPPLY: "tab:purple"}
    facts = []
    scenarios = symptom_scenarios()
    for row, (label, volts) in enumerate(scenarios):
        verdict = classify(volts, EXAMPLE_INPUT_VOLTS, EXAMPLE_TOP_OHMS, EXAMPLE_BOTTOM_OHMS, 5.0)
        axes.plot([volts], [row], marker="o", markersize=10, color=colors[verdict])
        axes.annotate(f"{volts:.3f} V  {verdict.value}", (volts, row), textcoords="offset points",
                      xytext=(-120, 8) if volts > 2.5 else (8, 8), fontsize=8)
        facts.append(f"{label}: {volts:.3f}V → {verdict.value}")
    axes.set_yticks(range(len(scenarios)), labels=[label for label, _ in scenarios])
    axes.invert_yaxis()
    axes.set_xlim(-0.1, 3.5)
    axes.set_ylim(len(scenarios) - 0.4, -0.8)
    axes.set_xlabel("Vout to GND (V), 10 kΩ / 4.7 kΩ divider at 3.3 V")
    axes.set_title("Where would each mistake put the reading?")
    axes.grid(alpha=0.3, axis="x")
    axes.legend(loc="lower right")
    return facts + ["10MΩ 측정기는 범위 안에 머물지만, 10kΩ 부하·위치 바꿈·저항값 착오는 범위를 벗어난다. 0V와 Vin은 연결 문제부터 본다"]


POWER_EXAMPLES = (("series", "R1"), ("series", "R2"), ("parallel", "R1"), ("parallel", "R2"),
                  ("mixed", "R1"), ("mixed", "R2"), ("divider", "R1"))


def draw_power_check(figure: Figure) -> list[str]:
    axes = figure.subplots()
    labels, powers_milliwatts = [], []
    for circuit_name, element in POWER_EXAMPLES:
        circuit = CIRCUITS[circuit_name]
        branches = to_branches(circuit.network)
        solution = solve(branches, circuit.supply_volts)
        branch = next(item for item in branches if item.label == element)
        drop = solution.node_volts[branch.from_node] - solution.node_volts[branch.to_node]
        powers_milliwatts.append(abs(drop * solution.branch_amperes[element]) * 1000)
        labels.append(f"{circuit_name} {element}\n{number_text(branch.resistance_ohms / 1000)}k @ {number_text(drop)} V")
    bars = axes.bar(labels, powers_milliwatts, color="tab:orange")
    axes.bar_label(bars, labels=[f"{number_text(value)} mW" for value in powers_milliwatts])
    axes.axhline(RATING_WATTS * 1000, color="tab:red", linestyle="--", label="0.25 W rating (example)")
    axes.set_yscale("log")
    axes.set_ylim(0.05, 1000)
    axes.set_ylabel("Power turned into heat (mW, log)")
    axes.set_title("Every resistor in this lesson stays far below 0.25 W")
    axes.tick_params(axis="x", labelsize=8)
    axes.legend()
    return ([f"{label.splitlines()[0]}: {number_text(power)} mW" for label, power in zip(labels, powers_milliwatts)]
            + ["병렬 R1(1kΩ에 5V)이 25mW로 가장 크다 (본문 17절). 정격 250mW의 1/10이다"])


FIGURES: dict[str, FigureEntry] = {
    "tolerance-spread": FigureEntry("16, 23", "±5%와 ±1% 저항으로 만든 분압의 Vout은 얼마나 퍼지는가?", draw_tolerance_spread, (9, 5),
                                    f"synthetic resistors, seed {SYNTHETIC_SEED}"),
    "meter-loading": FigureEntry("13, 16", "측정기를 대는 것만으로 분압 표시가 낮아질 수 있는가?", draw_meter_loading, (9, 5),
                                 "assumed meter input resistance"),
    "symptom-ladder": FigureEntry("20", "흔한 실수마다 측정값은 어디에 찍히는가?", draw_symptom_ladder, (10, 5)),
    "power-check": FigureEntry("17", "이번 차시 회로의 저항들은 정격 전력 안에 있는가?", draw_power_check, (11, 5)),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="이론값과 측정값 비교: 계산과 그림")
    commands = parser.add_subparsers(dest="command_name", required=True)
    diagnose = commands.add_parser("diagnose", help="측정한 분압 출력 판정")
    diagnose.add_argument("--measured-volts", type=float, required=True)
    diagnose.add_argument("--input-volts", type=float, required=True)
    diagnose.add_argument("--top-ohms", type=float, required=True)
    diagnose.add_argument("--bottom-ohms", type=float, required=True)
    diagnose.add_argument("--tolerance-percent", type=float, default=5.0)
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "diagnose":
            print("\n".join(diagnose_report(options.measured_volts, options.input_volts, options.top_ohms,
                                            options.bottom_ohms, options.tolerance_percent)))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
