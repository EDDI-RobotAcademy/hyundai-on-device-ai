"""ARM 장비의 신원 카드: ISA → CPU 코어 → SoC → 보드를 구분해 보여 준다 (본문 01~04절).

Linux가 보고하는 정보를 읽는다.
- ISA        : 실행 중인 커널의 아키텍처(`uname -m`)와 /proc/cpuinfo의 `CPU architecture`
- CPU 코어   : /proc/cpuinfo의 `CPU implementer`, `CPU part` → 코어 설계 이름
- ISA 확장   : /proc/cpuinfo의 `Features` → 같은 ARMv8 계열 안에서도 달라지는 선택 기능
- SoC, 보드  : /proc/device-tree/compatible, /proc/device-tree/model

다른 장비에서 수집한 파일을 분석할 수도 있다(Windows 실습용): --cpuinfo, --device-model, --compatible.
/proc/cpuinfo의 `Serial` 같은 장비 고유 식별값은 읽지 않고 출력하지도 않는다.

실행 예:
    python3 arm_identity.py                              # 지금 장비
    python3 arm_identity.py compare pi4.txt orin.txt     # 두 장비의 cpuinfo 비교
"""

from __future__ import annotations

import argparse
import platform
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

MAX_INPUT_FILE_BYTES = 1024 * 1024  # cpuinfo, device-tree 파일은 수 KiB다. 큰 파일은 잘못된 입력으로 본다
ARM_IMPLEMENTER_CODE = 0x41

# MIDR_EL1의 PartNum 값 (Arm Ltd. 설계, implementer 0x41). 출처: 각 코어의 Technical Reference Manual.
ARM_CORE_PART_NAMES: dict[int, str] = {
    0xD03: "Cortex-A53",
    0xD04: "Cortex-A35",
    0xD05: "Cortex-A55",
    0xD07: "Cortex-A57",
    0xD08: "Cortex-A72",
    0xD09: "Cortex-A73",
    0xD0A: "Cortex-A75",
    0xD0B: "Cortex-A76",
    0xD0C: "Neoverse-N1",
    0xD0D: "Cortex-A77",
    0xD41: "Cortex-A78",
    0xD42: "Cortex-A78AE",
    0xD44: "Cortex-X1",
    0xD4B: "Cortex-A78C",
}

# Linux AArch64 hwcap 이름 → (처음 등장한 아키텍처 버전, 의미). 표에 없는 이름은 "기타"로 표시한다.
FEATURE_MEANINGS: dict[str, tuple[str, str]] = {
    "fp": ("ARMv8.0", "부동소수점 연산"),
    "asimd": ("ARMv8.0", "NEON SIMD: 여러 데이터에 같은 연산"),
    "crc32": ("ARMv8.0 (선택)", "CRC32 체크섬 명령"),
    "aes": ("ARMv8.0 (선택)", "AES 암호화 명령"),
    "pmull": ("ARMv8.0 (선택)", "다항식 곱셈 (암호화·체크섬)"),
    "sha1": ("ARMv8.0 (선택)", "SHA-1 해시 명령"),
    "sha2": ("ARMv8.0 (선택)", "SHA-256 해시 명령"),
    "atomics": ("ARMv8.1", "LSE 원자 명령: ldadd 등 한 명령으로 원자적 덧셈"),
    "asimdrdm": ("ARMv8.1", "SIMD 반올림 곱셈-누산"),
    "fphp": ("ARMv8.2", "반정밀도(FP16) 부동소수점"),
    "asimdhp": ("ARMv8.2", "반정밀도(FP16) SIMD"),
    "asimddp": ("ARMv8.2 (선택)", "int8 내적(dot product): sdot/udot. 양자화 AI 추론에 쓰인다"),
    "dcpop": ("ARMv8.2", "영구 메모리용 캐시 정리 명령"),
    "lrcpc": ("ARMv8.3", "약한 순서 load-acquire (RCpc)"),
    "jscvt": ("ARMv8.3", "JavaScript 부동소수점 변환"),
    "fcma": ("ARMv8.3", "복소수 곱셈-누산"),
    "ilrcpc": ("ARMv8.4", "RCpc 확장"),
    "uscat": ("ARMv8.4", "정렬되지 않은 원자 접근 완화"),
    "flagm": ("ARMv8.4", "조건 플래그 조작"),
    "paca": ("ARMv8.3", "포인터 인증 (주소)"),
    "pacg": ("ARMv8.3", "포인터 인증 (일반)"),
    "sve": ("ARMv8.2 (선택)", "SVE 가변 길이 SIMD"),
    "i8mm": ("ARMv8.6 (선택)", "int8 행렬 곱"),
    "bf16": ("ARMv8.6 (선택)", "BFloat16 연산"),
    "evtstrm": ("Linux", "타이머 이벤트 스트림 (커널 기능)"),
    "cpuid": ("Linux", "사용자 공간에서 CPU ID 레지스터 읽기 허용"),
}


