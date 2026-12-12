"""Lab 2: stdout, stderr, >, >>, | — 그리고 실습 폴더 점검 (본문 08~10, 16, 17, 19절).

명령:
  emit [--lines 200] [--seed 1]  : 합성 카메라 로그를 **stdout**에, 요약 한 줄을 **stderr**에 쓴다
  count --level ERROR            : stdin으로 받은 로그에서 그 등급의 줄 수를 센다 (파이프 뒤에 붙인다)
  check [--directory DIR]        : ~/linux-foundations-demo 실습 결과를 읽기만 해서 점검한다

로그는 시드로 만든 가짜 데이터다. 실제 장비·사용자 정보는 들어 있지 않다.
"""

from __future__ import annotations

import argparse
import os
import random
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Iterable, Sequence, TextIO

LEVELS = ("INFO", "WARN", "ERROR")
LEVEL_WEIGHTS = (80, 15, 5)
COMPONENTS = ("camera", "preprocess", "inference", "network")
MESSAGES = {
    "INFO": ("frame captured", "frame resized", "inference done", "result sent"),
    "WARN": ("frame dropped", "queue length high", "retrying send"),
    "ERROR": ("camera timeout", "model load failed", "send failed"),
}
MAX_LINES = 100_000
MAX_LINE_BYTES = 4096
MAX_CHECK_FILE_BYTES = 1024 * 1024
DEFAULT_DEMO_DIRECTORY = Path("~/linux-foundations-demo")
NOTES_CONTENT = "Linux is running!\n"
RESULT_CONTENT = "first line\nsecond line\n"


def generate_log_lines(line_count: int, seed: int) -> list[str]:
    if not 1 <= line_count <= MAX_LINES:
        raise ValueError(f"줄 수는 1~{MAX_LINES}")
    generator = random.Random(seed)
    elapsed_ms = 0
    lines = []
    for _ in range(line_count):
        elapsed_ms += generator.randint(10, 60)
        level = generator.choices(LEVELS, LEVEL_WEIGHTS)[0]
        component = generator.choice(COMPONENTS)
        lines.append(f"t={elapsed_ms / 1000:08.3f}s {level:<5} {component:<10} {generator.choice(MESSAGES[level])}")
    return lines


def line_level(line: str) -> str | None:
    fields = line.split()
    return fields[1] if len(fields) >= 2 and fields[1] in LEVELS else None


def count_level(lines: Iterable[str], level: str) -> int:
    count = 0
    for line in lines:
        if len(line) > MAX_LINE_BYTES:
            raise ValueError("줄이 너무 길다")
        if line_level(line) == level:
            count += 1
    return count


