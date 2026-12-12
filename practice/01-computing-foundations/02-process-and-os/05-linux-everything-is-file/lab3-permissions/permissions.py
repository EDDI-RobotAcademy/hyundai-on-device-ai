"""Lab 3: rwx 권한은 어떻게 판단되는가 — 숫자·문자 변환, chmod, 접근 판단 모형 (본문 11~15절).

명령:
  convert 755 | convert rwxr-xr--        : 숫자 ↔ 문자열
  chmod MODE EXPRESSION                    : 예) chmod 644 u+x,go-r → 결과 모드
  scenarios                                : 본문의 상황을 모형으로 판단 (소유자·그룹·기타, 디렉터리 x, 삭제와 sticky bit)

접근 판단 모형은 전통적인 Unix 규칙만 다룬다.
  1. root(UID 0)는 읽기·쓰기 검사를 통과한다. 실행은 x가 하나라도 있어야 한다(디렉터리 탐색은 통과).
  2. 그 외에는 **한 범주만** 고른다: 소유자이면 소유자 비트, 아니고 그룹에 속하면 그룹 비트, 아니면 기타 비트.
     (소유자 비트가 그룹 비트보다 좁으면 소유자가 오히려 거부될 수 있다)
  3. 경로를 따라갈 때는 지나가는 모든 디렉터리에 x(탐색)가 필요하다.
  4. 삭제·이름 변경은 파일이 아니라 **부모 디렉터리**의 w와 x로 판단한다. sticky bit(t)가 있으면
     파일 소유자·디렉터리 소유자·root만 지울 수 있다.
ACL, capabilities, SELinux/AppArmor, 읽기 전용 마운트는 다루지 않는다 (본문 11절 예외).
"""

from __future__ import annotations

import argparse
import re
import stat
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Sequence

PERMISSION_BITS = 0o777
SPECIAL_BITS = 0o7000
STICKY_BIT = stat.S_ISVTX
ROOT_USER_ID = 0
SYMBOLIC_CLAUSE = re.compile(r"^([ugoa]*)([+\-=])([rwx]*)$")
CLASS_SHIFTS = {"u": 6, "g": 3, "o": 0}
PERMISSION_VALUES = {"r": 4, "w": 2, "x": 1}


class FileKind(Enum):
    REGULAR = "-"
    DIRECTORY = "d"
    SYMBOLIC_LINK = "l"
    CHARACTER_DEVICE = "c"


class Operation(Enum):
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"   # 파일 실행 / 디렉터리 탐색
    LIST = "list"         # 디렉터리 이름 목록 (ls)
    DELETE = "delete"     # 디렉터리 안의 항목 삭제


@dataclass(frozen=True)
class Identity:
    user_name: str
    user_id: int
    group_ids: frozenset[int]


@dataclass(frozen=True)
class FileNode:
    name: str
    kind: FileKind
    mode: int
    owner_user_id: int
    owner_group_id: int


@dataclass(frozen=True)
class AccessDecision:
    allowed: bool
    reason: str


# --- 변환 ---
def parse_octal_mode(text: str) -> int:
    """'755', '0644', '1777' → 정수. 3~4자리 8진수만."""
    if not re.fullmatch(r"[0-7]{3,4}", text):
        raise ValueError(f"3~4자리 8진수가 아니다: {text!r}")
    return int(text, 8)


def format_permission_string(mode: int) -> str:
    """하위 9비트 + 특수 비트 → 'rwxr-xr-x' (sticky면 마지막이 t/T)."""
    characters = []
    for shift in (6, 3, 0):
        bits = (mode >> shift) & 0o7
        characters += ["r" if bits & 4 else "-", "w" if bits & 2 else "-", "x" if bits & 1 else "-"]
    if mode & STICKY_BIT:
        characters[8] = "t" if characters[8] == "x" else "T"
    return "".join(characters)


def parse_permission_string(text: str) -> int:
    """'rwxr-xr--' 또는 '-rwxr-xr--' → 정수 (특수 비트는 다루지 않는다)."""
    if len(text) == 10 and text[0] in "-dl":
        text = text[1:]
    if not re.fullmatch(r"([r-][w-][x-]){3}", text):
        raise ValueError(f"rwx 아홉 글자가 아니다: {text!r}")
    mode = 0
    for index, character in enumerate(text):
        if character != "-":
            mode |= 1 << (8 - index)
    return mode


