"""Lab 4: 메모리 숫자 읽기와 영상 파이프라인의 실제 메모리 (본문 12~15, 17, 18절).

명령:
  system            : 전체 메모리. free와 available의 차이, 파일 캐시, 스왑, 이 프로세스가 속한 cgroup의 메모리 한도
  process [PID]     : 한 프로세스의 VmSize(VSZ), VmRSS(RSS)와 그 구성(익명·파일·공유), VmSwap, PSS
  pipeline          : 카메라 프레임 큐 길이와 전처리 복사본 수를 바꾸며 RSS가 얼마나 늘어나는지 잰다

읽기만 한다. 스왑·overcommit·cgroup 설정은 바꾸지 않고, OOM을 일부러 일으키지 않는다.
pipeline은 사용 가능한 메모리의 절반과 1 GiB 중 작은 값을 넘게 잡지 않는다.
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lab2-demand-paging"))
import demand_paging  # noqa: E402  (Lab 2의 OS별 카운터 읽기를 그대로 쓴다)

BYTES_PER_MEBIBYTE = 1024 * 1024
PROCESS_FILESYSTEM_ROOT = Path("/proc")
CGROUP_ROOT = Path("/sys/fs/cgroup")
NOT_REPORTED = "보고되지 않음"
MAX_PIPELINE_BYTES = 1024 * BYTES_PER_MEBIBYTE
MAX_SHARE_OF_AVAILABLE = 0.5
MAX_QUEUE_LENGTH = 256
MAX_COPIES = 8
MAX_FRAME_SIDE = 4096
BYTES_PER_PIXEL = 3  # 8비트 RGB

MEMINFO_KEYS = ("MemTotal", "MemFree", "MemAvailable", "Buffers", "Cached", "SReclaimable", "Shmem",
                "SwapTotal", "SwapFree")
STATUS_KEYS = ("VmSize", "VmRSS", "RssAnon", "RssFile", "RssShmem", "VmSwap")


def format_mebibytes(byte_count: int | None) -> str:
    return NOT_REPORTED if byte_count is None else f"{byte_count / BYTES_PER_MEBIBYTE:,.1f} MiB"


# --- system ---
@dataclass(frozen=True)
class CgroupMemory:
    path: str
    limit_bytes: int | None  # None = 한도 없음("max")
    current_bytes: int | None


def parse_cgroup_v2_path(cgroup_text: str) -> str | None:
    """/proc/self/cgroup에서 cgroup v2 경로("0::/user.slice/...")를 찾는다. v1만 있으면 None."""
    for line in cgroup_text.splitlines():
        hierarchy, _, rest = line.partition(":")
        controllers, _, path = rest.partition(":")
        if hierarchy == "0" and controllers == "" and path.startswith("/"):
            return path
    return None


def parse_cgroup_limit(text: str) -> int | None:
    value = text.strip()
    if value == "max":
        return None
    if not value.isdigit():
        raise ValueError(f"memory.max 형식이 아니다: {value!r}")
    return int(value)


def read_cgroup_memory(cgroup_root: Path = CGROUP_ROOT) -> CgroupMemory | None:
    cgroup_text = demand_paging.read_kernel_report(PROCESS_FILESYSTEM_ROOT / "self" / "cgroup")
    path = parse_cgroup_v2_path(cgroup_text) if cgroup_text else None
    if path is None:
        return None
    directory = (cgroup_root / path.lstrip("/")).resolve()
    if cgroup_root.resolve() not in (directory, *directory.parents):
        return None  # 경로가 cgroup 루트 밖을 가리키면 읽지 않는다
    # 자기 그룹에 한도가 없으면 위쪽 그룹의 한도가 적용될 수 있다. 가장 가까운 한도를 찾는다
    limit_bytes, current_bytes = None, None
    current_text = demand_paging.read_kernel_report(directory / "memory.current")
    if current_text and current_text.strip().isdigit():
        current_bytes = int(current_text.strip())
    for candidate in (directory, *directory.parents):
        if cgroup_root.resolve() not in (candidate, *candidate.parents):
            break
        limit_text = demand_paging.read_kernel_report(candidate / "memory.max")
        if limit_text is not None:
            limit = parse_cgroup_limit(limit_text)
            if limit is not None:
                limit_bytes = limit if limit_bytes is None else min(limit_bytes, limit)
    return CgroupMemory(path, limit_bytes, current_bytes)


def format_system_report(meminfo: Mapping[str, int], cgroup: CgroupMemory | None) -> str:
    def field(key: str) -> int | None:
        return meminfo.get(key)

    cache = None
    if field("Cached") is not None and field("Buffers") is not None:
        cache = field("Cached") + field("Buffers") + (field("SReclaimable") or 0)
    swap_used = None
    if field("SwapTotal") is not None and field("SwapFree") is not None:
        swap_used = field("SwapTotal") - field("SwapFree")
    lines = [f"전체 RAM              {format_mebibytes(field('MemTotal'))}",
             f"free (아무도 안 씀)   {format_mebibytes(field('MemFree'))}",
             f"buff/cache (회수 가능한 몫이 많다) {format_mebibytes(cache)}",
             f"available (새 프로그램이 쓸 수 있다는 추정) {format_mebibytes(field('MemAvailable'))}",
             f"스왑 전체 / 사용     {format_mebibytes(field('SwapTotal'))} / {format_mebibytes(swap_used)}"]
    if field("MemFree") is not None and field("MemAvailable") is not None:
        lines.append(f"→ available − free = {format_mebibytes(field('MemAvailable') - field('MemFree'))}: "
                     "free만 보면 놓치는, 회수해서 쓸 수 있는 메모리")
    if cgroup is None:
        lines.append(f"cgroup v2 메모리 한도: {NOT_REPORTED}")
    else:
        limit = "없음 (max)" if cgroup.limit_bytes is None else format_mebibytes(cgroup.limit_bytes)
        lines.append(f"cgroup {cgroup.path}: 한도 {limit}, 현재 {format_mebibytes(cgroup.current_bytes)}")
        if cgroup.limit_bytes is not None and field("MemAvailable") is not None and \
                cgroup.limit_bytes < field("MemAvailable"):
            lines.append("→ 이 그룹의 한도가 시스템 available보다 작다: RAM이 남아도 이 그룹에서 OOM이 날 수 있다")
    return "\n".join(lines)


def run_system_report() -> str:
    if sys.platform == "win32":
        status = demand_paging._windows_memory_status()
        return "\n".join([
            f"전체 RAM                {format_mebibytes(status.ullTotalPhys)}",
            f"사용 가능 (ullAvailPhys) {format_mebibytes(status.ullAvailPhys)}  ← 대기(standby) 캐시를 포함한다",
            f"커밋 한도 / 남은 커밋   {format_mebibytes(status.ullTotalPageFile)} / {format_mebibytes(status.ullAvailPageFile)}",
            "Windows는 free와 available을 따로 주지 않는다. 작업 관리자 → 성능 → 메모리의 '사용 가능', '캐시됨'을 함께 본다",
        ])
    meminfo_text = demand_paging.read_kernel_report(PROCESS_FILESYSTEM_ROOT / "meminfo")
    if meminfo_text is None:
        raise OSError("/proc/meminfo를 읽을 수 없다")
    return format_system_report(demand_paging.parse_kibibyte_fields(meminfo_text, MEMINFO_KEYS), read_cgroup_memory())


# --- process ---
def parse_pss_bytes(smaps_rollup_text: str) -> int | None:
    return demand_paging.parse_kibibyte_fields(smaps_rollup_text, ("Pss",)).get("Pss")


def format_process_report(process_id: int, status_fields: Mapping[str, int], pss_bytes: int | None) -> str:
    lines = [f"PID {process_id}"]
    for key, meaning in (("VmSize", "가상 주소 공간 (VSZ)"), ("VmRSS", "RAM에 상주 (RSS)"),
                         ("RssAnon", "  └ 익명 (Heap, Stack)"), ("RssFile", "  └ 파일 매핑 (코드, 라이브러리)"),
                         ("RssShmem", "  └ 공유 메모리"), ("VmSwap", "스왑으로 나간 양")):
        lines.append(f"{key:<9}{format_mebibytes(status_fields.get(key)):>14}  {meaning}")
    lines.append(f"{'Pss':<9}{format_mebibytes(pss_bytes):>14}  공유 페이지를 나눠 계산한 몫 (smaps_rollup)")
    if "VmSize" in status_fields and "VmRSS" in status_fields and status_fields["VmRSS"] > 0:
        lines.append(f"→ VSZ는 RSS의 {status_fields['VmSize'] / status_fields['VmRSS']:.1f}배")
    return "\n".join(lines)


def run_process_report(process_id: int) -> str:
    if sys.platform == "win32":
        if process_id != os.getpid():
            raise OSError("Windows에서는 이 프로그램 자신만 본다. 다른 프로세스는 작업 관리자 → 세부 정보를 쓴다")
        counters = demand_paging.read_counters()
        return format_process_report(process_id, {"VmSize": counters.virtual_bytes, "VmRSS": counters.resident_bytes},
                                     None)
    status_text = demand_paging.read_kernel_report(PROCESS_FILESYSTEM_ROOT / str(process_id) / "status")
    if status_text is None:
        raise OSError(f"PID {process_id}의 status를 읽을 수 없다 (없는 PID이거나 권한 없음)")
    smaps_text = demand_paging.read_kernel_report(PROCESS_FILESYSTEM_ROOT / str(process_id) / "smaps_rollup")
    return format_process_report(process_id, demand_paging.parse_kibibyte_fields(status_text, STATUS_KEYS),
                                 parse_pss_bytes(smaps_text) if smaps_text else None)


# --- pipeline ---
@dataclass(frozen=True)
class PipelineShape:
    frame_width: int
    frame_height: int
    queue_length: int
    preprocessing_copies: int  # 프레임마다 만드는 전처리 결과(크기 변경·색 변환 등)의 수

    @property
    def frame_bytes(self) -> int:
        return self.frame_width * self.frame_height * BYTES_PER_PIXEL

    @property
    def expected_bytes(self) -> int:
        return self.queue_length * (1 + self.preprocessing_copies) * self.frame_bytes


@dataclass(frozen=True)
class PipelineMeasurement:
    shape: PipelineShape
    resident_increase_bytes: int


def check_pipeline_budget(total_bytes: int, available_bytes: int | None) -> None:
    budget = MAX_PIPELINE_BYTES
    if available_bytes is not None:
        budget = min(budget, int(available_bytes * MAX_SHARE_OF_AVAILABLE))
    if total_bytes > budget:
        raise ValueError(f"필요 {format_mebibytes(total_bytes)} > 허용 {format_mebibytes(budget)}")


def measure_pipeline(shape: PipelineShape) -> PipelineMeasurement:
    """큐에 프레임을 채우고 프레임마다 전처리 복사본을 만든 상태의 RSS 증가를 잰다. 끝나면 모두 놓는다."""
    before = demand_paging.read_counters().resident_bytes
    held: list[bytearray] = []
    try:
        for frame_index in range(shape.queue_length):
            frame = bytearray(shape.frame_bytes)  # 카메라가 채운 프레임이라고 본다
            frame[0] = frame_index % 256
            held.append(frame)
            for _ in range(shape.preprocessing_copies):
                held.append(bytearray(frame))  # 복사 = 새 메모리
        after = demand_paging.read_counters().resident_bytes
    finally:
        held.clear()
    return PipelineMeasurement(shape, after - before)


def format_pipeline(measurements: Sequence[PipelineMeasurement]) -> str:
    first = measurements[0].shape
    lines = [f"프레임 {first.frame_width}×{first.frame_height} RGB = {format_mebibytes(first.frame_bytes)}, "
             f"전처리 복사본 {first.preprocessing_copies}개",
             f"{'큐 길이':>8}{'계산값':>14}{'RSS 증가':>14}"]
    for measurement in measurements:
        lines.append(f"{measurement.shape.queue_length:>8}{format_mebibytes(measurement.shape.expected_bytes):>14}"
                     f"{format_mebibytes(measurement.resident_increase_bytes):>14}")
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


def parse_queue_lengths(text: str) -> list[int]:
    parse_one = bounded_integer(1, MAX_QUEUE_LENGTH)
    lengths = [parse_one(part.strip()) for part in text.split(",") if part.strip()]
    if not lengths or len(lengths) > 10:
        raise argparse.ArgumentTypeError("큐 길이 1~10개")
    return lengths


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="메모리 숫자 읽기, 파이프라인 메모리")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("system")
    process_parser = commands.add_parser("process")
    process_parser.add_argument("process_id", nargs="?", type=bounded_integer(1, 2**22), default=os.getpid())
    pipeline_parser = commands.add_parser("pipeline")
    pipeline_parser.add_argument("--width", type=bounded_integer(16, MAX_FRAME_SIDE), default=640)
    pipeline_parser.add_argument("--height", type=bounded_integer(16, MAX_FRAME_SIDE), default=480)
    pipeline_parser.add_argument("--queue-lengths", type=parse_queue_lengths, default=[1, 4, 16, 64])
    pipeline_parser.add_argument("--copies", type=bounded_integer(0, MAX_COPIES), default=2)
    options = parser.parse_args(arguments)

    try:
        if options.command_name == "system":
            print(run_system_report())
        elif options.command_name == "process":
            print(run_process_report(options.process_id))
        else:
            shapes = [PipelineShape(options.width, options.height, length, options.copies)
                      for length in options.queue_lengths]
            check_pipeline_budget(max(shape.expected_bytes for shape in shapes), demand_paging.read_available_bytes())
            print(format_pipeline([measure_pipeline(shape) for shape in shapes]))
    except (OSError, ValueError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
