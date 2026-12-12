"""Lab 2: 예외가 생기면 어느 줄이 실행되고, 어디서 멈추는가 — try, except, else, finally, raise, with (본문 08~14절).

명령:
  predict [--section N]   : 짧은 코드만 보여 준다. events에 무엇이 어떤 순서로 쌓이는지, 밖으로 나가는 예외가 있는지 적는다
  reveal [--section N]    : 실제로 쌓인 events와, 코드 밖으로 나간 예외를 보여 준다

코드는 이 파일의 함수에 미리 적어 둔 것만 실행한다. 화면에 보이는 코드는 그 함수의 본문을 그대로 읽은 것이다.
`events.append(...)`는 "이 줄까지 실행됐다"는 표시다.
"""

from __future__ import annotations

import argparse
import inspect
import io
import sys
import textwrap
from dataclasses import dataclass
from typing import Callable, Sequence


# --- 1. 예외가 나면 다음 줄은 실행되지 않는다 (본문 09, 10절) ---
def stops_at_error(events):
    events.append("시작")
    value = int("abc")
    events.append("완료")


def except_handles_and_continues(events):
    raw = "오류"
    try:
        temperature = float(raw)
        events.append(f"온도 {temperature}")
    except ValueError:
        events.append("숫자로 변환할 수 없음")
    events.append("다음 데이터 처리")


def success_skips_except(events):
    raw = "53.2"
    try:
        temperature = float(raw)
        events.append(f"온도 {temperature}")
    except ValueError:
        events.append("숫자로 변환할 수 없음")
    events.append("다음 데이터 처리")


# --- 2. 어떤 except가 잡는가 (본문 11절) ---
def other_error_is_not_caught(events):
    sensor = {"name": "temperature"}
    try:
        events.append(sensor["value"])
    except ValueError:
        events.append("ValueError 처리")
    events.append("다음 줄")


def tuple_catches_either(events):
    for raw in ["52", None, "오류"]:
        try:
            events.append(float(raw))
        except (TypeError, ValueError) as error:
            events.append(type(error).__name__)


def first_matching_except_wins(events):
    try:
        events.append(10 / 0)
    except ZeroDivisionError:
        events.append("0으로 나눔")
    except Exception:
        events.append("그 밖의 예외")


# --- 3. else와 finally (본문 13절) ---
def else_and_finally_on_success(events):
    raw = "42"
    try:
        value = int(raw)
    except ValueError:
        events.append("변환 실패")
    else:
        events.append(f"변환 성공 {value}")
    finally:
        events.append("변환 시도 종료")


def else_and_finally_on_failure(events):
    raw = "4.2"
    try:
        value = int(raw)
    except ValueError:
        events.append("변환 실패")
    else:
        events.append(f"변환 성공 {value}")
    finally:
        events.append("변환 시도 종료")


def finally_runs_even_when_not_caught(events):
    try:
        events.append("파일 처리 중")
        raise KeyError("unit")
    finally:
        events.append("정리")
    events.append("다음 줄")


# --- 4. 함수 사이에서 예외가 이동한다 (본문 09, 12절) ---
def caller_catches_inner_raise(events):
    def check_temperature(value):
        if value < -40 or value > 150:
            raise ValueError("허용 범위 밖")
        return value

    for value in [25, 155, 30]:
        try:
            events.append(check_temperature(value))
        except ValueError as error:
            events.append(f"거절: {error}")


def raise_from_keeps_cause(events):
    try:
        try:
            float("오류")
        except ValueError as original:
            raise ValueError("온도 값은 숫자여야 합니다.") from original
    except ValueError as error:
        events.append(str(error))
        events.append(type(error.__cause__).__name__)


def uncaught_in_function_reaches_caller(events):
    def parse(raw):
        events.append("parse 시작")
        return float(raw)

    events.append(parse("52"))
    events.append(parse("오류"))
    events.append("끝")


# --- 5. 자원은 예외가 나도 정리되는가 (본문 14절) ---
def close_without_with(events):
    stream = io.StringIO("23.5")
    try:
        events.append(stream.read())
        raise ValueError("중간 실패")
        stream.close()
    except ValueError:
        events.append(stream.closed)


