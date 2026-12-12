"""Lab 1: 경로는 어떻게 해석되고, cd는 왜 쉘 안에 있어야 하는가 (본문 02~07절).

명령:
  resolve PATH [--cwd DIR] [--home DIR] : 경로를 한 이름씩 따라가며 어떤 절대 경로가 되는지 보여 준다
  lecture                              : 본문 05절 표기(., .., ~, /) 예시를 한 번에
  child-chdir                          : 자식 프로세스가 작업 디렉터리를 바꿔도 부모(이 프로그램)는 그대로인지 확인

resolve는 **글자만으로** 해석한다(쉘의 `cd`가 기본으로 쓰는 논리적 해석과 같다). 실제 파일시스템을 보지
않으므로 심볼릭 링크를 따라가지 않고, 경로가 실제로 있는지도 확인하지 않는다.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Sequence

MAX_PATH_LENGTH = 4096
LECTURE_CURRENT_DIRECTORY = "/home/student/course"
LECTURE_HOME_DIRECTORY = "/home/student"
CHILD_TIMEOUT_SECONDS = 10


@dataclass(frozen=True)
class ResolutionStep:
    component: str
    directory_after: str
    explanation: str


@dataclass(frozen=True)
class Resolution:
    original_path: str
    starting_directory: str
    steps: tuple[ResolutionStep, ...]

    @property
    def absolute_path(self) -> str:
        return self.steps[-1].directory_after if self.steps else self.starting_directory


def _require_absolute(label: str, directory: str) -> None:
    if not directory.startswith("/"):
        raise ValueError(f"{label}는 /로 시작하는 절대 경로여야 한다: {directory!r}")


def resolve_path(path: str, current_directory: str, home_directory: str) -> Resolution:
    """쉘 사용자 관점의 경로 해석. ~ 확장(쉘이 함) → 시작점 결정 → 이름을 하나씩 따라감."""
    if not path:
        raise ValueError("빈 경로")
    if len(path) > MAX_PATH_LENGTH or "\0" in path:
        raise ValueError("경로가 너무 길거나 NUL 문자를 포함한다")
    _require_absolute("현재 디렉터리", current_directory)
    _require_absolute("홈 디렉터리", home_directory)

    steps: list[ResolutionStep] = []
    if path == "~" or path.startswith("~/"):
        location, start, remainder = PurePosixPath(home_directory), "~", path[1:]
        steps.append(ResolutionStep("~", home_directory, f"쉘이 ~를 홈 디렉터리 {home_directory}로 바꾼다"))
    elif path.startswith("~"):
        raise ValueError("~이름 형식(다른 사용자의 홈)은 이 모형에서 다루지 않는다")
    elif path.startswith("/"):
        location, start, remainder = PurePosixPath("/"), "/", path
        steps.append(ResolutionStep("/", "/", "/로 시작하는 절대 경로: 루트에서 출발"))
    else:
        location, start, remainder = PurePosixPath(current_directory), current_directory, path
    for component in remainder.split("/"):
        if component == "":
            continue  # 겹친 / 와 맨 앞 / 는 이름이 없다
        if component == ".":
            explanation = "현재 디렉터리: 그대로"
        elif component == "..":
            explanation = "부모 디렉터리로" if location != PurePosixPath("/") else "/의 부모는 / 자신"
            location = location.parent
        else:
            location = location / component
            explanation = f"{component} 안으로"
        steps.append(ResolutionStep(component, str(location), explanation))
    return Resolution(path, start, tuple(steps))


def format_resolution(resolution: Resolution) -> str:
    lines = [f"경로 {resolution.original_path!r}, 출발 {resolution.starting_directory}"]
    for step in resolution.steps:
        lines.append(f"  {step.component:<12} → {step.directory_after:<28} {step.explanation}")
    lines.append(f"결과: {resolution.absolute_path}")
    return "\n".join(lines)


LECTURE_EXAMPLES = ("notes.txt", "./run.sh", "..", "../..", "~", "~/course/notes.txt", "/etc", "/", "../../../..",
                    "course/./../course//notes.txt")


def run_child_chdir(target_directory: str) -> tuple[str, str, str]:
    """(부모 작업 디렉터리 전, 자식이 바꾼 뒤 본 작업 디렉터리, 부모 작업 디렉터리 후)."""
    before = os.getcwd()
    child_code = "import os, sys; os.chdir(sys.argv[1]); print(os.getcwd())"
    completed = subprocess.run([sys.executable, "-c", child_code, target_directory], capture_output=True, text=True,
                               timeout=CHILD_TIMEOUT_SECONDS, check=True)
    return before, completed.stdout.strip(), os.getcwd()


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="경로 해석과 작업 디렉터리")
    commands = parser.add_subparsers(dest="command_name", required=True)
    resolve_parser = commands.add_parser("resolve")
    resolve_parser.add_argument("path")
    resolve_parser.add_argument("--cwd", default=LECTURE_CURRENT_DIRECTORY)
    resolve_parser.add_argument("--home", default=LECTURE_HOME_DIRECTORY)
    commands.add_parser("lecture")
    commands.add_parser("child-chdir")
    options = parser.parse_args(arguments)

    try:
        if options.command_name == "resolve":
            print(format_resolution(resolve_path(options.path, options.cwd, options.home)))
        elif options.command_name == "lecture":
            print(f"현재 디렉터리 {LECTURE_CURRENT_DIRECTORY}, 홈 {LECTURE_HOME_DIRECTORY}")
            for example in LECTURE_EXAMPLES:
                resolution = resolve_path(example, LECTURE_CURRENT_DIRECTORY, LECTURE_HOME_DIRECTORY)
                print(f"  {example:<32} → {resolution.absolute_path}")
        else:
            with tempfile.TemporaryDirectory() as target:
                before, child_view, after = run_child_chdir(target)
            print(f"부모의 작업 디렉터리 (전) : {before}")
            print(f"자식이 chdir 후 본 위치   : {child_view}")
            print(f"부모의 작업 디렉터리 (후) : {after}")
            print("같다: 작업 디렉터리는 프로세스마다 따로 있다. 그래서 cd는 외부 프로그램이 아니라 쉘 내장 명령이어야 한다"
                  if before == after else "다르다: 예상 밖")
    except (ValueError, subprocess.SubprocessError, OSError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
