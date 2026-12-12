"""/proc/interrupts 읽기와 두 시점 비교 (본문 05, 17절).

/proc/interrupts는 부팅 이후 CPU별로 받은 인터럽트 수의 **누적 통계**다. 두 번 읽어 차이를 보면 그 사이에
어떤 인터럽트가 몇 번 들어왔는지 알 수 있다. 다만 그 수가 늘었다고 해서 특정 프로그램이 그 인터럽트를
일으켰다고 단정할 수 없다(본문 17절): 다른 프로세스, 타이머, 네트워크도 같은 시간에 인터럽트를 만든다.

형식 (예):
               CPU0       CPU1
     11:      12345        678   GICv2  30 Level     arch_timer
    IPI0:       123        456   Rescheduling interrupts
     Err:         0

명령:
  watch --seconds 5 --top 10 : 5초 동안 늘어난 인터럽트를 많은 순서로
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

INTERRUPTS_PATH = Path("/proc/interrupts")
MAX_INTERRUPTS_BYTES = 1024 * 1024
MIN_SECONDS, MAX_SECONDS = 1.0, 120.0
MAX_TOP = 50


@dataclass(frozen=True)
class InterruptLine:
    label: str
    per_cpu_counts: tuple[int, ...]
    description: str

    @property
    def total(self) -> int:
        return sum(self.per_cpu_counts)


@dataclass(frozen=True)
class InterruptDelta:
    label: str
    per_cpu_deltas: tuple[int, ...]
    description: str

    @property
    def total(self) -> int:
        return sum(self.per_cpu_deltas)


def parse_interrupts(text: str) -> tuple[tuple[str, ...], dict[str, InterruptLine]]:
    """(CPU 이름들, 레이블 → 줄). 첫 줄이 CPU 머리글이 아니면 ValueError."""
    lines = text.splitlines()
    if not lines:
        raise ValueError("빈 입력")
    cpu_names = tuple(lines[0].split())
    if not cpu_names or not all(name.startswith("CPU") for name in cpu_names):
        raise ValueError("첫 줄이 CPU 머리글이 아니다")
    interrupt_lines = {}
    for line in lines[1:]:
        label, separator, rest = line.partition(":")
        label = label.strip()
        if not separator or not label:
            continue
        tokens = rest.split()
        counts = []
        for token in tokens[:len(cpu_names)]:
            if not token.isdigit():
                break
            counts.append(int(token))
        if not counts:
            continue
        description = " ".join(tokens[len(counts):])
        counts += [0] * (len(cpu_names) - len(counts))  # Err:, Mis:처럼 숫자가 하나뿐인 줄
        interrupt_lines[label] = InterruptLine(label, tuple(counts), description)
    return cpu_names, interrupt_lines


def read_interrupts(path: Path = INTERRUPTS_PATH) -> tuple[tuple[str, ...], dict[str, InterruptLine]] | None:
    """읽을 수 없으면(Linux가 아니거나 컨테이너에서 숨겨짐) None."""
    try:
        with path.open("rb") as interrupts_file:
            content = interrupts_file.read(MAX_INTERRUPTS_BYTES + 1)
    except OSError:
        return None
    if len(content) > MAX_INTERRUPTS_BYTES:
        raise ValueError(f"{path}: 예상보다 크다")
    return parse_interrupts(content.decode("utf-8", errors="replace"))


def compute_deltas(before: Mapping[str, InterruptLine], after: Mapping[str, InterruptLine]) -> list[InterruptDelta]:
    """늘어난 줄만, 많이 늘어난 순서로. 새로 생긴 줄은 이전 값을 0으로 본다."""
    deltas = []
    for label, later in after.items():
        earlier = before.get(label)
        earlier_counts = earlier.per_cpu_counts if earlier else (0,) * len(later.per_cpu_counts)
        per_cpu = tuple(max(0, now - then) for now, then in zip(later.per_cpu_counts, earlier_counts))
        if sum(per_cpu) > 0:
            deltas.append(InterruptDelta(label, per_cpu, later.description))
    return sorted(deltas, key=lambda delta: delta.total, reverse=True)


def format_deltas(cpu_names: Sequence[str], deltas: Sequence[InterruptDelta], seconds: float, top: int) -> str:
    lines = [f"{seconds:g}초 동안 늘어난 인터럽트 (상위 {min(top, len(deltas))}줄 / 전체 {len(deltas)}줄)",
             f"{'레이블':<8}{'합계':>9}{'초당':>9}  " + " ".join(f"{name:>7}" for name in cpu_names) + "  설명"]
    for delta in deltas[:top]:
        lines.append(f"{delta.label:<8}{delta.total:>9}{delta.total / seconds:>9.0f}  "
                     + " ".join(f"{count:>7}" for count in delta.per_cpu_deltas) + f"  {delta.description}")
    lines.append(f"전체 합계 {sum(delta.total for delta in deltas)}회")
    return "\n".join(lines)


def bounded_seconds(text: str) -> float:
    try:
        seconds = float(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"숫자가 아니다: {text}") from error
    if not MIN_SECONDS <= seconds <= MAX_SECONDS:
        raise argparse.ArgumentTypeError(f"{MIN_SECONDS:g}~{MAX_SECONDS:g}초: {text}")
    return seconds


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="/proc/interrupts 두 시점 비교")
    commands = parser.add_subparsers(dest="command_name", required=True)
    watch_parser = commands.add_parser("watch")
    watch_parser.add_argument("--seconds", type=bounded_seconds, default=5.0)
    watch_parser.add_argument("--top", type=int, choices=range(1, MAX_TOP + 1), default=10, metavar=f"1~{MAX_TOP}")
    options = parser.parse_args(arguments)

    before = read_interrupts()
    if before is None:
        print("/proc/interrupts를 읽을 수 없다 (Linux가 아니거나 숨겨진 환경). Lab README의 대체 방법을 쓴다",
              file=sys.stderr)
        return 1
    time.sleep(options.seconds)
    after = read_interrupts()
    if after is None:
        print("/proc/interrupts를 다시 읽지 못했다", file=sys.stderr)
        return 1
    print(format_deltas(after[0], compute_deltas(before[1], after[1]), options.seconds, options.top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
