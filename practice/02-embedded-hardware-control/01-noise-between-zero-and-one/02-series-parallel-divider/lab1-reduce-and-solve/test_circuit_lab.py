"""Lab 1 도구 테스트: 점검기가 맞는 답은 통과시키고 틀린 답은 잡는지, 노드 해석이 본문 숫자와 같은지 확인한다.

실행: python3 -m unittest discover -s lab1-reduce-and-solve -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import random
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_reduce_exercises  # noqa: E402
import circuit_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from figure_tool import render_figure  # noqa: E402
from network_model import LECTURE_MIXED, Parallel, Resistor, Series, describe, resistor_list  # noqa: E402
from node_solver import GROUND, SOURCE, Branch, kcl_residuals_amperes, loops_through_source, solve, to_branches  # noqa: E402

CORRECT_REDUCE = '''
import math

from network_model import Parallel, Resistor, Series


def equivalent_resistance_ohms(network):
    if isinstance(network, Resistor):
        if not math.isfinite(network.resistance_ohms) or network.resistance_ohms <= 0:
            raise ValueError("resistance")
        return network.resistance_ohms
    if not network.parts:
        raise ValueError("empty")
    values = [equivalent_resistance_ohms(part) for part in network.parts]
    if isinstance(network, Series):
        return sum(values)
    return 1 / sum(1 / value for value in values)


def _expand(network, voltage, current, results):
    if isinstance(network, Resistor):
        if network.label in results:
            raise ValueError("label")
        results[network.label] = (voltage, current)
        return
    for part in network.parts:
        part_ohms = equivalent_resistance_ohms(part)
        if isinstance(network, Series):
            _expand(part, current * part_ohms, current, results)
        else:
            _expand(part, voltage, voltage / part_ohms, results)


def element_values(network, voltage_volts):
    if not math.isfinite(voltage_volts):
        raise ValueError("voltage")
    total = voltage_volts / equivalent_resistance_ohms(network)
    results = {}
    _expand(network, voltage_volts, total, results)
    return results
'''

MUTANTS = (
    ("병렬도 더한다", "    return 1 / sum(1 / value for value in values)", "    return sum(values)", "equivalent_resistance_ohms"),
    ("빈 묶음을 0으로", '        raise ValueError("empty")', "        return 0.0", "equivalent_resistance_ohms"),
    ("0Ω을 받는다", "network.resistance_ohms <= 0:", "network.resistance_ohms < 0:", "equivalent_resistance_ohms"),
    ("직렬도 같은 전압", "            _expand(part, current * part_ohms, current, results)",
     "            _expand(part, voltage, current, results)", "element_values"),
    ("병렬도 같은 전류", "            _expand(part, voltage, voltage / part_ohms, results)",
     "            _expand(part, voltage, current, results)", "element_values"),
    ("같은 이름을 덮어쓴다", '            raise ValueError("label")', "            pass", "element_values"),
    ("전류를 mA로", "    total = voltage_volts / equivalent_resistance_ohms(network)",
     "    total = voltage_volts / equivalent_resistance_ohms(network) * 1000", "element_values"),
    ("묶음 안을 펼치지 않는다 (첫 단계만)",
     "        if isinstance(network, Series):\n            _expand(part, current * part_ohms",
     "        if not isinstance(part, Resistor):\n            continue\n        if isinstance(network, Series):\n"
     "            _expand(part, current * part_ohms", "element_values"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "reduce_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_reduce_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_REDUCE)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"equivalent_resistance_ohms": (13, 13), "element_values": (11, 11)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_reduce_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 2)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_REDUCE)
                results = checked(CORRECT_REDUCE.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


def random_network(generator: random.Random, depth: int, labels: list[str]) -> Series | Parallel | Resistor:
    if depth == 0 or generator.random() < 0.3:
        labels.append(f"R{len(labels) + 1}")
        return Resistor(labels[-1], generator.choice([100.0, 220.0, 330.0, 1000.0, 2200.0, 4700.0, 10000.0]))
    kind = generator.choice([Series, Parallel])
    return kind(tuple(random_network(generator, depth - 1, labels) for _ in range(generator.randint(2, 3))))


class NodeSolverTest(unittest.TestCase):
    def test_lecture_mixed_circuit(self) -> None:
        branches, solution = circuit_lab.solved("mixed")
        self.assertAlmostEqual(solution.node_volts["N1"], 2.5)
        self.assertAlmostEqual(solution.supply_amperes, 0.0025)
        self.assertAlmostEqual(solution.branch_amperes["R3"], 0.00125)
        self.assertEqual(describe(LECTURE_MIXED), "R1 + (R2 ∥ R3)")
        self.assertEqual(len(loops_through_source(branches)), 2)

    def test_two_methods_agree_on_random_networks(self) -> None:
        """노드 해석(연립방정식)과 정답 '묶어서 줄이기'가 무작위 회로 200개에서 같은 답을 내는가."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "reduce_exercises.py"
            path.write_text(CORRECT_REDUCE, encoding="utf-8")
            reduction = load_exercise_module(path)
        generator = random.Random(2026)
        for trial in range(200):
            network = random_network(generator, 3, [])
            branches = to_branches(network)
            solution = solve(branches, 5.0)
            expected = reduction.element_values(network, 5.0)
            with self.subTest(trial=trial, network=describe(network)):
                self.assertEqual(set(expected), {resistor.label for resistor in resistor_list(network)})
                for branch in branches:
                    drop = solution.node_volts[branch.from_node] - solution.node_volts[branch.to_node]
                    self.assertAlmostEqual(drop, expected[branch.label][0], places=9)
                    self.assertAlmostEqual(solution.branch_amperes[branch.label], expected[branch.label][1], places=12)
                for entering, leaving in kcl_residuals_amperes(branches, solution).values():
                    self.assertAlmostEqual(entering, leaving, places=12)

    def test_bridge_that_cannot_be_reduced(self) -> None:
        """다리(bridge) 회로는 직렬·병렬로 줄일 수 없지만 노드 해석은 푼다 (평형이면 가운데 전류 0)."""
        balanced = [Branch("Ra", "VIN", "A", 1000.0), Branch("Rb", "A", "GND", 2000.0),
                    Branch("Rc", "VIN", "B", 1000.0), Branch("Rd", "B", "GND", 2000.0), Branch("Rm", "A", "B", 500.0)]
        self.assertAlmostEqual(solve(balanced, 3.0).branch_amperes["Rm"], 0.0)
        unbalanced = balanced[:3] + [Branch("Rd", "B", "GND", 1000.0), balanced[4]]
        self.assertNotAlmostEqual(solve(unbalanced, 3.0).branch_amperes["Rm"], 0.0)

    def test_branch_written_backwards(self) -> None:
        """저항을 GND → VIN 방향으로 적어도 전원 전류는 같고, 그 저항의 전류만 음수가 된다."""
        solution = solve([Branch("R1", GROUND, SOURCE, 1000.0), Branch("R2", SOURCE, GROUND, 1000.0)], 5.0)
        self.assertAlmostEqual(solution.branch_amperes["R1"], -0.005)
        self.assertAlmostEqual(solution.supply_amperes, 0.010)

    def test_rejects_wrong_inputs(self) -> None:
        for branches, volts in (([Branch("R1", "VIN", "GND", 0.0)], 5.0),
                                ([Branch("R1", "VIN", "GND", 1000.0)], float("nan")),
                                ([Branch("R1", "VIN", "GND", 1.0), Branch("R1", "VIN", "GND", 2.0)], 5.0),
                                ([Branch("R1", "VIN", "GND", 1.0), Branch("R2", "X", "Y", 1.0)], 5.0)):
            with self.subTest(branches=branches, volts=volts):
                with self.assertRaises(ValueError):
                    solve(branches, volts)
        with self.assertRaises(ValueError):
            to_branches(Series(()))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(circuit_lab.main(["solve", "bridge"]), 2)


