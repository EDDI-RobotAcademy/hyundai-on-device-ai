"""Lab 3 도구 테스트: 점검기, PWM 분해능, UART 비트 시간·수신 모델, Raspberry Pi UART 분주, 그림·슬라이더 창·애니메이션.

실행: python3 -m unittest discover -s lab3-pwm-and-uart-timing -v  (차시 폴더에서)
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

import matplotlib

matplotlib.use("Agg")       # 테스트 중에는 창을 띄우지 않는다

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_peripheral_exercises  # noqa: E402
import peripheral_timing_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_PERIPHERAL = '''
import math


def require_finite(value):
    if isinstance(value, bool) or not math.isfinite(value):
        raise ValueError("finite number")


def require_whole(value, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError("whole number in range")


def pwm_resolution_bits(source_hertz, pwm_hertz):
    require_finite(source_hertz)
    require_finite(pwm_hertz)
    if source_hertz <= 0 or pwm_hertz <= 0:
        raise ValueError("positive")
    counts = source_hertz / pwm_hertz
    if counts < 2:
        raise ValueError("less than one bit")
    return int(math.floor(math.log2(counts) + 1e-12))


def uart_frame_seconds(baud, data_bits, parity_bits, stop_bits):
    require_finite(baud)
    if baud <= 0:
        raise ValueError("positive")
    require_whole(data_bits, 5, 9)
    require_whole(parity_bits, 0, 1)
    require_whole(stop_bits, 1, 2)
    return (1 + data_bits + parity_bits + stop_bits) / baud


def last_sample_offset_bits(clock_error_ratio, frame_bits):
    require_finite(clock_error_ratio)
    if not -0.5 < clock_error_ratio < 0.5:
        raise ValueError("error range")
    require_whole(frame_bits, 2, 1000)
    return (frame_bits - 0.5) * clock_error_ratio
'''

MUTANTS = (
    ("반올림한다", "    return int(math.floor(math.log2(counts) + 1e-12))", "    return round(math.log2(counts))",
     "pwm_resolution_bits"),
    ("2의 거듭제곱에서 한 비트 모자란다", "    return int(math.floor(math.log2(counts) + 1e-12))",
     "    return int(math.ceil(math.log2(counts))) - 1", "pwm_resolution_bits"),
    ("시작 비트를 빠뜨린다", "    return (1 + data_bits + parity_bits + stop_bits) / baud",
     "    return (data_bits + parity_bits + stop_bits) / baud", "uart_frame_seconds"),
    ("데이터 비트만 센다", "    return (1 + data_bits + parity_bits + stop_bits) / baud", "    return data_bits / baud",
     "uart_frame_seconds"),
    ("비트 중앙을 잊는다", "    return (frame_bits - 0.5) * clock_error_ratio", "    return frame_bits * clock_error_ratio",
     "last_sample_offset_bits"),
    ("부호를 버린다", "    return (frame_bits - 0.5) * clock_error_ratio", "    return (frame_bits - 0.5) * abs(clock_error_ratio)",
     "last_sample_offset_bits"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "peripheral_exercises.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_peripheral_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_PERIPHERAL)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"pwm_resolution_bits": (12, 12), "uart_frame_seconds": (12, 12),
                                  "last_sample_offset_bits": (11, 11)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_peripheral_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_PERIPHERAL)
                results = checked(CORRECT_PERIPHERAL.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class PwmAndUartTest(unittest.TestCase):
    def test_pwm_matches_lecture_section_11(self) -> None:
        lines = lab.pwm_report(80e6, 1000, [25, 75])
        self.assertEqual(lines[0], "PWM 1 kHz: 한 주기 1 ms")
        self.assertEqual(lines[2], "듀티 25%: HIGH 250 µs, LOW 750 µs")
        self.assertIn("최대 16비트", lines[1])
        self.assertIn("(실제로는 33.301%)", lab.pwm_report(80e6, 20e3, [33.3])[2])
        self.assertEqual(lab.pwm_resolution_bits(1024, 1), 10)
        self.assertEqual(lab.quantized_duty(0.25, 2), 0.25)
        with self.assertRaises(ValueError):
            lab.pwm_resolution_bits(80e6, 60e6)

    def test_uart_matches_lecture_section_12(self) -> None:
        lines = lab.uart_report(115200, 8, 0, 1, [1, 100])
        self.assertEqual(lines[0], "115200 baud: 한 비트 8.681 µs")
        self.assertTrue(lines[1].endswith("= 10비트 → 86.81 µs"))
        self.assertIn("100바이트: 순수 신호 시간 8.681 ms", lines[3])
        with self.assertRaises(ValueError):
            lab.uart_frame_bits(10, 0, 1)

    def test_receiver_model(self) -> None:
        self.assertEqual(lab.frame_bits_8n1(0x41), (0, 1, 0, 0, 0, 0, 0, 1, 0, 1))
        self.assertTrue(lab.receive_8n1(0x41, 0.05).correct)
        fast = lab.receive_8n1(0x41, 0.06)
        self.assertEqual((fast.received_byte, fast.framing_error), (0xC1, False))       # 오류 표시 없이 틀린다
        slow = lab.receive_8n1(0x41, -0.06)
        self.assertEqual((slow.received_byte, slow.framing_error), (0xC1, True))
        lines = lab.receive_report(0x41, [6])
        self.assertIn("깨진 문자 (오류 표시 없이)", lines[1])
        self.assertIn("약 ±5.26%", lines[2])
        with self.assertRaises(ValueError):
            lab.frame_bits_8n1(256)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            lab.main(["receive", "--byte", "0xZZ", "--error-percent", "1"])

    def test_raspberry_pi_uart_divisors(self) -> None:
        divisor = lab.pl011_divisor(48e6, 115200)
        self.assertEqual((divisor.integer_part, divisor.fraction_part), (26, 3))
        self.assertAlmostEqual(divisor.error_ratio(115200) * 100, -0.0199, places=3)
        self.assertEqual(lab.pl011_divisor(48e6, 9600).error_ratio(9600), 0.0)
        self.assertEqual(lab.mini_uart_register(250e6, 115200), 270)
        lines = lab.mini_uart_report(250e6, 115200, 400e6)
        self.assertIn("→ 184502 baud (+60.2%)", lines[1])
        with self.assertRaises(ValueError):
            lab.pl011_divisor(48e6, 4e6)


class FigureTest(unittest.TestCase):
    def test_figure_facts(self) -> None:
        _, resolution = render_figure("pwm-frequency-vs-resolution", lab.FIGURES)
        self.assertEqual(resolution[1], "20 kHz: 한 주기 4000카운트 → 11비트 (2048단계)")
        _, error = render_figure("uart-clock-error", lab.FIGURES)
        self.assertIn("받은 값 0xC1, 프레이밍 오류", error[3])
        _, pi = render_figure("pi-uart-clocks", lab.FIGURES)
        self.assertIn("IBRD 26, FBRD 3", pi[1])
        _, frame = render_figure("uart-8n1-frame", lab.FIGURES)
        self.assertIn("1 0 0 0 0 0 1 0", frame[2])


class ExplorerAndAnimationTest(unittest.TestCase):
    def test_explorer_sliders(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("  bits     16 (65536 steps)", explorer.readout_lines())
        self.assertIn("  result   OK", explorer.readout_lines())
        explorer.sliders["pwm-kilohertz"].set_val(500.0)
        self.assertIn("  bits     7 (128 steps)", explorer.readout_lines())
        explorer.sliders["error-percent"].set_val(-6.0)
        self.assertIn("  result   FRAMING ERROR", explorer.readout_lines())

    def test_animation_reads_bits_one_by_one(self) -> None:
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_uart_scene, {"error-percent": 6.0})
        self.assertEqual(scene.show_frame(0)[1], "received ...   ...")
        self.assertEqual(scene.show_frame(scene.frame_count - 1)[1], "received 0xC1   WRONG BYTE")
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_uart_scene)
        self.assertEqual(scene.show_frame(scene.frame_count - 1)[1], "received 0x41 ('A')   OK")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["animate"]), 3)


if __name__ == "__main__":
    unittest.main()