def apply_symbolic_mode(mode: int, expression: str) -> int:
    """chmod의 문자 표현 'u+x,go-w,a=r'을 적용한다. 범주를 생략하면 a로 본다(umask는 무시)."""
    if not expression:
        raise ValueError("빈 표현")
    result = mode
    for clause in expression.split(","):
        match = SYMBOLIC_CLAUSE.match(clause)
        if not match:
            raise ValueError(f"chmod 표현이 아니다: {clause!r}")
        classes, operator, permissions = match.groups()
        classes = "ugo" if classes in ("", "a") or "a" in classes else classes
        value = sum(PERMISSION_VALUES[permission] for permission in set(permissions))
        for permission_class in set(classes):
            shift = CLASS_SHIFTS[permission_class]
            if operator == "+":
                result |= value << shift
            elif operator == "-":
                result &= ~(value << shift)
            else:
                result = (result & ~(0o7 << shift)) | (value << shift)
    return result


# --- 접근 판단 ---
def _class_bits(identity: Identity, node: FileNode) -> tuple[int, str]:
    if identity.user_id == node.owner_user_id:
        return (node.mode >> 6) & 0o7, "소유자"
    if node.owner_group_id in identity.group_ids:
        return (node.mode >> 3) & 0o7, "그룹"
    return node.mode & 0o7, "기타 사용자"


def check_access(identity: Identity, node: FileNode, operation: Operation) -> AccessDecision:
    """한 객체에 대한 한 동작. DELETE는 check_delete를 쓴다."""
    if operation is Operation.DELETE:
        raise ValueError("삭제는 check_delete로 부모 디렉터리와 함께 판단한다")
    if operation is Operation.LIST and node.kind is not FileKind.DIRECTORY:
        raise ValueError("목록은 디렉터리에만")
    needed = {Operation.READ: 4, Operation.LIST: 4, Operation.WRITE: 2, Operation.EXECUTE: 1}[operation]
    if identity.user_id == ROOT_USER_ID:
        if operation is Operation.EXECUTE and node.kind is FileKind.REGULAR and not node.mode & 0o111:
            return AccessDecision(False, "root라도 x가 하나도 없는 파일은 실행할 수 없다")
        return AccessDecision(True, "root: 권한 비트 검사를 통과")
    bits, class_name = _class_bits(identity, node)
    allowed = bool(bits & needed)
    meaning = {Operation.EXECUTE: "탐색(x)" if node.kind is FileKind.DIRECTORY else "실행(x)",
               Operation.LIST: "목록(r)", Operation.READ: "읽기(r)", Operation.WRITE: "쓰기(w)"}[operation]
    return AccessDecision(allowed, f"{node.name}: {class_name} 범주 {_bits_text(bits)}"
                                   f"에 {meaning} {'있음' if allowed else '없음'}")


def _bits_text(bits: int) -> str:
    return ("r" if bits & 4 else "-") + ("w" if bits & 2 else "-") + ("x" if bits & 1 else "-")


def check_path_access(identity: Identity, directories: Sequence[FileNode], target: FileNode,
                      operation: Operation) -> AccessDecision:
    """/부터 대상의 부모까지 directories를 차례로 지나간 뒤 target에 operation."""
    for directory in directories:
        if directory.kind is not FileKind.DIRECTORY:
            raise ValueError(f"{directory.name}는 디렉터리가 아니다")
        passage = check_access(identity, directory, Operation.EXECUTE)
        if not passage.allowed:
            return AccessDecision(False, f"경로 탐색 실패 → {passage.reason}")
    return check_access(identity, target, operation)


def check_delete(identity: Identity, parent: FileNode, target: FileNode) -> AccessDecision:
    if parent.kind is not FileKind.DIRECTORY:
        raise ValueError("부모는 디렉터리여야 한다")
    if identity.user_id == ROOT_USER_ID:
        return AccessDecision(True, "root: 삭제 가능")
    for operation in (Operation.WRITE, Operation.EXECUTE):
        decision = check_access(identity, parent, operation)
        if not decision.allowed:
            return AccessDecision(False, f"부모 디렉터리 {decision.reason} (파일 자신의 w와는 무관)")
    if parent.mode & STICKY_BIT and identity.user_id not in (target.owner_user_id, parent.owner_user_id):
        return AccessDecision(False, f"{parent.name}에 sticky bit(t): 남의 파일은 지울 수 없다")
    return AccessDecision(True, f"부모 디렉터리 {parent.name}에 w와 x가 있다")


