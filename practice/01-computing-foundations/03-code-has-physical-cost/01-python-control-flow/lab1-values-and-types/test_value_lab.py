"""value_lab 테스트: 본문의 실행 결과와 일치하는지 확인한다."""

import contextlib
import io
import unittest

import value_lab as lab


def outcome_of(source):
    for _, expressions in lab.SECTIONS.values():
        for expression in expressions:
            if expression.source == source:
                return lab.evaluate_expression(expression)
    raise KeyError(source)


class LectureResultTest(unittest.TestCase):
    def test_types(self):
        expected = {"20": "int", "20.5": "float", '"20"': "str", "True": "bool", "None": "NoneType"}
        for source, type_name in expected.items():
            self.assertEqual(outcome_of(source).type_name, type_name, source)

    def test_same_twenty_different_result(self):
        self.assertEqual(outcome_of("20 + 3").value_text, "23")
        self.assertEqual(outcome_of('"20" + "3"').value_text, "'203'")
        self.assertEqual(outcome_of('int("20") + 3').value_text, "23")
        self.assertEqual(outcome_of('"나이: " + str(20)').value_text, "'나이: 20'")

    def test_errors_are_reported_not_raised(self):
        for source, error_name in (('"나이: " + 20', "TypeError"), ('int("사과")', "ValueError"),
                                   ('int("20.5")', "ValueError")):
            outcome = outcome_of(source)
            self.assertTrue(outcome.is_error, source)
            self.assertEqual(outcome.type_name, error_name)

    def test_operators(self):
        expected = {"7 / 2": "3.5", "7 // 2": "3", "7 % 2": "1", "2 ** 3": "8", "6 / 2": "3.0", "-7 // 2": "-4",
                    "int(29.9)": "29"}
        for source, value_text in expected.items():
            self.assertEqual(outcome_of(source).value_text, value_text, source)

    def test_comparisons(self):
        expected = {"score == 80": "True", "score == 60": "False", "30 >= 30": "True", "30 > 30": "False",
                    "True and False": "False", "True or False": "True", "not True": "False",
                    "0.1 + 0.2 == 0.3": "False"}
        for source, value_text in expected.items():
            self.assertEqual(outcome_of(source).value_text, value_text, source)

    def test_sources_are_unique(self):
        sources = [expression.source for _, expressions in lab.SECTIONS.values() for expression in expressions]
        self.assertEqual(len(sources), len(set(sources)))


class ConvertTest(unittest.TestCase):
    def results(self, text):
        return {conversion.function_name: conversion.outcome for conversion in lab.convert_text(text)}

    def test_input_text_rules(self):
        self.assertEqual(self.results("20")["int(text)"].value_text, "20")
        self.assertEqual(self.results("20")['text + "1"'].value_text, "'201'")
        self.assertEqual(self.results(" 20 ")["int(text)"].value_text, "20")        # 앞뒤 공백은 허용
        self.assertTrue(self.results("20.5")["int(text)"].is_error)
        self.assertEqual(self.results("20.5")["float(text)"].value_text, "20.5")
        self.assertTrue(self.results("사과")["float(text)"].is_error)
        self.assertEqual(self.results("")["text.isdigit()"].value_text, "False")

    def test_length_limit(self):
        with self.assertRaises(ValueError):
            lab.convert_text("1" * (lab.MAX_TEXT_LENGTH + 1))


class CommandLineTest(unittest.TestCase):
    def run_main(self, arguments):
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
            status = lab.main(arguments)
        return status, output.getvalue()

    def test_predict_hides_results(self):
        status, text = self.run_main(["predict", "--section", "2"])
        self.assertEqual(status, 0)
        self.assertIn('"20" + "3"', text)
        self.assertNotIn("'203'", text)

    def test_reveal_and_others(self):
        for arguments, expected in ((["reveal", "--section", "2"], "'203'"), (["convert", "20"], "20 (int)"),
                                    (["sizes"], "getsizeof")):
            status, text = self.run_main(arguments)
            self.assertEqual(status, 0)
            self.assertIn(expected, text)

    def test_unknown_section(self):
        self.assertEqual(self.run_main(["reveal", "--section", "9"])[0], 2)


if __name__ == "__main__":
    unittest.main()
