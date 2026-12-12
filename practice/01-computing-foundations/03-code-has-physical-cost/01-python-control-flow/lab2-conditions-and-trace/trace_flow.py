"""코드를 한 줄씩 따라가며 보여 준다: 어느 줄이 실행됐고, 어떤 이름이 무엇으로 바뀌었고, 무엇이 출력됐는가.

사용:
  python3 trace_flow.py examples/02_temperature_alert.py
  python3 trace_flow.py examples/07_input_age.py --input 20      # input()에 줄 값 (여러 번 줄 수 있다)
  python3 trace_flow.py ../lab3-loops/examples/04_infinite_while.txt --max-steps 30
  python3 trace_flow.py 예제.py --objects    # 리스트·딕셔너리·집합에 #번호: 같은 번호 = 같은 객체 (모듈 3 · 2차시)

- 이 프로그램은 지정한 파일을 **실제로 실행한다**. 내가 쓴 실습 파일이나 이 과정의 예제만 넣는다.
- --max-steps(기본 200, 최대 5000)를 넘으면 멈춘다. 종료 조건이 바뀌지 않는 while도 여기서 멈춘다.
  단, 실행하는 코드가 모든 예외를 잡는 `except:`를 쓰면 멈추지 못할 수 있다.
- 문법 오류(SyntaxError, IndentationError)는 실행 전에, 실행 중 오류(TypeError 등)는 그 줄에서 보여 준다.
"""

from __future__ import annotations

import argparse
import builtins
import contextlib
import io
import sys
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

DEFAULT_MAX_STEPS = 200
MAX_STEPS_LIMIT = 5000
MAX_SOURCE_BYTES = 100_000
MAX_VALUE_TEXT = 40
CHANGE_COLUMN_MINIMUM = 28   # "바뀐 이름" 칸 너비: 내용에 맞추되 이 범위 안에서
CHANGE_COLUMN_MAXIMUM = 64
HIDDEN_KINDS = (types.ModuleType, types.FunctionType, types.BuiltinFunctionType, type)


class StepLimitReached(Exception):
    pass


@dataclass(frozen=True)
class TraceStep:
    step: int
    line_number: int
    source_line: str
    function_name: str        # "<module>"이면 파일의 맨 바깥
    changes: tuple[str, ...]  # "이름=값"
    output: str
    call_note: str = ""       # 함수를 부르는 줄: "→ 이름 호출"(매개변수가 받은 값) / 함수에서 "← 돌아옴"

    @property
    def is_call(self) -> bool:
        return self.call_note.startswith("→")


@dataclass(frozen=True)
class ProgramError:
    error_name: str
    message: str
    line_number: int | None
    source_line: str


@dataclass
class TraceResult:
    steps: list[TraceStep] = field(default_factory=list)
    compile_error: ProgramError | None = None
    runtime_error: ProgramError | None = None
    stopped_at_limit: bool = False
    code_lines: set[int] = field(default_factory=set)   # 실행될 수 있는 코드가 있는 줄

    @property
    def executed_lines(self) -> set[int]:
        return {step.line_number for step in self.steps}

    @property
    def line_counts(self) -> dict[int, int]:
        """줄마다 실행된 횟수. 함수를 부르는 줄은 '호출'과 '돌아옴' 두 단계로 보이지만 한 번으로 센다."""
        counts: dict[int, int] = {}
        for step in self.steps:
            if not step.is_call:
                counts[step.line_number] = counts.get(step.line_number, 0) + 1
        return counts


def describe_value(value: object) -> str:
    text = repr(value)
    return text if len(text) <= MAX_VALUE_TEXT else text[:MAX_VALUE_TEXT - 3] + "..."


class ObjectLabels:
    """변경 가능한 객체(list, dict, set, bytearray)에 처음 본 순서대로 #1, #2 ... 번호를 붙인다.
    번호를 붙인 객체는 따라가기가 끝날 때까지 참조를 쥐고 있어, 사라진 객체의 id가 재사용되어 번호가 섞이지 않는다."""

    MUTABLE_KINDS = (list, dict, set, bytearray)

    def __init__(self) -> None:
        self._numbers: dict[int, int] = {}
        self._kept_objects: list[object] = []

    def label(self, value: object) -> str:
        if not isinstance(value, self.MUTABLE_KINDS):
            return ""
        key = id(value)
        if key not in self._numbers:
            self._numbers[key] = len(self._numbers) + 1
            self._kept_objects.append(value)
        return f"#{self._numbers[key]} "


