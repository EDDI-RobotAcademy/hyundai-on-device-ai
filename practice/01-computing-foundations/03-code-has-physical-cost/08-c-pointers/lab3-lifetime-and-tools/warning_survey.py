"""Lab 3 · 컴파일러 경고가 어떤 결함을 잡는지 표로 본다 (본문 17절).

    python3 warning_survey.py                      # gcc·clang 중 있는 것으로, -O0과 -O2
    python3 warning_survey.py --compilers gcc --levels O0 O1 O2

pointer_faults.c를 컴파일만 하고(실행하지 않는다) 경고가 난 줄을 "scenario:" 주석으로 시나리오에 연결한다.
결과는 컴파일러 종류와 버전, 최적화 수준에 따라 다르다. 경고가 없다는 것은 결함이 없다는 뜻이 아니다.
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lab1-pointer-basics"))

import c_build  # noqa: E402

DEFAULT_SOURCE = HERE / "pointer_faults.c"
DEFAULT_COMPILERS = ("gcc", "clang")
DEFAULT_LEVELS = ("O0", "O2")                      # 명령줄에서는 대시 없이 받는다 (-O0은 옵션 이름처럼 읽힌다)
ALLOWED_LEVELS = ("O0", "O1", "O2", "O3", "Os", "Og")
SCENARIO_MARKER = re.compile(r"/\*\s*scenario:\s*([\w-]+)\s*\*/")
WARNING_PATTERN = re.compile(r":(\d+):\d+: warning: (.*?)(?: \[(-W[^\]=]+)[^\]]*\])?$", re.MULTILINE)
OUTSIDE_SCENARIO = "(시나리오 밖)"


@dataclass(frozen=True)
class CompilerWarning:
    line: int
    flag: str           # 예: -Wreturn-local-addr. 플래그가 없는 경고는 "(기본 경고)"
    message: str


def scenario_ranges(source_text: str) -> list[tuple[int, str]]:
    """(시작 줄 번호, 시나리오 이름) 목록. 줄 번호는 1부터, 시작 줄 순서대로."""
    return [(number, match.group(1))
            for number, line in enumerate(source_text.splitlines(), start=1)
            if (match := SCENARIO_MARKER.search(line))]


def scenario_of_line(ranges: Sequence[tuple[int, str]], line: int) -> str:
    """line이 속한 시나리오: 그 줄보다 앞에 있는 마지막 marker. 첫 marker보다 앞이면 시나리오 밖."""
    owner = OUTSIDE_SCENARIO
    for start, name in ranges:
        if start > line:
            break
        owner = name
    return owner


def parse_warnings(compiler_text: str, source_name: str) -> list[CompilerWarning]:
    """컴파일러 출력에서 source_name 파일의 경고만 꺼낸다."""
    warnings = []
    for text_line in compiler_text.splitlines():
        if source_name not in text_line:
            continue
        match = WARNING_PATTERN.search(text_line)
        if match:
            warnings.append(CompilerWarning(int(match.group(1)), match.group(3) or "(기본 경고)",
                                            match.group(2).strip()))
    return warnings


def compile_warnings(compiler: str, source: Path, level: str) -> list[CompilerWarning]:
    """source를 오브젝트 파일로만 컴파일해 경고를 모은다. 컴파일 자체가 실패하면 RuntimeError."""
    with tempfile.TemporaryDirectory() as folder:
        build = c_build.build_program(compiler, [source], Path(folder) / "survey.o", ("-c", level))
    if not build.succeeded:
        raise RuntimeError(f"{Path(compiler).stem} {level} 컴파일 실패:\n{build.diagnostics}")
    return parse_warnings(build.diagnostics, source.name)


def survey_table(source: Path, columns: Sequence[tuple[str, str, str]]) -> tuple[list[str], dict[str, dict[str, set[str]]], dict[str, str]]:
    """columns: (열 이름, 컴파일러 경로, 최적화 수준). 돌려주는 값: 시나리오 목록, 시나리오→열→플래그 집합, 플래그→예시 메시지."""
    ranges = scenario_ranges(source.read_text(encoding="utf-8"))
    scenarios = [name for _, name in ranges]
    table: dict[str, dict[str, set[str]]] = {name: {column: set() for column, _, _ in columns}
                                             for name in [*scenarios, OUTSIDE_SCENARIO]}
    examples: dict[str, str] = {}
    for column, compiler, level in columns:
        for warning in compile_warnings(compiler, source, level):
            table[scenario_of_line(ranges, warning.line)][column].add(warning.flag)
            examples.setdefault(warning.flag, warning.message)
    if not any(table[OUTSIDE_SCENARIO].values()):
        del table[OUTSIDE_SCENARIO]
    else:
        scenarios.append(OUTSIDE_SCENARIO)
    return scenarios, table, examples


def format_survey(source: Path, compiler_names: Sequence[str], levels: Sequence[str]) -> str:
    columns = []
    missing = []
    for name in compiler_names:
        compiler = c_build.find_compiler(name)
        if compiler is None:
            missing.append(name)
            continue
        columns += [(f"{name} -{level}", compiler, f"-{level}") for level in levels]
    if not columns:
        raise RuntimeError("사용할 수 있는 컴파일러가 없다: " + ", ".join(compiler_names))
    scenarios, table, examples = survey_table(source, columns)
    headers = [column for column, _, _ in columns]
    lines = [f"{source.name}의 경고 (-std=c11 -Wall -Wextra -Wpedantic, 컴파일만 하고 실행하지 않는다)", "",
             "| 시나리오 | " + " | ".join(headers) + " |",
             "| --- |" + " --- |" * len(headers)]
    for scenario in scenarios:
        cells = [", ".join(sorted(table[scenario][column])) or "-" for column in headers]
        lines.append(f"| {scenario} | " + " | ".join(cells) + " |")
    if examples:
        lines += ["", "경고 플래그의 뜻 (첫 메시지):"]
        lines += [f"  {flag}: {message}" for flag, message in sorted(examples.items())]
    if missing:
        lines += ["", "찾지 못한 컴파일러: " + ", ".join(missing)]
    lines += ["", "\"-\"는 경고가 없었다는 뜻이다. 결함이 없다는 뜻이 아니다 (correct만 결함이 없다)."]
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="컴파일러 경고가 어떤 결함을 잡는지 표로 본다")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--compilers", nargs="+", default=list(DEFAULT_COMPILERS))
    parser.add_argument("--levels", nargs="+", default=list(DEFAULT_LEVELS), choices=ALLOWED_LEVELS)
    options = parser.parse_args(arguments)
    if not options.source.is_file():
        print(f"소스 파일이 없다: {options.source}")
        return 2
    try:
        print(format_survey(options.source, options.compilers, options.levels))
    except RuntimeError as error:
        print(error)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
