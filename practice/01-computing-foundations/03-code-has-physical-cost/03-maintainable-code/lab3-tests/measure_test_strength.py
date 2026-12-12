"""Lab 3: 내 테스트는 실수를 잡아내는가 — 테스트의 힘 재기 (본문 15~22절).

사용: python3 measure_test_strength.py [--project ../lab1-modules/temperature_project] [--tests test_rules.py]

하는 일:
  1. 내 테스트를 **내 rules.py**로 실행한다 (지금 내 코드가 약속을 지키는가).
  2. 내 테스트를 **기준 rules.py**(본문 20절 코드 + read_readings)로 실행한다. 여기서 실패하면 테스트의 기대값이 틀린 것이다.
  3. 기준 rules.py에 **일부러 실수 하나씩** 넣은 변형으로 실행한다. 테스트가 실패하면 그 실수를 "잡은" 것이다.
     통과해 버리면 그 실수는 "살아남은" 것이고, 그 실수를 드러낼 테스트가 없다는 뜻이다 (본문 22절 회귀 테스트).

학습자의 테스트 파일과 프로젝트 파일을 실제로 실행한다 (`python3 -m unittest`와 같다). 내 실습 폴더만 넣는다.
기준 rules.py는 본문 20절에 이미 나온 코드다. Lab 1, 2를 직접 작성한 뒤 이 도구를 쓴다.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

DEFAULT_PROJECT = Path(__file__).resolve().parents[1] / "lab1-modules" / "temperature_project"
DEFAULT_TESTS = "test_rules.py"
RUN_TIMEOUT_SECONDS = 60

REFERENCE_RULES = '''"""기준 rules.py: 본문 20절 코드 + read_readings."""
from math import isfinite

WARNING_THRESHOLD_CELSIUS = 50.0
DANGER_THRESHOLD_CELSIUS = 70.0
MINIMUM_ACCEPTED_CELSIUS = -40.0
MAXIMUM_ACCEPTED_CELSIUS = 150.0


def classify_temperature(temperature):
    if temperature >= DANGER_THRESHOLD_CELSIUS:
        return "위험"
    if temperature >= WARNING_THRESHOLD_CELSIUS:
        return "주의"
    return "정상"


def parse_temperature(raw):
    try:
        temperature = float(raw)
    except (TypeError, ValueError) as error:
        raise ValueError("온도 값은 숫자여야 합니다.") from error
    if not isfinite(temperature):
        raise ValueError("유효한 유한 숫자가 아닙니다.")
    if not MINIMUM_ACCEPTED_CELSIUS <= temperature <= MAXIMUM_ACCEPTED_CELSIUS:
        raise ValueError("허용 범위(-40~150℃)를 벗어났습니다.")
    return temperature


def read_readings(path):
    with open(path, encoding="utf-8") as file:
        return [line.strip() for line in file if line.strip()]
'''


@dataclass(frozen=True)
class Mistake:
    """기준 rules.py에 넣는 실수 하나: original을 replacement로 바꾼다."""
    description: str
    original: str
    replacement: str
    hint: str   # 살아남았을 때: 어떤 테스트가 있으면 잡을 수 있는가

    def apply(self, source: str) -> str:
        if source.count(self.original) != 1:
            raise ValueError(f"변형을 만들 수 없다: {self.description}")
        return source.replace(self.original, self.replacement)


MISTAKES = (
    Mistake("위험 경계를 > 로", "temperature >= DANGER_THRESHOLD_CELSIUS", "temperature > DANGER_THRESHOLD_CELSIUS",
            "정확히 70.0을 넣는 테스트"),
    Mistake("주의 경계를 > 로", "temperature >= WARNING_THRESHOLD_CELSIUS", "temperature > WARNING_THRESHOLD_CELSIUS",
            "정확히 50.0을 넣는 테스트"),
    Mistake("숫자가 아닌 입력을 0.0으로 바꿈 (본문 25절 ④)",
            '        raise ValueError("온도 값은 숫자여야 합니다.") from error\n', "        return 0.0\n",
            '"오류"가 ValueError로 거절되는지 (assertRaises)'),
    Mistake("숫자로 바꾸지 않고 글자를 그대로 돌려줌", "    return temperature\n", "    return raw\n",
            'parse_temperature("52")의 결과가 52.0(float)인지'),
    Mistake("None 같은 자료형 오류(TypeError)를 잡지 않음", "except (TypeError, ValueError) as error:",
            "except ValueError as error:", "parse_temperature(None)이 ValueError로 거절되는지"),
    Mistake("허용 범위 검사를 빼먹음",
            '    if not MINIMUM_ACCEPTED_CELSIUS <= temperature <= MAXIMUM_ACCEPTED_CELSIUS:\n'
            '        raise ValueError("허용 범위(-40~150℃)를 벗어났습니다.")\n', "",
            '"155"가 거절되는지'),
    Mistake("허용 범위의 양 끝(-40, 150)을 거절함", "MINIMUM_ACCEPTED_CELSIUS <= temperature <= MAXIMUM_ACCEPTED_CELSIUS",
            "MINIMUM_ACCEPTED_CELSIUS < temperature < MAXIMUM_ACCEPTED_CELSIUS",
            '"-40"과 "150"이 받아들여지는지 (경계값)'),
    Mistake("nan, inf 검사를 빼먹음 (범위 검사가 대신 거절하지만 이유가 틀림)",
            '    if not isfinite(temperature):\n        raise ValueError("유효한 유한 숫자가 아닙니다.")\n', "",
            '"nan"이 거절되고 그 이유(메시지)가 "유효한 유한 숫자가 아닙니다."인지 (assertRaisesRegex 또는 str(예외))'),
    Mistake("read_readings가 빈 줄을 남김 (심화)", "[line.strip() for line in file if line.strip()]",
            "[line.strip() for line in file]", "빈 줄이 있는 파일을 만들어 read_readings 결과를 확인 (tempfile)"),
    Mistake("read_readings가 없는 파일을 빈 리스트로 숨김 (심화)",
            "    with open(path, encoding=\"utf-8\") as file:\n",
            "    try:\n        file = open(path, encoding=\"utf-8\")\n    except FileNotFoundError:\n        return []\n    with file:\n",
            "없는 파일이면 FileNotFoundError가 나는지"),
)


@dataclass(frozen=True)
class TestRun:
    tests_run: int
    passed: bool
    failed_tests: tuple[str, ...]
    problem: str = ""   # 실행 자체의 문제 (불러오기 실패, 시간 초과)


def run_tests(project: Path, tests_file: str, rules_source: str | None) -> TestRun:
    """project를 임시 폴더에 복사하고 (rules_source가 있으면 rules.py를 바꿔 넣고) 테스트를 실행한다."""
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder) / "project"
        shutil.copytree(project, work, ignore=shutil.ignore_patterns("__pycache__"))
        if rules_source is not None:
            (work / "rules.py").write_text(rules_source, encoding="utf-8")
        try:
            completed = subprocess.run(
                [sys.executable, "-B", "-m", "unittest", Path(tests_file).stem],
                cwd=work, capture_output=True, text=True, encoding="utf-8", timeout=RUN_TIMEOUT_SECONDS,
                env={**os.environ, "PYTHONUTF8": "1"})
        except subprocess.TimeoutExpired:
            return TestRun(0, False, (), f"{RUN_TIMEOUT_SECONDS}초 안에 끝나지 않았다")
    output = completed.stderr
    ran = re.search(r"^Ran (\d+) tests?", output, re.MULTILINE)
    failed = tuple(re.findall(r"^(?:FAIL|ERROR): (\S+)", output, re.MULTILINE))
    problem = ""
    if ran is None or "_FailedTest" in output:   # 테스트 파일을 불러오지 못함 (import 실패, 문법 오류)
        problem = (output.strip().splitlines() or ["(출력 없음)"])[-1]
    return TestRun(int(ran.group(1)) if ran else 0, completed.returncode == 0, failed, problem)


@dataclass(frozen=True)
class StrengthReport:
    own: TestRun
    reference: TestRun
    mistakes: tuple[tuple[Mistake, TestRun], ...]

    @property
    def caught(self) -> list[Mistake]:
        return [mistake for mistake, run in self.mistakes if not run.passed]

    @property
    def survived(self) -> list[Mistake]:
        return [mistake for mistake, run in self.mistakes if run.passed]


def measure_strength(project: Path, tests_file: str) -> StrengthReport:
    own = run_tests(project, tests_file, None)
    reference = run_tests(project, tests_file, REFERENCE_RULES)
    mistakes = tuple((mistake, run_tests(project, tests_file, mistake.apply(REFERENCE_RULES))) for mistake in MISTAKES)
    return StrengthReport(own, reference, mistakes)


def _run_text(run: TestRun) -> str:
    if run.problem:
        return f"실행 문제: {run.problem}"
    if run.passed:
        return f"{run.tests_run}개 모두 통과"
    return f"{run.tests_run}개 중 실패: {', '.join(run.failed_tests) or '(이름 없음)'}"


def format_strength(report: StrengthReport) -> str:
    lines = [f"1. 내 rules.py로 실행:   {_run_text(report.own)}",
             f"2. 기준 rules.py로 실행: {_run_text(report.reference)}"]
    if report.reference.tests_run == 0 or report.reference.problem:
        lines.append("   테스트를 찾지 못했다. 파일 이름이 test_로 시작하는지, 메서드 이름이 test_로 시작하는지 확인한다.")
        return "\n".join(lines)
    if not report.reference.passed:
        lines.append("   기준 규칙에서도 실패하는 테스트가 있다. 그 테스트의 **기대값**이 본문의 규칙과 맞는지 먼저 확인한다.")
        lines.append("   (이 상태에서는 아래 '잡음'을 믿을 수 없다)")
    lines.append(f"3. 일부러 넣은 실수 {len(report.mistakes)}개 중 {len(report.caught)}개를 잡았다")
    for mistake, run in report.mistakes:
        if run.passed:
            lines.append(f"   [살아남음] {mistake.description}\n              → 추가할 테스트: {mistake.hint}")
        else:
            lines.append(f"   [잡음]     {mistake.description}  ({', '.join(run.failed_tests) or run.problem})")
    lines.append("\n테스트가 모두 통과해도, 여기 없는 실수나 실제 센서·장비의 문제까지 없다는 뜻은 아니다 (본문 15, 23절).")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    """종료 코드: 0 기준에서 통과하고 모든 실수를 잡음, 1 아직 아님, 2 테스트 파일이 없음."""
    parser = argparse.ArgumentParser(description="테스트가 실수를 잡아내는지 잰다")
    parser.add_argument("--project", type=Path, default=DEFAULT_PROJECT)
    parser.add_argument("--tests", default=DEFAULT_TESTS, help="project 안의 테스트 파일 이름")
    options = parser.parse_args(arguments)
    if Path(options.tests).name != options.tests or not options.tests.endswith(".py"):
        print("--tests에는 project 폴더 안의 파일 이름만 쓴다 (예: test_rules.py)", file=sys.stderr)
        return 2
    if not (options.project / options.tests).is_file():
        print(f"{options.project / options.tests} 가 없다. 먼저 lecture_tests.py를 그 이름으로 복사한다.")
        return 2
    report = measure_strength(options.project, options.tests)
    print(format_strength(report))
    strong = report.reference.passed and not report.reference.problem and not report.survived
    return 0 if strong else 1


if __name__ == "__main__":
    sys.exit(main())
