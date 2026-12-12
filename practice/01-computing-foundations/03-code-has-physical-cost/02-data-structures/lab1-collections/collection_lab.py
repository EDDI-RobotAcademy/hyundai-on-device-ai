"""Lab 1: 네 가지 컬렉션을 예측하고 확인한다 — list, tuple, dict, set, 그리고 이름과 객체 (본문 02~12절).

명령:
  predict [--section N]   : 짧은 코드만 보여 준다. 마지막 줄(?)의 값이나 오류 이름을 worksheet에 먼저 적는다
  reveal [--section N]    : 같은 코드의 실제 값, 자료형, 오류를 보여 준다
  sizes                   : 같은 값 네 개를 list, tuple, dict, set으로 담으면 메모리 크기가 어떻게 다른가 (심화)

코드는 이 파일의 함수에 미리 적어 둔 것만 실행한다. 화면에 보이는 코드는 그 함수의 본문을 그대로 읽은 것이다.
"""

from __future__ import annotations

import argparse
import inspect
import sys
import textwrap
from dataclasses import dataclass
from typing import Callable, Sequence

EXPECTED_ERRORS = (IndexError, KeyError, TypeError, ValueError)


# --- 1. list: 인덱스와 슬라이싱 (본문 03, 04절) ---
def list_first():
    items = ["car", "person", "bike", "car"]
    return items[0]


def list_last():
    items = ["car", "person", "bike", "car"]
    return items[-1]


def list_slice():
    items = ["car", "person", "bike", "car"]
    return items[1:3]


def list_length():
    items = ["car", "person", "bike", "car"]
    return len(items)


def list_out_of_range():
    items = ["car", "person", "bike", "car"]
    return items[4]


def list_mixed_types():
    record = ["sensor-A", 27.5, True]
    return record[1]


# --- 2. list: 내용이 바뀐다 (본문 05, 06절) ---
def list_append():
    numbers = [10, 20]
    numbers.append(30)
    return numbers


def list_pop():
    numbers = [10, 20, 30]
    removed = numbers.pop()
    return removed, numbers


def list_remove_first_match():
    numbers = [2, 2, 3]
    numbers.remove(2)
    return numbers


def list_remove_missing():
    numbers = [2, 2, 3]
    numbers.remove(5)
    return numbers


def list_append_list():
    numbers = [1, 2]
    numbers.append([3, 4])
    return numbers


def list_extend_list():
    numbers = [1, 2]
    numbers.extend([3, 4])
    return numbers


def list_enumerate():
    labels = ["car", "person"]
    return list(enumerate(labels))


# --- 3. tuple: 바뀌지 않는 묶음 (본문 07절) ---
def tuple_index():
    resolution = (1920, 1080)
    return resolution[1]


def tuple_assign_item():
    resolution = (1920, 1080)
    resolution[0] = 1280
    return resolution


def tuple_rebind_name():
    resolution = (1920, 1080)
    resolution = (1280, 720)
    return resolution


def tuple_single_without_comma():
    size = (5)
    return size


def tuple_single_with_comma():
    size = (5,)
    return size


def tuple_holding_list():
    pair = ("front", [1, 2])
    pair[1].append(3)
    return pair


# --- 4. dict: 키로 찾는다 (본문 08, 09절) ---
def dict_lookup():
    detection = {"label": "car", "confidence": 0.91}
    return detection["label"]


def dict_missing_key():
    sensor = {"name": "temperature", "value": 27}
    return sensor["unit"]


def dict_get_default():
    sensor = {"name": "temperature", "value": 27}
    return sensor.get("unit", "단위 미설정")


def dict_get_without_default():
    sensor = {"name": "temperature", "value": 27}
    return sensor.get("unit")


def dict_update_and_add():
    detection = {"label": "car", "confidence": 0.91}
    detection["confidence"] = 0.95
    detection["camera"] = "front"
    return detection


def dict_in_checks_keys():
    detection = {"label": "car", "confidence": 0.91}
    return "car" in detection


def dict_by_position():
    detection = {"label": "car", "confidence": 0.91}
    return detection[0]


# --- 5. set: 중복 없는 원소 (본문 10절) ---
def set_sorted_unique():
    labels = ["car", "person", "car", "bike"]
    return sorted(set(labels))


def set_length():
    labels = ["car", "person", "car", "bike"]
    return len(set(labels))


def set_membership():
    classes = {"car", "person"}
    return "bicycle" in classes


def set_empty_braces():
    empty = {}
    return type(empty).__name__


def set_list_element():
    classes = {"car", ["person"]}
    return classes


# --- 6. 이름과 객체 (본문 12절) ---
def alias_append():
    a = [1, 2]
    b = a
    b.append(3)
    return a


def copy_append():
    a = [1, 2]
    b = a.copy()
    b.append(3)
    return a


def copy_equal_but_not_same():
    a = [1, 2]
    b = a.copy()
    return a == b, a is b


def shallow_copy_inner_list():
    a = [[1, 2], [3]]
    b = a.copy()
    b[0].append(9)
    return a


def rebind_does_not_change():
    a = [1, 2]
    b = a
    b = [9]
    return a


