"""Lab 3: read()는 언제 저장장치까지 가는가 (본문 10, 13, 16, 17절).

임시 파일 하나를 만들고 같은 파일을 두 번 읽는다.

  cold : 커널에게 "이 파일의 캐시를 버려도 된다"고 알린 뒤(posix_fadvise DONTNEED) 읽는다 → 실제 저장장치 I/O (경우 B)
  warm : 바로 다시 읽는다 → 대부분 페이지 캐시에서 (경우 A)

각 회차에서 비교하는 값 (Linux):
  read() 호출 수        : 이 프로그램이 부른 시스템 콜 수 (청크 크기로 정해진다)
  /proc/self/io rchar   : read 계열 시스템 콜이 돌려준 바이트 (캐시든 장치든)
  /proc/self/io read_bytes : 실제로 저장장치에서 가져온 바이트 (커널 설정에 따라 0일 수 있다)
  /proc/interrupts 증가 : 그동안 시스템 전체에 들어온 인터럽트 (이 프로그램 때문이라고 단정할 수 없다)

posix_fadvise는 관리자 권한이 필요 없고 **이 파일**의 캐시에만 영향을 준다. 시스템 전체 캐시 비우기
(/proc/sys/vm/drop_caches)는 쓰지 않는다. 임시 파일은 끝나면 지운다.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from interrupt_counters import InterruptDelta, compute_deltas, read_interrupts

NOT_REPORTED = "보고되지 않음"
BYTES_PER_MEBIBYTE = 1024 * 1024
MIN_SIZE_MIB, MAX_SIZE_MIB = 8, 512
MIN_CHUNK_KIB, MAX_CHUNK_KIB = 4, 4096
FREE_SPACE_MARGIN = 2  # 파일 크기의 2배 이상 여유가 있어야 만든다
IO_STATS_PATH = Path("/proc/self/io")
MOUNTS_PATH = Path("/proc/self/mounts")
MEMORY_FILESYSTEMS = {"tmpfs", "ramfs"}
MAX_PROC_FILE_BYTES = 1024 * 1024


@dataclass(frozen=True)
class IoStats:
    returned_bytes: int   # rchar
    read_syscalls: int    # syscr
    storage_bytes: int    # read_bytes


@dataclass(frozen=True)
class ReadPass:
    label: str
    elapsed_seconds: float
    bytes_read: int
    read_calls: int
    digest: str
    io_delta: IoStats | None
    interrupt_deltas: tuple[InterruptDelta, ...] | None

    @property
    def mebibytes_per_second(self) -> float:
        return self.bytes_read / BYTES_PER_MEBIBYTE / self.elapsed_seconds if self.elapsed_seconds > 0 else 0.0


def parse_io_stats(text: str) -> IoStats | None:
    values = {}
    for line in text.splitlines():
        key, separator, field_value = line.partition(":")
        if separator:
            try:
                values[key.strip()] = int(field_value.strip())
            except ValueError:
                return None
    if not {"rchar", "syscr", "read_bytes"} <= values.keys():
        return None
    return IoStats(values["rchar"], values["syscr"], values["read_bytes"])


def read_small_text(path: Path) -> str | None:
    try:
        with path.open("rb") as kernel_report_file:
            content = kernel_report_file.read(MAX_PROC_FILE_BYTES + 1)
    except OSError:
        return None
    if len(content) > MAX_PROC_FILE_BYTES:
        return None
    return content.decode("utf-8", errors="replace")


def read_io_stats() -> IoStats | None:
    text = read_small_text(IO_STATS_PATH)
    return parse_io_stats(text) if text is not None else None


def find_filesystem_type(directory: Path, mounts_text: str) -> str | None:
    """마운트 목록에서 directory를 담은 가장 긴 마운트 지점의 파일 시스템 종류."""
    resolved = str(directory.resolve())
    best_mount_point, best_type = "", None
    for line in mounts_text.splitlines():
        fields = line.split()
        if len(fields) < 3:
            continue
        mount_point = fields[1].replace("\\040", " ")
        inside = resolved == mount_point or resolved.startswith(mount_point.rstrip("/") + "/")
        if inside and len(mount_point) >= len(best_mount_point):
            best_mount_point, best_type = mount_point, fields[2]
    return best_type


def create_test_file(directory: Path, size_bytes: int, chunk_bytes: int) -> Path:
    """size_bytes 크기의 임시 파일을 만들고 저장장치까지 내려보낸다(fsync). 호출자가 지워야 한다."""
    pattern = os.urandom(chunk_bytes)
    file_descriptor, name = tempfile.mkstemp(prefix="lab3-read-", suffix=".bin", dir=directory)
    path = Path(name)
    try:
        with os.fdopen(file_descriptor, "wb") as test_file:
            written = 0
            while written < size_bytes:
                piece = pattern[:min(chunk_bytes, size_bytes - written)]
                test_file.write(piece)
                written += len(piece)
            test_file.flush()
            os.fsync(test_file.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path


def drop_file_cache(path: Path) -> bool:
    """이 파일의 페이지 캐시를 버리도록 커널에 알린다. 지원하지 않으면 False."""
    if not hasattr(os, "posix_fadvise"):
        return False
    file_descriptor = os.open(path, os.O_RDONLY)
    try:
        os.posix_fadvise(file_descriptor, 0, 0, os.POSIX_FADV_DONTNEED)
    finally:
        os.close(file_descriptor)
    return True


def read_whole_file(path: Path, chunk_bytes: int, label: str) -> ReadPass:
    io_before, interrupts_before = read_io_stats(), read_interrupts()
    digest = hashlib.blake2b(digest_size=16)
    bytes_read = read_calls = 0
    file_descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    try:
        start = time.perf_counter()
        while True:
            chunk = os.read(file_descriptor, chunk_bytes)  # read() 시스템 콜 한 번
            read_calls += 1
            if not chunk:
                break
            bytes_read += len(chunk)
            digest.update(chunk)
        elapsed = time.perf_counter() - start
    finally:
        os.close(file_descriptor)
    io_after, interrupts_after = read_io_stats(), read_interrupts()
    io_delta = None
    if io_before is not None and io_after is not None:
        io_delta = IoStats(io_after.returned_bytes - io_before.returned_bytes,
                           io_after.read_syscalls - io_before.read_syscalls,
                           io_after.storage_bytes - io_before.storage_bytes)
    interrupt_deltas = None
    if interrupts_before is not None and interrupts_after is not None:
        interrupt_deltas = tuple(compute_deltas(interrupts_before[1], interrupts_after[1]))
    return ReadPass(label, elapsed, bytes_read, read_calls, digest.hexdigest(), io_delta, interrupt_deltas)


def format_mebibytes(byte_count: int | None) -> str:
    return NOT_REPORTED if byte_count is None else f"{byte_count / BYTES_PER_MEBIBYTE:.1f} MiB"


def format_pass(read_pass: ReadPass) -> str:
    io_delta = read_pass.io_delta
    lines = [f"[{read_pass.label}] {read_pass.elapsed_seconds * 1000:.1f} ms, {read_pass.mebibytes_per_second:.0f} MiB/s, "
             f"read() {read_pass.read_calls}번",
             f"  rchar(돌려받은 바이트)      {format_mebibytes(io_delta.returned_bytes if io_delta else None)}",
             f"  read_bytes(저장장치에서)    {format_mebibytes(io_delta.storage_bytes if io_delta else None)}",
             f"  syscr(read 계열 시스템 콜)  {io_delta.read_syscalls if io_delta else NOT_REPORTED}"]
    if read_pass.interrupt_deltas is None:
        lines.append(f"  인터럽트 증가               {NOT_REPORTED}")
    else:
        total = sum(delta.total for delta in read_pass.interrupt_deltas)
        top = ", ".join(f"{delta.label}({delta.description[-24:].strip()}) +{delta.total}"
                        for delta in read_pass.interrupt_deltas[:3])
        lines.append(f"  인터럽트 증가 (시스템 전체) {total}회. 많이 늘어난 줄: {top or '없음'}")
    return "\n".join(lines)


def bounded_integer(minimum: int, maximum: int):
    def parse(text: str) -> int:
        try:
            parsed = int(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(f"정수가 아니다: {text}") from error
        if not minimum <= parsed <= maximum:
            raise argparse.ArgumentTypeError(f"{minimum}~{maximum}: {text}")
        return parsed
    return parse


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="페이지 캐시 vs 저장장치 읽기")
    parser.add_argument("--size-mib", type=bounded_integer(MIN_SIZE_MIB, MAX_SIZE_MIB), default=64)
    parser.add_argument("--chunk-kib", type=bounded_integer(MIN_CHUNK_KIB, MAX_CHUNK_KIB), default=1024)
    parser.add_argument("--directory", type=Path, default=Path("."), help="임시 파일을 만들 폴더 (저장장치 위)")
    options = parser.parse_args(arguments)

    directory = options.directory
    if not directory.is_dir():
        print(f"폴더가 없다: {directory}", file=sys.stderr)
        return 1
    size_bytes, chunk_bytes = options.size_mib * BYTES_PER_MEBIBYTE, options.chunk_kib * 1024
    if shutil.disk_usage(directory).free < size_bytes * FREE_SPACE_MARGIN:
        print(f"여유 공간이 부족하다 ({options.size_mib} MiB의 {FREE_SPACE_MARGIN}배 필요)", file=sys.stderr)
        return 1
    mounts_text = read_small_text(MOUNTS_PATH)
    filesystem_type = find_filesystem_type(directory, mounts_text) if mounts_text else None
    print(f"파일 {options.size_mib} MiB, 청크 {options.chunk_kib} KiB, 파일 시스템 {filesystem_type or NOT_REPORTED}")
    if filesystem_type in MEMORY_FILESYSTEMS:
        print(f"경고: {filesystem_type}는 메모리 위의 파일 시스템이라 저장장치 I/O가 없다. --directory로 다른 폴더를 고른다")

    path = create_test_file(directory, size_bytes, chunk_bytes)
    try:
        cold = None
        if drop_file_cache(path):
            cold = read_whole_file(path, chunk_bytes, "cold: 캐시를 버린 뒤")
            print(format_pass(cold))
        else:
            print("[cold] NOT RUN: 이 OS에는 posix_fadvise가 없어 파일 캐시를 버릴 수 없다")
        warm = read_whole_file(path, chunk_bytes, "warm: 바로 다시")
        print(format_pass(warm))
        if warm.bytes_read != size_bytes:
            print(f"오류: {size_bytes}바이트 중 {warm.bytes_read}바이트만 읽었다", file=sys.stderr)
            return 1
        if cold is not None and cold.digest != warm.digest:
            print("오류: 두 번 읽은 내용이 다르다", file=sys.stderr)
            return 1
        same_content = "예" if cold is not None else "(cold 없음)"
        print(f"두 번 읽은 내용이 같은가: {same_content} / 결과 해시 {warm.digest[:16]}")
    finally:
        path.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
