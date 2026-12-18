"""Lab 1 도구 테스트: 점검기, 주기·PLL 계산, 그림·슬라이더 창·애니메이션의 숫자, Raspberry Pi 클록 읽기(가짜 /sys).

실행: python3 -m unittest discover -s lab1-clock-source-and-pll -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_clock_exercises  # noqa: E402
import clock_lab  # noqa: E402
import clock_model  # noqa: E402
import pi_clock_probe  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_CLOCK = '''
import math


def require_positive(value):
    if isinstance(value, bool) or not math.isfinite(value) or value <= 0:
        raise ValueError("positive finite number")


def require_whole(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("whole number >= 1")


def period_seconds(frequency_hertz):
    require_positive(frequency_hertz)
    return 1 / frequency_hertz


def frequency_hertz(period):
    require_positive(period)
    return 1 / period


def pll_output_hertz(reference_hertz, multiplier, divider):
    require_positive(reference_hertz)
    require_whole(multiplier)
    require_whole(divider)
    return reference_hertz * multiplier / divider
'''

MUTANTS = (
    ("주기를 ms로 돌려준다", "    return 1 / frequency_hertz\n", "    return 1000 / frequency_hertz\n", "period_seconds"),
    ("주파수를 그대로 돌려준다", "    return 1 / period\n", "    return period\n", "frequency_hertz"),
    ("분주를 곱한다", "    return reference_hertz * multiplier / divider", "    return reference_hertz * multiplier * divider",
     "pll_output_hertz"),
    ("분주를 빠뜨린다", "    return reference_hertz * multiplier / divider", "    return reference_hertz * multiplier",
     "pll_output_hertz"),
    ("실수 배수를 받아들인다", "    if isinstance(value, bool) or not isinstance(value, int) or value < 1:",
     "    if isinstance(value, bool) or value < 1:", "pll_output_hertz"),
    ("0 Hz를 받아들인다", "or value <= 0:", "or value < 0:", "period_seconds"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "clock_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_clock_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_CLOCK)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"period_seconds": (10, 10), "frequency_hertz": (8, 8), "pll_output_hertz": (12, 12)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_clock_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_CLOCK)
                results = checked(CORRECT_CLOCK.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class CalculationTest(unittest.TestCase):
    def test_period_matches_lecture_section_02(self) -> None:
        lines = clock_lab.period_report([1, 1e3, 1e6, 40e6, 240e6])
        self.assertEqual(lines[3], "40 MHz: 한 주기 25 ns, 1초에 40000000주기")
        self.assertEqual(lines[4], "240 MHz: 한 주기 4.167 ns, 1초에 240000000주기")
        self.assertEqual(clock_model.time_text(1e-3), "1 ms")
        self.assertEqual(clock_model.frequency_text(32768), "32.77 kHz")

    def test_pll_relation_and_rejections(self) -> None:
        self.assertEqual(clock_lab.pll_report(40e6, 12, [2, 3, 6])[1:4], ["  ÷2 → 240 MHz", "  ÷3 → 160 MHz", "  ÷6 → 80 MHz"])
        for bad in ((40e6, 12.0, 2), (40e6, True, 2), (40e6, 0, 1), (0.0, 12, 2)):
            with self.subTest(bad), self.assertRaises(ValueError):
                clock_model.pll_output_hertz(*bad)
        with self.assertRaises(ValueError):
            clock_model.whole_from_float("multiplier", 12.5)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(clock_lab.main(["pll", "--reference-hertz", "40e6", "--multiplier", "0"]), 2)

    def test_toy_pll_locks_and_too_much_gain_does_not(self) -> None:
        trace = clock_model.simulate_pll(-0.10, 0.3)
        self.assertEqual(trace.lock_cycle, 41)
        self.assertLess(abs(trace.output_ratio[-1] - 1), 1e-9)
        self.assertEqual(clock_lab.lock_report(-10, 0.3, 40e6)[1], "잠김: 기준 클록 41주기 뒤 (기준 40 MHz이면 1.025 µs)")
        self.assertIsNone(clock_model.simulate_pll(-0.10, 1.9).lock_cycle)
        self.assertEqual(clock_model.simulate_pll(0.0, 0.3).lock_cycle, 0)          # 처음부터 목표면 바로 잠김
        self.assertIsNone(clock_model.first_locked_cycle(np.ones(10)))               # 20주기를 지켜보지 못했다
        with self.assertRaises(ValueError):
            clock_model.simulate_pll(-0.95, 0.3)

    def test_rising_edges_and_square_wave(self) -> None:
        self.assertEqual(clock_model.rising_edges_until(0.0, 40e6), 1)
        self.assertEqual(clock_model.rising_edges_until(100e-9, 40e6), 5)
        wave = clock_model.square_wave(np.array([0.0, 10e-9, 13e-9, 25e-9]), 40e6)
        np.testing.assert_array_equal(wave, [1.0, 1.0, 0.0, 1.0])


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, crystal = render_figure("rc-vs-crystal", clock_lab.FIGURES)
        self.assertIn("하루면 864초", crystal[0])
        self.assertIn("하루면 1.728초", crystal[1])
        _, lock = render_figure("pll-lock", clock_lab.FIGURES)
        self.assertEqual([line.split(":")[1].split("주기")[0] for line in lock[:3]], [" 기준 124", " 기준 41", " 기준 15"])
        _, cycles = render_figure("cycles-are-not-instructions", clock_lab.FIGURES)
        self.assertTrue(cycles[0].endswith("= 175.0 ns"))
        self.assertTrue(cycles[1].endswith("= 191.7 ns"))
        _, tree = render_figure("clock-tree", clock_lab.FIGURES)
        self.assertIn("pi_clock_probe.py", tree[2])


class ExplorerTest(unittest.TestCase):
    def test_sliders_change_lock(self) -> None:
        explorer = snapshot_explorer(clock_lab.EXPLORE_TITLE, 2, clock_lab.EXPLORE_CONTROLS, clock_lab.redraw_explorer)
        self.assertIn("  41 ref cycles", explorer.readout_lines())
        self.assertIn("Target     480 MHz", explorer.readout_lines())
        explorer.sliders["multiplier"].set_val(6.0)
        self.assertIn("Target     240 MHz", explorer.readout_lines())
        explorer.sliders["loop-gain"].set_val(1.9)
        self.assertIn("NOT locked in", explorer.readout_lines())
        self.assertEqual(len(explorer.plot_axes[0].get_lines()[0].get_xdata()), clock_lab.PLL_TRACE_CYCLES)


class AnimationTest(unittest.TestCase):
    def scene(self, **initial: float):
        return snapshot_scene(clock_lab.ANIMATION_TITLE, clock_lab.ANIMATION_CONTROLS, clock_lab.build_clock_tree_scene, initial)

    def test_edges_counted_per_clock(self) -> None:
        scene = self.scene()
        self.assertIn("reference 1, PLL 1, CPU 1, peripheral 1", scene.show_frame(0)[0])
        self.assertIn("reference 3, PLL 29, CPU 15, peripheral 5", scene.show_frame(70)[0])
        self.assertIn("reference 5, PLL 49, CPU 25, peripheral 9", scene.show_frame(scene.frame_count - 1)[0])
        self.assertIn("reference 5, PLL 25, CPU 13, peripheral 13", self.scene(multiplier=6, **{"peripheral-divider": 2})
                      .show_frame(scene.frame_count - 1)[0])
        with self.assertRaises(ValueError):
            scene.show_frame(scene.frame_count)

    def test_save_gif_and_no_window_without_display(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tree.gif"
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(clock_lab.main(["animate", "--multiplier", "2", "--save", str(path)]), 0)
            self.assertEqual(path.read_bytes()[:6], b"GIF89a")
            self.assertIn("120프레임", output.getvalue())
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(clock_lab.main(["animate", "--save", str(Path(folder) / "tree.png")]), 2)
                self.assertEqual(clock_lab.main(["animate", "--multiplier", "40"]), 2)     # 범위 밖
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(clock_lab.main(["animate"]), 3)
        self.assertIn("animate --save", errors.getvalue())


class ProbeTest(unittest.TestCase):
    def fake_root(self, folder: str) -> Path:
        root = Path(folder)
        files = {pi_clock_probe.MODEL: "Raspberry Pi test board\x00",
                 pi_clock_probe.CPUFREQ / "scaling_cur_freq": "600000\n",
                 pi_clock_probe.CPUFREQ / "cpuinfo_min_freq": "600000\n",
                 pi_clock_probe.CPUFREQ / "cpuinfo_max_freq": "1500000\n",
                 pi_clock_probe.CPUFREQ / "scaling_governor": "ondemand\n",
                 pi_clock_probe.CLOCKSOURCE / "current_clocksource": "arch_sys_counter\n"}
        for relative, text in files.items():
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            (root / relative).write_text(text, encoding="utf-8")
        return root

    def test_reads_fake_sysfs_and_firmware(self) -> None:
        firmware = {"arm": "frequency(48)=600117184\n", "core": "frequency(1)=200000000\n", "uart": "frequency(19)=47999000\n",
                    "pwm": "garbage"}
        with tempfile.TemporaryDirectory() as folder:
            report = pi_clock_probe.read_clock_report(self.fake_root(folder), lambda arguments: firmware[arguments[1]])
        self.assertEqual(report.model, "Raspberry Pi test board")
        self.assertEqual((report.current_kilohertz, report.maximum_kilohertz), (600000, 1500000))
        self.assertIsNone(report.available_clocksources)
        self.assertEqual(report.firmware_clocks_hertz, {"arm": 600117184, "core": 200000000, "uart": 47999000, "pwm": None})
        lines = pi_clock_probe.format_report(report)
        self.assertIn("  현재 600 MHz, 최소 600 MHz, 최대 1500 MHz, governor ondemand", lines)
        self.assertIn("  uart  47.999 MHz", lines)
        self.assertIn("  pwm   보고되지 않음", lines)

    def test_missing_files_are_not_reported_not_zero(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            report = pi_clock_probe.read_clock_report(Path(folder))
        self.assertIsNone(report.current_kilohertz)
        self.assertIn("이 장비에는 Linux cpufreq가 없다", pi_clock_probe.format_report(report)[-1])
        self.assertIsNone(pi_clock_probe.parse_kilohertz("abc"))

    def test_samples_show_change(self) -> None:
        lines = pi_clock_probe.sample_lines([600000, 1500000, None], 0.2)
        self.assertIn("600 MHz, 1500 MHz, 보고되지 않음", lines[1])
        self.assertIn("600 MHz ~ 1500 MHz로 바뀌었다", lines[2])
        with tempfile.TemporaryDirectory() as folder:
            root = self.fake_root(folder)
            self.assertEqual(pi_clock_probe.sample_current_kilohertz(root, 3, 0.2, sleep=lambda seconds: None), [600000] * 3)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(pi_clock_probe.main(["--samples", "101"]), 2)
        if shutil.which("vcgencmd") is None:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(pi_clock_probe.main(["--vcgencmd"]), 3)


if __name__ == "__main__":
    unittest.main()