# --- check ---
class CheckState(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_YET = "아직"


@dataclass(frozen=True)
class CheckItem:
    name: str
    state: CheckState
    detail: str


def _read_small_text(path: Path) -> str | None:
    """일반 파일만, 1 MiB까지 읽는다. 없거나 일반 파일이 아니면 None."""
    if not path.is_file():
        return None
    with path.open("rb") as text_file:
        content = text_file.read(MAX_CHECK_FILE_BYTES + 1)
    if len(content) > MAX_CHECK_FILE_BYTES:
        raise ValueError(f"{path.name}가 1 MiB보다 크다")
    return content.decode("utf-8", errors="replace")


def _expect_content(directory: Path, name: str, expected: str, hint: str) -> CheckItem:
    content = _read_small_text(directory / name)
    if content is None:
        return CheckItem(name, CheckState.NOT_YET, hint)
    if content == expected:
        return CheckItem(name, CheckState.PASS, f"내용 {len(expected)}바이트 일치")
    return CheckItem(name, CheckState.FAIL, f"내용이 다르다: {content[:40]!r}")


def check_demo_directory(directory: Path) -> list[CheckItem]:
    items = [_expect_content(directory, "notes.txt", NOTES_CONTENT, "printf 'Linux is running!\\n' > notes.txt"),
             _expect_content(directory, "backup.txt", NOTES_CONTENT, "cp notes.txt notes_copy.txt; mv notes_copy.txt backup.txt")]
    leftover = directory / "notes_copy.txt"
    items.append(CheckItem("notes_copy.txt 없음", CheckState.FAIL if leftover.exists() else CheckState.PASS,
                           "mv는 이름을 바꾸므로 원래 이름은 남지 않아야 한다" if leftover.exists() else "mv로 이름이 바뀌었다"))
    items.append(_expect_content(directory, "result.txt", RESULT_CONTENT, "printf 'first line\\n' > result.txt; "
                                                                           "printf 'second line\\n' >> result.txt"))

    log_text = _read_small_text(directory / "app.log")
    errors_text = _read_small_text(directory / "errors.txt")
    if log_text is None:
        items.append(CheckItem("app.log", CheckState.NOT_YET, "python3 camera_log.py emit > ~/linux-foundations-demo/app.log"))
    elif any(line_level(line) is None for line in log_text.splitlines()):
        items.append(CheckItem("app.log", CheckState.FAIL, "로그 형식이 아닌 줄이 있다 (stderr까지 저장했는가?)"))
    else:
        items.append(CheckItem("app.log", CheckState.PASS, f"{len(log_text.splitlines())}줄, 요약 줄(stderr)은 섞이지 않았다"))
    if errors_text is None:
        items.append(CheckItem("errors.txt", CheckState.NOT_YET, "grep ERROR app.log > errors.txt"))
    elif log_text is not None:
        error_lines = errors_text.splitlines()
        expected = count_level(log_text.splitlines(), "ERROR")
        is_correct = len(error_lines) == expected and all(line_level(line) == "ERROR" for line in error_lines)
        items.append(CheckItem("errors.txt", CheckState.PASS if is_correct else CheckState.FAIL,
                               f"ERROR 줄 {len(error_lines)}개 / app.log의 ERROR {expected}개"))
    summary_text = _read_small_text(directory / "emit-summary.txt")
    if summary_text is None:
        items.append(CheckItem("emit-summary.txt", CheckState.NOT_YET, "... emit > app.log 2> emit-summary.txt"))
    else:
        has_summary = summary_text.startswith("emitted")
        items.append(CheckItem("emit-summary.txt", CheckState.PASS if has_summary else CheckState.FAIL,
                               "stderr만 따로 저장되었다" if has_summary else "요약 줄이 아니다"))

    shortcut = directory / "shortcut.txt"
    if not shortcut.is_symlink():
        state = CheckState.FAIL if shortcut.exists() else CheckState.NOT_YET
        items.append(CheckItem("shortcut.txt", state, "심볼릭 링크가 아니다 (복사본?)" if shortcut.exists()
                               else "ln -s notes.txt shortcut.txt"))
    else:
        target = os.readlink(shortcut)
        items.append(CheckItem("shortcut.txt", CheckState.PASS if target == "notes.txt" else CheckState.FAIL,
                               f"-> {target}"))
    return items


def format_check(directory: Path, items: Sequence[CheckItem]) -> str:
    lines = [f"점검 폴더: {directory}"]
    lines += [f"  {item.state.value:<5} {item.name:<20} {item.detail}" for item in items]
    passed = sum(item.state is CheckState.PASS for item in items)
    lines.append(f"{passed}/{len(items)} 통과")
    return "\n".join(lines)


def bounded_integer(minimum: int, maximum: int):
    def parse(text: str) -> int:
        try:
            parsed = int(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(f"정수가 아니다: {text}") from error
        if not minimum <= parsed <= maximum:
            raise argparse.ArgumentTypeError(f"{minimum}~{maximum}: {text}")
        return parsed
    return parse


def main(arguments: Sequence[str] | None = None, stdin: TextIO | None = None) -> int:
    parser = argparse.ArgumentParser(description="표준 스트림과 실습 폴더 점검")
    commands = parser.add_subparsers(dest="command_name", required=True)
    emit_parser = commands.add_parser("emit")
    emit_parser.add_argument("--lines", type=bounded_integer(1, MAX_LINES), default=200)
    emit_parser.add_argument("--seed", type=int, default=1)
    count_parser = commands.add_parser("count")
    count_parser.add_argument("--level", choices=LEVELS, default="ERROR")
    check_parser = commands.add_parser("check")
    check_parser.add_argument("--directory", type=Path, default=DEFAULT_DEMO_DIRECTORY)
    options = parser.parse_args(arguments)

    try:
        if options.command_name == "emit":
            lines = generate_log_lines(options.lines, options.seed)
            for line in lines:
                print(line)
            print(f"emitted {len(lines)} lines, ERROR {count_level(lines, 'ERROR')}", file=sys.stderr)
        elif options.command_name == "count":
            source = stdin if stdin is not None else sys.stdin
            print(count_level((line.rstrip("\n") for line in source), options.level))
        else:
            directory = options.directory.expanduser()
            if not directory.is_dir():
                print(f"폴더가 없다: {directory}. Lab 2 README 1단계부터 진행한다", file=sys.stderr)
                return 1
            items = check_demo_directory(directory)
            print(format_check(directory, items))
            return 0 if all(item.state is CheckState.PASS for item in items) else 2
    except (ValueError, OSError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
