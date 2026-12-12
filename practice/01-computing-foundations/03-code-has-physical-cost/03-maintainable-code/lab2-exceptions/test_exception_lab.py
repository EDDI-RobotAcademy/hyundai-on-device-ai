"""Lab 2 테스트: 예외 흐름의 결과가 본문과 같은지, 보여 주는 코드와 실행하는 코드가 같은지, 예제가 동작하는지 확인한다."""

import contextlib
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path

import exception_lab as lab

EXAMPLES = Path(__file__).resolve().parent / "examples"


def outcome_of(section, index):
    return lab.run_snippet(lab.SECTIONS[section][1][index - 1])


EXPECTED = {
    (1, 1): (("시작",), "ValueError"),                                  # 본문 09절: "완료"는 실행되지 않는다
    (1, 2): (("숫자로 변환할 수 없음", "다음 데이터 처리"), ""),          # 본문 10절
    (1, 3): (("온도 53.2", "다음 데이터 처리"), ""),                     # 성공하면 except는 건너뛴다
    (2, 1): ((), "KeyError"),                                           # except ValueError는 KeyError를 잡지 않는다
    (2, 2): ((52.0, "TypeError", "ValueError"), ""),
    (2, 3): (("0으로 나눔",), ""),
    (3, 1): (("변환 성공 42", "변환 시도 종료"), ""),                     # 본문 13절
    (3, 2): (("변환 실패", "변환 시도 종료"), ""),
    (3, 3): (("파일 처리 중", "정리"), "KeyError"),                       # finally 다음 줄은 실행되지 않는다
    (4, 1): ((25, "거절: 허용 범위 밖", 30), ""),                          # 본문 12절
    (4, 2): (("온도 값은 숫자여야 합니다.", "ValueError"), ""),             # from으로 원인 연결
    (4, 3): (("parse 시작", 52.0, "parse 시작"), "ValueError"),
    (5, 1): (("23.5", False), ""),                                      # 본문 14절
    (5, 2): (("23.5", True), ""),
    (6, 1): ((0,), ""),                                                 # 오타(NameError)가 사라졌다
    (6, 2): ((52.0, 0.0, 70.0), ""),                                    # 본문 25절 ④
}


class ExceptionLabTest(unittest.TestCase):
    def test_lecture_flows(self):
        for (section, index), (events, error_name) in EXPECTED.items():
            outcome = outcome_of(section, index)
            self.assertEqual(outcome.events, events, (section, index))
            self.assertEqual(outcome.escaped_error.split(":")[0], error_name, (section, index))

    def test_every_snippet_is_checked(self):
        every = {(section, index) for section, (_, snippets) in lab.SECTIONS.items()
                 for index in range(1, len(snippets) + 1)}
        self.assertEqual(set(EXPECTED), every)

    def test_shown_code_is_the_function_body(self):
        body = lab.Snippet(lab.stops_at_error).body_lines
        self.assertEqual(body, ['events.append("시작")', 'value = int("abc")', 'events.append("완료")'])

    def test_snippets_are_independent(self):
        self.assertEqual(outcome_of(2, 2), outcome_of(2, 2))

    def test_predict_hides_results(self):
        text = lab.format_predict(None)
        self.assertNotIn("밖으로 나간 예외 →", text)
        self.assertNotIn("events = [", text)

    def test_commands(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(lab.main(["reveal", "--section", "5"]), 0)
            self.assertEqual(lab.main(["predict"]), 0)
        self.assertIn("events = ['23.5', True]", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lab.main(["reveal", "--section", "7"]), 2)


class ExampleTest(unittest.TestCase):
    def run_example(self, *arguments):
        return subprocess.run([sys.executable, *arguments], cwd=EXAMPLES, capture_output=True, text=True,
                              encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}, timeout=30)

    def test_traceback_shows_cause_and_stops(self):
        result = self.run_example("traceback_chain.py")
        self.assertEqual(result.stdout, "평균 계산 시작\n")
        self.assertIn("The above exception was the direct cause of the following exception", result.stderr)
        self.assertIn("could not convert string to float: '오류'", result.stderr)
        self.assertIn("ValueError: 온도 값은 숫자여야 합니다: '오류'", result.stderr.strip().splitlines()[-1])
        self.assertIn("line 13, in average_temperature", result.stderr)

    def test_read_status(self):
        found = self.run_example("read_status.py", "status.txt")
        self.assertEqual(found.stdout.splitlines(), ["읽은 내용: sensor-A ok", "with 블록을 나온 뒤 파일이 닫혔나: True"])
        missing = self.run_example("read_status.py", "missing.txt")
        self.assertTrue(missing.stdout.startswith("파일이 없다:"))
        self.assertEqual(missing.returncode, 0)


if __name__ == "__main__":
    unittest.main()
