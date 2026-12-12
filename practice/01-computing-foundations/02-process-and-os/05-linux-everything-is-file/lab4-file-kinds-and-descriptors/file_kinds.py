"""Lab 4: 같은 "파일"이라도 정체가 다르다 — 파일 종류, 가상 파일, 파일 디스크립터, 장치 권한 (본문 01, 16~20절).

명령:
  inspect [PATH ...]  : 종류(일반·디렉터리·링크·문자 장치·블록 장치·FIFO·소켓), 권한, 소유자, 크기, inode,
                        그리고 일반 파일이면 **stat이 말하는 크기와 실제로 읽힌 바이트 수**를 비교한다
                        (/proc 파일은 크기 0이라고 말하지만 읽으면 내용이 나온다)
  fds                 : 파일을 열 때 받는 번호(파일 디스크립터)를 관찰한다. 닫은 번호는 다시 쓰인다
  devices             : 카메라·GPIO·I2C·SPI 장치 파일의 권한과 그룹, 현재 사용자가 열 수 있는지 (열지는 않는다)

모두 읽기만 한다. 장치 파일은 열지 않고 stat과 os.access만 쓴다. 일반 파일은 64 KiB까지만 읽는다.
"""

from __future__ import annotations

import argparse
import glob
import os
import stat
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

MAX_READ_BYTES = 64 * 1024
NOT_REPORTED = "보고되지 않음"
DEFAULT_PATHS = ("/", "/root", "/home", "/bin", "/etc/os-release", "/proc/meminfo", "/proc/self/status",
                 "/sys/class", "/dev/null", "/dev/tty", "/tmp")
DEVICE_PATTERNS = ("/dev/video*", "/dev/media*", "/dev/gpiochip*", "/dev/i2c-*", "/dev/spidev*", "/dev/ttyAMA*",
                   "/dev/ttyUSB*")
FILE_DESCRIPTOR_DIRECTORY = Path("/proc/self/fd")

KIND_NAMES = ((stat.S_ISLNK, "심볼릭 링크"), (stat.S_ISDIR, "디렉터리"), (stat.S_ISREG, "일반 파일"),
              (stat.S_ISCHR, "문자 장치"), (stat.S_ISBLK, "블록 장치"), (stat.S_ISFIFO, "FIFO(파이프)"),
              (stat.S_ISSOCK, "소켓"))


@dataclass(frozen=True)
class FileDescription:
    path: str
    kind: str
    mode_text: str
    owner: str
    group: str
    size_bytes: int
    inode: int
    link_count: int
    link_target: str | None
    readable_bytes: int | None   # 일반 파일을 실제로 읽은 바이트 (최대 MAX_READ_BYTES, 못 읽으면 None)
    read_note: str


def classify_mode(mode: int) -> str:
    return next((name for predicate, name in KIND_NAMES if predicate(mode)), "알 수 없음")


def _user_name(user_id: int) -> str:
    try:
        import pwd
        return pwd.getpwuid(user_id).pw_name
    except (ImportError, KeyError):
        return str(user_id)


def _group_name(group_id: int) -> str:
    try:
        import grp
        return grp.getgrgid(group_id).gr_name
    except (ImportError, KeyError):
        return str(group_id)


def _measure_readable_bytes(path: str) -> tuple[int | None, str]:
    try:
        with open(path, "rb") as regular_file:
            content = regular_file.read(MAX_READ_BYTES + 1)
    except OSError as error:
        return None, f"읽기 실패: {error.strerror}"
    if len(content) > MAX_READ_BYTES:
        return MAX_READ_BYTES, f"{MAX_READ_BYTES} 바이트 이상 (여기까지만 읽음)"
    return len(content), "끝까지 읽음"


def describe_path(path: str) -> FileDescription:
    """심볼릭 링크는 따라가지 않고 링크 자체를 설명한다 (lstat)."""
    status = os.lstat(path)
    link_target = os.readlink(path) if stat.S_ISLNK(status.st_mode) else None
    readable_bytes, read_note = None, "일반 파일이 아니라 읽지 않음"
    if stat.S_ISREG(status.st_mode):
        readable_bytes, read_note = _measure_readable_bytes(path)
    return FileDescription(path, classify_mode(status.st_mode), stat.filemode(status.st_mode),
                           _user_name(status.st_uid), _group_name(status.st_gid), status.st_size, status.st_ino,
                           status.st_nlink, link_target, readable_bytes, read_note)


def is_virtual_file_hint(description: FileDescription) -> bool:
    """stat 크기와 실제 읽힌 크기가 다르면 커널이 그때그때 만들어 주는 내용일 가능성이 크다."""
    if description.readable_bytes is None or description.readable_bytes >= MAX_READ_BYTES:
        return False
    return description.readable_bytes != description.size_bytes


def format_description(description: FileDescription) -> str:
    lines = [f"{description.path}",
             f"  종류 {description.kind}, {description.mode_text}, 소유 {description.owner}:{description.group}, "
             f"inode {description.inode}, 링크 수 {description.link_count}"]
    if description.link_target is not None:
        lines.append(f"  -> {description.link_target}")
    lines.append(f"  stat 크기 {description.size_bytes} 바이트, 실제 읽힘 "
                 f"{NOT_REPORTED if description.readable_bytes is None else description.readable_bytes} ({description.read_note})")
    if is_virtual_file_hint(description):
        lines.append("  → stat 크기와 읽힌 크기가 다르다: 디스크에 저장된 내용이 아니라 커널이 만들어 주는 내용")
    return "\n".join(lines)


