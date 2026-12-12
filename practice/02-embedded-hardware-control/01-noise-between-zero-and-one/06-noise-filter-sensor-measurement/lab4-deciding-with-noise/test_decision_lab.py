"""Lab 4 도구 테스트: 점검기, 판단 규칙, IMU 환산, 그림·슬라이더 창의 숫자를 확인한다.

실행: python3 -m unittest discover -s lab4-deciding-with-noise -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_decision_exercises  # noqa: E402
import decision_lab  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_DECISION = '''
import math


def count_transitions(states):
    for state in states:
        if type(state) is not bool:
            raise ValueError("state")
    return sum(1 for before, after in zip(states, states[1:]) if before != after)


def hysteresis_states(values, on_celsius, off_celsius):
    for value in [*values, on_celsius, off_celsius]:
        if isinstance(value, bool) or not math.isfinite(value):
            raise ValueError("value")
    if not on_celsius > off_celsius:
        raise ValueError("band")
    state = False
    result = []
    for value in values:
        if not state and value >= on_celsius:
            state = True
        elif state and value <= off_celsius:
            state = False
        result.append(state)
    return result


def acceleration_g(high_byte, low_byte):
    for value in (high_byte, low_byte):
        if type(value) is not int or not 0 <= value <= 255:
            raise ValueError("byte")
    combined = high_byte * 256 + low_byte
    if combined >= 32768:
        combined -= 65536
    return combined / 16384
'''

MUTANTS = (
    ("첫 상태도 전환으로 센다", "    return sum(1 for before, after in zip(states, states[1:]) if before != after)",
     "    return sum(1 for before, after in zip([False, *states], states) if before != after)", "count_transitions"),
    ("ON만 센다", "if before != after)", "if after and not before)", "count_transitions"),
    ("켜는 기준을 '초과'로", "        if not state and value >= on_celsius:", "        if not state and value > on_celsius:",
     "hysteresis_states"),
    ("끄는 기준을 '미만'으로", "        elif state and value <= off_celsius:", "        elif state and value < off_celsius:",
     "hysteresis_states"),
    ("이전 상태를 잊는다 (단일 임계값)", "        if not state and value >= on_celsius:\n            state = True\n        elif state and value <= off_celsius:\n            state = False",
     "        state = value > (on_celsius + off_celsius) / 2", "hysteresis_states"),
    ("2의 보수를 빠뜨린다", "    if combined >= 32768:\n        combined -= 65536\n", "", "acceleration_g"),
    ("바이트 순서를 바꾼다", "    combined = high_byte * 256 + low_byte", "    combined = low_byte * 256 + high_byte", "acceleration_g"),
    ("±4g 감도로 나눈다", "    return combined / 16384", "    return combined / 8192", "acceleration_g"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "decision_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_decision_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_DECISION)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"count_transitions": (9, 9), "hysteresis_states": (10, 10), "acceleration_g": (12, 12)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_decision_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_DECISION)
                results = checked(CORRECT_DECISION.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class RuleTest(unittest.TestCase):
    def test_alarm_matches_lecture_sections_14_and_15(self) -> None:
        lines = decision_lab.alarm_report([29.9, 30.1, 29.8, 30.2], 30.0, 30.4, 29.6)
        self.assertEqual(lines[2], "2: 30.1°C → 단일 ON  | 히스테리시스 OFF")
        self.assertEqual(lines[5], "전환 횟수: 단일 3번, 히스테리시스 0번")
        np.testing.assert_array_equal(decision_lab.hysteresis_states([30.4, 29.7, 29.6, 30.0], 30.4, 29.6),
                                      [True, True, False, False])
        self.assertFalse(decision_lab.threshold_states([30.0], 30.0)[0])           # 같으면 OFF로 둔다
        for call in (lambda: decision_lab.hysteresis_states([30.0], 30.0, 30.0),
                     lambda: decision_lab.threshold_states([float("nan")], 30.0),
                     lambda: decision_lab.persistent_alarm_states([30.0], 30.0, 0)):
            with self.assertRaises(ValueError):
                call()

    def test_persistence_needs_consecutive_samples(self) -> None:
        values = [31, 29, 31, 31, 29, 31, 31, 31]
        np.testing.assert_array_equal(decision_lab.persistent_alarm_states(values, 30.0, 3),
                                      [False, False, False, False, False, False, False, True])
        np.testing.assert_array_equal(decision_lab.persistent_alarm_states(values, 30.0, 1),
                                      decision_lab.threshold_states(values, 30.0))
        self.assertIsNone(decision_lab.first_on_seconds(np.arange(3.0), np.zeros(3, dtype=bool)))

    def test_imu_decoding_matches_lecture_section_19(self) -> None:
        self.assertEqual(decision_lab.signed_16bit(0xFF, 0xF0), -16)
        self.assertEqual(decision_lab.decode_acceleration([0x00, 0x00, 0xC0, 0x00, 0x40, 0x00]), (0.0, -1.0, 1.0))
        counts = np.array([16384, -16384, -1, 32767, -32768], dtype=np.int16)
        register_bytes = decision_lab.counts_to_bytes(counts)
        decoded = [decision_lab.signed_16bit(register_bytes[index], register_bytes[index + 1]) for index in range(0, 10, 2)]
        self.assertEqual(decoded, [16384, -16384, -1, 32767, -32768])
        lines = decision_lab.imu_report([0x00, 0x10, 0xFF, 0xF0, 0x40, 0x08])
        self.assertEqual(lines[3], "z: 0x40 0x08 → 16392 → +1.00049 g")
        for bad in ([0] * 5, [256, 0, 0, 0, 0, 0], [True, 0, 0, 0, 0, 0]):
            with self.assertRaises(ValueError):
                decision_lab.decode_acceleration(bad)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            decision_lab.main(["imu", "--bytes", "0x40", "zz", "0", "0", "0", "0"])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(decision_lab.main(["imu", "--bytes", "0x140", "0", "0", "0", "0", "0"]), 2)


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, chatter = render_figure("chattering-single-threshold", decision_lab.FIGURES)
        self.assertEqual(chatter[0], "본문 14절 29.9 → 30.1 → 29.8 → 30.2: OFF → ON → OFF → ON, 전환 3번")
        self.assertEqual(chatter[1], "합성 데이터(20초, 29.5 → 30.5°C, 잡음 σ 0.2°C): 단일 30°C 기준 전환 79번")
        _, band = render_figure("hysteresis-band", decision_lab.FIGURES)
        self.assertEqual(band[0], "같은 합성 데이터: 단일 임계값 전환 79번, 히스테리시스 전환 1번")
        _, paths = render_figure("separate-paths", decision_lab.FIGURES)
        self.assertEqual(paths[1:4], ["원본 1샘플: 처음 경보 5.45초", "원본 3샘플 연속: 처음 경보 11.40초", "표시용 EMA 0.1: 처음 경보 11.70초"])
        _, imu = render_figure("imu-at-rest", decision_lab.FIGURES)
        self.assertIn("z +0.999 g", imu[0])


class ExplorerTest(unittest.TestCase):
    def make(self, **initial: float):
        return snapshot_explorer(decision_lab.EXPLORE_TITLE, 2, decision_lab.EXPLORE_CONTROLS, decision_lab.redraw_explorer, initial)

    def test_band_and_ema_trade_flips_for_delay(self) -> None:
        explorer = self.make()
        lines = explorer.readout_lines()
        self.assertEqual(lines[5:7], ["  single      79", "  hysteresis  1"])
        explorer.sliders["band-celsius"].set_val(0.1)
        narrow = explorer.readout_lines()
        self.assertGreater(int(narrow[6].split()[1]), 1)                      # 좁은 띠: 다시 자주 바뀐다
        explorer.sliders["alpha"].set_val(0.05)
        smoothed = explorer.readout_lines()
        self.assertLess(int(smoothed[5].split()[1]), 79)                      # 판단 전 EMA: 단일도 덜 바뀐다
        explorer.sliders["noise-celsius"].set_val(0.0)
        quiet = explorer.readout_lines()
        self.assertEqual(quiet[5:7], ["  single      1", "  hysteresis  1"])
        wide = self.make(**{"noise-celsius": 0.0, "alpha": 0.05, "band-celsius": 2.0}).readout_lines()
        self.assertIn("  single      10.95 s", wide)                          # EMA 때문에 추세(10.00초)보다 늦다
        self.assertIn("  hysteresis  never", wide)                            # 31°C에 닿지 않는다

    def test_snapshot_command_and_no_window_without_display(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "explore.png"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(decision_lab.main(["explore", "--band-celsius", "0.4", "--snapshot", str(path)]), 0)
            self.assertTrue(path.stat().st_size > 0)
            self.assertIn("ON  at >= 30.20 °C", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(decision_lab.main(["explore"]), 3)        # Agg 백엔드: 창을 띄울 수 없다고 알린다
        self.assertIn("explore --snapshot", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
