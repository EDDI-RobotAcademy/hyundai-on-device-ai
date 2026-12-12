"""Lab 4: 같은 질문, 다른 자료구조 — 선택에 따라 시간과 메모리가 어떻게 달라지는가 (본문 11, 12, 21절).

명령:
  membership [--sizes 1000,100000,1000000]  : "이 값이 있나?"를 list와 set에 물어보는 시간, set을 만드는 시간
  lookup [--count 100000]                   : 탐지 번호로 탐지 결과 찾기 — 리스트를 훑기 vs 딕셔너리 키로 찾기
  copy [--count 200000]                     : b = a, a.copy(), copy.deepcopy(a)의 시간과 '같은 객체인가'
  memory [--count 100000]                   : 같은 정수 N개를 list, tuple, set, dict에 담을 때 컬렉션 자체의 크기

측정값은 이 장비, 이 Python 버전에서의 값이다. 다른 장비와 비교할 때는 '몇 배'를 비교한다.
"본문 21절: 먼저 의미가 분명한 자료구조를 고르고, 성능이 문제가 되면 측정한다"를 확인하는 실습이다.
"""

from __future__ import annotations

import argparse
import copy
import sys
import time
from dataclasses import dataclass
from typing import Callable, Sequence

MAX_ITEMS = 5_000_000
MAX_DEEPCOPY_ITEMS = 200_000
MEASUREMENT_BUDGET_SECONDS = 0.2   # 측정 하나에 쓰는 대략의 시간
REPEATS = 3


def seconds_per_call(action: Callable[[], object], budget_seconds: float = MEASUREMENT_BUDGET_SECONDS) -> float:
    """action을 여러 번 실행해 한 번에 걸린 시간(초)을 잰다. 세 번 재어 가장 짧은 값을 쓴다 (다른 프로그램 방해를 줄인다)."""
    calls = 1
    while True:   # 한 번 재는 데 budget의 1/REPEATS 정도가 걸리도록 횟수를 늘린다
        started = time.perf_counter()
        for _ in range(calls):
            action()
        elapsed = time.perf_counter() - started
        if elapsed >= budget_seconds / REPEATS or calls >= 10_000_000:
            break
        calls *= 10 if elapsed < budget_seconds / REPEATS / 20 else 2
    best = elapsed / calls
    for _ in range(REPEATS - 1):
        started = time.perf_counter()
        for _ in range(calls):
            action()
        best = min(best, (time.perf_counter() - started) / calls)
    return best


def _checked_count(count: int, limit: int = MAX_ITEMS) -> int:
    if not 1 <= count <= limit:
        raise ValueError(f"개수는 1~{limit:,}")
    return count


def _time_text(seconds: float) -> str:
    if seconds < 1e-6:
        return f"{seconds * 1e9:.0f} ns"
    if seconds < 1e-3:
        return f"{seconds * 1e6:.1f} µs"
    return f"{seconds * 1e3:.2f} ms"


# --- membership ---
@dataclass(frozen=True)
class MembershipRow:
    size: int
    list_missing_seconds: float   # 없는 값: 리스트는 끝까지 확인해야 '없다'를 안다
    set_missing_seconds: float
    set_build_seconds: float      # set(values)를 한 번 만드는 시간

    @property
    def lookups_to_repay_build(self) -> float:
        """set을 만드는 비용을 몇 번 물어봐야 되찾는가."""
        saved_per_lookup = self.list_missing_seconds - self.set_missing_seconds
        return self.set_build_seconds / saved_per_lookup if saved_per_lookup > 0 else float("inf")


def measure_membership(size: int) -> MembershipRow:
    _checked_count(size)
    values = list(range(size))
    unique_values = set(values)
    missing = -1
    return MembershipRow(
        size,
        seconds_per_call(lambda: missing in values),
        seconds_per_call(lambda: missing in unique_values),
        seconds_per_call(lambda: set(values), budget_seconds=MEASUREMENT_BUDGET_SECONDS / 2),
    )


