"""temperature_project 점검기 (Lab 1, Lab 2).

사용: python3 check_project.py [--project temperature_project]

확인하는 것:
  [구조]  rules.py, main.py를 import할 때 아무것도 출력되지 않는가 (본문 07절)
          python3 main.py로 직접 실행하면 본문 20절과 같은 결과가 나오는가
          기준 상수를 바꾸면 classify_temperature와 summarize가 함께 따라 바뀌는가 (본문 05절: 기준은 한 곳에)
  [함수]  classify_temperature, parse_temperature, read_readings, summarize의 사례 (경계값, 거절해야 할 입력 포함)

학습자 파일을 실제로 실행한다 (`python3 main.py`와 같다). 내 실습 폴더만 넣는다.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import types
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

CHECKER_FOLDER = Path(__file__).resolve().parents[2] / "01-python-control-flow" / "lab2-conditions-and-trace"
sys.path.insert(0, str(CHECKER_FOLDER))
from exercise_checker import (  # noqa: E402  (모듈 3 · 1차시의 공통 점검기)
    Case, CaseStatus, ExpectedError, FunctionSpecification, ModuleLoadError, all_passed, check_module,
    format_report)

DEFAULT_PROJECT = Path(__file__).resolve().parent / "temperature_project"
DIRECT_RUN_TIMEOUT_SECONDS = 20
NOT_NUMBER = "온도 값은 숫자여야 합니다."
NOT_FINITE = "유효한 유한 숫자가 아닙니다."
OUT_OF_RANGE = "허용 범위(-40~150℃)를 벗어났습니다."
LECTURE_READINGS = ["23.5", "52", "70", "오류", "155"]
LECTURE_LINES = ["23.5℃ → 정상", "52.0℃ → 주의", "70.0℃ → 위험",
                 f"'오류' → 입력 무시: {NOT_NUMBER}", f"'155' → 입력 무시: {OUT_OF_RANGE}"]   # 본문 20절


@dataclass(frozen=True)
class StructureResult:
    description: str
    status: CaseStatus
    detail: str = ""


@dataclass(frozen=True)
class LoadedProject:
    rules: types.ModuleType
    main: types.ModuleType | None
    rules_printed: str
    main_problem: str          # import main에서 생긴 문제 (없으면 빈 문자열)


def _load(project: Path, name: str) -> tuple[types.ModuleType, str]:
    """project/name.py를 name이라는 모듈로 불러온다. main.py의 `from rules import ...`가 같은 rules를 쓰도록 등록한다."""
    path = project / f"{name}.py"
    if not path.is_file():
        raise ModuleLoadError(f"파일이 없다: {path}")
    specification = importlib.util.spec_from_file_location(name, path)
    if specification is None or specification.loader is None:
        raise ModuleLoadError(f"Python 파일로 불러올 수 없다: {path}")
    module = importlib.util.module_from_spec(specification)
    sys.modules[name] = module
    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed):
            specification.loader.exec_module(module)   # 학습자 자신의 파일 (python3 파일.py와 같은 신뢰 수준)
    except SyntaxError as error:
        del sys.modules[name]
        raise ModuleLoadError(f"{path.name}: {type(error).__name__} (줄 {error.lineno}): {error.msg}") from error
    return module, printed.getvalue()


def load_project(project: Path) -> LoadedProject:
    project = project.resolve()
    for name in ("rules", "main"):
        sys.modules.pop(name, None)
    if str(project) in sys.path:
        sys.path.remove(str(project))
    sys.path.insert(0, str(project))
    rules, rules_printed = _load(project, "rules")
    try:
        main, main_printed = _load(project, "main")
    except ModuleLoadError:   # 문법 오류는 아래에서 다루지 않고 그대로 알린다
        raise
    except Exception as error:   # import 중 main()이 실행되어 생긴 오류 등을 결과로 보여 준다
        return LoadedProject(rules, None, rules_printed, f"import main 중 {type(error).__name__}: {error}")
    problem = f"import main만 했는데 출력이 나왔다: {main_printed.strip()[:80]!r}" if main_printed else ""
    return LoadedProject(rules, main, rules_printed, problem)


def rules_specifications(folder: Path) -> tuple[FunctionSpecification, ...]:
    """read_readings 사례에 쓸 파일을 folder에 만든 뒤 사례 목록을 돌려준다."""
    files = {
        "lecture.txt": "23.5\n52\n\n 70 \n",
        "empty.txt": "",
        "korean.txt": "오류\n155\n",
    }
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    return (
        FunctionSpecification("classify_temperature", (
            Case((53.2,), "주의", "본문 04절"),
            Case((25.0,), "정상"),
            Case((49.9,), "정상", "경계 바로 아래"),
            Case((50.0,), "주의", "경계값: 50 이상은 주의"),
            Case((69.9,), "주의"),
            Case((70.0,), "위험", "경계값: 70 이상은 위험"),
            Case((-40.0,), "정상"),
        )),
        FunctionSpecification("parse_temperature", (
            Case(("52",), 52.0, "float로 돌려준다"),
            Case(("23.5",), 23.5),
            Case((" 70 ",), 70.0, "앞뒤 공백은 float()가 처리한다"),
            Case(("-40",), -40.0, "허용 범위의 끝은 받아들인다"),
            Case(("150",), 150.0, "허용 범위의 끝은 받아들인다"),
            Case(("오류",), ExpectedError(ValueError, True, NOT_NUMBER), "숫자가 아님: from으로 원인 연결"),
            Case((None,), ExpectedError(ValueError, True, NOT_NUMBER), "자료형이 다름 (TypeError) → ValueError로"),
            Case(("155",), ExpectedError(ValueError, message=OUT_OF_RANGE), "허용 범위 밖"),
            Case(("-40.1",), ExpectedError(ValueError, message=OUT_OF_RANGE), "허용 범위 밖 (아래쪽)"),
            Case(("nan",), ExpectedError(ValueError, message=NOT_FINITE), "float('nan')은 성공한다. 범위 검사보다 먼저 거절해야 이유가 맞다"),
            Case(("inf",), ExpectedError(ValueError, message=NOT_FINITE), "무한대도 유한하지 않은 수로 거절"),
        )),
        FunctionSpecification("read_readings", (
            Case((str(folder / "lecture.txt"),), ["23.5", "52", "70"], "공백 제거, 빈 줄 건너뜀"),
            Case((str(folder / "empty.txt"),), [], "빈 파일"),
            Case((str(folder / "korean.txt"),), ["오류", "155"], "숫자로 바꾸지 않는다 (UTF-8)"),
            Case((str(folder / "missing.txt"),), ExpectedError(FileNotFoundError), "없는 파일: 잡지 말고 그대로 알린다"),
        )),
    )


MAIN_SPECIFICATIONS = (
    FunctionSpecification("summarize", (
        Case((LECTURE_READINGS,), LECTURE_LINES, "본문 20절 실행 결과"),
        Case(([],), []),
        Case((["69.9", "nan"],), ["69.9℃ → 주의", f"'nan' → 입력 무시: {NOT_FINITE}"], "거절 뒤에도 계속 처리"),
    )),
)


def check_thresholds_in_one_place(loaded: LoadedProject) -> StructureResult:
    """기준 상수를 바꾸면 분류와 요약이 모두 따라 바뀌는가 (판단 기준이 한 곳에만 있는가)."""
    description = "기준 상수만 바꿔도 classify_temperature와 summarize가 함께 바뀌는가"
    rules = loaded.rules
    names = ("WARNING_THRESHOLD_CELSIUS", "DANGER_THRESHOLD_CELSIUS")
    if not all(hasattr(rules, name) for name in names):
        return StructureResult(description, CaseStatus.FAIL, "rules.py의 기준 상수 이름을 바꾸지 않는다")
    original = {name: getattr(rules, name) for name in names}
    try:
        rules.WARNING_THRESHOLD_CELSIUS, rules.DANGER_THRESHOLD_CELSIUS = 55.0, 75.0
        with contextlib.redirect_stdout(io.StringIO()):
            observed = (rules.classify_temperature(52.0), rules.classify_temperature(72.0))
            summary = loaded.main.summarize(["72"]) if loaded.main is not None else None
    except NotImplementedError:
        return StructureResult(description, CaseStatus.NOT_WRITTEN)
    except Exception as error:  # 학습자 코드의 오류를 결과로 보여 준다
        return StructureResult(description, CaseStatus.ERROR, f"{type(error).__name__}: {error}")
    finally:
        for name, value in original.items():
            setattr(rules, name, value)
    expected = ("정상", "주의")
    if observed != expected:
        return StructureResult(description, CaseStatus.FAIL,
                               f"기준을 55/75로 바꿨을 때 52℃, 72℃ → {observed} (기대 {expected}). 함수 안에 숫자를 직접 썼는가?")
    if summary is not None and summary != ["72.0℃ → 주의"]:
        return StructureResult(description, CaseStatus.FAIL,
                               f"summarize(['72']) → {summary!r}. main.py가 판단을 직접 하지 말고 rules를 써야 한다")
    return StructureResult(description, CaseStatus.PASS)


def check_direct_run(project: Path) -> StructureResult:
    description = "python3 main.py로 직접 실행하면 본문 20절과 같은 다섯 줄이 나오는가"
    try:
        completed = subprocess.run([sys.executable, "main.py"], cwd=project, capture_output=True, text=True,
                                   encoding="utf-8", timeout=DIRECT_RUN_TIMEOUT_SECONDS,
                                   env={**os.environ, "PYTHONUTF8": "1"})
    except subprocess.TimeoutExpired:
        return StructureResult(description, CaseStatus.STEP_LIMIT, f"{DIRECT_RUN_TIMEOUT_SECONDS}초 안에 끝나지 않았다")
    if "NotImplementedError" in completed.stderr:
        return StructureResult(description, CaseStatus.NOT_WRITTEN)
    if completed.returncode != 0:
        last_line = (completed.stderr.strip().splitlines() or ["(오류 출력 없음)"])[-1]
        return StructureResult(description, CaseStatus.ERROR, last_line)
    lines = completed.stdout.splitlines()
    if not lines:
        return StructureResult(description, CaseStatus.FAIL,
                               "아무것도 출력되지 않았다: 맨 아래에 if __name__ == \"__main__\": main() 을 썼는가?")
    if lines != LECTURE_LINES:
        return StructureResult(description, CaseStatus.FAIL, f"출력 {lines!r}")
    return StructureResult(description, CaseStatus.PASS)


def structure_results(project: Path, loaded: LoadedProject) -> list[StructureResult]:
    import_rules = StructureResult(
        "import rules 할 때 아무것도 출력되지 않는가",
        CaseStatus.FAIL if loaded.rules_printed else CaseStatus.PASS,
        f"출력: {loaded.rules_printed.strip()[:80]!r} — 규칙 파일에는 print를 두지 않는다" if loaded.rules_printed else "")
    import_main = StructureResult(
        "import main 할 때 main()이 실행되지 않는가",
        CaseStatus.FAIL if loaded.main_problem else CaseStatus.PASS, loaded.main_problem)
    return [import_rules, import_main, check_direct_run(project), check_thresholds_in_one_place(loaded)]


def format_structure(results: Sequence[StructureResult]) -> str:
    lines = []
    for result in results:
        detail = f" — {result.detail}" if result.detail else ""
        lines.append(f"  [{result.status.value}] {result.description}{detail}")
    return "\n".join(lines)


def run_project_checker(project: Path) -> int:
    """종료 코드: 0 모두 통과, 1 통과하지 못한 항목 있음, 2 파일을 불러오지 못함."""
    try:
        loaded = load_project(project)
    except ModuleLoadError as error:
        print(f"불러오기 실패 — {error}")
        return 2
    with tempfile.TemporaryDirectory() as folder:
        rules_report = check_module(loaded.rules, rules_specifications(Path(folder)))
    main_report = check_module(loaded.main, MAIN_SPECIFICATIONS) if loaded.main is not None else \
        {"summarize": "main.py를 불러오지 못했다 (위의 구조 결과 참고)"}
    structure = structure_results(project.resolve(), loaded)
    print("[구조] (Lab 1)")
    print(format_structure(structure))
    print("\n[rules.py] classify_temperature는 Lab 1, parse_temperature·read_readings는 Lab 2")
    print(format_report(rules_report))
    print("\n[main.py] (Lab 1, 2)")
    print(format_report(main_report))
    passed = (all(result.status is CaseStatus.PASS for result in structure)
              and all_passed(rules_report) and all_passed(main_report))
    return 0 if passed else 1


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="temperature_project 점검")
    parser.add_argument("--project", type=Path, default=DEFAULT_PROJECT)
    options = parser.parse_args(arguments)
    return run_project_checker(options.project)


if __name__ == "__main__":
    sys.exit(main())
