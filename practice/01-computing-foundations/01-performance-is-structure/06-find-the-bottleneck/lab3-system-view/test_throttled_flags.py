"""throttled_flags 테스트. 값은 비트 해석 검증용 예시이며 실제 장비에서 읽은 값이 아니다."""

import contextlib
import io
import unittest
from unittest import mock

import throttled_flags as flags
from throttled_flags import FlagTiming


class ParseTest(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(flags.parse_throttled_text("throttled=0x50000\n"), 0x50000)
        self.assertEqual(flags.parse_throttled_text("0x0"), 0)
        self.assertEqual(flags.parse_throttled_text("327680"), 0x50000)

    def test_invalid(self):
        for text in ("", "throttled=", "0xZZ", "-1", "0x100000000", "hot"):
            with self.assertRaises(ValueError, msg=text):
                flags.parse_throttled_text(text)


class DecodeTest(unittest.TestCase):
    def test_zero(self):
        report = flags.decode_throttled(0)
        self.assertEqual(report.active_flags, ())
        self.assertFalse(report.limited_now)
        self.assertIn("켜진 비트 없음", flags.format_report(report))

    def test_past_only_is_not_current_limit(self):
        report = flags.decode_throttled(0x50000)  # 비트 16, 18
        self.assertEqual([flag.bit for flag in report.active_flags], [16, 18])
        self.assertTrue(all(flag.timing is FlagTiming.SINCE_BOOT for flag in report.active_flags))
        self.assertFalse(report.limited_now)
        self.assertIn("지금은 제한이 없다", flags.format_report(report))

    def test_current_throttling(self):
        report = flags.decode_throttled(0x60004)  # 비트 2, 17, 18
        self.assertTrue(report.limited_now)
        text = flags.format_report(report)
        self.assertIn("[지금]", text)
        self.assertIn("스로틀링 중", text)
        self.assertIn("지금 제한이 걸려 있다", text)

    def test_every_documented_bit(self):
        for flag in flags.DOCUMENTED_FLAGS:
            report = flags.decode_throttled(1 << flag.bit)
            self.assertEqual(report.active_flags, (flag,))
            self.assertEqual(report.limited_now, flag.timing is FlagTiming.NOW)

    def test_undocumented_bit_is_not_guessed(self):
        report = flags.decode_throttled(1 << 5)
        self.assertEqual(report.undocumented_bits, (5,))
        self.assertIn("표에 없는 비트", flags.format_report(report))

    def test_out_of_range(self):
        with self.assertRaises(ValueError):
            flags.decode_throttled(-1)


class CommandLineTest(unittest.TestCase):
    def test_value_argument(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(flags.main(["0x50000"]), 0)
        self.assertIn("비트 16", output.getvalue())

    def test_bad_value_exits_with_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(flags.main(["warm"]), 1)

    def test_read_without_vcgencmd(self):
        with mock.patch("shutil.which", return_value=None), contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(flags.main(["--read"]), 1)
        self.assertIn("vcgencmd", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