def close_with_with(events):
    stream = io.StringIO("23.5")
    try:
        with stream:
            events.append(stream.read())
            raise ValueError("중간 실패")
    except ValueError:
        events.append(stream.closed)


# --- 6. 오류를 숨기면 (본문 11, 24, 25절) ---
def silent_except_hides_typo(events):
    total = 0
    try:
        total = totl + 1
    except Exception:
        pass
    events.append(total)


def zero_instead_of_error(events):
    readings = ["52", "오류", "70"]
    for raw in readings:
        try:
            value = float(raw)
        except ValueError:
            value = 0.0
        events.append(value)


@dataclass(frozen=True)
class Snippet:
    run: Callable[[list], None]

    @property
    def body_lines(self) -> list[str]:
        """함수의 본문을 그대로 읽어 보여 준다."""
        source_lines = inspect.getsource(self.run).splitlines()
        return textwrap.dedent("\n".join(source_lines[1:])).splitlines()


SECTIONS: dict[int, tuple[str, tuple[Snippet, ...]]] = {
    1: ("예외가 나면 다음 줄은 실행되지 않는다 (본문 09, 10절)", tuple(map(Snippet, (
        stops_at_error, except_handles_and_continues, success_skips_except)))),
    2: ("어떤 except가 잡는가 (본문 11절)", tuple(map(Snippet, (
        other_error_is_not_caught, tuple_catches_either, first_matching_except_wins)))),
    3: ("else와 finally (본문 13절)", tuple(map(Snippet, (
        else_and_finally_on_success, else_and_finally_on_failure, finally_runs_even_when_not_caught)))),
    4: ("함수 사이에서 예외가 이동한다 (본문 09, 12절)", tuple(map(Snippet, (
        caller_catches_inner_raise, raise_from_keeps_cause, uncaught_in_function_reaches_caller)))),
    5: ("자원은 예외가 나도 정리되는가 (본문 14절)", tuple(map(Snippet, (close_without_with, close_with_with)))),
    6: ("오류를 숨기면 (본문 11, 24, 25절)", tuple(map(Snippet, (silent_except_hides_typo, zero_instead_of_error)))),
}


@dataclass(frozen=True)
class Outcome:
    events: tuple[object, ...]
    escaped_error: str   # 코드 밖으로 나간 예외 "이름: 메시지", 없으면 빈 문자열


def run_snippet(snippet: Snippet) -> Outcome:
    events: list[object] = []
    try:
        snippet.run(events)
    except Exception as error:  # 코드 밖으로 나간 예외를 보여 주는 것이 이 도구의 목적이다
        return Outcome(tuple(events), f"{type(error).__name__}: {error}")
    return Outcome(tuple(events), "")


def _selected(section: int | None) -> list[int]:
    if section is None:
        return sorted(SECTIONS)
    if section not in SECTIONS:
        raise ValueError(f"구역은 {min(SECTIONS)}~{max(SECTIONS)}만 있다")
    return [section]


def format_predict(section: int | None) -> str:
    lines = []
    for number in _selected(section):
        title, snippets = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, snippet in enumerate(snippets, 1):
            body = snippet.body_lines
            lines.append(f"  {number}-{index:<3} {body[0]}")
            lines += [f"        {line}" for line in body[1:]]
            lines.append("")
    lines.append("events에 쌓이는 값(순서대로)과, 밖으로 나가는 예외(있다면 이름)를 먼저 적은 뒤 reveal을 실행한다.")
    return "\n".join(lines)


def format_reveal(section: int | None) -> str:
    lines = []
    for number in _selected(section):
        title, snippets = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, snippet in enumerate(snippets, 1):
            outcome = run_snippet(snippet)
            escaped = f"   밖으로 나간 예외 → {outcome.escaped_error}" if outcome.escaped_error else "   예외 없이 끝남"
            lines.append(f"  {number}-{index:<3} events = {list(outcome.events)!r}")
            lines.append(f"        {escaped}")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="예외 흐름 예측과 확인")
    commands = parser.add_subparsers(dest="command_name", required=True)
    for name in ("predict", "reveal"):
        commands.add_parser(name).add_argument("--section", type=int)
    options = parser.parse_args(arguments)
    try:
        print(format_predict(options.section) if options.command_name == "predict" else format_reveal(options.section))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
