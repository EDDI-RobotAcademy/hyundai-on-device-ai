"""Lab 4: 버튼 하나, LED 하나가 시스템이 되기까지 — 접점 바운스·디바운스, 핀 번호, 가상 Raspberry Pi 실행, 부팅 중 핀 상태
(본문 13, 15, 16, 21, 22, 24절).

명령:
  bounce [--bounce-ms B] [--sample-ms S] [--stable-ms T] [--lockout-ms L] [--seed N]
        버튼을 한 번 누르고 뗄 때(바운스 포함) 방식별로 몇 번의 '사건'이 생기는가
  header [--bcm N [N ...]] [--physical N [N ...]]
        BCM GPIO 번호 ↔ 40핀 헤더의 물리 번호 (본문 15절)
  virtual-run [--bounce-time-ms B] [--no-pull-up] [--bounce-ms B]
        본문 16절 코드(Button(17, pull_up=True, bounce_time=0.03) → LED(27))를 가상 핀으로 시뮬레이션한다
  boot [--internal-pull up|down|none] [--external-pull-down-ohms R]
        프로그램이 핀을 설정하기 전(부팅·재부팅) 모터 드라이버 Enable 핀이 어떤 전압을 보는가 (본문 21절)
  explore [...] [--snapshot 파일.png]    바운스와 디바운스 방식 비교 슬라이더 창
  animate [--bounce-time-ms B] [--pull-up 0|1] [--save 파일.gif]
        가상 Raspberry Pi: 헤더의 핀, 버튼, LED가 본문 16절 코드대로 움직이는 모습
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. gpiozero를 불러오지 않고 GPIO에 접근하지 않는다. 'lockout' 방식은 gpiozero의 bounce_time처럼
'받아들인 변화 뒤 일정 시간 다른 변화를 무시'하는 설명용 모델이며, 라이브러리의 실제 동작은 버전에 따라 다를 수 있다.
바운스 길이·간격, 부팅 시간, 부팅 중 내부 풀 방향과 값은 설명용 가정이다. 헤더 핀 배치는 Raspberry Pi 40핀 헤더 기준이다.
"""

from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle

