"""collection_lab 테스트: 본문의 결과와 같은지, 보여 주는 코드와 실행하는 코드가 같은지 확인한다."""

import contextlib
import io
import unittest

import collection_lab as lab


def outcome_of(section, index):
    return lab.run_snippet(lab.SECTIONS[section][1][index - 1])


class CollectionLabTest(unittest.TestCase):
    def test_lecture_results(self):
        expected = {
            (1, 2): ("'car'", "str"),                     # items[-1] (본문 04절)
            (1, 3): ("['person', 'bike']", "list"),       # [1:3]은 3 직전까지
            (2, 2): ("(30, [10, 20])", "tuple"),          # pop은 꺼내면서 지운다 (본문 05절)
            (2, 3): ("[2, 3]", "list"),                   # remove는 처음 것 하나만
            (3, 3): ("(1280, 720)", "tuple"),             # 이름을 다시 연결 (본문 07절)
            (4, 3): ("'단위 미설정'", "str"),              # get 기본값 (본문 09절)
            (4, 4): ("None", "NoneType"),
            (4, 5): ("{'label': 'car', 'confidence': 0.95, 'camera': 'front'}", "dict"),
            (5, 1): ("['bike', 'car', 'person']", "list"),  # 본문 10절
            (5, 4): ("'dict'", "str"),                     # 빈 중괄호는 dict
            (6, 1): ("[1, 2, 3]", "list"),                 # b = a는 복사가 아니다 (본문 12절)
            (6, 2): ("[1, 2]", "list"),
            (6, 4): ("[[1, 2, 9], [3]]", "list"),          # 얕은 복사
            (6, 5): ("[1, 2]", "list"),                    # 이름을 다시 연결해도 원래 객체는 그대로
        }
        for (section, index), (value_text, type_name) in expected.items():
            outcome = outcome_of(section, index)
            self.assertEqual((outcome.value_text, outcome.type_name), (value_text, type_name), (section, index))

    def test_lecture_errors(self):
        expected = {(1, 5): "IndexError", (2, 4): "ValueError", (3, 2): "TypeError", (4, 2): "KeyError",
                    (4, 7): "KeyError", (5, 5): "TypeError"}
        for (section, index), error_name in expected.items():
            outcome = outcome_of(section, index)
            self.assertTrue(outcome.is_error, (section, index))
            self.assertEqual(outcome.type_name, error_name, (section, index))

    def test_only_errors_are_marked_as_errors(self):
        error_places = {(1, 5), (2, 4), (3, 2), (4, 2), (4, 7), (5, 5)}
        for section, (_, snippets) in lab.SECTIONS.items():
            for index, snippet in enumerate(snippets, 1):
                self.assertEqual(lab.run_snippet(snippet).is_error, (section, index) in error_places, (section, index))

    def test_shown_code_is_the_function_body(self):
        body = lab.Snippet(lab.alias_append).body_lines
        self.assertEqual(body, ["a = [1, 2]", "b = a", "b.append(3)", "? a"])
        for _, snippets in lab.SECTIONS.values():
            for snippet in snippets:
                self.assertTrue(snippet.body_lines[-1].startswith("? "), snippet.run.__name__)
                self.assertFalse(any("return" in line for line in snippet.body_lines), snippet.run.__name__)

    def test_snippets_are_independent(self):
        first = outcome_of(2, 1)
        second = outcome_of(2, 1)
        self.assertEqual(first, second)   # 함수마다 새 리스트를 만든다

    def test_predict_hides_results(self):
        text = lab.format_predict(None)
        self.assertEqual(text.count("? "), sum(len(snippets) for _, snippets in lab.SECTIONS.values()) + 1)
        self.assertNotIn("IndexError", text)
        self.assertNotIn("→", text)

    def test_reveal_and_sizes(self):
        self.assertIn("KeyError", lab.format_reveal(4))
        sizes = lab.format_sizes()
        for kind in ("list", "tuple", "set", "dict"):
            self.assertIn(kind, sizes)
        self.assertIn("크기가 커진 순간", sizes)

    def test_command_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(lab.main(["reveal", "--section", "6"]), 0)
            self.assertEqual(lab.main(["sizes"]), 0)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["predict", "--section", "9"]), 2)


if __name__ == "__main__":
    unittest.main()
