"""표준 라이브러리만으로 만든 작은 샘플링 프로파일러와 글자 Flame Graph (본문 08절).

StackSampler는 별도 스레드에서 interval_seconds마다 대상 스레드의 호출 스택을 한 번 들여다보고
같은 스택이 관찰된 횟수를 센다. 함수 호출마다 기록하는 cProfile(계측 기반)과 달리 프로그램을 거의 느리게 하지 않지만,
interval보다 짧은 일은 놓칠 수 있다.

주의:
- 이 샘플러는 **경과 시간(wall-clock) 샘플러**다. 대상 스레드가 잠자거나 I/O를 기다리는 동안에도 스택을 센다.
  Linux perf 같은 CPU 샘플러는 CPU에서 실행 중일 때만 표본을 모으므로 기다린 시간이 보이지 않을 수 있다.
- sys._current_frames()는 진단 용도로 제공되는 CPython 함수다. 교육용 도구이며 운영 코드에 넣지 않는다.
- 표본 저장소(stack_counts)는 샘플러 스레드만 쓴다. 호출자는 stop()으로 스레드를 join한 뒤에 읽는다.
"""

from __future__ import annotations

import sys
import threading
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from types import FrameType

DEFAULT_INTERVAL_SECONDS = 0.002
DEFAULT_MAX_DEPTH = 64
FLAME_BAR_WIDTH = 40


def fold_stack(frame: FrameType | None, max_depth: int = DEFAULT_MAX_DEPTH) -> tuple[str, ...]:
    """가장 바깥 호출부터 안쪽 순서의 (모듈.함수) 이름 튜플. max_depth보다 깊으면 바깥쪽을 자른다."""
    names: list[str] = []
    while frame is not None:
        code = frame.f_code
        names.append(f"{Path(code.co_filename).stem}.{code.co_name}")
        frame = frame.f_back
    names.reverse()
    return tuple(names[-max_depth:])


class StackSampler:
    """with 문으로 쓴다. 블록이 끝나면 샘플러 스레드를 멈추고 join한다."""

    def __init__(self, target_thread_id: int, interval_seconds: float = DEFAULT_INTERVAL_SECONDS,
                 max_depth: int = DEFAULT_MAX_DEPTH) -> None:
        if interval_seconds <= 0.0 or max_depth < 1:
            raise ValueError("interval_seconds는 양수, max_depth는 1 이상이어야 한다")
        self._target_thread_id = target_thread_id
        self._interval_seconds = interval_seconds
        self._max_depth = max_depth
        self._stop_requested = threading.Event()
        self._sampler_thread: threading.Thread | None = None
        self._stack_counts: Counter[tuple[str, ...]] = Counter()

    def start(self) -> None:
        if self._sampler_thread is not None:
            raise RuntimeError("이미 시작했다")
        self._sampler_thread = threading.Thread(target=self._collect_samples, name="stack-sampler", daemon=True)
        self._sampler_thread.start()

    def stop(self) -> Counter[tuple[str, ...]]:
        if self._sampler_thread is None:
            raise RuntimeError("시작하지 않았다")
        self._stop_requested.set()
        self._sampler_thread.join()
        return Counter(self._stack_counts)

    def __enter__(self) -> StackSampler:
        self.start()
        return self

    def __exit__(self, *exception_details: object) -> None:
        if self._sampler_thread is not None and self._sampler_thread.is_alive():
            self.stop()

    @property
    def stack_counts(self) -> Counter[tuple[str, ...]]:
        if self._sampler_thread is None or self._sampler_thread.is_alive():
            raise RuntimeError("stop() 후에 읽는다")
        return Counter(self._stack_counts)

    def _collect_samples(self) -> None:
        while not self._stop_requested.wait(self._interval_seconds):
            frame = sys._current_frames().get(self._target_thread_id)
            if frame is not None:
                self._stack_counts[fold_stack(frame, self._max_depth)] += 1


@dataclass
class FlameNode:
    name: str
    sample_count: int = 0
    children: dict[str, FlameNode] = field(default_factory=dict)


def build_flame_tree(stack_counts: Counter[tuple[str, ...]]) -> FlameNode:
    root = FlameNode("all")
    for stack, count in stack_counts.items():
        if count < 0:
            raise ValueError("표본 수는 음수일 수 없다")
        root.sample_count += count
        node = root
        for name in stack:
            node = node.children.setdefault(name, FlameNode(name))
            node.sample_count += count
    return root


def format_flame_text(stack_counts: Counter[tuple[str, ...]], minimum_percent: float = 2.0,
                      start_at_function: str | None = None) -> str:
    """세로 Flame Graph를 옆으로 눕힌 글자 그림. 들여쓰기 = 호출 깊이, 막대 길이 = 전체 표본 중 비율.

    start_at_function을 주면 그 함수가 처음 나오는 지점부터 보여 준다 (그 위의 실행기·main 등을 생략).
    """
    if start_at_function is not None:
        trimmed: Counter[tuple[str, ...]] = Counter()
        for stack, count in stack_counts.items():
            names = [name.rsplit(".", 1)[-1] for name in stack]
            if start_at_function in names:
                trimmed[stack[names.index(start_at_function):]] += count
        stack_counts = trimmed
    root = build_flame_tree(stack_counts)
    if root.sample_count == 0:
        return "표본 없음: 실행 시간이 샘플 간격보다 짧았거나 대상 함수가 관찰되지 않았다"
    lines = [f"표본 {root.sample_count}개 (막대 = 전체 표본 중 비율, 들여쓰기 = 호출 깊이, {minimum_percent:g}% 미만 생략)"]

    def append_node(node: FlameNode, depth: int) -> None:
        percent = 100.0 * node.sample_count / root.sample_count
        if percent < minimum_percent:
            return
        bar = "#" * max(1, round(FLAME_BAR_WIDTH * node.sample_count / root.sample_count))
        lines.append(f"{'  ' * depth}{node.name:<{max(1, 44 - 2 * depth)}} {percent:5.1f}% {bar}")
        for child in sorted(node.children.values(), key=lambda child_node: -child_node.sample_count):
            append_node(child, depth + 1)

    for child in sorted(root.children.values(), key=lambda child_node: -child_node.sample_count):
        append_node(child, 0)
    return "\n".join(lines)
