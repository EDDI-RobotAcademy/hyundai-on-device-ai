"""연습 문제 점검기의 공통 부분: 학습자 파일을 불러와 함수마다 사례를 넣고, 기대값과 비교해 알려 준다.

- 기대값과 **자료형까지** 같아야 통과다 (21과 "21", 1과 True는 다르다).
- 아직 작성하지 않은 함수(NotImplementedError)는 "아직"으로 표시한다.
- 한 사례가 MAX_STEPS_PER_CASE 줄 넘게 실행되면 멈추고 "무한 반복 의심"으로 표시한다.
- 학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
- 사례에 arguments_after가 있으면, 호출이 끝난 뒤 넘긴 인자의 모습도 확인한다
  (함수가 받은 리스트를 바꾸면 안 되는지, 바꿔야 하는지: 모듈 3 · 2차시).
- 함수 안에서 print한 글자는 화면에 바로 나오지 않고, 통과하지 못한 사례 옆에 보여 준다.
  값을 print만 하고 return하지 않아 None이 나오면 그 사실을 알려 준다.
- NumPy 배열과 pandas 표도 비교한다 (모듈 3 · 4차시). 이 파일은 NumPy·pandas 없이도 동작한다.
"""

from __future__ import annotations

import contextlib
import copy
import enum
import importlib.util
import io
import math
import sys
import types
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

MAX_STEPS_PER_CASE = 100_000


class CaseStatus(enum.Enum):
    PASS = "통과"
    FAIL = "다름"
    NOT_WRITTEN = "아직"
    ERROR = "오류"
    STEP_LIMIT = "무한 반복 의심"
    ARGUMENT_CHANGED = "인자 다름"   # 반환값은 맞지만, 호출 뒤 인자의 모습이 기대와 다르다


@dataclass(frozen=True)
class ExpectedError:
    """'이 입력은 거절해야 한다'는 기대 (모듈 3 · 3차시). 지정한 예외가 나면 통과, 값을 돌려주면 다름.
    caused_by_original이면 `raise ... from 원래_예외`로 원인을 이어 붙였는지도, message가 있으면 메시지가 같은지도 확인한다."""
    error_type: type[BaseException]
    caused_by_original: bool = False
    message: str | None = None

    def __repr__(self) -> str:
        return (f"{self.error_type.__name__} 발생" + (f" {self.message!r}" if self.message is not None else "")
                + (" (from으로 원인 연결)" if self.caused_by_original else ""))


@dataclass(frozen=True)
class Case:
    arguments: tuple
    expected: object   # 값 또는 ExpectedError
    note: str = ""
    arguments_after: tuple | None = None   # None이면 확인하지 않는다


@dataclass(frozen=True)
class FunctionSpecification:
    name: str
    cases: tuple[Case, ...]


@dataclass(frozen=True)
class CaseResult:
    case: Case
    status: CaseStatus
    actual_text: str


class _StepLimitReached(Exception):
    pass


class ModuleLoadError(Exception):
    pass


def load_exercise_module(path: Path) -> types.ModuleType:
    """학습자 파일을 모듈로 불러온다. 문법 오류는 ModuleLoadError로 바꿔 알려 준다."""
    if not path.is_file():
        raise ModuleLoadError(f"파일이 없다: {path}")
    specification = importlib.util.spec_from_file_location(f"learner_{path.stem}", path)
    if specification is None or specification.loader is None:
        raise ModuleLoadError(f"Python 파일로 불러올 수 없다: {path}")
    module = importlib.util.module_from_spec(specification)
    try:
        specification.loader.exec_module(module)   # 학습자 자신의 파일 (python3 파일.py와 같은 신뢰 수준)
    except SyntaxError as error:
        raise ModuleLoadError(f"{type(error).__name__} (줄 {error.lineno}): {error.msg}") from error
    return module


def _run_with_step_limit(function: Callable, arguments: tuple, filename: str, step_limit: int) -> object:
    steps = 0

    def local_tracer(frame: types.FrameType, event: str, argument: object):
        nonlocal steps
        if event == "line":
            steps += 1
            if steps > step_limit:
                raise _StepLimitReached
        return local_tracer

    def global_tracer(frame: types.FrameType, event: str, argument: object):
        return local_tracer if frame.f_code.co_filename == filename else None

    sys.settrace(global_tracer)
    try:
        return function(*arguments)
    finally:
        sys.settrace(None)


