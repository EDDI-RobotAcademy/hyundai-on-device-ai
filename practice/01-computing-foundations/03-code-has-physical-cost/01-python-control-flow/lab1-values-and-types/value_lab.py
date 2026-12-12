"""Lab 1: 같은 20인데 왜 결과가 다를까 — 자료형, 형 변환, 연산자, 비교 (본문 04~09절).

명령:
  predict [--section N]   : 식만 보여 준다. 결과와 자료형을 worksheet에 먼저 예측해 적는다
  reveal [--section N]    : 같은 식의 실제 결과, 자료형, 오류를 보여 준다
  convert TEXT            : input()이 돌려준 글자 TEXT를 int(), float()로 바꾸면 어떻게 되는지 보여 준다
  sizes                   : 같은 "20"이라도 자료형마다 메모리에서 차지하는 크기가 다르다 (심화)

식은 이 파일에 미리 적어 둔 것만 실행한다. 사용자가 입력한 글자를 코드로 실행하지 않는다.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from typing import Callable, Sequence

MAX_TEXT_LENGTH = 100


@dataclass(frozen=True)
class Expression:
    source: str
    evaluate: Callable[[], object]


def _score_compare(expected: int) -> Callable[[], object]:
    def evaluate() -> object:
        score = 80
        return score == expected
    return evaluate


SECTIONS: dict[int, tuple[str, tuple[Expression, ...]]] = {
    1: ("값과 자료형 (본문 05절)", (
        Expression("20", lambda: 20),
        Expression("20.5", lambda: 20.5),
        Expression('"20"', lambda: "20"),
        Expression("True", lambda: True),
        Expression("None", lambda: None),
    )),
    2: ("같은 20, 다른 계산 (본문 06, 20절)", (
        Expression("20 + 3", lambda: 20 + 3),
        Expression('"20" + "3"', lambda: "20" + "3"),
        Expression('int("20") + 3', lambda: int("20") + 3),
        Expression('"20" * 3', lambda: "20" * 3),
        Expression('"나이: " + str(20)', lambda: "나이: " + str(20)),
        Expression('"나이: " + 20', lambda: "나이: " + 20),  # type: ignore[operator]  (일부러 일으키는 TypeError)
        Expression('int("사과")', lambda: int("사과")),
        Expression('int("20.5")', lambda: int("20.5")),
        Expression('float("20.5")', lambda: float("20.5")),
    )),
    3: ("연산자 (본문 08절)", (
        Expression("7 / 2", lambda: 7 / 2),
        Expression("7 // 2", lambda: 7 // 2),
        Expression("7 % 2", lambda: 7 % 2),
        Expression("2 ** 3", lambda: 2 ** 3),
        Expression("6 / 2", lambda: 6 / 2),
        Expression("-7 // 2", lambda: -7 // 2),
        Expression("int(29.9)", lambda: int(29.9)),
    )),
    4: ("대입과 비교 (본문 09, 12절) — 모두 score = 80 다음에 실행", (
        Expression("score == 80", _score_compare(80)),
        Expression("score == 60", _score_compare(60)),
        Expression("30 >= 30", lambda: 30 >= 30),
        Expression("30 > 30", lambda: 30 > 30),
        Expression("True and False", lambda: True and False),
        Expression("True or False", lambda: True or False),
        Expression("not True", lambda: not True),
    )),
    5: ("심화: 실수는 정확하지 않을 수 있다", (
        Expression("0.1 + 0.2", lambda: 0.1 + 0.2),
        Expression("0.1 + 0.2 == 0.3", lambda: 0.1 + 0.2 == 0.3),
        Expression("29.999999999999996 >= 30", lambda: 29.999999999999996 >= 30),
    )),
}


@dataclass(frozen=True)
class Outcome:
    value_text: str      # 결과의 repr, 오류면 빈 문자열
    type_name: str       # 결과의 자료형 이름, 오류면 오류 이름
    error_message: str   # 오류가 없으면 빈 문자열

    @property
    def is_error(self) -> bool:
        return bool(self.error_message)


def evaluate_expression(expression: Expression) -> Outcome:
    try:
        value = expression.evaluate()
    except (TypeError, ValueError) as error:
        return Outcome("", type(error).__name__, str(error))
    return Outcome(repr(value), type(value).__name__, "")


def _selected(section: int | None) -> list[int]:
    if section is None:
        return sorted(SECTIONS)
    if section not in SECTIONS:
        raise ValueError(f"구역은 {min(SECTIONS)}~{max(SECTIONS)}만 있다")
    return [section]


def format_predict(section: int | None) -> str:
    lines = []
    for number in _selected(section):
        title, expressions = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        lines += [f"  {number}-{index}  {expression.source}" for index, expression in enumerate(expressions, 1)]
    lines.append("\n결과와 자료형(또는 오류 이름)을 먼저 적은 뒤 reveal을 실행한다.")
    return "\n".join(lines)


def format_reveal(section: int | None) -> str:
    lines = []
    for number in _selected(section):
        title, expressions = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, expression in enumerate(expressions, 1):
            outcome = evaluate_expression(expression)
            result = (f"오류 {outcome.type_name}: {outcome.error_message}" if outcome.is_error
                      else f"{outcome.value_text:<22} ({outcome.type_name})")
            lines.append(f"  {number}-{index}  {expression.source:<28} → {result}")
    return "\n".join(lines)


# --- convert ---
@dataclass(frozen=True)
class Conversion:
    function_name: str
    outcome: Outcome


def convert_text(text: str) -> list[Conversion]:
    """input()은 언제나 str을 돌려준다. 그 글자를 숫자로 바꿀 때 일어나는 일."""
    if len(text) > MAX_TEXT_LENGTH:
        raise ValueError(f"{MAX_TEXT_LENGTH}글자까지만 받는다")
    return [Conversion("int(text)", evaluate_expression(Expression("", lambda: int(text)))),
            Conversion("float(text)", evaluate_expression(Expression("", lambda: float(text)))),
            Conversion("text + \"1\"", evaluate_expression(Expression("", lambda: text + "1"))),
            Conversion("text.isdigit()", evaluate_expression(Expression("", lambda: text.isdigit())))]


def format_conversions(text: str, conversions: Sequence[Conversion]) -> str:
    lines = [f"text = {text!r}  (자료형 {type(text).__name__}, 글자 수 {len(text)})"]
    for conversion in conversions:
        outcome = conversion.outcome
        result = f"오류 {outcome.type_name}: {outcome.error_message}" if outcome.is_error else \
            f"{outcome.value_text} ({outcome.type_name})"
        lines.append(f"  {conversion.function_name:<16} → {result}")
    return "\n".join(lines)


# --- sizes ---
SIZE_EXAMPLES: tuple[tuple[str, object], ...] = (
    ("0", 0), ("20", 20), ("2 ** 100", 2 ** 100), ("20.5", 20.5), ('"20"', "20"), ('"온도"', "온도"),
    ("True", True), ("None", None),
)


def format_sizes() -> str:
    lines = [f"{'값':<12}{'자료형':<10}{'sys.getsizeof (바이트)':>24}"]
    for source, value in SIZE_EXAMPLES:
        lines.append(f"{source:<12}{type(value).__name__:<10}{sys.getsizeof(value):>24}")
    lines.append("값 하나도 자료형 정보와 참조 개수 등을 함께 저장한다. 크기는 Python 버전과 CPU(32/64비트)에 따라 다르다.")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="자료형, 형 변환, 연산자")
    commands = parser.add_subparsers(dest="command_name", required=True)
    for name in ("predict", "reveal"):
        commands.add_parser(name).add_argument("--section", type=int)
    commands.add_parser("convert").add_argument("text")
    commands.add_parser("sizes")
    options = parser.parse_args(arguments)

    try:
        if options.command_name == "predict":
            print(format_predict(options.section))
        elif options.command_name == "reveal":
            print(format_reveal(options.section))
        elif options.command_name == "convert":
            print(format_conversions(options.text, convert_text(options.text)))
        else:
            print(format_sizes())
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