@dataclass(frozen=True)
class Snippet:
    run: Callable[[], object]

    @property
    def body_lines(self) -> list[str]:
        """함수의 본문을 그대로 읽어 보여 준다. 마지막 `return X`는 `? X`로 바꿔 '이 값은?'이라는 뜻으로 쓴다."""
        source_lines = inspect.getsource(self.run).splitlines()
        body = textwrap.dedent("\n".join(source_lines[1:])).splitlines()
        last = body[-1]
        body[-1] = "? " + last.removeprefix("return ")
        return body


SECTIONS: dict[int, tuple[str, tuple[Snippet, ...]]] = {
    1: ("list: 인덱스와 슬라이싱 (본문 03, 04절)", tuple(map(Snippet, (
        list_first, list_last, list_slice, list_length, list_out_of_range, list_mixed_types)))),
    2: ("list: 내용이 바뀐다 (본문 05, 06절)", tuple(map(Snippet, (
        list_append, list_pop, list_remove_first_match, list_remove_missing, list_append_list,
        list_extend_list, list_enumerate)))),
    3: ("tuple: 바뀌지 않는 묶음 (본문 07절)", tuple(map(Snippet, (
        tuple_index, tuple_assign_item, tuple_rebind_name, tuple_single_without_comma,
        tuple_single_with_comma, tuple_holding_list)))),
    4: ("dict: 키로 찾는다 (본문 08, 09절)", tuple(map(Snippet, (
        dict_lookup, dict_missing_key, dict_get_default, dict_get_without_default, dict_update_and_add,
        dict_in_checks_keys, dict_by_position)))),
    5: ("set: 중복 없는 원소 (본문 10절)", tuple(map(Snippet, (
        set_sorted_unique, set_length, set_membership, set_empty_braces, set_list_element)))),
    6: ("이름과 객체 (본문 12절)", tuple(map(Snippet, (
        alias_append, copy_append, copy_equal_but_not_same, shallow_copy_inner_list, rebind_does_not_change)))),
}


@dataclass(frozen=True)
class Outcome:
    value_text: str      # 결과의 repr, 오류면 빈 문자열
    type_name: str       # 결과의 자료형 이름, 오류면 오류 이름
    error_message: str   # 오류가 없으면 빈 문자열

    @property
    def is_error(self) -> bool:
        return bool(self.error_message)


def run_snippet(snippet: Snippet) -> Outcome:
    try:
        value = snippet.run()
    except EXPECTED_ERRORS as error:
        message = str(error) or type(error).__name__
        return Outcome("", type(error).__name__, message)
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
        title, snippets = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, snippet in enumerate(snippets, 1):
            body = snippet.body_lines
            lines.append(f"  {number}-{index:<3} {body[0]}")
            lines += [f"        {line}" for line in body[1:]]
    lines.append("\n? 줄의 값(또는 오류 이름)을 먼저 적은 뒤 reveal을 실행한다.")
    return "\n".join(lines)


def format_reveal(section: int | None) -> str:
    lines = []
    for number in _selected(section):
        title, snippets = SECTIONS[number]
        lines.append(f"[{number}] {title}")
        for index, snippet in enumerate(snippets, 1):
            outcome = run_snippet(snippet)
            asked = snippet.body_lines[-1]
            result = (f"오류 {outcome.type_name}: {outcome.error_message}" if outcome.is_error
                      else f"{outcome.value_text}  ({outcome.type_name})")
            lines.append(f"  {number}-{index:<3} {asked:<26} → {result}")
    return "\n".join(lines)


# --- sizes ---
SIZE_EXAMPLES: tuple[tuple[str, object], ...] = (
    ("list", [24, 27, 29, 31]),
    ("tuple", (24, 27, 29, 31)),
    ("set", {24, 27, 29, 31}),
    ("dict", {"t0": 24, "t1": 27, "t2": 29, "t3": 31}),
)


def format_sizes() -> str:
    lines = [f"{'담는 방법':<8}{'코드':<44}{'컬렉션 자체 (바이트)':>20}"]
    for kind, collection in SIZE_EXAMPLES:
        lines.append(f"{kind:<8}{repr(collection):<44}{sys.getsizeof(collection):>20}")
    growing_list: list[int] = []
    growth = []
    previous_size = sys.getsizeof(growing_list)
    for count in range(1, 17):
        growing_list.append(count)
        size = sys.getsizeof(growing_list)
        if size != previous_size:
            growth.append(f"{count}개째 {size}")
            previous_size = size
    lines.append("\n빈 리스트에 append를 16번 할 때 크기가 커진 순간: " + ", ".join(growth))
    lines.append("리스트는 늘어날 것을 대비해 자리를 미리 잡는다. 크기는 담긴 값의 크기를 빼고 잰 것이며,"
                 " Python 버전과 CPU(32/64비트)에 따라 다르다.")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="list, tuple, dict, set 예측과 확인")
    commands = parser.add_subparsers(dest="command_name", required=True)
    for name in ("predict", "reveal"):
        commands.add_parser(name).add_argument("--section", type=int)
    commands.add_parser("sizes")
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "predict":
            print(format_predict(options.section))
        elif options.command_name == "reveal":
            print(format_reveal(options.section))
        else:
            print(format_sizes())
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
