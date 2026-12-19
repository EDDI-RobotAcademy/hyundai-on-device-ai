"""Lab 2 도구 테스트: 점검기, 본문 07절 바이트, 줄바꿈·패킷 디코더, 체크섬의 한계, 버퍼 넘침, 배선 진단 순서, 그림·창.

실행: python3 -m unittest discover -s lab2-uart-messages-and-wiring -v  (차시 폴더에서)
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

import check_message_exercises  # noqa: E402
import uart_message_lab as lab  # noqa: E402
from animation_tool import snapshot_scene  # noqa: E402
from circuit_check import CaseStatus, check_module  # noqa: E402
from exercise_checker import load_exercise_module  # noqa: E402
from explorer_tool import snapshot_explorer  # noqa: E402
from figure_tool import render_figure  # noqa: E402

CORRECT_MESSAGE = '''
def require_bytes(value):
    if not isinstance(value, bytes):
        raise ValueError("bytes")


def hex_text(message):
    require_bytes(message)
    return " ".join(f"{value:02X}" for value in message)


def split_lines(buffer):
    require_bytes(buffer)
    pieces = buffer.split(b"\\n")
    return pieces[:-1], pieces[-1]


def checksum8(payload):
    require_bytes(payload)
    return sum(payload) % 256
'''

MUTANTS = (
    ("소문자 16진수", '{value:02X}', '{value:02x}', "hex_text"),
    ("한 자리로", '{value:02X}', '{value:X}', "hex_text"),
    ("나머지를 메시지로", "return pieces[:-1], pieces[-1]", "return [piece for piece in pieces if piece], b\"\"", "split_lines"),
    ("줄바꿈을 남긴다", 'pieces = buffer.split(b"\\n")\n    return pieces[:-1], pieces[-1]',
     'pieces = buffer.split(b"\\n")\n    return [piece + b"\\n" for piece in pieces[:-1]], pieces[-1]', "split_lines"),
    ("8비트로 자르지 않는다", "return sum(payload) % 256", "return sum(payload)", "checksum8"),
    ("XOR로 바꾼다", "return sum(payload) % 256", "import functools, operator\n    return functools.reduce(operator.xor, payload, 0)",
     "checksum8"),
)


def checked(source: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "message_answers.py"
        path.write_text(source, encoding="utf-8")
        return check_module(load_exercise_module(path), check_message_exercises.SPECIFICATIONS)


def passed_count(results: list) -> int:
    return sum(result.status is CaseStatus.PASS for result in results)


class CheckerTest(unittest.TestCase):
    def test_correct_answer_passes_every_case(self) -> None:
        report = checked(CORRECT_MESSAGE)
        counts = {name: (passed_count(results), len(results)) for name, results in report.items()}
        self.assertEqual(counts, {"hex_text": (10, 10), "split_lines": (10, 10), "checksum8": (10, 10)})

    def test_starter_file_is_reported_as_not_written(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(check_message_exercises.main([]), 1)
        self.assertEqual(output.getvalue().count("아직 작성하지 않았다"), 3)

    def test_each_mutant_fails_its_function(self) -> None:
        for description, original, mutated, function_name in MUTANTS:
            with self.subTest(description):
                self.assertIn(original, CORRECT_MESSAGE)
                results = checked(CORRECT_MESSAGE.replace(original, mutated, 1))[function_name]
                self.assertLess(passed_count(results), len(results))


class MessageTest(unittest.TestCase):
    def test_section_07_bytes(self) -> None:
        self.assertEqual(lab.hex_text(b"OK\n"), "4F 4B 0A")
        self.assertIn("큰 바이트 먼저 20299, 작은 바이트 먼저 19279", lab.bytes_report(b"OK\n")[3])

    def test_line_framer_rebuilds_messages_from_any_pieces(self) -> None:
        stream = lab.temperature_messages(5)
        for seed in range(20):
            framer = lab.LineFramer()
            lines = [line for chunk in lab.split_randomly(stream, seed) for line in framer.feed(chunk)]
            self.assertEqual(lines, [f"TEMP:{24.5 + 0.1 * index:.1f}".encode() for index in range(5)])
            self.assertEqual(framer.pending, b"")
        bounded = lab.LineFramer(max_line_bytes=8)
        self.assertEqual(bounded.feed(b"0123456789"), [])
        self.assertEqual(bounded.dropped_bytes, 9)

    def test_packet_decoder_and_checksum_limit(self) -> None:
        decoder = lab.PacketDecoder()
        packets = decoder.feed(b"\x00\x11" + lab.encode_packet(b"HI"))
        self.assertEqual([(packet.payload, packet.status) for packet in packets], [(b"HI", lab.PacketStatus.ACCEPTED)])
        self.assertEqual(decoder.skipped_bytes, 2)
        statuses = [case.packet_status for case in lab.corruption_cases()]
        self.assertEqual(statuses, [lab.PacketStatus.ACCEPTED, lab.PacketStatus.BAD_CHECKSUM, lab.PacketStatus.ACCEPTED])
        self.assertEqual([case.received_text for case in lab.corruption_cases()], [b"TEMP:24.5", b"TEMP:64.5", b"TEMP:64.1"])
        with self.assertRaises(ValueError):
            lab.encode_packet(b"")

    def test_buffer_overrun(self) -> None:
        steady = lab.simulate_receive_buffer(115200, 128, 10e-3, 0.0)
        self.assertEqual((steady.peak(), steady.lost()), (116, 0))
        stalled = lab.simulate_receive_buffer(115200, 128, 10e-3, 40e-3)
        self.assertEqual(stalled.lost(), 448)
        slow = lab.simulate_receive_buffer(9600, 128, 10e-3, 40e-3)
        self.assertEqual((slow.peak(), slow.lost()), (48, 0))
        with self.assertRaises(ValueError):
            lab.simulate_receive_buffer(9600, 0, 10e-3, 0.0)

    def test_diagnosis_order(self) -> None:
        failures = {setup.name: lab.diagnose_link(setup).first_failure() for setup in lab.LINK_CASES}
        self.assertEqual(failures, {"normal": "-", "sender-off": "1 전원", "tx-to-tx": "2 배선", "ground-missing": "2 배선",
                                    "five-volt": "3 전압", "rs-232": "3 전압", "baud-mismatch": "4 설정",
                                    "baud-mismatch-small": "4 설정", "byte-order": "6 해석"})
        both = lab.LinkSetup("both", "", ground=lab.Ground.MISSING, signal=lab.SignalStandard.LOGIC_5V)
        self.assertEqual(lab.diagnose_link(both).statuses[2:], (lab.StepStatus.HOLD,) * 4)   # 앞 단계가 실패하면 보류
        self.assertIn("수신 핀이 손상", lab.receiver_view(lab.LINK_CASES[4]))
        self.assertIn("6272°C", lab.receiver_view(lab.LINK_CASES[-1]))

    def test_command_errors(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["overrun", "--buffer-bytes", "0"]), 2)
            self.assertEqual(lab.main(["overrun", "--read-period-ms", "0"]), 2)
            self.assertEqual(lab.main(["overrun", "--stall-ms", "-1"]), 2)
            self.assertEqual(lab.main(["bytes", "--text", "온도"]), 2)


class FigureAndWindowTest(unittest.TestCase):
    def test_figures(self) -> None:
        _, overrun = render_figure("receive-buffer-overrun", lab.FIGURES)
        self.assertIn("잃은 바이트 0 / 288", overrun[0])
        self.assertIn("잃은 바이트 448 / 3455", overrun[1])
        _, checksum = render_figure("checksum-catches-flip", lab.FIGURES)
        self.assertIn("bad checksum", checksum[0])
        for name in ("bytes-vs-meaning", "message-framing", "uart-wiring-cases", "signal-levels"):
            render_figure(name, lab.FIGURES)

    def test_explorer_and_animation(self) -> None:
        explorer = snapshot_explorer(lab.EXPLORE_TITLE, 2, lab.EXPLORE_CONTROLS, lab.redraw_explorer)
        self.assertIn("Lost     448 B", explorer.readout_lines())
        explorer.sliders["stall-ms"].set_val(0.0)
        self.assertIn("Lost     0 B", explorer.readout_lines())
        explorer.sliders["read-period-ms"].set_val(20.0)          # 20ms마다 230바이트 > 128바이트
        self.assertNotIn("Lost     0 B", explorer.readout_lines())
        scene = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_buffer_scene)
        self.assertIn("arrived 0 B", scene.show_frame(0)[0])
        last = scene.show_frame(lab.ANIMATION_FRAMES - 1)[0]
        self.assertIn("lost 22", last)
        slow = snapshot_scene(lab.ANIMATION_TITLE, lab.ANIMATION_CONTROLS, lab.build_buffer_scene, {"buffer-bytes": 64.0})
        self.assertIn("lost 0", slow.show_frame(lab.ANIMATION_FRAMES - 1)[0])


if __name__ == "__main__":
    unittest.main()