def format_membership(rows: Sequence[MembershipRow]) -> str:
    lines = ["질문: 이 값(-1)이 들어 있나? — 없는 값이라 리스트는 끝까지 확인한다",
             f"{'개수':>10} {'list에서 in':>14} {'set에서 in':>12} {'set 만들기 (한 번)':>20} {'set이 이득이 되는 질문 수':>26}"]
    for row in rows:
        lines.append(f"{row.size:>10,} {_time_text(row.list_missing_seconds):>14} {_time_text(row.set_missing_seconds):>12} "
                     f"{_time_text(row.set_build_seconds):>20} {row.lookups_to_repay_build:>24,.1f}번")
    lines.append("\n개수가 100배가 되면 list의 in은 대략 100배, set의 in은 거의 그대로다."
                 "\n하지만 한두 번만 물어볼 거라면 set을 만드는 비용이 더 크다: 무엇을 몇 번 하는지가 선택의 기준이다.")
    return "\n".join(lines)


# --- lookup ---
def make_detections(count: int) -> list[dict]:
    """설명용 가상 탐지 결과: 번호(id), 종류, 신뢰도."""
    labels = ("car", "person", "bike")
    return [{"id": number, "label": labels[number % 3], "confidence": 0.5 + (number % 50) / 100}
            for number in range(count)]


def find_by_scanning(detections: list[dict], detection_id: int) -> dict | None:
    for detection in detections:
        if detection["id"] == detection_id:
            return detection
    return None


def index_by_id(detections: list[dict]) -> dict[int, dict]:
    return {detection["id"]: detection for detection in detections}


@dataclass(frozen=True)
class LookupMeasurement:
    count: int
    scan_last_seconds: float
    scan_first_seconds: float
    dictionary_seconds: float
    index_build_seconds: float


def measure_lookup(count: int) -> LookupMeasurement:
    _checked_count(count)
    detections = make_detections(count)
    index = index_by_id(detections)
    last_id = count - 1
    return LookupMeasurement(
        count,
        seconds_per_call(lambda: find_by_scanning(detections, last_id)),
        seconds_per_call(lambda: find_by_scanning(detections, 0)),
        seconds_per_call(lambda: index[last_id]),
        seconds_per_call(lambda: index_by_id(detections), budget_seconds=MEASUREMENT_BUDGET_SECONDS / 2),
    )


def format_lookup(measurement: LookupMeasurement) -> str:
    return "\n".join([
        f"탐지 결과 {measurement.count:,}개에서 번호로 하나 찾기",
        f"  리스트를 앞에서부터 훑기 (맨 뒤 번호)  {_time_text(measurement.scan_last_seconds):>12}",
        f"  리스트를 앞에서부터 훑기 (맨 앞 번호)  {_time_text(measurement.scan_first_seconds):>12}",
        f"  딕셔너리 index[번호]                 {_time_text(measurement.dictionary_seconds):>12}",
        f"  딕셔너리를 한 번 만드는 시간          {_time_text(measurement.index_build_seconds):>12}",
        "\n훑는 방법은 찾는 값이 어디 있느냐에 따라 시간이 달라진다. 딕셔너리는 키로 바로 찾는다."
        "\n딕셔너리를 만드는 비용과 메모리는 따로 든다. 번호로 여러 번 찾을 때 이득이다.",
    ])


# --- copy ---
@dataclass(frozen=True)
class CopyRow:
    expression: str
    seconds: float
    same_object: bool
    inner_shared: bool   # 안쪽 리스트까지 함께 쓰는가