HERE = Path(__file__).resolve().parent
LESSON = HERE.parent
sys.path.insert(0, str(LESSON / "lab1-input-levels-and-floating"))
sys.path.insert(1, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(2, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402
from gpio_model import (ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, ASSUMED_INTERNAL_PULL_OHMS, SUPPLY_VOLTS, PullMode,  # noqa: E402
                        logic_level, ohms_text, require_non_negative, require_positive, volts_text)

DEFAULT_OUTPUT = HERE / "figures"
MILLI = 1e-3
SPAN_SECONDS = 0.4
PRESS_SECONDS = 0.1
RELEASE_SECONDS = 0.26
ASSUMED_BOUNCE_SECONDS = 5e-3          # 보통 버튼의 바운스 길이 가정
ASSUMED_WORN_BOUNCE_SECONDS = 25e-3    # 낡은 버튼 가정
SAMPLE_SECONDS = 20e-3                 # 본문 13절: 20~30ms마다 읽기
READ_PHASE_SECONDS = 3e-3              # 첫 읽기 시각 (누르는 순간과 우연히 맞물리지 않게 둔 임의의 위상)
STABLE_SECONDS = 10e-3
LECTURE_BOUNCE_TIME_SECONDS = 0.03     # 본문 16절 bounce_time=0.03
BOUNCE_SEED = 7
MONTE_CARLO_TRIALS = 200
ASSUMED_BOOT_SECONDS = 3.0             # 전원 인가 → 프로그램이 핀을 출력 LOW로 설정할 때까지 (가정)
REBOOT_SECONDS = 5.0
BOOT_SPAN_SECONDS = 9.0
LECTURE_EXTERNAL_PULL_DOWN_OHMS = 10e3
VIRTUAL_PRESSES = ((0.15, 0.45), (0.7, 1.0))
VIRTUAL_SPAN_SECONDS = 1.2
ANIMATION_FRAMES = 120

# Raspberry Pi 40핀 헤더: 물리 번호 → 기능 (본문 15절). 27·28번은 HAT ID EEPROM용(ID_SD/ID_SC)으로 남겨 두는 핀이다.
HEADER_PIN_NAMES: dict[int, str] = {
    1: "3V3", 2: "5V", 3: "GPIO2", 4: "5V", 5: "GPIO3", 6: "GND", 7: "GPIO4", 8: "GPIO14", 9: "GND", 10: "GPIO15",
    11: "GPIO17", 12: "GPIO18", 13: "GPIO27", 14: "GND", 15: "GPIO22", 16: "GPIO23", 17: "3V3", 18: "GPIO24", 19: "GPIO10",
    20: "GND", 21: "GPIO9", 22: "GPIO25", 23: "GPIO11", 24: "GPIO8", 25: "GND", 26: "GPIO7", 27: "GPIO0", 28: "GPIO1",
    29: "GPIO5", 30: "GND", 31: "GPIO6", 32: "GPIO12", 33: "GPIO13", 34: "GND", 35: "GPIO19", 36: "GPIO16", 37: "GPIO26",
    38: "GPIO20", 39: "GND", 40: "GPIO21",
}

EXPLORE_CONTROLS = (
    ControlSpecification("bounce-ms", "Bounce length (ms)", 0.0, 40.0, ASSUMED_BOUNCE_SECONDS / MILLI, 0.5),
    ControlSpecification("sample-ms", "Read every (ms)", 1.0, 50.0, SAMPLE_SECONDS / MILLI, 1.0),
    ControlSpecification("stable-ms", "Stable for (ms)", 1.0, 50.0, STABLE_SECONDS / MILLI, 1.0),
    ControlSpecification("lockout-ms", "Ignore after edge (ms)", 0.0, 100.0, LECTURE_BOUNCE_TIME_SECONDS / MILLI, 1.0),
    ControlSpecification("seed", "Random seed", 1.0, 30.0, float(BOUNCE_SEED), 1.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("bounce-time-ms", "bounce_time (ms)", 0.0, 100.0, LECTURE_BOUNCE_TIME_SECONDS / MILLI, 1.0),
    ControlSpecification("pull-up", "pull_up (1 True, 0 False)", 0.0, 1.0, 1.0, 1.0),
)


# --- 헤더 핀 (본문 15절) ---
def physical_pin_for(bcm_number: int) -> int:
    """BCM GPIO 번호 → 헤더 물리 번호. gpiozero.Button(17)의 17은 BCM 번호다."""
    if isinstance(bcm_number, bool) or not isinstance(bcm_number, int):
        raise ValueError(f"BCM 번호는 정수: {bcm_number!r}")
    name = f"GPIO{bcm_number}"
    for physical, pin_name in HEADER_PIN_NAMES.items():
        if pin_name == name:
            return physical
    raise ValueError(f"40핀 헤더에 없는 BCM 번호: {bcm_number}")


def pin_name(physical: int) -> str:
    if isinstance(physical, bool) or not isinstance(physical, int) or physical not in HEADER_PIN_NAMES:
        raise ValueError(f"물리 핀 번호는 1~40: {physical!r}")
    return HEADER_PIN_NAMES[physical]


def header_report(bcm_numbers: Sequence[int], physical_numbers: Sequence[int]) -> list[str]:
    lines = [f"BCM GPIO{number} → 물리 {physical_pin_for(number)}번" for number in bcm_numbers]
    for physical in physical_numbers:
        name = pin_name(physical)
        warning = " — GPIO가 아니다. 버튼을 여기와 GND 사이에 두면 누를 때 전원 단락" if name in ("3V3", "5V") else ""
        lines.append(f"물리 {physical}번 → {name}{warning}")
    return lines + ["gpiozero.Button(17)의 17은 BCM GPIO17(물리 11번)이다. 헤더 17번 핀(3V3)이 아니다 (본문 15절)",
                    "Raspberry Pi GPIO는 3.3V 논리이며 5V 신호를 직접 받지 않는다. 핀 기능은 보드 핀맵으로 확인한다"]


# --- 접점 바운스 모델 (본문 13절) ---
@dataclass(frozen=True)
class ContactSignal:
    """버튼 핀의 논리 값: 처음 값과 '값이 뒤집히는 시각' 목록. 풀업 + 버튼 → GND라서 떼면 1, 누르면 0."""
    initial_level: int
    change_times: np.ndarray
    span_seconds: float

    def levels_at(self, times: np.ndarray) -> np.ndarray:
        flips = np.searchsorted(self.change_times, np.asarray(times, dtype=float), side="right")
        return np.bitwise_xor(self.initial_level, flips % 2)

    def final_level(self) -> int:
        return int(self.initial_level ^ (len(self.change_times) % 2))


@dataclass(frozen=True)
class ButtonEvent:
    time_seconds: float
    level: int


def bounced_signal(transitions: Sequence[float], bounce_seconds: float, random: np.random.Generator,
                   span_seconds: float, initial_level: int = 1) -> ContactSignal:
    """전환 시각마다: 첫 변화 → bounce_seconds 동안 무작위로 붙었다 떨어짐 → 끝에는 새 값으로 안정 (설명용 모델)."""
    require_non_negative(bounce_seconds=bounce_seconds)
    require_positive(span_seconds=span_seconds)
    changes: list[float] = []
    for transition in transitions:
        toggles = [transition]
        if bounce_seconds > 0:
            moment = transition
            while True:
                moment += float(random.exponential(bounce_seconds / 6))
                if moment >= transition + bounce_seconds:
                    break
                toggles.append(moment)
            if len(toggles) % 2 == 0:            # 짝수 번 뒤집히면 옛 값 → 창 끝에서 한 번 더 뒤집어 새 값으로 안정
                toggles.append(transition + bounce_seconds)
        changes.extend(toggles)
    return ContactSignal(initial_level, np.array(sorted(changes)), span_seconds)


def raw_events(signal: ContactSignal) -> list[ButtonEvent]:
    """모든 변화를 사건으로 본다 (디바운스 없음)."""
    levels = signal.levels_at(signal.change_times)
    return [ButtonEvent(float(time), int(level)) for time, level in zip(signal.change_times, levels)]


def sampled_events(signal: ContactSignal, read_seconds: float) -> list[ButtonEvent]:
    """read_seconds마다 한 번 읽고, 앞서 읽은 값과 다르면 사건 (본문 13절의 '20~30ms마다 읽기')."""
    require_positive(read_seconds=read_seconds)
    read_times = np.arange(READ_PHASE_SECONDS, signal.span_seconds, read_seconds)
    levels = signal.levels_at(read_times)
    return [ButtonEvent(float(read_times[index]), int(levels[index])) for index in range(1, len(levels))
            if levels[index] != levels[index - 1]]


def stable_events(signal: ContactSignal, stable_seconds: float) -> list[ButtonEvent]:
    """새 값이 stable_seconds 동안 바뀌지 않고 유지되어야 사건으로 인정한다 (안정 시간 디바운스)."""
    require_positive(stable_seconds=stable_seconds)
    boundaries = [0.0, *signal.change_times.tolist(), signal.span_seconds]
    reported = signal.initial_level
    events = []
    for index in range(len(boundaries) - 1):
        level = signal.initial_level ^ (index % 2)
        start, end = boundaries[index], boundaries[index + 1]
        if level != reported and end - start >= stable_seconds:
            reported = level
            events.append(ButtonEvent(start + stable_seconds, level))
    return events


def lockout_events(signal: ContactSignal, lockout_seconds: float) -> list[ButtonEvent]:
    """변화를 받아들이면 lockout_seconds 동안 다른 변화를 무시한다 (gpiozero bounce_time과 비슷한 설명용 모델).
    무시하는 동안 바뀐 값은 다음 변화가 올 때까지 반영되지 않을 수 있다."""
    require_non_negative(lockout_seconds=lockout_seconds)
    reported = signal.initial_level
    last_accepted = -math.inf
    events = []
    for event in raw_events(signal):
        if event.time_seconds - last_accepted >= lockout_seconds and event.level != reported:
            reported = event.level
            last_accepted = event.time_seconds
            events.append(event)
    return events


def method_events(signal: ContactSignal, sample_seconds: float, stable_seconds: float,
                  lockout_seconds: float) -> dict[str, list[ButtonEvent]]:
    return {"raw": raw_events(signal), f"read every {sample_seconds / MILLI:g} ms": sampled_events(signal, sample_seconds),
            f"stable {stable_seconds / MILLI:g} ms": stable_events(signal, stable_seconds),
            f"ignore {lockout_seconds / MILLI:g} ms after edge": lockout_events(signal, lockout_seconds)}


def final_reported_level(signal: ContactSignal, events: Sequence[ButtonEvent]) -> int:
    return events[-1].level if events else signal.initial_level


def bounce_report(bounce_seconds: float, sample_seconds: float, stable_seconds: float, lockout_seconds: float,
                  seed: int) -> list[str]:
    signal = bounced_signal((PRESS_SECONDS, RELEASE_SECONDS), bounce_seconds, np.random.default_rng(seed), SPAN_SECONDS)
    lines = [f"한 번 누르고 뗌, 바운스 {bounce_seconds / MILLI:g} ms (가정 모델, seed {seed}). 기대: 사건 2번 (누름 0, 뗌 1)"]
    for name, events in method_events(signal, sample_seconds, stable_seconds, lockout_seconds).items():
        first = events[0].time_seconds - PRESS_SECONDS if events else None
        final_ok = final_reported_level(signal, events) == signal.final_level()
        lines.append(f"{name:<26}: 사건 {len(events):>2}번, 누른 뒤 첫 반응 "
                     f"{'-' if first is None else f'{first / MILLI:.1f} ms'}, 마지막 값 {'맞음' if final_ok else '틀림'}")
    return lines + ["플로팅과 다르다: 바운스는 기본값이 정해져 있어도 기계 접점 때문에 생긴다 (본문 13절 표)"]


def monte_carlo(bounce_seconds: float, sample_seconds: float, stable_seconds: float, lockout_seconds: float,
                trials: int = MONTE_CARLO_TRIALS, seed: int = BOUNCE_SEED) -> dict[str, tuple[float, float]]:
    """여러 번 눌러 본 결과: 방식별 (사건 수가 2가 아닌 비율, 마지막 값이 틀린 비율)."""
    random = np.random.default_rng(seed)
    totals: dict[str, list[int]] = {}
    for _ in range(trials):
        signal = bounced_signal((PRESS_SECONDS, RELEASE_SECONDS), bounce_seconds, random, SPAN_SECONDS)
        for index, (name, events) in enumerate(method_events(signal, sample_seconds, stable_seconds, lockout_seconds).items()):
            wrong_count = len(events) != 2
            wrong_final = final_reported_level(signal, events) != signal.final_level()
            counts = totals.setdefault(("raw", "sampled", "stable", "lockout")[index], [0, 0])
            counts[0] += int(wrong_count)
            counts[1] += int(wrong_final)
    return {name: (counts[0] / trials, counts[1] / trials) for name, counts in totals.items()}


# --- 본문 16절 코드의 가상 실행 ---
@dataclass(frozen=True)
class VirtualRun:
    pin_signal: ContactSignal
    events: list[ButtonEvent]
    led_on_times: list[tuple[float, float]]
    active_level: int

    def led_is_on(self, time_seconds: float) -> bool:
        return any(start <= time_seconds < end for start, end in self.led_on_times)


def virtual_button_led(pull_up: bool, bounce_time_seconds: float | None, bounce_seconds: float,
                       seed: int = BOUNCE_SEED) -> VirtualRun:
    """Button(17, pull_up=..., bounce_time=...) → when_pressed = led.on, when_released = led.off 를 가상 핀으로 돌린다.
    배선은 본문 16절과 같다: GPIO17 ↔ 버튼 ↔ GND. pull_up=False면 핀은 풀다운으로 0에 머물고 버튼도 0으로 당기므로 변화가 없다."""
    random = np.random.default_rng(seed)
    transitions = [moment for press in VIRTUAL_PRESSES for moment in press]
    if pull_up:
        signal = bounced_signal(transitions, bounce_seconds, random, VIRTUAL_SPAN_SECONDS, initial_level=1)
    else:
        signal = ContactSignal(0, np.array([]), VIRTUAL_SPAN_SECONDS)
    active_level = 0 if pull_up else 1                   # pull_up=True면 Active-Low
    events = lockout_events(signal, bounce_time_seconds or 0.0)
    led_on_times = []
    start = None
    for event in events:
        if event.level == active_level and start is None:
            start = event.time_seconds
        elif event.level != active_level and start is not None:
            led_on_times.append((start, event.time_seconds))
            start = None
    if start is not None:
        led_on_times.append((start, VIRTUAL_SPAN_SECONDS))
    return VirtualRun(signal, events, led_on_times, active_level)


def virtual_run_report(pull_up: bool, bounce_time_seconds: float | None, bounce_seconds: float) -> list[str]:
    run = virtual_button_led(pull_up, bounce_time_seconds, bounce_seconds)
    setting = f"Button(17, pull_up={pull_up}, bounce_time={bounce_time_seconds})"
    lines = [f"{setting} → when_pressed = led.on, when_released = led.off, LED(27)",
             f"실제로 누른 횟수 {len(VIRTUAL_PRESSES)}번, 핀 값 변화 {len(run.pin_signal.change_times)}번(바운스 {bounce_seconds / MILLI:g} ms 가정), "
             f"받아들인 사건 {len(run.events)}번, LED가 켜진 횟수 {len(run.led_on_times)}번"]
    if not pull_up:
        lines.append("pull_up=False: 핀이 0에 머물러 버튼을 눌러도(GND) 변화가 없다 → 'pressed'가 한 번도 생기지 않는다. 회로와 설정이 맞아야 한다")
    elif len(run.led_on_times) > len(VIRTUAL_PRESSES):
        lines.append("바운스 때문에 LED가 누른 횟수보다 많이 켜졌다 꺼졌다 했다. bounce_time이 바운스보다 짧다")
    elif run.led_is_on(VIRTUAL_SPAN_SECONDS - 1e-9):
        lines.append("마지막에 LED가 켜진 채 남았다: 무시하는 동안 뗀 변화가 반영되지 않았다")
    else:
        lines.append("누른 횟수만큼 켜지고, 뗀 뒤에는 꺼져 있다")
    return lines + ["시뮬레이션이다. 실제 보드·라이브러리 버전에서의 동작은 실물 실습에서 확인한다 (본문 16절)"]


# --- 부팅 중 핀 상태 (본문 21절) ---
def default_pin_volts(internal_pull: PullMode, external_pull_down_ohms: float | None,
                      internal_pull_ohms: float = ASSUMED_INTERNAL_PULL_OHMS) -> float | None:
    """프로그램이 설정하기 전 핀이 입력 + 내부 풀(가정)일 때, 드라이버 Enable 입력(전류 무시)이 보는 전압.
    내부 풀과 외부 풀다운이 분압을 만든다. 아무 풀도 없으면 None (정해지지 않음)."""
    if external_pull_down_ohms is not None:
        require_positive(external_pull_down_ohms=external_pull_down_ohms)
    if internal_pull is PullMode.UP:
        if external_pull_down_ohms is None:
            return SUPPLY_VOLTS
        return SUPPLY_VOLTS * external_pull_down_ohms / (internal_pull_ohms + external_pull_down_ohms)
    if internal_pull is PullMode.DOWN or external_pull_down_ohms is not None:
        return 0.0
    return None


def boot_phase_is_default(time_seconds: float) -> bool:
    """0 ~ 부팅 끝, 재부팅 ~ 다시 부팅 끝 동안은 프로그램이 핀을 아직 설정하지 않았다 (가정한 시각)."""
    return time_seconds < ASSUMED_BOOT_SECONDS or REBOOT_SECONDS <= time_seconds < REBOOT_SECONDS + ASSUMED_BOOT_SECONDS


def boot_trace(times: np.ndarray, internal_pull: PullMode, external_pull_down_ohms: float | None) -> np.ndarray:
    default = default_pin_volts(internal_pull, external_pull_down_ohms)
    default_value = np.nan if default is None else default
    return np.array([default_value if boot_phase_is_default(float(time)) else 0.0 for time in times])


def boot_report(internal_pull: PullMode, external_pull_down_ohms: float | None) -> list[str]:
    default = default_pin_volts(internal_pull, external_pull_down_ohms)
    external = "없음" if external_pull_down_ohms is None else ohms_text(external_pull_down_ohms)
    lines = [f"부팅 중 핀: 입력 + 내부 풀 {internal_pull.value} ({ohms_text(ASSUMED_INTERNAL_PULL_OHMS)}, 가정), 외부 풀다운 {external}",
             f"프로그램이 출력 LOW로 설정하기 전까지 {ASSUMED_BOOT_SECONDS:g}초(가정), 재부팅 때 다시 {ASSUMED_BOOT_SECONDS:g}초"]
    if default is None:
        lines.append("Enable 핀 전압이 정해지지 않는다 (플로팅) → 모터가 켜질지 알 수 없다")
    else:
        level = logic_level(default)
        state = {1: "켜진다 (의도하지 않은 동작)", 0: "꺼져 있다", None: "보장되지 않는다"}[level]
        lines.append(f"Enable 핀 {volts_text(default)} → 드라이버 입력 {'?' if level is None else level} → 모터가 {state}")
    return lines + ["'output = 0'이 실행되기 전까지 안전할 것이라는 기대만으로는 부족하다. 외부 풀 저항·Enable 회로로 기본 상태를 정한다 (본문 21절)",
                    "실제 부팅 중 기본 풀 방향은 핀·보드마다 다르다. 보드 문서로 확인한다"]


# --- 그림 ---
def draw_contact_bounce(figure: Figure) -> list[str]:
    zoom_axes, decision_axes = figure.subplots(2, 1)
    signal = bounced_signal((PRESS_SECONDS, RELEASE_SECONDS), ASSUMED_BOUNCE_SECONDS, np.random.default_rng(BOUNCE_SEED), SPAN_SECONDS)
    zoom = np.linspace(PRESS_SECONDS - 2e-3, PRESS_SECONDS + 8e-3, 4000)
    zoom_axes.step((zoom - PRESS_SECONDS) / MILLI, signal.levels_at(zoom), where="post", color="tab:purple")
    zoom_axes.set_xlabel("Time after the finger closes the contact (ms)")
    zoom_axes.set_ylabel("GPIO17 value")
    zoom_axes.set_title(f"Zoom: the contact makes and breaks for a few ms ({ASSUMED_BOUNCE_SECONDS / MILLI:g} ms bounce, assumed)",
                        fontsize=10)
    zoom_axes.grid(alpha=0.3)
    times = np.linspace(0, SPAN_SECONDS, 8000)
    decision_axes.step(times / MILLI, signal.levels_at(times) + 1.5, where="post", color="tab:purple", label="raw (+1.5)")
    stable = stable_events(signal, STABLE_SECONDS)
    reported = np.full(times.shape, signal.initial_level)
    for event in stable:
        reported[times >= event.time_seconds] = event.level
    decision_axes.step(times / MILLI, reported, where="post", color="tab:green", label=f"stable {STABLE_SECONDS / MILLI:g} ms")
    decision_axes.set_yticks([0, 1, 1.5, 2.5], ["0", "1", "0", "1"])
    decision_axes.set_xlabel("Time (ms)")
    decision_axes.legend(fontsize=8, loc="upper right")
    decision_axes.grid(alpha=0.3)
    return bounce_report(ASSUMED_BOUNCE_SECONDS, SAMPLE_SECONDS, STABLE_SECONDS, LECTURE_BOUNCE_TIME_SECONDS, BOUNCE_SEED)


def draw_debounce_methods(figure: Figure) -> list[str]:
    count_axes, final_axes = figure.subplots(1, 2)
    bounce_values = (2e-3, ASSUMED_BOUNCE_SECONDS, 15e-3, ASSUMED_WORN_BOUNCE_SECONDS, 40e-3)
    names = ("raw", "sampled", "stable", "lockout")
    colors = ("tab:gray", "tab:blue", "tab:green", "tab:orange")
    results = [monte_carlo(value, SAMPLE_SECONDS, STABLE_SECONDS, LECTURE_BOUNCE_TIME_SECONDS) for value in bounce_values]
    width = 0.2
    positions = np.arange(len(bounce_values))
    for index, (name, color) in enumerate(zip(names, colors)):
        count_axes.bar(positions + (index - 1.5) * width, [result[name][0] * 100 for result in results], width, color=color, label=name)
        final_axes.bar(positions + (index - 1.5) * width, [result[name][1] * 100 for result in results], width, color=color, label=name)
    for axes, title in ((count_axes, "Presses NOT seen as exactly 2 events (%)"), (final_axes, "Final value wrong (%)")):
        axes.set_xticks(positions, [f"{value / MILLI:g} ms" for value in bounce_values])
        axes.set_xlabel("Bounce length (assumed model)")
        axes.set_title(title, fontsize=10)
        axes.set_ylim(0, 105)
        axes.grid(alpha=0.3, axis="y")
    count_axes.legend(fontsize=8, title=f"read {SAMPLE_SECONDS / MILLI:g} ms / stable {STABLE_SECONDS / MILLI:g} ms / "
                                       f"lockout {LECTURE_BOUNCE_TIME_SECONDS / MILLI:g} ms", title_fontsize=7)
    facts = []
    for value, result in zip(bounce_values, results):
        facts.append(f"바운스 {value / MILLI:g} ms: " + ", ".join(f"{name} {result[name][0] * 100:.0f}%" for name in names)
                     + " (사건 수가 2가 아닌 비율)")
    worst = results[-1]
    facts.append(f"바운스 40 ms: 마지막 값이 틀린 비율 lockout {worst['lockout'][1] * 100:.0f}%, stable {worst['stable'][1] * 100:.0f}%")
    return facts + [f"{MONTE_CARLO_TRIALS}번씩 시뮬레이션. 20~30ms마다 읽는 것만으로 모든 바운스가 사라진다고 보장할 수 없다 (본문 13절)"]


def header_position(physical: int) -> tuple[float, float]:
    """물리 번호 → 그림 좌표. 홀수는 왼쪽 열, 짝수는 오른쪽 열, 1·2번이 맨 위."""
    return (0.0 if physical % 2 else 1.0, -((physical - 1) // 2))


def header_color(name: str) -> str:
    return {"3V3": "tab:red", "5V": "darkred", "GND": "black"}.get(name, "tab:blue" if name.startswith("GPIO") else "gray")


def draw_header(axes: Axes, highlights: Mapping[int, str]) -> None:
    for physical, name in HEADER_PIN_NAMES.items():
        x_position, y_position = header_position(physical)
        size = 0.32 if physical in highlights else 0.22
        axes.add_patch(Circle((x_position, y_position), size, facecolor=header_color(name), edgecolor="black",
                              alpha=1.0 if physical in highlights else 0.35))
        side = -0.5 if x_position == 0 else 1.5
        axes.text(side, y_position, f"{name} ({physical})", ha="right" if x_position == 0 else "left", va="center",
                  fontsize=7 if physical not in highlights else 8, fontweight="bold" if physical in highlights else "normal")
    for physical, note in highlights.items():
        x_position, y_position = header_position(physical)
        axes.annotate(note, (x_position, y_position), xytext=(-5.0 if x_position == 0 else 5.6, y_position - 0.6),
                      fontsize=8, color="tab:red" if "not" in note.lower() else "tab:green",
                      arrowprops={"arrowstyle": "->", "color": "gray"})
    axes.set_xlim(-7.5, 8.5)
    axes.set_ylim(-20.2, 0.8)
    axes.set_aspect("equal")
    axes.set_axis_off()


LECTURE_HIGHLIGHTS = {1: "3.3 V", 6: "GND", 11: "Button(17) = here", 13: "LED(27) = here", 17: "pin 17 is NOT GPIO17"}


def draw_header_map(figure: Figure) -> list[str]:
    axes = figure.subplots()
    draw_header(axes, LECTURE_HIGHLIGHTS)
    axes.set_title("Raspberry Pi 40-pin header: physical numbers vs BCM GPIO names", fontsize=10)
    return header_report([17, 27, 2, 3], [11, 13, 17, 1, 6])


def draw_virtual_button_led(figure: Figure) -> list[str]:
    rows = figure.subplots(4, 1, sharex=True)
    times = np.linspace(0, VIRTUAL_SPAN_SECONDS, 6000)
    pressed = np.zeros(times.shape, dtype=bool)
    for start, end in VIRTUAL_PRESSES:
        pressed |= (times >= start) & (times < end)
    rows[0].step(times, pressed.astype(int), where="post", color="black")
    rows[0].set_ylabel("finger", fontsize=8)
    cases = ((True, LECTURE_BOUNCE_TIME_SECONDS, "pull_up=True, bounce_time=0.03"), (True, None, "pull_up=True, no bounce_time"),
             (False, LECTURE_BOUNCE_TIME_SECONDS, "pull_up=False (wrong for this wiring)"))
    facts = []
    for axes, (pull_up, bounce_time, label) in zip(rows[1:], cases):
        run = virtual_button_led(pull_up, bounce_time, ASSUMED_WORN_BOUNCE_SECONDS)
        axes.step(times, run.pin_signal.levels_at(times) * 0.8 + 1.2, where="post", color="tab:purple", linewidth=0.8)
        axes.step(times, np.array([run.led_is_on(float(time)) for time in times]).astype(int), where="post", color="tab:orange")
        axes.set_yticks([0, 1, 1.2, 2.0], ["LED off", "LED on", "pin 0", "pin 1"], fontsize=7)
        axes.set_title(label, fontsize=9, loc="left")
        facts.append(virtual_run_report(pull_up, bounce_time, ASSUMED_WORN_BOUNCE_SECONDS)[1])
    rows[-1].set_xlabel("Time (s)")
    for axes in rows:
        axes.grid(alpha=0.3)
    return facts + [f"바운스 {ASSUMED_WORN_BOUNCE_SECONDS / MILLI:g} ms(낡은 버튼, 가정). 같은 코드라도 회로 설정과 bounce_time이 맞아야 의도대로 동작한다 (본문 16, 24절)"]


def draw_boot_glitch(figure: Figure) -> list[str]:
    rows = figure.subplots(3, 1, sharex=True)
    times = np.linspace(0, BOOT_SPAN_SECONDS, 2000)
    cases = ((PullMode.UP, None, "internal pull-up during boot (assumed), no external resistor"),
             (PullMode.UP, LECTURE_EXTERNAL_PULL_DOWN_OHMS, "same, plus external 10 kΩ pull-down"),
             (PullMode.NONE, None, "no pull during boot (assumed): floating"))
    facts = []
    for axes, (internal, external, label) in zip(rows, cases):
        trace = boot_trace(times, internal, external)
        axes.plot(times, trace, color="tab:purple")
        undefined = np.isnan(trace)
        axes.fill_between(times, 0, SUPPLY_VOLTS, where=undefined, color="tab:gray", alpha=0.3, step="post")
        enabled = np.where(undefined, False, trace >= ASSUMED_INPUT_HIGH_MINIMUM_VOLTS)
        axes.fill_between(times, 0, SUPPLY_VOLTS, where=enabled, color="tab:red", alpha=0.15, step="post")
        axes.axhline(ASSUMED_INPUT_HIGH_MINIMUM_VOLTS, color="gray", linestyle=":", linewidth=0.8)
        axes.set_ylim(-0.2, 3.6)
        axes.set_ylabel("Enable (V)", fontsize=8)
        axes.set_title(label + "  (red: motor ON, gray: unknown)", fontsize=9, loc="left")
        axes.grid(alpha=0.3)
        facts.append(boot_report(internal, external)[2])
    for axes in rows:
        for moment in (0.0, ASSUMED_BOOT_SECONDS, REBOOT_SECONDS, REBOOT_SECONDS + ASSUMED_BOOT_SECONDS):
            axes.axvline(moment, color="black", linewidth=0.6, linestyle="--")
    for moment, text in ((0.0, "power on"), (ASSUMED_BOOT_SECONDS, "program sets LOW"), (REBOOT_SECONDS, "reboot"),
                         (REBOOT_SECONDS + ASSUMED_BOOT_SECONDS, "program sets LOW")):
        rows[0].text(moment + 0.05, 3.35, text, fontsize=7)
    rows[-1].set_xlabel("Time (s) — boot length assumed 3 s")
    divided = default_pin_volts(PullMode.UP, LECTURE_EXTERNAL_PULL_DOWN_OHMS)
    return facts + [f"외부 10kΩ 풀다운이 내부 풀업 50kΩ(가정)을 이겨 {volts_text(SUPPLY_VOLTS if divided is None else divided)}로 만든다 (분압)",
                    "중요한 출력은 프로그램이 아니라 회로가 기본 상태를 정해야 한다 (본문 21절)"]


FIGURES: dict[str, FigureEntry] = {
    "contact-bounce": FigureEntry("13", "한 번 눌렀는데 왜 여러 번 눌린 것처럼 보이는가?", draw_contact_bounce, (11, 6),
                                  "assumed bounce model, seed 7"),
    "debounce-methods": FigureEntry("13, 16", "20ms마다 읽으면 바운스가 사라지는가?", draw_debounce_methods, (13, 4.6),
                                    "assumed bounce model, 200 runs each"),
    "header-map": FigureEntry("15", "Button(17)의 17은 어느 핀인가?", draw_header_map, (8, 9), "Raspberry Pi 40-pin header"),
    "virtual-button-led": FigureEntry("16, 24", "본문 16절 코드는 가상 핀에서 어떻게 움직이는가?", draw_virtual_button_led, (12, 7),
                                      "simulation, not a run on a board"),
    "boot-glitch": FigureEntry("21", "프로그램이 핀을 설정하기 전에도 안전한가?", draw_boot_glitch, (12, 6.5),
                               "assumed boot timing and pulls"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    bounce = values["bounce-ms"] * MILLI
    sample = values["sample-ms"] * MILLI
    stable = values["stable-ms"] * MILLI
    lockout = values["lockout-ms"] * MILLI
    seed = int(values["seed"])
    signal = bounced_signal((PRESS_SECONDS, RELEASE_SECONDS), bounce, np.random.default_rng(seed), SPAN_SECONDS)
    raw_axes, event_axes = plot_axes
    times = np.linspace(0, SPAN_SECONDS, 8000)
    raw_axes.step(times / MILLI, signal.levels_at(times), where="post", color="tab:purple")
    for moment in np.arange(READ_PHASE_SECONDS, SPAN_SECONDS, sample):
        raw_axes.axvline(moment / MILLI, color="tab:blue", linewidth=0.4, alpha=0.4)
    raw_axes.set_ylim(-0.2, 1.2)
    raw_axes.set_yticks([0, 1], ["0 pressed", "1 released"])
    raw_axes.set_title("raw GPIO17 (pull-up, button to GND); blue lines: read times", fontsize=9, loc="left")
    raw_axes.grid(alpha=0.3)
    events = method_events(signal, sample, stable, lockout)
    colors = ("tab:gray", "tab:blue", "tab:green", "tab:orange")
    for row, ((name, method), color) in enumerate(zip(events.items(), colors)):
        y_position = 3 - row
        event_axes.plot([event.time_seconds / MILLI for event in method], [y_position] * len(method), "|", color=color,
                        markersize=14, markeredgewidth=2)
    event_axes.set_yticks([3, 2, 1, 0], ["raw", "read", "stable", "ignore"])
    event_axes.set_ylim(-0.7, 3.7)
    event_axes.set_xlim(raw_axes.get_xlim())
    event_axes.set_xlabel("Time (ms): press at 100 ms, release at 260 ms")
    event_axes.grid(alpha=0.3, axis="x")
    lines = [f"Bounce     {bounce / MILLI:g} ms", f"Edges      {len(signal.change_times)}", "", "Events (want 2):"]
    for name, method in events.items():
        final_ok = final_reported_level(signal, method) == signal.final_level()
        lines.append(f"  {name.split()[0]:<7}{len(method):>3}{'' if final_ok else '  END WRONG'}")
    return lines + ["", "read   = every", f"  {sample / MILLI:g} ms", f"stable = {stable / MILLI:g} ms",
                    f"ignore = {lockout / MILLI:g} ms", "  after an edge"]


EXPLORE_TITLE = "Debounce explorer: one press and release with contact bounce (assumed model, simulation)"


# --- animate: 가상 Raspberry Pi ---
def build_virtual_pi_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    bounce_time = values["bounce-time-ms"] * MILLI
    pull_up = values["pull-up"] == 1.0
    run = virtual_button_led(pull_up, bounce_time if bounce_time > 0 else None, ASSUMED_WORN_BOUNCE_SECONDS)
    grid = figure.add_gridspec(2, 3, width_ratios=[2.2, 1.2, 3], bottom=0.16, top=0.9, hspace=0.45, wspace=0.25)
    header_axes = figure.add_subplot(grid[:, 0])
    parts_axes = figure.add_subplot(grid[:, 1])
    pin_axes = figure.add_subplot(grid[0, 2])
    led_axes = figure.add_subplot(grid[1, 2], sharex=pin_axes)
    draw_header(header_axes, {11: "GPIO17", 13: "GPIO27", 6: "GND"})
    header_axes.set_title("virtual Raspberry Pi header", fontsize=9)
    times = np.linspace(0, VIRTUAL_SPAN_SECONDS, 6000)
    pin_levels = run.pin_signal.levels_at(times)
    led_levels = np.array([run.led_is_on(float(time)) for time in times]).astype(int)
    pin_axes.step(times, pin_levels, where="post", color="tab:purple", alpha=0.15)
    led_axes.step(times, led_levels, where="post", color="tab:orange", alpha=0.15)
    pin_trace = pin_axes.step([], [], where="post", color="tab:purple", linewidth=1.5)[0]
    led_trace = led_axes.step([], [], where="post", color="tab:orange", linewidth=2)[0]
    pin_axes.set_ylabel("GPIO17 value")
    led_axes.set_ylabel("GPIO27 LED")
    led_axes.set_yticks([0, 1], ["off", "on"])
    led_axes.set_xlabel("Time (s)")
    for axes in (pin_axes, led_axes):
        axes.set_ylim(-0.2, 1.2)
        axes.grid(alpha=0.3)
    parts_axes.set_xlim(0, 4)
    parts_axes.set_ylim(0, 10)
    parts_axes.set_axis_off()
    lamp = Circle((2, 3), 0.9, facecolor="white", edgecolor="black", linewidth=2)
    parts_axes.add_patch(lamp)
    parts_axes.text(2, 1.4, "LED (GPIO27\n→ 330 Ω → GND)", ha="center", fontsize=7)
    button_cap = Circle((2, 7.2), 0.8, facecolor="lightgray", edgecolor="black", linewidth=2)
    parts_axes.add_patch(button_cap)
    parts_axes.text(2, 5.6, "button\n(GPIO17 ↔ GND)", ha="center", fontsize=7)

    def update(frame: int) -> list[str]:
        now = VIRTUAL_SPAN_SECONDS * frame / (ANIMATION_FRAMES - 1)
        shown = times <= now
        pin_trace.set_data(times[shown], pin_levels[shown])
        led_trace.set_data(times[shown], led_levels[shown])
        finger = any(start <= now < end for start, end in VIRTUAL_PRESSES)
        button_cap.set_facecolor("tab:red" if finger else "lightgray")
        lamp.set_facecolor("gold" if run.led_is_on(now) else "white")
        edges = int(np.count_nonzero(run.pin_signal.change_times <= now))
        accepted = sum(1 for event in run.events if event.time_seconds <= now)
        level = int(run.pin_signal.levels_at(np.array([now]))[0])
        return [f"t = {now:4.2f} s   finger {'DOWN' if finger else 'up  '}   GPIO17 = {level}   raw edges {edges:>2}   "
                f"accepted {accepted:>2}   LED {'ON ' if run.led_is_on(now) else 'off'}",
                f"Button(17, pull_up={pull_up}, bounce_time={bounce_time if bounce_time > 0 else None}) → LED(27); "
                f"bounce {ASSUMED_WORN_BOUNCE_SECONDS / MILLI:g} ms assumed. Simulation, no GPIO is touched."]

    return update, ANIMATION_FRAMES


ANIMATION_TITLE = "Lecture section 16 on a virtual Raspberry Pi: Button(17) → LED(27) (simulation)"


def pull_argument(text: str) -> PullMode:
    try:
        return PullMode(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"up, down, none 중 하나: {text}") from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="바운스·핀 번호·가상 실행·부팅 상태 (Raspberry Pi 가정 시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    bounce = commands.add_parser("bounce", help="바운스와 디바운스 방식별 사건 수")
    bounce.add_argument("--bounce-ms", type=float, default=ASSUMED_BOUNCE_SECONDS / MILLI)
    bounce.add_argument("--sample-ms", type=float, default=SAMPLE_SECONDS / MILLI)
    bounce.add_argument("--stable-ms", type=float, default=STABLE_SECONDS / MILLI)
    bounce.add_argument("--lockout-ms", type=float, default=LECTURE_BOUNCE_TIME_SECONDS / MILLI)
    bounce.add_argument("--seed", type=int, default=BOUNCE_SEED)
    header = commands.add_parser("header", help="BCM 번호 ↔ 물리 번호")
    header.add_argument("--bcm", type=int, nargs="*", default=[17, 27])
    header.add_argument("--physical", type=int, nargs="*", default=[11, 13, 17])
    virtual = commands.add_parser("virtual-run", help="본문 16절 코드를 가상 핀으로 시뮬레이션")
    virtual.add_argument("--bounce-time-ms", type=float, default=LECTURE_BOUNCE_TIME_SECONDS / MILLI, help="0이면 bounce_time 없음")
    virtual.add_argument("--no-pull-up", action="store_true", help="pull_up=False로 설정했을 때")
    virtual.add_argument("--bounce-ms", type=float, default=ASSUMED_WORN_BOUNCE_SECONDS / MILLI)
    boot = commands.add_parser("boot", help="부팅 중 Enable 핀 전압")
    boot.add_argument("--internal-pull", type=pull_argument, default=PullMode.UP)
    boot.add_argument("--external-pull-down-ohms", type=float, default=0.0, help="0이면 외부 풀다운 없음")
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "가상 Raspberry Pi에서 본문 16절 코드를 느리게 본다 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "bounce":
            print("\n".join(bounce_report(options.bounce_ms * MILLI, options.sample_ms * MILLI, options.stable_ms * MILLI,
                                          options.lockout_ms * MILLI, options.seed)))
        elif options.command_name == "header":
            print("\n".join(header_report(options.bcm, options.physical)))
        elif options.command_name == "virtual-run":
            require_non_negative(bounce_time_ms=options.bounce_time_ms)
            bounce_time = options.bounce_time_ms * MILLI if options.bounce_time_ms > 0 else None
            print("\n".join(virtual_run_report(not options.no_pull_up, bounce_time, options.bounce_ms * MILLI)))
        elif options.command_name == "boot":
            require_non_negative(external_pull_down_ohms=options.external_pull_down_ohms)
            external = options.external_pull_down_ohms if options.external_pull_down_ohms > 0 else None
            print("\n".join(boot_report(options.internal_pull, external)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_virtual_pi_scene))
        else:
            print(run_figure_command(options, FIGURES))
    except ValueError as error:
        print(f"입력 오류: {error}", file=sys.stderr)
        return 2
    except ExplorerUnavailable as error:
        print(f"실행 환경: {error}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