@dataclass(frozen=True)
class LogicalProcessor:
    """/proc/cpuinfo의 processor 블록 하나."""

    processor_number: int
    implementer_code: int | None
    part_code: int | None
    architecture_field: str | None
    features: frozenset[str]
    model_name: str | None = None  # x86 등 implementer/part 대신 이름을 보고하는 CPU

    @property
    def core_design_name(self) -> str:
        if self.implementer_code is None or self.part_code is None:
            return self.model_name or "보고되지 않음"
        if self.implementer_code == ARM_IMPLEMENTER_CODE and self.part_code in ARM_CORE_PART_NAMES:
            return ARM_CORE_PART_NAMES[self.part_code]
        return f"표에 없음 (implementer 0x{self.implementer_code:02x}, part 0x{self.part_code:03x}) → 제조사 TRM 확인"


@dataclass(frozen=True)
class CoreGroup:
    core_design_name: str
    processor_numbers: tuple[int, ...]


@dataclass(frozen=True)
class DeviceIdentity:
    machine: str
    architecture_fields: tuple[str, ...]
    core_groups: tuple[CoreGroup, ...]
    common_features: frozenset[str]
    compatible_entries: tuple[str, ...]
    device_model: str | None


def _parse_code(field_text: str) -> int:
    return int(field_text, 0)  # "0x41", "0xd08" 같은 표기


def parse_cpuinfo(cpuinfo_text: str) -> list[LogicalProcessor]:
    """processor 블록마다 LogicalProcessor를 만든다. 형식이 틀린 코드 값은 ValueError."""
    processors: list[LogicalProcessor] = []
    block: dict[str, str] = {}

    def finish_block() -> None:
        if "processor" not in block:
            return
        processor_number = int(block["processor"])
        implementer = block.get("CPU implementer")
        part = block.get("CPU part")
        processors.append(LogicalProcessor(
            processor_number=processor_number,
            implementer_code=_parse_code(implementer) if implementer is not None else None,
            part_code=_parse_code(part) if part is not None else None,
            architecture_field=block.get("CPU architecture"),
            features=frozenset(block.get("Features", block.get("flags", "")).split()),
            model_name=block.get("model name"),
        ))

    for line in cpuinfo_text.splitlines():
        if not line.strip():
            finish_block()
            block = {}
            continue
        key, separator, field_value = line.partition(":")
        if not separator:
            continue
        key = key.strip()
        if key == "processor" and "processor" in block:
            finish_block()  # 빈 줄 없이 다음 processor가 시작된 경우
            block = {}
        block[key] = field_value.strip()
    finish_block()
    return processors


def parse_compatible(compatible_bytes: bytes) -> tuple[str, ...]:
    """device-tree compatible은 NUL로 구분된 문자열 목록이다. 앞쪽이 보드, 뒤쪽이 SoC인 경우가 많다."""
    return tuple(entry for entry in compatible_bytes.decode("utf-8", errors="replace").split("\0") if entry)


def parse_device_model(model_bytes: bytes) -> str:
    return model_bytes.decode("utf-8", errors="replace").rstrip("\0").strip()


def summarize_identity(processors: Sequence[LogicalProcessor], machine: str,
                       compatible_entries: tuple[str, ...], device_model: str | None) -> DeviceIdentity:
    groups: dict[str, list[int]] = {}
    for processor in processors:
        groups.setdefault(processor.core_design_name, []).append(processor.processor_number)
    feature_sets = [processor.features for processor in processors if processor.features]
    common_features = frozenset.intersection(*feature_sets) if feature_sets else frozenset()
    architecture_fields = tuple(sorted({p.architecture_field for p in processors if p.architecture_field}))
    return DeviceIdentity(
        machine=machine,
        architecture_fields=architecture_fields,
        core_groups=tuple(CoreGroup(name, tuple(numbers)) for name, numbers in groups.items()),
        common_features=common_features,
        compatible_entries=compatible_entries,
        device_model=device_model,
    )


def describe_feature(feature_name: str) -> str:
    introduced, meaning = FEATURE_MEANINGS.get(feature_name, ("기타", "표에 없음: Arm 문서 또는 Linux hwcap 문서 확인"))
    return f"{feature_name:<10} {introduced:<16} {meaning}"


def format_identity(identity: DeviceIdentity) -> str:
    not_reported = "보고되지 않음"
    lines = ["[① ISA]"]
    lines.append(f"  실행 중인 커널의 아키텍처 : {identity.machine}")
    lines.append(f"  CPU architecture 필드    : {', '.join(identity.architecture_fields) or not_reported}")
    lines.append("[② CPU 코어]")
    if identity.core_groups:
        for group in identity.core_groups:
            lines.append(f"  {group.core_design_name} x {len(group.processor_numbers)} (processor {', '.join(map(str, group.processor_numbers))})")
    else:
        lines.append(f"  {not_reported}")
    lines.append("[③ SoC / ④ 보드] device-tree compatible (보통 앞쪽이 보드, 뒤쪽이 SoC)")
    lines.extend(_indented_or_placeholder([f"  {entry}" for entry in identity.compatible_entries], not_reported))
    lines.append(f"[④ 보드] device-tree model: {identity.device_model or not_reported}")
    lines.append("[ISA 확장] 모든 코어가 공통으로 보고한 Features")
    lines.extend(_indented_or_placeholder(
        [f"  {describe_feature(name)}" for name in sorted(identity.common_features)], not_reported))
    return "\n".join(lines)


