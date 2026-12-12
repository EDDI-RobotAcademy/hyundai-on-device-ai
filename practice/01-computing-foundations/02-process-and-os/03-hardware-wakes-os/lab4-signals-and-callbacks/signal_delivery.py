"""Lab 4: 신호(Signal)를 보냈는데 Python 콜백은 언제 실행되는가 (본문 14, 18~20절).

SIGINT는 하드웨어 IRQ가 아니라 커널이 프로세스에 전달하는 **소프트웨어 통지**다. 그리고 Python의 신호
처리기(handler)는 신호가 도착한 순간이 아니라, **메인 스레드의 인터프리터가 확인할 수 있는 시점**에 실행된다.

보조 스레드가 메인 스레드에 SIGINT를 보내고(POSIX: pthread_kill, Windows: raise_signal), 처리기가 실제로
실행될 때까지의 지연을 잰다. 그동안 메인 스레드는 세 가지 중 하나를 하고 있다.

  sleep       : time.sleep 중 (커널 안에서 기다림) → 신호가 대기를 깨운다
  python_loop : 순수 Python 반복문 → 다음 확인 지점에서 곧 실행
  c_call      : 하나의 긴 C 함수 호출 hashlib.pbkdf2_hmac (OpenSSL) → 그 호출이 끝날 때까지 처리기가 미뤄진다.
                이 함수는 실행 중 GIL을 놓으므로 신호를 보내는 스레드는 제때 실행된다. 늦어지는 것은 처리기뿐이다

명령:
  measure --work-seconds 1.0 : 세 경우 측정
  wait --seconds 20          : Ctrl+C를 직접 눌러 본다 (키보드 → 터미널 드라이버 → SIGINT → 처리기)

신호 처리기는 측정이 끝나면 원래대로 되돌린다.
"""

from __future__ import annotations

import argparse
import hashlib
import signal
import sys
import threading
import time
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Sequence

MIN_WORK_SECONDS, MAX_WORK_SECONDS = 0.2, 5.0
SEND_FRACTION = 0.3  # 작업 시간의 30% 지점에서 신호를 보낸다
CALIBRATION_ITERATIONS = 50_000
MAX_KEY_DERIVATION_ITERATIONS = 200_000_000
MAX_WAIT_SECONDS = 60.0
NANOSECONDS_PER_MILLISECOND = 1_000_000


class MainThreadActivity(Enum):
    SLEEP = "sleep"
    PYTHON_LOOP = "python_loop"
    C_CALL = "c_call"


@dataclass(frozen=True)
class DeliveryMeasurement:
    activity: MainThreadActivity
    sent_after_ns: int
    handled_after_ns: int
    activity_seconds: float

    @property
    def delay_ns(self) -> int:
        return self.handled_after_ns - self.sent_after_ns


def send_interrupt_to_main_thread(main_thread_id: int) -> None:
    """메인 스레드에 SIGINT를 보낸다. POSIX는 대상 스레드를 정확히 지정할 수 있다."""
    if hasattr(signal, "pthread_kill"):
        signal.pthread_kill(main_thread_id, signal.SIGINT)
    else:
        signal.raise_signal(signal.SIGINT)  # Windows: C 런타임 처리기를 거쳐 메인 스레드에 전달된다


def run_key_derivation(iterations: int) -> bytes:
    """OpenSSL로 구현된 한 번의 긴 C 호출. 실행 중 GIL을 놓고, 신호로 중간에 멈추지 않는다."""
    return hashlib.pbkdf2_hmac("sha256", b"lab4-password", b"lab4-salt", iterations)


def calibrate_key_derivation_iterations(target_seconds: float) -> int:
    """run_key_derivation이 대략 target_seconds 걸리는 반복 수."""
    start = time.perf_counter()
    run_key_derivation(CALIBRATION_ITERATIONS)
    seconds_per_iteration = max((time.perf_counter() - start) / CALIBRATION_ITERATIONS, 1e-10)
    return max(CALIBRATION_ITERATIONS, min(MAX_KEY_DERIVATION_ITERATIONS, int(target_seconds / seconds_per_iteration)))


def _run_activity(activity: MainThreadActivity, work_seconds: float, key_derivation_iterations: int) -> None:
    if activity is MainThreadActivity.SLEEP:
        time.sleep(work_seconds)  # 처리기가 예외를 던지지 않으면 남은 시간만큼 다시 잔다 (PEP 475)
    elif activity is MainThreadActivity.PYTHON_LOOP:
        deadline = time.perf_counter() + work_seconds
        accumulator = 0
        while time.perf_counter() < deadline:
            accumulator += 1
    else:
        run_key_derivation(key_derivation_iterations)  # 끝날 때까지 Python 처리기가 실행되지 못한다