# --- 본문 상황 ---
STUDENT = Identity("student", 1000, frozenset({1000, 44}))   # 44 = video 그룹 (Raspberry Pi OS 관례)
GUEST = Identity("guest", 1001, frozenset({1001}))
ROOT = Identity("root", 0, frozenset({0}))
ROOT_DIRECTORY = FileNode("/", FileKind.DIRECTORY, 0o755, 0, 0)
HOME_DIRECTORY = FileNode("/home", FileKind.DIRECTORY, 0o755, 0, 0)
STUDENT_HOME = FileNode("/home/student", FileKind.DIRECTORY, 0o750, 1000, 1000)
TEMPORARY_DIRECTORY = FileNode("/tmp", FileKind.DIRECTORY, 0o1777, 0, 0)


def run_scenarios() -> list[tuple[str, AccessDecision]]:
    notes = FileNode("notes.txt", FileKind.REGULAR, 0o644, 1000, 1000)
    script = FileNode("hello.sh", FileKind.REGULAR, 0o644, 1000, 1000)
    executable_script = FileNode("hello.sh", FileKind.REGULAR, apply_symbolic_mode(0o644, "u+x"), 1000, 1000)
    list_only = FileNode("list-only", FileKind.DIRECTORY, 0o400, 1000, 1000)  # 소유자 r--
    owner_narrower = FileNode("report.txt", FileKind.REGULAR, 0o070, 1000, 1000)
    guest_file_in_temporary_directory = FileNode("guest.tmp", FileKind.REGULAR, 0o666, 1001, 1001)
    camera = FileNode("/dev/video0", FileKind.CHARACTER_DEVICE, 0o660, 0, 44)
    shadow = FileNode("/etc/shadow", FileKind.REGULAR, 0o640, 0, 42)
    path = (ROOT_DIRECTORY, HOME_DIRECTORY, STUDENT_HOME)
    return [
        ("student가 ~/notes.txt(644) 읽기", check_path_access(STUDENT, path, notes, Operation.READ)),
        ("guest가 /home/student/notes.txt 읽기 (홈 750)", check_path_access(GUEST, path, notes, Operation.READ)),
        ("student가 hello.sh(644) 실행", check_access(STUDENT, script, Operation.EXECUTE)),
        ("chmod u+x 뒤 실행", check_access(STUDENT, executable_script, Operation.EXECUTE)),
        ("r--인 디렉터리 목록 보기 (ls)", check_access(STUDENT, list_only, Operation.LIST)),
        ("r--인 디렉터리 안으로 들어가기 (cd, cat 안쪽 파일)", check_access(STUDENT, list_only, Operation.EXECUTE)),
        ("모드 070 파일을 그 소유자가 읽기", check_access(STUDENT, owner_narrower, Operation.READ)),
        ("student가 /tmp의 guest 파일(666) 삭제", check_delete(STUDENT, TEMPORARY_DIRECTORY, guest_file_in_temporary_directory)),
        ("student가 /dev/video0(660, video 그룹) 읽기", check_access(STUDENT, camera, Operation.READ)),
        ("guest가 /dev/video0 읽기", check_access(GUEST, camera, Operation.READ)),
        ("student가 /etc/shadow(640) 읽기", check_access(STUDENT, shadow, Operation.READ)),
        ("root가 /etc/shadow 읽기", check_access(ROOT, shadow, Operation.READ)),
        ("root가 x 없는 hello.sh 실행", check_access(ROOT, script, Operation.EXECUTE)),
    ]


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="rwx 권한 모형")
    commands = parser.add_subparsers(dest="command_name", required=True)
    convert_parser = commands.add_parser("convert")
    convert_parser.add_argument("mode_text")
    chmod_parser = commands.add_parser("chmod")
    chmod_parser.add_argument("mode_text")
    chmod_parser.add_argument("expression")
    commands.add_parser("scenarios")
    options = parser.parse_args(arguments)

    try:
        if options.command_name == "convert":
            if options.mode_text[0].isdigit():
                mode = parse_octal_mode(options.mode_text)
                print(f"{options.mode_text} → {format_permission_string(mode)}")
                for name, shift in (("소유자", 6), ("그룹", 3), ("기타", 0)):
                    bits = (mode >> shift) & 0o7
                    parts = "+".join(str(value) for value in (4, 2, 1) if bits & value) or "0"
                    print(f"  {name:<4} {bits} = {parts:<7} {_bits_text(bits)}")
            else:
                print(f"{options.mode_text} → {parse_permission_string(options.mode_text):03o}")
        elif options.command_name == "chmod":
            before = parse_octal_mode(options.mode_text)
            after = apply_symbolic_mode(before, options.expression)
            print(f"{before:03o} {format_permission_string(before)} --{options.expression}--> "
                  f"{after:03o} {format_permission_string(after)}")
        else:
            for description, decision in run_scenarios():
                print(f"{'허용' if decision.allowed else '거부'}  {description:<44} {decision.reason}")
    except ValueError as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
