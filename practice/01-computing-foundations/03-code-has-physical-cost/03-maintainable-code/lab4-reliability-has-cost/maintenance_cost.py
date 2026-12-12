"""Lab 4: 믿을 수 있는 코드에도 비용이 있다 — 예외, import, 테스트를 재 본다 (본문 07, 10, 20~22절).

명령:
  exceptions   : 같은 변환을 try/except로 할 때, 성공한 경우와 실패한 경우의 시간. 그리고 '미리 검사'가 float()와 다르게 판단하는 입력
  imports      : 새 Python을 띄워 import만 하는 시간. 맨 위에서 일을 하는 모듈과 main()을 보호한 모듈의 차이, 두 번째 import의 시간
  tests        : 본문 21절 테스트 7개를 실행하는 데 드는 시간

측정값은 이 장비, 이 Python 버전에서의 값이다. 다른 장비와 비교할 때는 '몇 배'를 비교한다.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import os
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

LAB3_FOLDER = Path(__file__).resolve().parents[1] / "lab3-tests"
MEASUREMENT_BUDGET_SECONDS = 0.2
REPEATS = 3
MAX_STARTUP_RUNS = 20
TOP_LEVEL_WORK_ITEMS = 3_000_000


def seconds_per_call(action: Callable[[], object], budget_seconds: float = MEASUREMENT_BUDGET_SECONDS) -> float:
    """action을 여러 번 실행해 한 번에 걸린 시간(초). 세 번 재어 가장 짧은 값을 쓴다."""
    calls = 1
    while True:
        started = time.perf_counter()
        for _ in range(calls):
            action()
        elapsed = time.perf_counter() - started
        if elapsed >= budget_seconds / REPEATS or calls >= 10_000_000:
            break
        calls *= 10 if elapsed < budget_seconds / REPEATS / 20 else 2
    best = elapsed / calls
    for _ in range(REPEATS - 1):
        started = time.perf_counter()
        for _ in range(calls):
            action()
        best = min(best, (time.perf_counter() - started) / calls)
    return best


def _time_text(seconds: float) -> str:
    if seconds < 1e-6:
        return f"{seconds * 1e9:.0f} ns"
    if seconds < 1e-3:
        return f"{seconds * 1e6:.1f} µs"
    return f"{seconds * 1e3:.2f} ms"


# --- exceptions ---
def convert_with_try(raw: str) -> float | None:
    try:
        return float(raw)
    except ValueError:
        return None


def looks_like_number(raw: str) -> bool:
    """'미리 검사' 방식의 흔한 예: 소수점 하나를 빼고 모두 숫자 글자인가."""
    return raw.replace(".", "", 1).isdigit()


def convert_with_check(raw: str) -> float | None:
    return float(raw) if looks_like_number(raw) else None


@dataclass(frozen=True)
class ExceptionCost:
    try_success_seconds: float
    try_failure_seconds: float
    check_success_seconds: float
    check_failure_seconds: float


def measure_exception_cost() -> ExceptionCost:
    return ExceptionCost(
        seconds_per_call(lambda: convert_with_try("52.5")),
        seconds_per_call(lambda: convert_with_try("오류")),
        seconds_per_call(lambda: convert_with_check("52.5")),
        seconds_per_call(lambda: convert_with_check("오류")),
    )


DISAGREEMENT_INPUTS = ("52.5", "-5", "1e3", " 7", "nan", "²", "3.5.1")


def describe_float(raw: str) -> str:
    try:
        return repr(float(raw))
    except ValueError:
        return "ValueError"


def describe_check(raw: str) -> str:
    try:
        return repr(convert_with_check(raw))
    except ValueError:   # 검사는 숫자라고 했는데 float()가 거절했다
        return "검사 통과 후 ValueError"


def format_exceptions(cost: ExceptionCost) -> str:
    lines = ["같은 변환 한 번에 걸린 시간",
             f"  try/except, 성공 (\"52.5\")      {_time_text(cost.try_success_seconds):>10}",
             f"  try/except, 실패 (\"오류\")      {_time_text(cost.try_failure_seconds):>10}",
             f"  미리 검사 후 변환, 성공          {_time_text(cost.check_success_seconds):>10}",
             f"  미리 검사 후 변환, 실패          {_time_text(cost.check_failure_seconds):>10}",
             "\n예외가 나지 않으면 try는 거의 공짜다. 예외가 실제로 나면 그 경로가 더 비싸다.",
             "그렇다고 '미리 검사'로 바꾸면 빨라지기만 하는가? 판단이 float()와 같은지 본다:",
             f"  {'입력':<10}{'float(입력)':<16}{'미리 검사 후 변환':<24}"]
    for raw in DISAGREEMENT_INPUTS:
        by_float, by_check = describe_float(raw), describe_check(raw)
        mark = "" if by_float == by_check else "   ← 다르다"
        lines.append(f"  {raw!r:<10}{by_float:<16}{by_check:<24}{mark}")
    lines.append("\n규칙을 두 곳(검사와 변환)에 따로 적으면 두 판단이 어긋난다. 시간보다 먼저 정확성을 본다 (본문 05, 21절).")
    return "\n".join(lines)


# --- imports ---
HEAVY_MODULE = f'''
total = sum(range({TOP_LEVEL_WORK_ITEMS}))   # import할 때마다 실행되는 맨 위 코드


def summarize():
    return total
'''

GUARDED_MODULE = f'''
def summarize():
    return sum(range({TOP_LEVEL_WORK_ITEMS}))


if __name__ == "__main__":
    print(summarize())
'''


@dataclass(frozen=True)
class ImportRow:
    description: str
    seconds: float


def _startup_seconds(arguments: list[str], folder: Path, runs: int) -> float:
    """새 Python을 띄워 arguments를 실행하는 시간. 여러 번 재어 가운데 값을 쓴다."""
    durations = []
    for _ in range(runs):
        started = time.perf_counter()
        subprocess.run([sys.executable, "-B", *arguments], cwd=folder, check=True, capture_output=True,
                       env={**os.environ, "PYTHONUTF8": "1"}, timeout=60)
        durations.append(time.perf_counter() - started)
    return statistics.median(durations)


def measure_imports(runs: int = 7) -> list[ImportRow]:
    if not 1 <= runs <= MAX_STARTUP_RUNS:
        raise ValueError(f"runs는 1~{MAX_STARTUP_RUNS}")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        (work / "heavy_module.py").write_text(HEAVY_MODULE, encoding="utf-8")
        (work / "guarded_module.py").write_text(GUARDED_MODULE, encoding="utf-8")
        rows = [ImportRow(description, _startup_seconds(["-c", code], work, runs)) for description, code in (
            ("Python만 시작 (pass)", "pass"),
            ("import json", "import json"),
            ("import unittest", "import unittest"),
            ("import heavy_module (맨 위에서 계산)", "import heavy_module"),
            ("import guarded_module (main 보호)", "import guarded_module"),
        )]
    importlib.import_module("json")
    rows.append(ImportRow("같은 프로그램 안에서 두 번째 import json", seconds_per_call(lambda: importlib.import_module("json"))))
    return rows


def format_imports(rows: Sequence[ImportRow]) -> str:
    lines = ["새 Python을 띄워 실행하는 시간 (가운데 값)"]
    for row in rows:
        lines.append(f"  {row.description:<40}{_time_text(row.seconds):>12}")
    lines.append("\nimport는 그 파일의 맨 위 코드를 실행한다. 계산·출력·장치 열기를 맨 위에 두면 import하는 모든 곳이 그 비용을 낸다."
                 "\n한 번 불러온 모듈은 sys.modules에 남아 두 번째 import는 거의 공짜다 (본문 07절).")
    return "\n".join(lines)


# --- tests ---
@dataclass(frozen=True)
class TestSuiteCost:
    tests_run: int
    in_process_seconds: float
    fresh_process_seconds: float


def measure_test_suite(runs: int = 5) -> TestSuiteCost:
    """본문 21절 테스트 7개를 기준 rules.py로 실행한다."""
    if not 1 <= runs <= MAX_STARTUP_RUNS:
        raise ValueError(f"runs는 1~{MAX_STARTUP_RUNS}")
    sys.path.insert(0, str(LAB3_FOLDER))
    try:
        reference_rules = importlib.import_module("measure_test_strength").REFERENCE_RULES
    finally:
        sys.path.remove(str(LAB3_FOLDER))
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        (work / "rules.py").write_text(reference_rules, encoding="utf-8")
        (work / "test_rules.py").write_text((LAB3_FOLDER / "lecture_tests.py").read_text(encoding="utf-8"), encoding="utf-8")
        for name in ("rules", "test_rules"):
            sys.modules.pop(name, None)
        sys.path.insert(0, str(work))
        try:
            suite_module = importlib.import_module("test_rules")

            def run_suite() -> unittest.TestResult:
                # TestSuite는 한 번 실행하면 비워지므로 매번 새로 만든다 (모듈은 이미 불러와 있다)
                suite = unittest.defaultTestLoader.loadTestsFromModule(suite_module)
                with contextlib.redirect_stderr(io.StringIO()):
                    return unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)

            result = run_suite()
            if not result.wasSuccessful():
                raise RuntimeError("기준 rules.py에서 본문 21절 테스트가 실패했다")
            in_process = seconds_per_call(run_suite)
        finally:
            sys.path.remove(str(work))
            for name in ("rules", "test_rules"):
                sys.modules.pop(name, None)
        fresh = _startup_seconds(["-m", "unittest", "test_rules"], work, runs)
    return TestSuiteCost(result.testsRun, in_process, fresh)


def format_test_suite(cost: TestSuiteCost) -> str:
    return "\n".join([
        f"본문 21절 테스트 {cost.tests_run}개",
        f"  이미 켜진 Python 안에서 한 번 실행       {_time_text(cost.in_process_seconds):>12}"
        f"   (테스트 하나에 약 {_time_text(cost.in_process_seconds / cost.tests_run)})",
        f"  python3 -m unittest 로 처음부터 실행     {_time_text(cost.fresh_process_seconds):>12}",
        "\n대부분은 Python을 시작하고 모듈을 불러오는 시간이다. 경계값 테스트 몇 개를 더하는 비용은 매우 작다."
        "\n그 대신 테스트도 코드다: 기대값이 틀리면 틀린 코드를 '통과'시킨다 (Lab 3 2번).",
    ])


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="예외, import, 테스트의 비용 측정")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("exceptions")
    commands.add_parser("imports").add_argument("--runs", type=int, default=7)
    commands.add_parser("tests").add_argument("--runs", type=int, default=5)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "exceptions":
            print(format_exceptions(measure_exception_cost()))
        elif options.command_name == "imports":
            print(format_imports(measure_imports(options.runs)))
        else:
            print(format_test_suite(measure_test_suite(options.runs)))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