def measure_copies(count: int) -> list[CopyRow]:
    _checked_count(count)
    frames = [[number] for number in range(count)]   # 안쪽에 리스트가 있는 리스트
    deep_count = min(count, MAX_DEEPCOPY_ITEMS)
    rows = []
    for expression, make_copy in (("b = a", lambda: frames), ("b = a.copy()", frames.copy),
                                  ("b = copy.deepcopy(a)", lambda: copy.deepcopy(frames[:deep_count]))):
        copied = make_copy()
        seconds = seconds_per_call(make_copy, budget_seconds=MEASUREMENT_BUDGET_SECONDS / 2)
        if expression.startswith("b = copy.deepcopy") and deep_count < count:
            seconds *= count / deep_count   # 너무 큰 deepcopy는 앞부분만 재고 비례로 늘린다
        rows.append(CopyRow(expression, seconds, copied is frames, copied[0] is frames[0]))
    return rows


def format_copies(count: int, rows: Sequence[CopyRow]) -> str:
    lines = [f"a = 안쪽 리스트 {count:,}개를 담은 리스트 [[0], [1], ...]",
             f"{'코드':<22}{'시간':>12}  {'b is a':<8}{'b[0] is a[0]':<14}"]
    for row in rows:
        lines.append(f"{row.expression:<22}{_time_text(row.seconds):>12}  {str(row.same_object):<8}{str(row.inner_shared):<14}")
    lines.append("\nb = a는 이름을 하나 더 붙일 뿐이라 개수와 상관없이 빠르다 (그 대신 같은 객체다)."
                 "\ncopy()는 바깥 리스트만 새로 만든다 (안쪽은 공유). deepcopy는 안쪽까지 모두 새로 만들어 가장 느리다.")
    if count > MAX_DEEPCOPY_ITEMS:
        lines.append(f"deepcopy는 앞 {MAX_DEEPCOPY_ITEMS:,}개만 재고 개수에 비례해 늘린 추정값이다.")
    return "\n".join(lines)


# --- memory ---
def collection_sizes(count: int) -> dict[str, int]:
    _checked_count(count)
    values = list(range(count))
    return {
        "list": sys.getsizeof(values),
        "tuple": sys.getsizeof(tuple(values)),
        "set": sys.getsizeof(set(values)),
        "dict (키 → None)": sys.getsizeof(dict.fromkeys(values)),
    }


def format_memory(count: int, sizes: dict[str, int]) -> str:
    lines = [f"정수 {count:,}개를 담을 때 컬렉션 자체의 크기 (정수 객체의 크기는 빼고 잰 값)",
             f"{'담는 방법':<16}{'바이트':>14}{'항목당':>10}"]
    for kind, size in sizes.items():
        lines.append(f"{kind:<16}{size:>14,}{size / count:>9.1f}B")
    lines.append("\nset과 dict는 빨리 찾기 위해 빈자리를 넉넉히 둔다. 빠른 조회는 메모리로 산다."
                 "\n크기는 Python 버전과 CPU(32/64비트)에 따라 다르다.")
    return "\n".join(lines)


def _parse_sizes(text: str) -> list[int]:
    try:
        sizes = [int(part) for part in text.split(",") if part.strip()]
    except ValueError as error:
        raise ValueError("--sizes는 1000,100000 처럼 쉼표로 나눈 정수") from error
    if not 1 <= len(sizes) <= 5:
        raise ValueError("--sizes는 1~5개")
    return [_checked_count(size) for size in sizes]


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="자료구조 선택의 비용 측정")
    commands = parser.add_subparsers(dest="command_name", required=True)
    commands.add_parser("membership").add_argument("--sizes", default="1000,100000,1000000")
    commands.add_parser("lookup").add_argument("--count", type=int, default=100_000)
    commands.add_parser("copy").add_argument("--count", type=int, default=200_000)
    commands.add_parser("memory").add_argument("--count", type=int, default=100_000)
    options = parser.parse_args(arguments)
    try:
        if options.command_name == "membership":
            print(format_membership([measure_membership(size) for size in _parse_sizes(options.sizes)]))
        elif options.command_name == "lookup":
            print(format_lookup(measure_lookup(options.count)))
        elif options.command_name == "copy":
            print(format_copies(options.count, measure_copies(options.count)))
        else:
            print(format_memory(options.count, collection_sizes(options.count)))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