def visible_names(namespace: dict[str, object], object_labels: ObjectLabels | None = None) -> dict[str, str]:
    """번호는 값 앞에 붙인다: 긴 값이 표에서 잘려도 번호는 보인다."""
    return {name: (object_labels.label(value) if object_labels else "") + describe_value(value)
            for name, value in namespace.items()
            if not name.startswith("__") and name != "input" and not isinstance(value, HIDDEN_KINDS)}


def code_line_numbers(code: types.CodeType) -> set[int]:
    lines = {line for _, _, line in code.co_lines() if line is not None and line > 0}
    for constant in code.co_consts:
        if isinstance(constant, types.CodeType):
            lines |= code_line_numbers(constant)
    return lines


def _source_line(lines: Sequence[str], line_number: int | None) -> str:
    if line_number is None or not 1 <= line_number <= len(lines):
        return ""
    return lines[line_number - 1].rstrip()


def read_program(path: Path) -> str:
    data = path.read_bytes()
    if len(data) > MAX_SOURCE_BYTES:
        raise ValueError(f"{MAX_SOURCE_BYTES} 바이트보다 큰 파일은 따라가지 않는다")
    return data.decode("utf-8-sig")   # Windows 메모장이 붙이는 BOM이 있어도 읽는다


def trace_program(source: str, filename: str, inputs: Sequence[str] = (),
                  max_steps: int = DEFAULT_MAX_STEPS, show_objects: bool = False) -> TraceResult:
    if not 1 <= max_steps <= MAX_STEPS_LIMIT:
        raise ValueError(f"max_steps는 1~{MAX_STEPS_LIMIT}")
    lines = source.splitlines()
    result = TraceResult()
    object_labels = ObjectLabels() if show_objects else None
    try:
        code = compile(source, filename, "exec")
    except SyntaxError as error:   # IndentationError도 SyntaxError의 한 종류
        result.compile_error = ProgramError(type(error).__name__, error.msg, error.lineno,
                                            _source_line(lines, error.lineno))
        return result
    result.code_lines = code_line_numbers(code)

    captured = io.StringIO()
    remaining_inputs = list(inputs)
    output_position = 0
    pending: dict[int, tuple[int, dict[str, str], str]] = {}   # 프레임별 (아직 기록 안 한 줄, 그 전 이름들, 함수 이름)
    calling_frames: set[int] = set()   # 지금 줄에서 함수를 불러 아직 '돌아옴'을 기록하지 않은 프레임

    def fake_input(prompt: object = "") -> str:
        captured.write(str(prompt))
        if not remaining_inputs:
            raise EOFError("입력값이 부족하다: --input을 더 준다")
        value = remaining_inputs.pop(0)
        captured.write(value + "\n")
        return value

    def record(frame: types.FrameType) -> None:
        nonlocal output_position
        key = id(frame)
        if key not in pending:
            return
        if len(result.steps) >= max_steps:   # 함수가 끝날 때(return)의 기록도 한도를 넘지 않게
            raise StepLimitReached
        line_number, before, function_name = pending.pop(key)
        after = visible_names(frame.f_locals, object_labels)
        changes = tuple(f"{name}={value}" for name, value in after.items() if before.get(name) != value)
        output = captured.getvalue()[output_position:]
        output_position += len(output)
        call_note = "← 돌아옴" if key in calling_frames else ""
        calling_frames.discard(key)
        result.steps.append(TraceStep(len(result.steps) + 1, line_number, _source_line(lines, line_number),
                                      function_name, changes, output, call_note))

    def record_call(frame: types.FrameType) -> None:
        """함수 본문이 시작되기 전에, 부르는 줄을 '호출' 단계로 먼저 보여 준다 (매개변수가 받은 값과 함께).
        그 줄의 결과(대입 등)는 함수가 끝난 뒤 '돌아옴' 단계로 보인다."""
        nonlocal output_position
        caller = frame.f_back
        if caller is None or id(caller) not in pending or frame.f_code.co_name.startswith("<"):
            return   # <genexpr>, <lambda> 같은 이름 없는 함수는 따로 표시하지 않는다
        if len(result.steps) >= max_steps:
            raise StepLimitReached
        line_number, _, function_name = pending[id(caller)]
        parameters = tuple(f"{name}={value}" for name, value in visible_names(frame.f_locals, object_labels).items())
        output = captured.getvalue()[output_position:]
        output_position += len(output)
        calling_frames.add(id(caller))
        result.steps.append(TraceStep(len(result.steps) + 1, line_number, _source_line(lines, line_number),
                                      function_name, parameters, output, f"→ {frame.f_code.co_name} 호출"))

    def local_tracer(frame: types.FrameType, event: str, argument: object):
        if event == "line":
            record(frame)
            if len(result.steps) >= max_steps:
                raise StepLimitReached
            pending[id(frame)] = (frame.f_lineno, visible_names(frame.f_locals, object_labels), frame.f_code.co_name)
        elif event == "return":
            record(frame)
        return local_tracer

    def global_tracer(frame: types.FrameType, event: str, argument: object):
        if frame.f_code.co_filename != filename:
            return None
        if event == "call":
            record_call(frame)
        return local_tracer

    namespace: dict[str, object] = {"__name__": "__main__", "__builtins__": builtins, "input": fake_input}
    with contextlib.redirect_stdout(captured):
        sys.settrace(global_tracer)
        try:
            # 신뢰 경계: 학습자가 고른 자기 파일을 실행한다. `python3 파일.py`와 같은 권한·위험이며
            # 네트워크나 다른 사람이 보낸 글자를 실행하지 않는다 (SEC02 검토: 로컬 학습 도구)
            exec(code, namespace)
        except StepLimitReached:
            result.stopped_at_limit = True
        except Exception as error:  # 학습자 코드의 실행 오류를 보여 주는 것이 이 도구의 목적이다
            line_number = _error_line(error, filename)
            result.runtime_error = ProgramError(type(error).__name__, str(error), line_number,
                                                _source_line(lines, line_number))
        finally:
            sys.settrace(None)
    leftover = captured.getvalue()[output_position:]
    if leftover and result.steps:   # 오류가 난 줄에서 나온 출력
        last = result.steps[-1]
        result.steps[-1] = TraceStep(last.step, last.line_number, last.source_line, last.function_name,
                                     last.changes, last.output + leftover)
    return result


