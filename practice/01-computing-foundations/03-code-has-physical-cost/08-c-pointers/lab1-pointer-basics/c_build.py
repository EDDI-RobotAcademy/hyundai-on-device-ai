"""C 컴파일러를 찾아 빌드하고 실행하는 작은 도구 (모듈 3 · 8차시 Lab 1~4 공용).

Lab의 예측 도구(`pointer_lab.py` 등)와 단위 테스트가 이 모듈로 C 코드를 빌드한다.
학습자는 이 파일을 고치지 않는다. 직접 빌드할 때는 각 Lab의 Makefile을 쓴다.

컴파일러는 다음 순서로 고른다: 명령의 --compiler 값 → 환경 변수 CC → gcc → clang → cc.
컴파일러의 메시지를 영어로 받도록 LC_ALL=C로 실행한다 (메시지를 해석하는 코드가 있기 때문이다).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

COMPILER_CANDIDATES = ("gcc", "clang", "cc")
STANDARD_FLAGS = ("-std=c11", "-Wall", "-Wextra", "-Wpedantic", "-g")   # 본문 17절의 경고 옵션
BUILD_TIMEOUT_S = 60
RUN_TIMEOUT_S = 10
TIMEOUT_EXIT_CODE = -1                              # run_exercise_checker가 시간 초과를 알리는 값
SUPPORT_FOLDER = Path(__file__).resolve().parent     # 점검 틀(exercise_check.c)이 있는 Lab 1 폴더
# 점검기가 malloc·free 호출을 세기 위한 링커 옵션 (GNU ld, lld). macOS의 ld는 지원하지 않는다.
ALLOCATION_WRAP_FLAGS = ("-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free",)


@dataclass(frozen=True)
class BuildResult:
    succeeded: bool
    diagnostics: str          # 컴파일러가 출력한 경고·오류 원문


def find_compiler(preferred: str | None = None) -> str | None:
    """사용할 C 컴파일러의 실행 파일 경로. 찾지 못하면 None."""
    candidates = [preferred] if preferred else [os.environ.get("CC", ""), *COMPILER_CANDIDATES]
    for candidate in candidates:
        if candidate:
            found = shutil.which(candidate)
            if found:
                return found
    return None


def executable_path(folder: Path, name: str) -> Path:
    return folder / (name + (".exe" if sys.platform == "win32" else ""))


def compiler_environment() -> dict[str, str]:
    return dict(os.environ, LC_ALL="C", LANG="C")


def build_program(compiler: str, sources: Sequence[Path], output: Path,
                  extra_flags: Sequence[str] = ()) -> BuildResult:
    """sources를 빌드해 output 실행 파일을 만든다. 성공 여부와 컴파일러 메시지를 돌려준다."""
    command = [compiler, *STANDARD_FLAGS, *extra_flags, *(str(source) for source in sources), "-o", str(output)]
    completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=compiler_environment(), timeout=BUILD_TIMEOUT_S)
    return BuildResult(completed.returncode == 0 and output.exists(), completed.stderr + completed.stdout)


def run_program(executable: Path, arguments: Sequence[str] = (),
                timeout_s: float = RUN_TIMEOUT_S) -> subprocess.CompletedProcess:
    """빌드한 프로그램을 실행한다. 출력은 UTF-8로 읽는다 (소스의 한글 문자열이 UTF-8이다)."""
    return subprocess.run([str(executable), *arguments], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout_s)


@dataclass(frozen=True)
class CheckerRun:
    build: BuildResult
    exit_code: int | None        # 빌드에 실패했으면 None
    output: str


def run_exercise_checker(compiler: str, work_folder: Path, lab_folder: Path, exercise_source: Path,
                         checker_name: str, extra_sources: Sequence[Path] = (),
                         extra_flags: Sequence[str] = ()) -> CheckerRun:
    """연습 파일(exercise_source)을 Lab의 점검기와 함께 work_folder에 빌드해 실행한다 (단위 테스트용).

    exercise_source는 Lab 폴더의 원본이 아니어도 된다 (테스트가 만든 정답·결함 구현).
    헤더는 lab_folder와 Lab 1 폴더(점검 틀)에서 찾는다.
    """
    executable = executable_path(work_folder, checker_name)
    sources = [exercise_source, lab_folder / f"{checker_name}.c", SUPPORT_FOLDER / "exercise_check.c",
               *extra_sources]
    flags = ("-O0", f"-I{lab_folder}", f"-I{SUPPORT_FOLDER}", *extra_flags)
    build = build_program(compiler, sources, executable, flags)
    if not build.succeeded:
        return CheckerRun(build, None, "")
    try:
        completed = run_program(executable)
    except subprocess.TimeoutExpired as expired:     # 끝나지 않는 반복 등. 멈춘 위치를 알 수 있게 출력은 남긴다
        partial = expired.stdout.decode("utf-8", "replace") if isinstance(expired.stdout, bytes) else ""
        return CheckerRun(build, TIMEOUT_EXIT_CODE, partial + "\n(시간 초과)")
    return CheckerRun(build, completed.returncode, completed.stdout)
