"""Lab 4-B 도구 테스트: 브레드보드 연결 그룹과 닫힌 경로 판정.

실행: python3 -m unittest discover -s lab4-measure-and-breadboard -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import breadboard_lab  # noqa: E402
from breadboard_lab import Layout, Verdict, diagnose, hole_group, led, resistor, wire  # noqa: E402
from figure_tool import render_figure  # noqa: E402


class HoleGroupTest(unittest.TestCase):
    def test_strips_and_rails(self) -> None:
        self.assertEqual(hole_group("a8", rails_split=False), "row 8 a-e")
        self.assertEqual(hole_group("e8", rails_split=False), "row 8 a-e")
        self.assertEqual(hole_group("f8", rails_split=False), "row 8 f-j")
        self.assertNotEqual(hole_group("e8", False), hole_group("f8", False))    # 가운데 홈 건너편
        self.assertNotEqual(hole_group("a8", False), hole_group("a9", False))    # 옆 줄
        self.assertEqual(hole_group("T+1", False), hole_group("T+30", False))
        self.assertEqual(hole_group("T+15", True), "rail T+ 1-15")
        self.assertEqual(hole_group("T+16", True), "rail T+ 16-30")
        self.assertNotEqual(hole_group("T+1", False), hole_group("T-1", False))
        self.assertNotEqual(hole_group("T+1", False), hole_group("B+1", False))

    def test_rejects_unknown_holes(self) -> None:
        for hole in ("k1", "a0", "a31", "T+0", "T*3", "A8", "a 8", ""):
            with self.subTest(hole):
                with self.assertRaises(ValueError):
                    hole_group(hole, rails_split=False)


class DiagnoseTest(unittest.TestCase):
    def test_lecture_layouts(self) -> None:
        verdicts = {name: diagnose(layout).verdict for name, layout in breadboard_lab.LAYOUTS.items()}
        self.assertEqual(verdicts, {"working": Verdict.LED_ON, "led-same-strip": Verdict.OPEN_CIRCUIT,
                                    "reversed-led": Verdict.LED_REVERSED, "no-resistor": Verdict.NO_CURRENT_LIMIT,
                                    "split-rail": Verdict.OPEN_CIRCUIT, "split-rail-bridged": Verdict.LED_ON})

    def test_working_current_matches_lab3(self) -> None:
        result = diagnose(breadboard_lab.LAYOUTS["working"])
        self.assertAlmostEqual(result.model_current_amperes, 1.3 / 470)
        self.assertEqual(result.path_labels, ("R1", "D1"))

    def test_findings_explain_the_cause(self) -> None:
        same_strip = diagnose(breadboard_lab.LAYOUTS["led-same-strip"]).findings
        self.assertTrue(any("같은 연결 그룹 'row 8 a-e'" in finding for finding in same_strip))
        split = diagnose(breadboard_lab.LAYOUTS["split-rail"]).findings
        self.assertTrue(any("'rail T+ 16-30'은 전원과 이어져 있지 않다" in finding for finding in split))
        self.assertTrue(any("끝이 열린 곳: rail T- 16-30 + row 27 a-e" in finding for finding in split))

    def test_same_layout_on_a_continuous_board_works(self) -> None:
        split = breadboard_lab.LAYOUTS["split-rail"]
        continuous = Layout(split.description, split.question, split.parts, rails_split=False)
        self.assertIs(diagnose(continuous).verdict, Verdict.LED_ON)

    def test_bypassed_led_and_supply_short(self) -> None:
        bypassed = Layout("", "", (wire("W1", "T+3", "a3"), resistor("R1", "b3", "b8", 470.0), led("D1", "c8", "e8"),
                                   wire("W2", "a8", "T-8")))
        result = diagnose(bypassed)
        self.assertIs(result.verdict, Verdict.LED_BYPASSED)
        self.assertAlmostEqual(result.model_current_amperes, 3.3 / 470)
        short = Layout("", "", (wire("W1", "T+3", "a3"), wire("W2", "b3", "T-5")))
        self.assertIs(diagnose(short).verdict, Verdict.SUPPLY_SHORT)

    def test_led_across_the_center_gap_is_fine(self) -> None:
        layout = Layout("", "", (wire("W1", "T+3", "a3"), resistor("R1", "b3", "b8", 470.0), led("D1", "e8", "f8"),
                                 wire("W2", "j8", "B-8"), wire("W3", "B-1", "T-1")))
        self.assertIs(diagnose(layout).verdict, Verdict.LED_ON)

    def test_two_resistors_in_series_add(self) -> None:
        layout = Layout("", "", (wire("W1", "T+3", "a3"), resistor("R1", "b3", "b6", 220.0), resistor("R2", "c6", "c8", 250.0),
                                 led("D1", "d8", "d10"), wire("W2", "a10", "T-10")))
        self.assertAlmostEqual(diagnose(layout).model_current_amperes, 1.3 / 470)


class OutputTest(unittest.TestCase):
    def test_diagnose_command(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(breadboard_lab.main(["diagnose", "working"]), 0)
        self.assertIn("경로: + → R1 → D1 → -", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(breadboard_lab.main(["diagnose", "no-such"]), 2)

    def test_figure_highlights_only_path_groups(self) -> None:
        figure, facts = render_figure("working", breadboard_lab.FIGURES)
        green = [patch for patch in figure.axes[0].patches
                 if tuple(round(channel, 3) for channel in patch.get_facecolor()[:3]) == (0.725, 0.894, 0.69)]
        self.assertEqual(len(green), 3)   # 3, 8, 10번 줄의 a-e
        self.assertIn("판정: LED ON", facts)
        figure, _ = render_figure("split-rail", breadboard_lab.FIGURES)
        self.assertEqual(figure.axes[0].get_title().split("  —")[0], "OPEN CIRCUIT: LED off")


if __name__ == "__main__":
    unittest.main()
