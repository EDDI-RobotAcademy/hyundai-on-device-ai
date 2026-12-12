"""Lab 1: 프로그램 파일 하나, 프로세스 여러 개. 운영체제가 기록한 관리 정보 읽기 (본문 01, 02, 04, 05, 09~12, 14, 19절).

명령:
  instances --count 3 : 이 파일(같은 프로그램)을 자식 프로세스로 여러 번 동시에 실행한다.
                        각 자식은 자기 PID·PPID와, 자기 메모리에서 바꾼 값을 보고한다.
  self                : 지금 이 프로세스의 관리 정보 (PCB에 해당하는 정보의 일부)
  inspect PID         : 다른 프로세스의 관리 정보와 스레드별 정보 (TCB에 해당하는 정보의 일부). Linux 전용

Linux에서는 /proc/<PID>/status, /proc/<PID>/task/<TID>/status를 읽는다. 이것은 커널의 task_struct를
그대로 보여 주는 것이 아니라, 커널이 사람이 읽을 수 있게 내보낸 정보의 일부다 (본문 11절).
읽는 항목은 ALLOWED_STATUS_KEYS로 제한한다: 사용자 ID, 명령줄, 작업 폴더처럼 개인정보가 섞일 수 있는 값은 읽지 않는다.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

ALLOWED_STATUS_KEYS = ("Name", "State", "Tgid", "Pid", "PPid", "Threads", "VmRSS",
                       "voluntary_ctxt_switches", "nonvoluntary_ctxt_switches")
TASK_STATUS_KEYS = ("Name", "State", "Pid", "Tgid", "voluntary_ctxt_switches", "nonvoluntary_ctxt_switches")
MAX_STATUS_BYTES = 64 * 1024
MAX_PID = 4_194_304  # Linux pid_max의 상한 (2^22)
MAX_INSTANCES = 8
MAX_TASKS_SHOWN = 64
CHILD_TIMEOUT_SECONDS = 30
CHILD_OVERLAP_SECONDS = 0.5  # 자식들이 동시에 살아 있도록 잠깐 기다린다
CHILD_VALUE_STEP = 100

# 본문 14절의 교육용 상태 모델과 Linux ps/proc 상태 문자의 대응. 일대일이 아니다.
LINUX_STATE_MEANINGS = {
    "R": ("실행 중 또는 실행 대기", "Running / Ready"),
    "S": ("잠자는 중 (깨울 수 있는 대기)", "Waiting"),
    "D": ("잠자는 중 (깨울 수 없는 대기, 주로 I/O)", "Waiting"),
    "T": ("신호로 멈춤", "(교육 모델에 없음)"),
    "t": ("디버거에 의해 멈춤", "(교육 모델에 없음)"),
    "Z": ("좀비: 끝났지만 부모가 아직 회수하지 않음", "Terminated"),
    "X": ("사라지는 중", "Terminated"),
    "I": ("유휴 커널 스레드", "Waiting"),
}

# 자식 프로세스가 바꾸는 값. 각 프로세스는 자기 주소 공간에 이 값의 사본을 가진다.
process_local_value = 0


@dataclass(frozen=True)
class ChildReport:
    marker: int
    pid: int
    ppid: int
    program_name: str
    value_after_change: int


def parse_status_text(status_text: str, allowed_keys: Sequence[str] = ALLOWED_STATUS_KEYS) -> dict[str, str]:
    """'Key:\\tvalue' 줄에서 허용된 키만 골라낸다."""
    fields = {}
    for line in status_text.splitlines():
        key, separator, field_value = line.partition(":")
        if separator and key in allowed_keys:
            fields[key] = " ".join(field_value.split())
    return fields


def describe_linux_state(state_text: str) -> str:
    """'S (sleeping)' 같은 State 값을 교육 모델과 함께 설명한다."""
    code = state_text[:1]
    if code not in LINUX_STATE_MEANINGS:
        return f"{state_text} (표에 없는 상태: man 5 proc 확인)"
    meaning, model_state = LINUX_STATE_MEANINGS[code]
    return f"{code} = {meaning} → 교육 모델: {model_state}"


def read_limited_text(path: Path) -> str:
    with path.open("rb") as status_file:
        content = status_file.read(MAX_STATUS_BYTES + 1)
    if len(content) > MAX_STATUS_BYTES:
        raise ValueError(f"{path}: 예상보다 크다")
    return content.decode("utf-8", errors="replace")


def validate_pid(pid: int) -> int:
    if not 1 <= pid <= MAX_PID:
        raise ValueError(f"PID는 1~{MAX_PID} 범위여야 한다: {pid}")
    return pid


def read_process_view(pid: int, process_filesystem_root: Path = Path("/proc")) -> tuple[dict[str, str], list[dict[str, str]]]:
    """(프로세스 정보, 스레드별 정보 목록). 프로세스가 없으면 FileNotFoundError."""
    process_folder = process_filesystem_root / str(validate_pid(pid))
    process_fields = parse_status_text(read_limited_text(process_folder / "status"))
    task_fields = []
    task_names = sorted((entry.name for entry in (process_folder / "task").iterdir() if entry.name.isdigit()), key=int)
    for task_name in task_names[:MAX_TASKS_SHOWN]:
        try:
            task_fields.append(parse_status_text(read_limited_text(process_folder / "task" / task_name / "status"),
                                                 TASK_STATUS_KEYS))
        except FileNotFoundError:
            continue  # 읽는 사이에 끝난 스레드
    return process_fields, task_fields


def format_process_view(process_fields: dict[str, str], task_fields: Sequence[dict[str, str]]) -> str:
    lines = ["[프로세스: PCB에 해당하는 정보의 일부]"]
    for key in ALLOWED_STATUS_KEYS:
        if key in process_fields:
            suffix = f"   ← {describe_linux_state(process_fields[key])}" if key == "State" else ""
            lines.append(f"  {key:<28}{process_fields[key]}{suffix}")
    lines.append(f"[스레드 {len(task_fields)}개: TCB에 해당하는 정보의 일부]")
    lines.append(f"  {'TID(Pid)':>9} {'Tgid':>8}  {'State':<14} {'자발적 전환':>10} {'비자발적 전환':>12}  Name")
    for task in task_fields:
        lines.append(f"  {task.get('Pid', '?'):>9} {task.get('Tgid', '?'):>8}  {task.get('State', '?'):<14} "
                     f"{task.get('voluntary_ctxt_switches', '?'):>10} {task.get('nonvoluntary_ctxt_switches', '?'):>12}  "
                     f"{task.get('Name', '?')}")
    return "\n".join(lines)


def format_portable_self_view() -> str:
    return "\n".join([
        "[이 프로세스: 운영체제에 관계없이 읽을 수 있는 값]",
        f"  PID                         {os.getpid()}",
        f"  PPID                        {os.getppid()}",
        f"  Python 스레드 수            {threading.active_count()}  (Python이 만든 스레드만. OS 전체 스레드 수와 다를 수 있다)",
        f"  현재 스레드 native ID (TID) {threading.get_native_id()}",
    ])


def run_as_child(marker: int) -> int:
    global process_local_value
    process_local_value = marker * CHILD_VALUE_STEP  # 이 프로세스의 사본만 바뀐다
    time.sleep(CHILD_OVERLAP_SECONDS)
    print(json.dumps({"marker": marker, "pid": os.getpid(), "ppid": os.getppid(),
                      "program_name": Path(sys.executable).name, "value_after_change": process_local_value}))
    return 0


def parse_child_report(output_text: str) -> ChildReport:
    try:
        document = json.loads(output_text.strip().splitlines()[-1])
        return ChildReport(int(document["marker"]), int(document["pid"]), int(document["ppid"]),
                           str(document["program_name"]), int(document["value_after_change"]))
    except (IndexError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"자식 보고를 읽지 못했다: {output_text[:200]!r}") from error


def launch_instances(count: int) -> list[ChildReport]:
    """같은 프로그램(이 파일)을 count개 자식 프로세스로 동시에 실행하고 보고를 모은다."""
    script_path = str(Path(__file__).resolve())
    children = [subprocess.Popen([sys.executable, script_path, "child", str(marker)], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, encoding="utf-8")
                for marker in range(1, count + 1)]
    reports = []
    try:
        for child in children:
            output_text, error_text = child.communicate(timeout=CHILD_TIMEOUT_SECONDS)
            if child.returncode != 0:
                raise RuntimeError(f"자식 실패 (종료 코드 {child.returncode}): {error_text.strip()[:200]}")
            reports.append(parse_child_report(output_text))
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
                child.wait()
    return reports


def format_instances(reports: Sequence[ChildReport]) -> str:
    lines = [f"부모 PID {os.getpid()}, 실행한 프로그램: {Path(sys.executable).name} {Path(__file__).name}",
             f"  {'자식':>4} {'PID':>8} {'PPID':>8} {'PPID=부모?':>10} {'바꾼 값':>8}"]
    for report in reports:
        lines.append(f"  {report.marker:>4} {report.pid:>8} {report.ppid:>8} "
                     f"{'예' if report.ppid == os.getpid() else '아니오':>10} {report.value_after_change:>8}")
    distinct = len({report.pid for report in reports})
    lines.append(f"서로 다른 PID {distinct}개 / 자식 {len(reports)}개. 부모의 process_local_value는 여전히 {process_local_value}")
    if any(report.ppid != os.getpid() for report in reports):
        lines.append("PPID가 부모 PID와 다른 자식이 있다: 부모와 자식 사이에 중간 프로세스가 있다는 뜻이다. "
                     "예: Windows 가상환경(venv)의 python.exe는 실제 인터프리터를 자식으로 다시 실행하는 런처다. "
                     "실행 요청 1번 = 프로세스 1개가 아닐 수 있다")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="프로그램과 프로세스, 관리 정보 읽기")
    commands = parser.add_subparsers(dest="command_name", required=True)
    instances_parser = commands.add_parser("instances", help="같은 프로그램을 여러 프로세스로 실행")
    instances_parser.add_argument("--count", type=int, choices=range(1, MAX_INSTANCES + 1), default=3,
                                  metavar=f"1~{MAX_INSTANCES}")
    commands.add_parser("self", help="이 프로세스의 관리 정보")
    inspect_parser = commands.add_parser("inspect", help="다른 프로세스와 그 스레드 (Linux)")
    inspect_parser.add_argument("pid", type=int)
    child_parser = commands.add_parser("child", help=argparse.SUPPRESS)
    child_parser.add_argument("marker", type=int, choices=range(1, MAX_INSTANCES + 1))
    options = parser.parse_args(arguments)

    if options.command_name == "child":
        return run_as_child(options.marker)
    if options.command_name == "instances":
        try:
            print(format_instances(launch_instances(options.count)))
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
            print(f"오류: {error}", file=sys.stderr)
            return 1
        return 0
    pid = os.getpid() if options.command_name == "self" else options.pid
    if options.command_name == "self":
        print(format_portable_self_view())
    if not Path("/proc").is_dir():
        if options.command_name == "inspect":
            print("inspect는 /proc이 있는 Linux에서만 동작한다", file=sys.stderr)
            return 1
        print("(/proc이 없어 커널 관리 정보는 읽지 않았다: Linux에서 다시 실행한다)")
        return 0
    try:
        print(format_process_view(*read_process_view(pid)))
    except (OSError, ValueError) as error:
        print(f"PID {pid}의 정보를 읽지 못했다: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