def _error_line(error: BaseException, filename: str) -> int | None:
    line_number = None
    traceback = error.__traceback__
    while traceback is not None:
        if traceback.tb_frame.f_code.co_filename == filename:
            line_number = traceback.tb_lineno
        traceback = traceback.tb_next
    return line_number


def format_trace(result: TraceResult) -> str:
    if result.compile_error is not None:
        error = result.compile_error
        return (f"실행 전에 멈춤 — {error.error_name} (줄 {error.line_number}): {error.message}\n"
                f"  {error.line_number:>3} | {error.source_line}")
    change_texts = [", ".join(((step.call_note,) if step.call_note else ()) + step.changes)
                    for step in result.steps]
    change_width = min(max([CHANGE_COLUMN_MINIMUM] + [len(text) for text in change_texts]), CHANGE_COLUMN_MAXIMUM)
    lines = [f"{'단계':>4} {'줄':>3}  {'코드':<36} {'바뀐 이름':<{change_width}} 출력"]
    for step, change_text in zip(result.steps, change_texts):
        place = "" if step.function_name == "<module>" else f"[{step.function_name}] "
        output = step.output.rstrip("\n").replace("\n", " / ")
        lines.append(f"{step.step:>4} {step.line_number:>3}  {(place + step.source_line)[:36]:<36} "
                     f"{change_text[:change_width]:<{change_width}} {output}")
    if result.stopped_at_limit:
        lines.append(f"\n단계 한도 {len(result.steps)}에 도달해 멈췄다. 반복의 종료 조건이 실제로 바뀌는지 확인한다.")
    if result.runtime_error is not None:
        error = result.runtime_error
        lines.append(f"\n실행 중 오류 — {error.error_name} (줄 {error.line_number}): {error.message}")
    never = sorted(result.code_lines - result.executed_lines)
    if never and not result.stopped_at_limit:
        lines.append(f"\n한 번도 실행되지 않은 줄: {', '.join(map(str, never))}")
    repeated = [f"{line}번 줄 {count}회" for line, count in sorted(result.line_counts.items()) if count > 1]
    if repeated:
        lines.append("여러 번 실행된 줄: " + ", ".join(repeated))
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="코드를 한 줄씩 따라가기")
    parser.add_argument("program", type=Path)
    parser.add_argument("--input", action="append", default=[], help="input()에 줄 값, 순서대로")
    parser.add_argument("--max-steps", type=int, default=DEFAULT_MAX_STEPS)
    parser.add_argument("--objects", action="store_true",
                        help="리스트·딕셔너리·집합 뒤에 #번호를 붙인다. 같은 번호면 같은 객체다")
    options = parser.parse_args(arguments)
    try:
        source = read_program(options.program)
        result = trace_program(source, str(options.program.resolve()), options.input, options.max_steps,
                               show_objects=options.objects)
    except (OSError, ValueError, UnicodeDecodeError) as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    print(format_trace(result))
    return 1 if result.compile_error or result.runtime_error or result.stopped_at_limit else 0


if __name__ == "__main__":
    sys.exit(main())