class ReportTest(unittest.TestCase):
    def test_series_report_matches_lecture(self) -> None:
        lines = circuit_lab.solve_report("series")
        self.assertEqual(lines[1], "전원 전류 1.667 mA → 전원이 보는 합성 저항 3000 Ω")
        self.assertIn("  R2 2000 Ω (N1→GND): 전압 3.333 V, 전류 1.667 mA, 전력 5.556 mW", lines)
        self.assertIn("  +5 - 1.667 (R1) - 3.333 (R2) = 0.0e+00 V", lines)

    def test_voltage_option(self) -> None:
        lines = circuit_lab.solve_report("divider", 5.0)
        self.assertIn("노드 전압 (GND 기준): VIN 5 V, N1 2.5 V, GND 0 V", lines)


class FigureTest(unittest.TestCase):
    def test_same_parts_two_ways(self) -> None:
        figure, facts = render_figure("same-parts-two-ways", circuit_lab.FIGURES)
        heights = [[round(patch.get_height(), 3) for patch in axes.patches] for axes in figure.axes]
        self.assertEqual(heights, [[1.667, 3.333], [5.0, 5.0], [1.667, 1.667], [5.0, 2.5]])
        self.assertEqual(facts[1], "parallel: 전압 5 / 5 V, 전류 5 / 2.5 mA, 전원 전류 7.5 mA")

    def test_kcl_and_kvl_figures(self) -> None:
        _, kcl_facts = render_figure("kcl-split", circuit_lab.FIGURES)
        self.assertEqual(kcl_facts[0], "parallel 노드 VIN: 들어옴 7.5 mA = 나감 5 + 2.5 mA")
        self.assertEqual(kcl_facts[1], "mixed 노드 N1: 들어옴 2.5 mA = 나감 1.25 + 1.25 mA")
        _, kvl_facts = render_figure("kvl-walk", circuit_lab.FIGURES)
        self.assertEqual(kvl_facts[0], "series: +5 -1.667(R1) -3.333(R2) = 0")

    def test_parallel_never_exceeds_smaller(self) -> None:
        figure, facts = render_figure("parallel-below-minimum", circuit_lab.FIGURES)
        parallel_line, smaller_line, series_line = figure.axes[0].get_lines()[:3]
        self.assertTrue(all(p < s for p, s in zip(parallel_line.get_ydata(), smaller_line.get_ydata())))
        self.assertIn("R2 2000Ω: 병렬 666.7Ω, 직렬 3000Ω", facts)

    def test_reference_point_changes_numbers(self) -> None:
        _, facts = render_figure("node-potentials", circuit_lab.FIGURES)
        self.assertEqual(facts[1], "기준 N1: VIN +2.50V, N1 +0.00V, GND -2.50V")
        _, reduction_facts = render_figure("reduction-steps", circuit_lab.FIGURES)
        self.assertIn("KCL: R1 2.5 mA = R2 1.25 + R3 1.25 mA", reduction_facts)


if __name__ == "__main__":
    unittest.main()