def same_value(actual: object, expected: object) -> bool:
    """값과 자료형이 같은가. 리스트·튜플·딕셔너리는 안쪽 값의 자료형까지 비교한다 ((960, 540)과 (960.0, 540.0)은 다르다).
    딕셔너리는 키의 순서는 보지 않는다. nan은 nan과 같다고 본다 (결측끼리 비교: 모듈 3 · 4차시).
    NumPy 배열은 모양(shape)·자료형(dtype)·원소를, pandas Series/DataFrame은 여기에 인덱스·열 이름까지 비교한다.
    실수 원소는 계산 순서에 따른 마지막 자리 차이를 허용한다 (float64는 상대 1e-9, float32는 1e-6)."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, (list, tuple)):
        return len(actual) == len(expected) and all(map(same_value, actual, expected))
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(same_value(actual[key], expected[key]) for key in expected)
    if isinstance(expected, float) and math.isnan(expected):
        return math.isnan(actual)
    if _is_table(expected):
        return _same_table(actual, expected)
    if _is_array(expected):
        return _same_array(actual, expected)
    return actual == expected


# NumPy·pandas를 import하지 않고 모양으로 알아본다: 이 점검기는 표준 라이브러리만으로도 동작해야 한다 (1~3차시)
def _is_table(value: object) -> bool:
    return all(hasattr(value, name) for name in ("index", "to_numpy", "shape", "iloc"))


def _is_array(value: object) -> bool:
    return all(hasattr(value, name) for name in ("shape", "dtype", "ravel", "tolist"))


def _same_array(actual, expected) -> bool:
    if actual.shape != expected.shape or actual.dtype != expected.dtype:
        return False
    is_single_precision = getattr(expected.dtype, "kind", "") == "f" and getattr(expected.dtype, "itemsize", 8) <= 4
    relative_tolerance = 1e-6 if is_single_precision else 1e-9
    return all(_same_element(actual_item, expected_item, relative_tolerance)
               for actual_item, expected_item in zip(actual.ravel().tolist(), expected.ravel().tolist()))


def _same_element(actual: object, expected: object, relative_tolerance: float) -> bool:
    if isinstance(actual, float) and isinstance(expected, float):
        if math.isnan(actual) or math.isnan(expected):
            return math.isnan(actual) and math.isnan(expected)
        return math.isclose(actual, expected, rel_tol=relative_tolerance, abs_tol=relative_tolerance)
    return same_value(actual, expected)


def _same_table(actual, expected) -> bool:
    if actual.shape != expected.shape or not actual.index.equals(expected.index):
        return False
    if hasattr(expected, "columns"):   # DataFrame: 열 이름과 열마다의 자료형·값
        return actual.columns.equals(expected.columns) and all(
            _same_table(actual.iloc[:, position], expected.iloc[:, position]) for position in range(expected.shape[1]))
    return actual.dtype == expected.dtype and _same_array(actual.to_numpy(), expected.to_numpy())


def _shown(value: object) -> str:
    """repr이 여러 줄(배열, 표)이면 점검 결과 안에서 들여 써서 보여 준다."""
    return repr(value).replace("\n", "\n        ")


def _type_text(value: object) -> str:
    """자료형 이름. 배열과 표는 모양(shape)과 자료형(dtype)도 함께 보여 준다."""
    if _is_table(value):
        return f"{type(value).__name__}, shape {value.shape}"
    if _is_array(value):
        return f"{type(value).__name__}, shape {value.shape}, dtype {value.dtype}"
    return type(value).__name__


def _numpy_scalar_note(actual: object, expected: object) -> str:
    """np.float64(24.7)처럼 값은 맞는데 NumPy 자료형으로 돌려준 경우의 안내."""
    if (type(actual).__module__ == "numpy" and type(expected) in (int, float, bool) and hasattr(actual, "item")
            and same_value(actual.item(), expected)):
        return f" — 값은 맞지만 NumPy 자료형이다. {type(expected).__name__}(...)로 바꿔 돌려준다"
    return ""


def _printed_note(printed: str) -> str:
    return f", 화면 출력 {printed.rstrip()!r}" if printed else ""


def run_case(function: Callable, case: Case, step_limit: int = MAX_STEPS_PER_CASE) -> CaseResult:
    arguments = copy.deepcopy(case.arguments)   # 학습자 함수가 목록을 바꿔도 다음 사례에 영향이 없게
    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed):
            actual = _run_with_step_limit(function, arguments, function.__code__.co_filename, step_limit)
    except NotImplementedError:
        return CaseResult(case, CaseStatus.NOT_WRITTEN, "")
    except _StepLimitReached:
        return CaseResult(case, CaseStatus.STEP_LIMIT, f"{step_limit}줄 넘게 실행")
    except Exception as error:  # 학습자 코드의 오류를 사례별로 보여 주는 것이 목적이다
        error_text = f"{type(error).__name__}: {error}{_printed_note(printed.getvalue())}"
        if isinstance(case.expected, ExpectedError) and isinstance(error, case.expected.error_type):
            if case.expected.caused_by_original and error.__cause__ is None:
                return CaseResult(case, CaseStatus.FAIL, error_text + " — 원래 예외가 원인으로 연결되지 않았다 (raise ... from)")
            if case.expected.message is not None and str(error) != case.expected.message:
                return CaseResult(case, CaseStatus.FAIL, error_text + " — 예외 종류는 맞지만 이유(메시지)가 다르다")
            return CaseResult(case, CaseStatus.PASS, error_text)
        return CaseResult(case, CaseStatus.ERROR, error_text)
    actual_text = f"{_shown(actual)} ({_type_text(actual)}){_printed_note(printed.getvalue())}"
    if isinstance(case.expected, ExpectedError):
        return CaseResult(case, CaseStatus.FAIL, actual_text + " — 거절(예외)해야 할 입력을 값으로 받아들였다")
    if not same_value(actual, case.expected):
        if actual is None and printed.getvalue() and case.expected is not None:
            actual_text += " — print는 화면에 보여 줄 뿐, 값을 돌려주려면 return이 필요하다"
        actual_text += _numpy_scalar_note(actual, case.expected)
        return CaseResult(case, CaseStatus.FAIL, actual_text)
    if case.arguments_after is not None and not same_value(arguments, case.arguments_after):
        return CaseResult(case, CaseStatus.ARGUMENT_CHANGED,
                          f"호출 뒤 인자 {_arguments_text(arguments)} (기대 {_arguments_text(case.arguments_after)})")
    return CaseResult(case, CaseStatus.PASS, actual_text)


def check_module(module: types.ModuleType,
                 specifications: Sequence[FunctionSpecification]) -> dict[str, list[CaseResult] | str]:
    """함수 이름 → 사례 결과. 함수가 없으면 설명 문자열."""
    report: dict[str, list[CaseResult] | str] = {}
    for specification in specifications:
        function = getattr(module, specification.name, None)
        if not callable(function) or not hasattr(function, "__code__"):
            report[specification.name] = "함수가 없다 (이름을 바꾸지 않았는지 확인)"
            continue
        report[specification.name] = [run_case(function, case) for case in specification.cases]
    return report


def _arguments_text(arguments: tuple) -> str:
    return ", ".join(_shown(argument) for argument in arguments)


def format_report(report: dict[str, list[CaseResult] | str]) -> str:
    lines = []
    for name, results in report.items():
        if isinstance(results, str):
            lines.append(f"■ {name}: {results}")
            continue
        passed = sum(result.status is CaseStatus.PASS for result in results)
        lines.append(f"■ {name}: {passed}/{len(results)} 통과")
        if all(result.status is CaseStatus.NOT_WRITTEN for result in results):
            lines.append("    아직 작성하지 않았다 (raise NotImplementedError 줄을 지우고 작성한다)")
            continue
        for result in results:
            if result.status is CaseStatus.PASS:
                continue
            note = f"  ← {result.case.note}" if result.case.note else ""
            if result.status is CaseStatus.ARGUMENT_CHANGED:
                lines.append(f"    [{result.status.value}] {name}({_arguments_text(result.case.arguments)}) "
                             f"반환값은 맞다. {result.actual_text}{note}")
                continue
            expected = result.case.expected
            expected_text = (repr(expected) if isinstance(expected, ExpectedError)
                             else f"{_shown(expected)} ({_type_text(expected)})")
            lines.append(f"    [{result.status.value}] {name}({_arguments_text(result.case.arguments)}) "
                         f"기대 {expected_text}, 실제 {result.actual_text or '-'}{note}")
    return "\n".join(lines)


def all_passed(report: dict[str, list[CaseResult] | str]) -> bool:
    return all(not isinstance(results, str) and all(result.status is CaseStatus.PASS for result in results)
               for results in report.values())


def run_checker(path: Path, specifications: Sequence[FunctionSpecification]) -> int:
    """종료 코드: 0 모두 통과, 1 통과하지 못한 사례 있음, 2 파일을 불러오지 못함."""
    try:
        module = load_exercise_module(path)
    except ModuleLoadError as error:
        print(f"불러오기 실패 — {error}")
        return 2
    report = check_module(module, specifications)
    print(format_report(report))
    return 0 if all_passed(report) else 1
