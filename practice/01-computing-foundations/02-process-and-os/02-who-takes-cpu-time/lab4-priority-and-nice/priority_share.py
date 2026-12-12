"""Lab 4: 우선순위를 낮추면 CPU 몫은 어떻게 바뀌는가 (본문 13~15절).

계산만 하는 자식 프로세스 여러 개를 CPU 하나에 고정하고, 일부의 우선순위만 낮춘 채 같은 시간 동안 돌려
각자 해낸 일의 양(반복 횟수)과 CPU 시간을 비교한다.

안전 범위:
  - 우선순위는 **낮추기만** 한다 (nice 0~19). 높이기(음수 nice), 실시간 정책(SCHED_FIFO/RR/DEADLINE)은 쓰지 않는다
    (본문 15절: 실시간 정책을 잘못 적용하면 일반 작업이 실행 기회를 잃을 수 있다). 관리자 권한이 필요 없다.
  - 바뀌는 것은 이 프로그램이 만든 자식 프로세스뿐이며, 자식이 끝나면 효과도 사라진다.

Linux : os.nice(n). 일반 작업에서 nice는 "상대적인 CPU 몫"의 가중치다. 예측 몫 = 가중치 / 가중치 합
        (가중치는 커널 sched_prio_to_weight 표. nice가 1 오를 때마다 약 1.25배 작아진다)
Windows: nice > 0이면 프로세스 우선순위 클래스를 BELOW_NORMAL로 낮춘다. Windows는 nice가 없고 우선순위 동작이 다르다.

명령:
  predict --nice 0,5,10           : Linux 가중치로 예측한 몫
  share   --nice 0,5 --seconds 3  : 실제로 돌려 몫을 비교 (기본: CPU 하나에 고정)
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab2-observe-context-switches"))
from cpu_placement import choose_single_cpu, pin_current_process  # noqa: E402

# Linux kernel/sched/core.c sched_prio_to_weight 중 nice 0~19
NICE_TO_WEIGHT = (1024, 820, 655, 526, 423, 335, 272, 215, 172, 137,
                  110, 87, 70, 56, 45, 36, 29, 23, 18, 15)
MAX_NICE = 19
MAX_PROCESSES = 8
MIN_SECONDS, MAX_SECONDS = 1.0, 30.0
CHILD_START_TIMEOUT_SECONDS = 30.0
WINDOWS_BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


@dataclass(frozen=True)
class ShareObservation:
    label: str
    nice: int
    priority_description: str
    iterations: int
    cpu_seconds: float
    wall_seconds: float


def predict_linux_shares(nice_values: Sequence[int]) -> list[float]:
    """같은 CPU를 나눠 쓰는 일반(SCHED_OTHER) 작업들의 예측 몫. 합은 1."""
    for nice in nice_values:
        if not 0 <= nice <= MAX_NICE:
            raise ValueError(f"nice는 0~{MAX_NICE}: {nice}")
    weights = [NICE_TO_WEIGHT[nice] for nice in nice_values]
    total = sum(weights)
    return [weight / total for weight in weights]


def lower_current_process_priority(nice: int) -> str:
    """이 프로세스의 우선순위를 낮추고, 실제로 무엇을 했는지 설명을 돌려준다."""
    if not 0 <= nice <= MAX_NICE:
        raise ValueError(f"nice는 0~{MAX_NICE}: {nice}")
    if hasattr(os, "nice"):
        resulting_nice = os.nice(nice)
        return f"nice {resulting_nice}"
    if sys.platform == "win32":
        if nice == 0:
            return "NORMAL (그대로)"
        import ctypes  # Windows에서만 필요
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.SetPriorityClass.restype = wintypes.BOOL
        if not kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), WINDOWS_BELOW_NORMAL_PRIORITY_CLASS):
            raise OSError(ctypes.get_last_error(), "SetPriorityClass 실패")
        return "BELOW_NORMAL"
    raise OSError("이 운영체제에서는 우선순위를 낮출 수 없다")


def spin_until_stopped(is_stopped: Callable[[], bool]) -> int:
    """멈춤 신호가 올 때까지 정수 계산을 반복한다. 1000번 곱셈마다 한 번 신호를 확인한다."""
    iterations, accumulator = 0, 0
    while not is_stopped():
        for number in range(1000):
            accumulator += number * number
        iterations += 1
    return iterations if accumulator >= 0 else -1


def _share_child(label: str, nice: int, cpu_index: int | None, start_event, stop_event, results) -> None:
    """모든 자식은 부모가 정한 같은 구간 [start_event, stop_event) 동안만 일한다.
    시작 신호를 받고도 CPU를 받지 못한 자식은 그만큼 일을 못 한 것으로 드러난다 (기아)."""
    try:
        if cpu_index is not None:
            pin_current_process(cpu_index)
        priority_description = lower_current_process_priority(nice)
        if not start_event.wait(CHILD_START_TIMEOUT_SECONDS):
            raise TimeoutError("시작 신호를 받지 못했다")
        wall_start, cpu_start = time.perf_counter(), time.process_time()
        iterations = spin_until_stopped(stop_event.is_set)
        results.put(("ok", ShareObservation(label, nice, priority_description, iterations,
                                            time.process_time() - cpu_start, time.perf_counter() - wall_start)))
    except Exception as error:  # 부모에게 원인을 전달한다
        results.put(("error", f"{label}: {type(error).__name__}: {error}"))


def run_share_experiment(nice_values: Sequence[int], seconds: float, single_core: bool) -> list[ShareObservation]:
    if not 2 <= len(nice_values) <= MAX_PROCESSES:
        raise ValueError(f"프로세스는 2~{MAX_PROCESSES}개")
    predict_linux_shares(nice_values)  # 범위 검사
    cpu_index = choose_single_cpu() if single_core else None
    if single_core and cpu_index is None:
        raise OSError("이 운영체제에서는 CPU 고정을 지원하지 않는다")
    start_event, stop_event = multiprocessing.Event(), multiprocessing.Event()
    results = multiprocessing.Queue()
    children = [multiprocessing.Process(target=_share_child,
                                        args=(f"worker-{number}", nice, cpu_index, start_event, stop_event, results))
                for number, nice in enumerate(nice_values, start=1)]
    for child in children:
        child.start()
    observations, errors = [], []
    try:
        time.sleep(0.5)  # 자식들이 고정·우선순위 설정을 마치고 기다리는 자리까지 오도록
        start_event.set()
        time.sleep(seconds)  # 부모는 고정되지 않아 다른 코어에서 시간을 잰다
        stop_event.set()
        for _ in children:
            status, payload = results.get(timeout=CHILD_START_TIMEOUT_SECONDS)
            (observations if status == "ok" else errors).append(payload)
    finally:
        stop_event.set()
        for child in children:
            child.join(timeout=5)
            if child.is_alive():
                child.terminate()
                child.join()
    if errors:
        raise RuntimeError("; ".join(errors))
    return sorted(observations, key=lambda observation: observation.label)


def format_prediction(nice_values: Sequence[int]) -> str:
    lines = [f"{'nice':>5}{'가중치':>8}{'예측 몫':>9}"]
    for nice, share in zip(nice_values, predict_linux_shares(nice_values)):
        lines.append(f"{nice:>5}{NICE_TO_WEIGHT[nice]:>8}{share:>9.1%}")
    return "\n".join(lines)


def format_observations(observations: Sequence[ShareObservation]) -> str:
    total_iterations = sum(observation.iterations for observation in observations) or 1
    predictions = predict_linux_shares([observation.nice for observation in observations])
    lines = [f"{'실행':<10}{'요청 nice':>10}{'실제 설정':>16}{'반복':>10}{'일의 몫':>9}{'CPU s':>8}{'Linux 예측':>11}"]
    for observation, prediction in zip(observations, predictions):
        lines.append(f"{observation.label:<10}{observation.nice:>10}{observation.priority_description:>16}"
                     f"{observation.iterations:>10}{observation.iterations / total_iterations:>9.1%}"
                     f"{observation.cpu_seconds:>8.2f}{prediction:>11.1%}")
    return "\n".join(lines)


def parse_nice_list(text: str) -> list[int]:
    try:
        values = [int(part) for part in text.split(",")]
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"쉼표로 구분한 정수: {text}") from error
    if not 1 <= len(values) <= MAX_PROCESSES or any(not 0 <= value <= MAX_NICE for value in values):
        raise argparse.ArgumentTypeError(f"nice 0~{MAX_NICE}, 1~{MAX_PROCESSES}개 (우선순위를 높이는 음수는 쓰지 않는다)")
    return values


def bounded_seconds(text: str) -> float:
    try:
        seconds = float(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"숫자가 아니다: {text}") from error
    if not MIN_SECONDS <= seconds <= MAX_SECONDS:
        raise argparse.ArgumentTypeError(f"{MIN_SECONDS}~{MAX_SECONDS}초: {text}")
    return seconds


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="우선순위(nice)와 CPU 몫")
    commands = parser.add_subparsers(dest="command_name", required=True)
    predict_parser = commands.add_parser("predict", help="Linux 가중치 예측")
    predict_parser.add_argument("--nice", type=parse_nice_list, default=[0, 5, 10])
    share_parser = commands.add_parser("share", help="실제 실행")
    share_parser.add_argument("--nice", type=parse_nice_list, default=[0, 5])
    share_parser.add_argument("--seconds", type=bounded_seconds, default=3.0)
    share_parser.add_argument("--free", action="store_true", help="CPU에 고정하지 않는다 (코어가 충분하면 차이가 사라진다)")
    options = parser.parse_args(arguments)

    if options.command_name == "predict":
        print("Linux 일반 작업이 CPU 하나를 나눠 쓸 때의 예측 (커널 sched_prio_to_weight)")
        print(format_prediction(options.nice))
        return 0
    try:
        observations = run_share_experiment(options.nice, options.seconds, single_core=not options.free)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    placement = "운영체제가 배치" if options.free else f"CPU {choose_single_cpu()} 하나에 고정"
    print(f"{sys.platform}, 계산 프로세스 {len(options.nice)}개, {options.seconds:g}초, {placement}")
    print(format_observations(observations))
    if sys.platform == "win32":
        print("Windows는 nice 가중치가 아니라 우선순위 클래스로 동작한다. 'Linux 예측' 열은 비교용이다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
