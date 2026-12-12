"""이번 차시 연습 문제 점검기의 공통 부분 (Lab 1~4가 함께 쓴다).

- 학습자 파일 불러오기, "아직"/"다름"/"오류" 표시, 보고서 모양은 모듈 3 · 1차시의 exercise_checker를 그대로 쓴다.
- 다른 점은 실수 비교 하나다: 3.3 / 330과 3.3 * (1 / 330)은 마지막 자리가 다를 수 있으므로
  상대 오차 1e-9까지는 같은 값으로 본다. 단위를 잘못 바꾼 1000배 차이는 당연히 "다름"이다.
- 실수를 기대하는 자리에 정수를 돌려주어도 값이 같으면 통과다 (220 + 330 = 550).
- 튜플·리스트·딕셔너리 안의 실수도 같은 규칙으로 비교한다 (2장 모듈 1 · 2차시의 부품별 결과).
- 학습자 파일은 실제로 실행된다 (`python3 파일.py`와 같다). 내 실습 파일만 넣는다.
"""

from __future__ import annotations

import contextlib
import copy
import io
import math
import sys
from pathlib import Path
from typing import Callable, Sequence

CHECKER_FOLDER = (Path(__file__).resolve().parents[4] / "01-computing-foundations" / "03-code-has-physical-cost"
                  / "01-python-control-flow" / "lab2-conditions-and-trace")
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import (  # noqa: E402  (1장 모듈 3 · 1차시의 공통 점검기)
    Case, CaseResult, CaseStatus, ExpectedError, FunctionSpecification, ModuleLoadError,
    all_passed, format_report, load_exercise_module, same_value)

RELATIVE_TOLERANCE = 1e-9
ABSOLUTE_TOLERANCE = 1e-12

__all__ = ["Case", "ExpectedError", "FunctionSpecification", "close_value", "run_case", "check_module", "run_checker"]


def close_value(actual: object, expected: object) -> bool:
    """기대값과 같은가. 실수는 계산 순서 차이만 허용하고, 튜플·리스트는 자료형과 길이까지 같아야 한다."""
    if isinstance(expected, float):
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return False
        if math.isnan(expected):
            return isinstance(actual, float) and math.isnan(actual)
        return math.isclose(actual, expected, rel_tol=RELATIVE_TOLERANCE, abs_tol=ABSOLUTE_TOLERANCE)
    if isinstance(expected, (list, tuple)):
        return (type(actual) is type(expected) and len(actual) == len(expected)
                and all(map(close_value, actual, expected)))
    if isinstance(expected, dict):   # 키는 순서 없이 같아야 하고, 값은 위 규칙으로 비교한다
        return (type(actual) is dict and actual.keys() == expected.keys()
                and all(close_value(actual[key], expected[key]) for key in expected))
    return same_value(actual, expected)


def _printed_note(printed: str) -> str:
    return f", 화면 출력 {printed.rstrip()!r}" if printed else ""


def _arguments_text(arguments: tuple) -> str:
    return ", ".join(repr(argument) for argument in arguments)


def run_case(function: Callable, case: Case) -> CaseResult:
    """사례 하나를 실행한다. 인자는 복사해서 넘기므로 학습자 함수가 리스트를 바꿔도 다음 사례에 영향이 없다."""
    arguments = copy.deepcopy(case.arguments)
    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed):
            actual = function(*arguments)
    except NotImplementedError:
        return CaseResult(case, CaseStatus.NOT_WRITTEN, "")
    except Exception as error:  # 학습자 코드의 오류를 사례별로 보여 주는 것이 목적이다
        error_text = f"{type(error).__name__}: {error}{_printed_note(printed.getvalue())}"
        if isinstance(case.expected, ExpectedError) and isinstance(error, case.expected.error_type):
            return CaseResult(case, CaseStatus.PASS, error_text)
        return CaseResult(case, CaseStatus.ERROR, error_text)
    actual_text = f"{actual!r} ({type(actual).__name__}){_printed_note(printed.getvalue())}"
    if isinstance(case.expected, ExpectedError):
        return CaseResult(case, CaseStatus.FAIL, actual_text + " — 거절(예외)해야 할 입력을 값으로 받아들였다")
    if not close_value(actual, case.expected):
        if actual is None and printed.getvalue():
            actual_text += " — print는 화면에 보여 줄 뿐, 값을 돌려주려면 return이 필요하다"
        return CaseResult(case, CaseStatus.FAIL, actual_text)
    if case.arguments_after is not None and not same_value(arguments, case.arguments_after):
        return CaseResult(case, CaseStatus.ARGUMENT_CHANGED,
                          f"호출 뒤 인자 {_arguments_text(arguments)} (기대 {_arguments_text(case.arguments_after)})")
    return CaseResult(case, CaseStatus.PASS, actual_text)


def check_module(module: object, specifications: Sequence[FunctionSpecification]) -> dict[str, list[CaseResult] | str]:
    """함수 이름 → 사례 결과. 함수가 없으면 설명 문자열."""
    report: dict[str, list[CaseResult] | str] = {}
    for specification in specifications:
        function = getattr(module, specification.name, None)
        if not callable(function):
            report[specification.name] = "함수가 없다 (이름을 바꾸지 않았는지 확인)"
            continue
        report[specification.name] = [run_case(function, case) for case in specification.cases]
    return report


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