def _indented_or_placeholder(entry_lines: list[str], placeholder: str) -> list[str]:
    return entry_lines if entry_lines else [f"  {placeholder}"]


def format_feature_comparison(first_label: str, first_features: frozenset[str],
                              second_label: str, second_features: frozenset[str]) -> str:
    shared_features = first_features & second_features
    lines = [f"공통 ({len(shared_features)}개): {' '.join(sorted(shared_features)) or '-'}"]
    for label, only in ((first_label, first_features - second_features), (second_label, second_features - first_features)):
        lines.append(f"{label}에만 있음 ({len(only)}개):")
        lines.extend(_indented_or_placeholder([f"  {describe_feature(name)}" for name in sorted(only)], "-"))
    return "\n".join(lines)


def read_limited_bytes(path: Path) -> bytes:
    """파일 크기를 확인한 뒤 읽는다. 너무 크면 ValueError, 없으면 OSError."""
    with path.open("rb") as input_file:
        content = input_file.read(MAX_INPUT_FILE_BYTES + 1)  # /proc 파일은 stat 크기가 0이므로 읽어서 확인한다
    if len(content) > MAX_INPUT_FILE_BYTES:
        raise ValueError(f"{path}: {MAX_INPUT_FILE_BYTES} 바이트보다 크다. cpuinfo/device-tree 파일이 맞는지 확인한다")
    return content


def read_optional(path: Path) -> bytes | None:
    try:
        return read_limited_bytes(path)
    except FileNotFoundError:
        return None


def common_features_of(cpuinfo_path: Path) -> frozenset[str]:
    processors = parse_cpuinfo(read_limited_bytes(cpuinfo_path).decode("utf-8", errors="replace"))
    return summarize_identity(processors, "-", (), None).common_features


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ARM 장비의 ISA / CPU 코어 / SoC / 보드 신원 카드")
    commands = parser.add_subparsers(dest="command_name")
    show_parser = commands.add_parser("show", help="장비 하나의 신원 카드 (기본)")
    show_parser.add_argument("--cpuinfo", type=Path, default=Path("/proc/cpuinfo"))
    show_parser.add_argument("--device-model", type=Path, default=Path("/proc/device-tree/model"))
    show_parser.add_argument("--compatible", type=Path, default=Path("/proc/device-tree/compatible"))
    show_parser.add_argument("--machine", default=None, help="다른 장비 파일을 분석할 때 그 장비의 uname -m 값")
    compare_parser = commands.add_parser("compare", help="두 장비 cpuinfo의 Features 비교")
    compare_parser.add_argument("first_cpuinfo", type=Path)
    compare_parser.add_argument("second_cpuinfo", type=Path)
    return parser


SUBCOMMAND_NAMES = ("show", "compare")


def main(arguments: Sequence[str] | None = None) -> int:
    argument_list = list(sys.argv[1:] if arguments is None else arguments)
    if not argument_list or argument_list[0] not in (*SUBCOMMAND_NAMES, "-h", "--help"):
        argument_list = ["show", *argument_list]  # 하위 명령을 생략하면 show
    options = build_argument_parser().parse_args(argument_list)
    try:
        if options.command_name == "compare":
            print(format_feature_comparison(options.first_cpuinfo.name, common_features_of(options.first_cpuinfo),
                                            options.second_cpuinfo.name, common_features_of(options.second_cpuinfo)))
            return 0
        cpuinfo_text = read_limited_bytes(options.cpuinfo).decode("utf-8", errors="replace")
        compatible_bytes = read_optional(options.compatible)
        model_bytes = read_optional(options.device_model)
    except FileNotFoundError as error:
        print(f"파일을 찾을 수 없다: {error.filename}. Linux가 아니면 --cpuinfo로 장비에서 수집한 파일을 준다",
              file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"입력을 읽지 못했다: {error}", file=sys.stderr)
        return 1
    try:
        processors = parse_cpuinfo(cpuinfo_text)
    except ValueError as error:
        print(f"cpuinfo 형식 오류: {error}", file=sys.stderr)
        return 1
    identity = summarize_identity(
        processors,
        machine=options.machine or (platform.machine() if options.cpuinfo == Path("/proc/cpuinfo") else "알 수 없음 (--machine으로 지정)"),
        compatible_entries=parse_compatible(compatible_bytes) if compatible_bytes is not None else (),
        device_model=parse_device_model(model_bytes) if model_bytes is not None else None,
    )
    print(format_identity(identity))
    return 0


if __name__ == "__main__":
    sys.exit(main())