def measure_delivery(activity: MainThreadActivity, work_seconds: float, key_derivation_iterations: int,
                     send: Callable[[int], None] = send_interrupt_to_main_thread) -> DeliveryMeasurement:
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("신호 처리기는 메인 스레드에서만 설치할 수 있다")
    if not MIN_WORK_SECONDS <= work_seconds <= MAX_WORK_SECONDS:
        raise ValueError(f"작업 시간은 {MIN_WORK_SECONDS}~{MAX_WORK_SECONDS}초")
    handled_at_ns: list[int] = []
    sent_at_ns: list[int] = []

    def handle_interrupt(signal_number: int, frame) -> None:
        handled_at_ns.append(time.perf_counter_ns())

    def send_later(main_thread_id: int) -> None:
        time.sleep(work_seconds * SEND_FRACTION)
        sent_at_ns.append(time.perf_counter_ns())
        send(main_thread_id)

    previous_handler = signal.signal(signal.SIGINT, handle_interrupt)
    try:
        sender = threading.Thread(target=send_later, args=(threading.main_thread().ident,))
        start_ns = time.perf_counter_ns()
        sender.start()
        activity_start = time.perf_counter()
        _run_activity(activity, work_seconds, key_derivation_iterations)
        activity_seconds = time.perf_counter() - activity_start
        sender.join()
        deadline = time.perf_counter() + 2.0
        while not handled_at_ns and time.perf_counter() < deadline:
            time.sleep(0.01)  # 처리기가 아직이면 확인 지점을 만들어 준다
    finally:
        signal.signal(signal.SIGINT, previous_handler)
    if not handled_at_ns or not sent_at_ns:
        raise RuntimeError("신호 처리기가 실행되지 않았다")
    return DeliveryMeasurement(activity, sent_at_ns[0] - start_ns, handled_at_ns[0] - start_ns, activity_seconds)


def format_measurements(measurements: Sequence[DeliveryMeasurement]) -> str:
    lines = [f"{'메인 스레드':<13}{'작업 s':>8}{'보낸 시각 ms':>13}{'처리 시각 ms':>13}{'지연 ms':>10}"]
    for measurement in measurements:
        lines.append(f"{measurement.activity.value:<13}{measurement.activity_seconds:>8.2f}"
                     f"{measurement.sent_after_ns / NANOSECONDS_PER_MILLISECOND:>13.1f}"
                     f"{measurement.handled_after_ns / NANOSECONDS_PER_MILLISECOND:>13.1f}"
                     f"{measurement.delay_ns / NANOSECONDS_PER_MILLISECOND:>10.2f}")
    return "\n".join(lines)


def wait_for_keyboard_interrupt(seconds: float) -> bool:
    """seconds 동안 Ctrl+C를 기다린다. 눌렸으면 True. 처리기는 끝나면 되돌린다."""
    pressed = threading.Event()

    def handle_interrupt(signal_number: int, frame) -> None:
        pressed.set()

    previous_handler = signal.signal(signal.SIGINT, handle_interrupt)
    try:
        deadline = time.monotonic() + seconds
        while not pressed.is_set() and time.monotonic() < deadline:
            time.sleep(0.1)
    finally:
        signal.signal(signal.SIGINT, previous_handler)
    return pressed.is_set()


def bounded_seconds(minimum: float, maximum: float):
    def parse(text: str) -> float:
        try:
            parsed = float(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(f"숫자가 아니다: {text}") from error
        if not minimum <= parsed <= maximum:
            raise argparse.ArgumentTypeError(f"{minimum:g}~{maximum:g}초: {text}")
        return parsed
    return parse


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="신호 전달과 Python 처리기 실행 시점")
    commands = parser.add_subparsers(dest="command_name", required=True)
    measure_parser = commands.add_parser("measure")
    measure_parser.add_argument("--work-seconds", type=bounded_seconds(MIN_WORK_SECONDS, MAX_WORK_SECONDS), default=1.0)
    wait_parser = commands.add_parser("wait")
    wait_parser.add_argument("--seconds", type=bounded_seconds(1.0, MAX_WAIT_SECONDS), default=20.0)
    options = parser.parse_args(arguments)

    if options.command_name == "wait":
        print(f"{options.seconds:g}초 안에 Ctrl+C를 누른다 (프로그램은 끝나지 않고 처리기만 실행된다)")
        pressed = wait_for_keyboard_interrupt(options.seconds)
        print("처리기가 실행되었다: SIGINT 수신" if pressed else "시간 안에 SIGINT가 오지 않았다")
        return 0
    iterations = calibrate_key_derivation_iterations(options.work_seconds)
    print(f"작업 시간 {options.work_seconds:g}초, 신호는 {SEND_FRACTION:.0%} 지점에서 보낸다. "
          f"c_call = pbkdf2_hmac 반복 {iterations:,}번")
    try:
        measurements = [measure_delivery(activity, options.work_seconds, iterations) for activity in MainThreadActivity]
    except RuntimeError as error:
        print(f"오류: {error}", file=sys.stderr)
        return 1
    print(format_measurements(measurements))
    return 0


if __name__ == "__main__":
    sys.exit(main())
