"""C 코드 조각의 출력을 예측하고 확인하는 도구 (모듈 3 · 8차시 Lab 1·2·4 공용).

조각 하나는 main 함수 안의 문장들(body)과, 필요하면 main 앞에 둘 선언(declarations)이다.
`reveal`은 조각마다 C 파일을 만들어 실제로 컴파일하고 실행한다. 그래서 컴파일러의 경고와
컴파일 오류도 결과의 일부로 보여 준다. 정의되지 않은 동작을 담은 조각은 컴파일만 하고 실행하지 않는다.
"""
from __future__ import annotations

import argparse
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import c_build

HEADER = ("#include <stddef.h>\n#include <stdint.h>\n#include <stdio.h>\n"
          "#include <stdlib.h>\n#include <string.h>\n")
SOURCE_NAME = "snippet.c"
DIAGNOSTIC_PATTERN = re.compile(r"snippet\.c:\d+:\d+: (warning|error|fatal error): (.*)$", re.MULTILINE)
DIAGNOSTIC_LABELS = {"warning": "경고", "error": "오류", "fatal error": "오류"}
INDENT = "    "


@dataclass(frozen=True)
class Snippet:
    title: str
    body: str                    # main 안에 들어갈 문장들
    declarations: str = ""       # main 앞에 둘 함수·타입 선언
    runs: bool = True            # False: 정의되지 않은 동작이라 컴파일만 한다


@dataclass(frozen=True)
class SnippetOutcome:
    compiled: bool
    diagnostics: tuple[str, ...]     # "경고: ..." / "오류: ..." 로 줄인 컴파일러 메시지
    output: str | None               # 실행했을 때의 표준 출력, 실행하지 않았으면 None
    exit_code: int | None


def source_text(snippet: Snippet, prelude: str = "") -> str:
    parts = [HEADER, prelude, snippet.declarations,
             "int main(void)\n{\n" + _indented(snippet.body) + "\n    return 0;\n}\n"]
    return "\n".join(part for part in parts if part)


def simplify_diagnostics(compiler_text: str) -> tuple[str, ...]:
    """컴파일러 원문에서 경고·오류의 종류와 내용만 남긴다 (경로와 줄 번호는 생성한 파일의 것이라 뺀다)."""
    return tuple(f"{DIAGNOSTIC_LABELS[kind]}: {message.strip()}"
                 for kind, message in DIAGNOSTIC_PATTERN.findall(compiler_text))


def run_snippet(snippet: Snippet, compiler: str, prelude: str = "") -> SnippetOutcome:
    with tempfile.TemporaryDirectory() as folder_text:
        folder = Path(folder_text)
        source = folder / SOURCE_NAME
        source.write_text(source_text(snippet, prelude), encoding="utf-8")
        executable = c_build.executable_path(folder, "snippet")
        build = c_build.build_program(compiler, [source], executable, ("-O0",))
        diagnostics = simplify_diagnostics(build.diagnostics)
        if not build.succeeded or not snippet.runs:
            return SnippetOutcome(build.succeeded, diagnostics, None, None)
        completed = c_build.run_program(executable)
        return SnippetOutcome(True, diagnostics, completed.stdout, completed.returncode)


def format_predict(sections: Sequence[tuple[str, Sequence[Snippet]]], section_number: int,
                   prelude: str = "") -> str:
    title, snippets = sections[section_number - 1]
    lines = [f"== {section_number}. {title} ==", "출력을 예측해 worksheet에 적는다. 컴파일 경고·오류가 날 것 같으면 그것도 적는다."]
    if prelude:
        lines += ["", "(모든 조각 앞에 붙는 선언)", _indented(prelude.strip())]
    for number, snippet in enumerate(snippets, start=1):
        lines += ["", f"[{section_number}-{number}] {snippet.title}"]
        if snippet.declarations:
            lines.append(_indented(snippet.declarations.strip()))
            lines.append(INDENT + "/* main 안에서 */")
        lines.append(_indented(snippet.body))
        lines.append("  출력은?" if snippet.runs else "  컴파일 결과는? (실행하지 않는 조각)")
    return "\n".join(lines)


def format_outcome(outcome: SnippetOutcome) -> list[str]:
    lines = [f"  컴파일 {diagnostic}" for diagnostic in outcome.diagnostics]
    if not outcome.compiled:
        lines.append("  → 컴파일 실패 (실행 파일이 만들어지지 않았다)")
    elif outcome.output is None:
        lines.append("  → 컴파일 성공. 정의되지 않은 동작이라 실행하지 않는다")
    else:
        lines += [f"  → {line}" for line in outcome.output.rstrip("\n").split("\n")]
        if outcome.exit_code:
            lines.append(f"  → 종료 상태 {outcome.exit_code}")
    return lines


def format_reveal(sections: Sequence[tuple[str, Sequence[Snippet]]], section_number: int,
                  compiler: str, prelude: str = "") -> str:
    title, snippets = sections[section_number - 1]
    lines = [f"== {section_number}. {title} ==  (컴파일러: {Path(compiler).stem}, -O0)"]
    for number, snippet in enumerate(snippets, start=1):
        lines += ["", f"[{section_number}-{number}] {snippet.title}"]
        lines += format_outcome(run_snippet(snippet, compiler, prelude))
    return "\n".join(lines)


def main(arguments: Sequence[str] | None, sections: Sequence[tuple[str, Sequence[Snippet]]],
         description: str, prelude: str = "") -> int:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("command", choices=("predict", "reveal"))
    parser.add_argument("section", type=int, help=f"구역 번호 1~{len(sections)}")
    parser.add_argument("--compiler", help="사용할 C 컴파일러 (기본: CC 환경 변수, gcc, clang, cc 순)")
    options = parser.parse_args(arguments)
    if not 1 <= options.section <= len(sections):
        print(f"구역 번호는 1~{len(sections)}이다: {options.section}")
        return 2
    if options.command == "predict":
        print(format_predict(sections, options.section, prelude))
        return 0
    compiler = c_build.find_compiler(options.compiler)
    if compiler is None:
        print("C 컴파일러를 찾지 못했다. `gcc --version`을 확인하고, 없으면 강사에게 알린다.")
        return 2
    print(format_reveal(sections, options.section, compiler, prelude))
    return 0


def _indented(text: str) -> str:
    return "\n".join(INDENT + line if line else line for line in text.strip("\n").split("\n"))