# --- fds ---
@dataclass(frozen=True)
class DescriptorObservation:
    first_descriptor: int
    second_descriptor: int
    reopened_descriptor: int
    open_descriptors: dict[int, str] | None  # /proc/self/fd (Linux)


def list_open_descriptors() -> dict[int, str] | None:
    if not FILE_DESCRIPTOR_DIRECTORY.is_dir():
        return None
    descriptors = {}
    for entry in FILE_DESCRIPTOR_DIRECTORY.iterdir():
        try:
            descriptors[int(entry.name)] = os.readlink(entry)
        except (OSError, ValueError):
            continue  # 목록을 읽는 사이 닫힌 번호(디렉터리 자신을 연 번호 등)
    return dict(sorted(descriptors.items()))


def observe_descriptors(directory: Path) -> DescriptorObservation:
    """파일 두 개를 열고, 첫 번째를 닫은 뒤 다시 열어 같은 번호가 돌아오는지 본다. 모든 번호는 닫고 끝낸다."""
    first_path, second_path = directory / "first.txt", directory / "second.txt"
    first_path.write_text("first\n")
    second_path.write_text("second\n")
    first = os.open(first_path, os.O_RDONLY)
    second = os.open(second_path, os.O_RDONLY)
    try:
        open_descriptors = list_open_descriptors()
        os.close(first)
        reopened = os.open(first_path, os.O_RDONLY)
        os.close(reopened)
    finally:
        os.close(second)
    return DescriptorObservation(first, second, reopened, open_descriptors)


def format_descriptors(observation: DescriptorObservation) -> str:
    lines = ["0 stdin, 1 stdout, 2 stderr는 시작할 때부터 열려 있다",
             f"first.txt를 열자 받은 번호: {observation.first_descriptor}",
             f"second.txt를 열자 받은 번호: {observation.second_descriptor}",
             f"first.txt를 닫고 다시 열자: {observation.reopened_descriptor} "
             f"({'비어 있는 가장 작은 번호가 다시 쓰였다' if observation.reopened_descriptor == observation.first_descriptor else '다른 번호'})"]
    if observation.open_descriptors is None:
        lines.append(f"/proc/self/fd: {NOT_REPORTED}")
    else:
        lines.append("/proc/self/fd (두 파일이 열려 있던 순간):")
        lines += [f"  {number:>3} -> {target}" for number, target in observation.open_descriptors.items()]
    return "\n".join(lines)


# --- devices ---
@dataclass(frozen=True)
class DeviceAccess:
    path: str
    mode_text: str
    group: str
    user_in_group: bool
    can_read: bool
    can_write: bool


def inspect_devices(patterns: Sequence[str] = DEVICE_PATTERNS) -> list[DeviceAccess]:
    """장치 파일을 열지 않는다. stat과 os.access(권한 판단만)만 쓴다."""
    current_groups = set(os.getgroups()) | {os.getegid()} if hasattr(os, "getgroups") else set()
    devices = []
    for pattern in patterns:
        for path in sorted(glob.glob(pattern)):
            status = os.stat(path)
            devices.append(DeviceAccess(path, stat.filemode(status.st_mode), _group_name(status.st_gid),
                                        status.st_gid in current_groups, os.access(path, os.R_OK),
                                        os.access(path, os.W_OK)))
    return devices


def format_devices(devices: Sequence[DeviceAccess]) -> str:
    if not devices:
        return ("찾은 장치 파일이 없다 (" + ", ".join(DEVICE_PATTERNS) + "). "
                "장치가 없거나, 드라이버가 없거나, 이 OS에 /dev가 없다")
    lines = [f"{'경로':<20}{'권한':<12}{'그룹':<10}{'내가 그룹에?':<12}{'읽기':<6}쓰기"]
    for device in devices:
        lines.append(f"{device.path:<20}{device.mode_text:<12}{device.group:<10}{'예' if device.user_in_group else '아니오':<12}"
                     f"{'가능' if device.can_read else '불가':<6}{'가능' if device.can_write else '불가'}")
    return "\n".join(lines)


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="파일 종류, 파일 디스크립터, 장치 권한")
    commands = parser.add_subparsers(dest="command_name", required=True)
    inspect_parser = commands.add_parser("inspect")
    inspect_parser.add_argument("paths", nargs="*")
    commands.add_parser("fds")
    commands.add_parser("devices")
    options = parser.parse_args(arguments)

    if options.command_name == "inspect":
        status = 0
        for path in options.paths or DEFAULT_PATHS:
            try:
                print(format_description(describe_path(path)))
            except OSError as error:
                print(f"{path}\n  {NOT_REPORTED}: {error.strerror}")
                status = 1 if options.paths else status  # 기본 목록은 OS마다 없는 경로가 있다
        return status
    if options.command_name == "fds":
        with tempfile.TemporaryDirectory() as folder:
            print(format_descriptors(observe_descriptors(Path(folder))))
        return 0
    print(format_devices(inspect_devices()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
