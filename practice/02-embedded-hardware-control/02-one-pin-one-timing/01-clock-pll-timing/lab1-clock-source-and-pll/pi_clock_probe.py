"""Raspberry Pi에서 지금 쓰는 클록을 '읽기만' 한다 (본문 07, 16, 18절의 클록 도메인·동적 주파수를 실제 보드에서 확인).

사용:
  python3 pi_clock_probe.py                      # 보드 이름, CPU 주파수(cpufreq), Linux 시간원, Python 시계 해상도
  python3 pi_clock_probe.py --samples 10         # CPU 현재 주파수를 0.2초 간격으로 10번 읽는다 (부하에 따라 바뀌는가)
  python3 pi_clock_probe.py --vcgencmd           # vcgencmd measure_clock arm core uart pwm 도 읽는다 (Raspberry Pi OS)

읽는 곳 (모두 읽기 전용, 값을 쓰지 않는다):
  /proc/device-tree/model, /sys/devices/system/cpu/cpu0/cpufreq/*, /sys/devices/system/clocksource/clocksource0/*
  vcgencmd measure_clock <이름>  (--vcgencmd를 줄 때만, 펌웨어에 현재 클록을 묻는 명령)
GPIO·PWM·UART를 열거나 설정하지 않는다. 클록·governor를 바꾸지 않는다. root 권한이 필요 없다.
Raspberry Pi가 아닌 PC에서는 없는 항목이 '보고되지 않음'으로 나온다. 그 값을 Raspberry Pi 결과로 옮겨 적지 않는다.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence

CPUFREQ = Path("sys/devices/system/cpu/cpu0/cpufreq")
CLOCKSOURCE = Path("sys/devices/system/clocksource/clocksource0")
MODEL = Path("proc/device-tree/model")
VCGENCMD_CLOCKS = ("arm", "core", "uart", "pwm")
VCGENCMD_TIMEOUT_SECONDS = 3.0
SAMPLE_INTERVAL_SECONDS = 0.2
MAXIMUM_SAMPLES = 100
NOT_REPORTED = "보고되지 않음"

CommandRunner = Callable[[Sequence[str]], str]


@dataclass(frozen=True)
class ClockReport:
    model: str | None
    current_kilohertz: int | None
    minimum_kilohertz: int | None
    maximum_kilohertz: int | None
    governor: str | None
    clocksource: str | None
    available_clocksources: str | None
    firmware_clocks_hertz: dict[str, int | None] = field(default_factory=dict)


def read_text(root: Path, relative: Path) -> str | None:
    """파일이 없거나 읽을 수 없으면 None (그 장비에 없는 항목). 장치 트리 문자열 끝의 NUL은 지운다."""
    try:
        return (root / relative).read_text(encoding="utf-8", errors="replace").replace("\x00", "").strip() or None
    except OSError:
        return None


def parse_kilohertz(text: str | None) -> int | None:
    """cpufreq 값 '1500000' (kHz) → 1500000. 숫자가 아니면 None."""
    if text is None:
        return None
    stripped = text.strip()
    return int(stripped) if stripped.isdigit() else None


def parse_vcgencmd_clock(text: str) -> int | None:
    """'frequency(48)=1500398464' → 1500398464 (Hz). 모양이 다르면 None."""
    _, separator, value = text.strip().partition("=")
    return int(value) if separator and value.isdigit() else None


def run_vcgencmd(arguments: Sequence[str]) -> str:
    completed = subprocess.run(["vcgencmd", *arguments], capture_output=True, text=True, timeout=VCGENCMD_TIMEOUT_SECONDS,
                               check=False)
    return completed.stdout if completed.returncode == 0 else ""


def read_firmware_clocks(runner: CommandRunner) -> dict[str, int | None]:
    return {name: parse_vcgencmd_clock(runner(["measure_clock", name])) for name in VCGENCMD_CLOCKS}


def read_current_kilohertz(root: Path) -> int | None:
    return parse_kilohertz(read_text(root, CPUFREQ / "scaling_cur_freq"))


def read_clock_report(root: Path = Path("/"), runner: CommandRunner | None = None) -> ClockReport:
    """root 아래의 /proc·/sys를 읽는다 (테스트에서는 가짜 폴더를 root로 준다). runner가 있으면 vcgencmd도 읽는다."""
    return ClockReport(
        model=read_text(root, MODEL),
        current_kilohertz=read_current_kilohertz(root),
        minimum_kilohertz=parse_kilohertz(read_text(root, CPUFREQ / "cpuinfo_min_freq")),
        maximum_kilohertz=parse_kilohertz(read_text(root, CPUFREQ / "cpuinfo_max_freq")),
        governor=read_text(root, CPUFREQ / "scaling_governor"),
        clocksource=read_text(root, CLOCKSOURCE / "current_clocksource"),
        available_clocksources=read_text(root, CLOCKSOURCE / "available_clocksource"),
        firmware_clocks_hertz=read_firmware_clocks(runner) if runner is not None else {},
    )


def kilohertz_text(value: int | None) -> str:
    return NOT_REPORTED if value is None else f"{value / 1000:g} MHz"


def hertz_text(value: int | None) -> str:
    return NOT_REPORTED if value is None else f"{value / 1e6:.6g} MHz"


def python_clock_lines() -> list[str]:
    lines = []
    for name in ("monotonic", "perf_counter", "time"):
        information = time.get_clock_info(name)
        lines.append(f"  time.{name}: 해상도 {information.resolution:.3g} s, 구현 {information.implementation}, "
                     f"조정 가능 {'예' if information.adjustable else '아니오'}")
    return lines


def format_report(report: ClockReport) -> list[str]:
    lines = [f"보드: {report.model or NOT_REPORTED}",
             "CPU 클록 (cpufreq, kHz 파일을 MHz로):",
             f"  현재 {kilohertz_text(report.current_kilohertz)}, 최소 {kilohertz_text(report.minimum_kilohertz)}, "
             f"최대 {kilohertz_text(report.maximum_kilohertz)}, governor {report.governor or NOT_REPORTED}",
             f"Linux 시간원(clocksource): 현재 {report.clocksource or NOT_REPORTED}, 가능 {report.available_clocksources or NOT_REPORTED}",
             "Python 시계:", *python_clock_lines()]
    if report.firmware_clocks_hertz:
        lines.append("펌웨어가 알려 준 클록 (vcgencmd measure_clock):")
        lines += [f"  {name:<5} {hertz_text(value)}" for name, value in report.firmware_clocks_hertz.items()]
        lines.append("  arm·core·uart·pwm이 서로 다르면, 같은 보드 안에 클록 도메인이 여럿이라는 뜻이다 (본문 07절)")
    if report.current_kilohertz is None:
        lines.append("이 장비에는 Linux cpufreq가 없다. Raspberry Pi에서 다시 실행한다. Windows PC의 현재 클록은 1장 README의 '현재 클록 확인'")
    return lines


def sample_current_kilohertz(root: Path, samples: int, interval_seconds: float,
                             sleep: Callable[[float], None] = time.sleep) -> list[int | None]:
    if not 1 <= samples <= MAXIMUM_SAMPLES:
        raise ValueError(f"--samples는 1 ~ {MAXIMUM_SAMPLES}: {samples}")
    values = []
    for index in range(samples):
        if index:
            sleep(interval_seconds)
        values.append(read_current_kilohertz(root))
    return values


def sample_lines(values: Sequence[int | None], interval_seconds: float) -> list[str]:
    lines = [f"CPU 현재 주파수를 {interval_seconds:g}초 간격으로 {len(values)}번 읽음:",
             "  " + ", ".join(kilohertz_text(value) for value in values)]
    reported = [value for value in values if value is not None]
    if len(set(reported)) > 1:
        lines.append(f"  읽는 동안 {kilohertz_text(min(reported))} ~ {kilohertz_text(max(reported))}로 바뀌었다: "
                     "CPU 반복 횟수로 만든 지연은 이 변화에 따라 길이가 바뀐다 (본문 16절, Lab 4 busy-wait)")
    elif reported:
        lines.append("  읽는 동안 바뀌지 않았다. 다른 창에서 부하를 주거나 governor를 확인해 본다 (값을 바꾸지는 않는다)")
    return lines


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Raspberry Pi 클록 읽기 (읽기 전용)")
    parser.add_argument("--samples", type=int, default=0, help="CPU 현재 주파수를 여러 번 읽는다 (1~100)")
    parser.add_argument("--vcgencmd", action="store_true", help="vcgencmd measure_clock arm core uart pwm 도 읽는다")
    options = parser.parse_args(arguments)
    if options.samples and not 1 <= options.samples <= MAXIMUM_SAMPLES:
        print(f"입력 오류: --samples는 1 ~ {MAXIMUM_SAMPLES}: {options.samples}", file=sys.stderr)
        return 2
    runner: CommandRunner | None = None
    if options.vcgencmd:
        if shutil.which("vcgencmd") is None:
            print("실행 환경: vcgencmd가 없다 (Raspberry Pi OS에서만 있다). --vcgencmd 없이 실행한다", file=sys.stderr)
            return 3
        runner = run_vcgencmd
    root = Path("/")
    print("\n".join(format_report(read_clock_report(root, runner))))
    if options.samples:
        values = sample_current_kilohertz(root, options.samples, SAMPLE_INTERVAL_SECONDS)
        print("\n".join(sample_lines(values, SAMPLE_INTERVAL_SECONDS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
