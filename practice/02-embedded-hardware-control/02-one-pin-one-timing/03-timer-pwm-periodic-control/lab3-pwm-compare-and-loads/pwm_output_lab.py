"""Lab 3: PWM도 결국 타이머가 만든다 — 비교값, 주파수와 단계 수, 소프트웨어·하드웨어 PWM, 순간 전압과 평균, LED 밝기, 서보 펄스
(본문 12~18, 22절).

명령:
  compare [--period-ticks N] [--compare C]
        본문 13절: 8틱 주기에서 비교값 3 → HIGH 3틱 = 37.5%. 비교 규칙(<, <=)에 따라 달라지는 것, 100%·0%를 내는 값
  steps [--counter-hertz F] [--counts N [N ...]]
        본문 14절 표: 고정 1MHz 카운터에서 한 주기 카운트 수 → PWM 주파수, 듀티 조정 단위
  levels
        본문 22절 LEDC 예의 듀티 값 0·64·128·192 (8비트, 1kHz) → 듀티비, HIGH 시간, 이상적 평균 전압
  jitter [--duty-percent D] [--seed N]
        같은 1kHz PWM을 소프트웨어 반복문과 하드웨어 카운터로 만들 때 주기·듀티의 흔들림 (본문 15절)
  average [--duty-percent D] [--tau-ms T [T ...]]
        3.3V PWM은 1.65V가 아니다: 순간 전압과 RC 필터를 거친 평균 (본문 12절)
  servo [--bits B [B ...]]
        20ms 주기의 1.0/1.5/2.0ms 펄스 → 듀티 5/7.5/10%, 분해능에 따른 펄스 폭 단계 (본문 17절)
  explore [...] [--snapshot 파일.png]    듀티·주파수·카운터 클록·RC·소프트웨어 지연 → 파형과 평균
  animate [--compare C] [--save 파일.gif]
        8틱 카운터가 세는 동안 비교값과 만나 핀이 바뀌는 모습, 화면 속 LED 밝기
  list / draw 이름 [이름 ...] [--output 폴더]  (draw all은 전부)

시뮬레이션 전용이다. PWM 주변장치·GPIO에 접근하지 않는다. ESP32 LEDC 코드(본문 22절)는 저장소에 넣지 않았고 실행하지 않았다.
소프트웨어 PWM의 지연 분포, RC 값, LED 밝기 인식 모델(CIE 1976 L*, 빛의 양이 듀티에 비례한다고 가정), 서보의 1.0~2.0ms ↔ 0~180° 대응은
설명용 가정이다. 실제 LED·서보의 특성은 데이터시트로 확인한다.
"""

from __future__ import annotations

import argparse
import enum
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
sys.path.insert(1, str(HERE.parents[2] / "01-noise-between-zero-and-one" / "01-voltage-current-resistance" / "lab1-ohms-law"))
from animation_tool import (ControlSpecification, ExplorerUnavailable, SceneUpdate, add_animate_command,  # noqa: E402
                            run_animate_command)
from clock_model import (frequency_text, require_non_negative, require_positive, require_whole, time_text,  # noqa: E402
                         whole_from_float)
from explorer_tool import add_explore_command, run_explore_command  # noqa: E402
from figure_tool import FigureEntry, add_figure_commands, run_figure_command  # noqa: E402

DEFAULT_OUTPUT = HERE / "figures"
MILLI = 1e-3
MICRO = 1e-6
SUPPLY_VOLTS = 3.3
LECTURE_PERIOD_TICKS = 8                   # 본문 13절
LECTURE_COMPARE = 3
LECTURE_COUNTER_HERTZ = 1e6                # 본문 14절: 분주 후 1MHz
LECTURE_COUNTS = (100, 256, 1000)
FAST_COUNTER_HERTZ = 80e6                  # 비교용: 분주하지 않은 80MHz (이전 차시 Lab 3의 가정과 같다)
LECTURE_PWM_HERTZ = 1000.0                 # 본문 22절: PWM_HZ = 1000
LECTURE_PWM_BITS = 8                       # 본문 22절: PWM_BITS = 8
LECTURE_LEDC_LEVELS = (0, 64, 128, 192)    # 본문 22절: levels
LECTURE_SERVO_PERIOD_SECONDS = 20e-3       # 본문 17절
LECTURE_SERVO_PULSES = (1.0e-3, 1.5e-3, 2.0e-3)
ASSUMED_SERVO_DEGREES = 180.0              # 1.0~2.0ms ↔ 0~180°로 가정 (모델마다 다르다)
ASSUMED_SOFTWARE_DELAY_SECONDS = 15e-6     # 소프트웨어 PWM: 핀을 바꾸는 코드가 늦게 도는 평균 시간 (가정)
ASSUMED_INTERRUPTION_PROBABILITY = 0.03    # 가끔 다른 작업이 끼어드는 비율 (가정)
ASSUMED_INTERRUPTION_SECONDS = (200e-6, 400e-6)
ASSUMED_TAU_SECONDS = (0.2e-3, 10e-3)      # RC 시간 상수 예 (10kΩ × 20nF, 10kΩ × 1µF)
PICOSECOND_DECIMALS = 12
JITTER_CYCLES = 400
JITTER_SEED = 3
CIE_LINEAR_LIMIT = 0.008856                # CIE 1976 L*: 아주 어두운 영역은 선형
ANIMATION_PERIODS = 3
ANIMATION_SUBFRAMES = 4

EXPLORE_CONTROLS = (
    ControlSpecification("duty-percent", "Duty (%)", 0.0, 100.0, 25.0, 1.0),
    ControlSpecification("pwm-hertz", "PWM frequency (Hz)", 100.0, 20000.0, LECTURE_PWM_HERTZ, 100.0),
    ControlSpecification("counter-megahertz", "Counter clock (MHz)", 1.0, 80.0, LECTURE_COUNTER_HERTZ / 1e6, 1.0),
    ControlSpecification("tau-ms", "RC time constant (ms)", 0.05, 20.0, 2.0, 0.05),
    ControlSpecification("software-delay-us", "Software PWM delay (us)", 0.0, 100.0, ASSUMED_SOFTWARE_DELAY_SECONDS / MICRO, 5.0),
)
ANIMATION_CONTROLS = (
    ControlSpecification("compare", "Compare value", 0.0, float(LECTURE_PERIOD_TICKS), float(LECTURE_COMPARE), 1.0),
)


# --- 본문 13절: 카운터와 비교값 ---
class CompareRule(enum.Enum):
    BELOW = "HIGH while counter < compare"
    UP_TO = "HIGH while counter <= compare"


def pwm_levels(period_ticks: int, compare: int, rule: CompareRule = CompareRule.BELOW) -> list[int]:
    """카운터 0, 1, ..., period_ticks-1 동안 핀 값. 비교값을 포함하는지는 칩마다 다르다 (본문 13절)."""
    require_whole(1, period_ticks=period_ticks)
    require_whole(0, compare=compare)
    if compare > period_ticks:
        raise ValueError(f"비교값 {compare}가 주기 {period_ticks}틱보다 크다")
    return [int(count < compare if rule is CompareRule.BELOW else count <= compare) for count in range(period_ticks)]


def duty_ratio(period_ticks: int, compare: int, rule: CompareRule = CompareRule.BELOW) -> float:
    levels = pwm_levels(period_ticks, compare, rule)
    return sum(levels) / len(levels)


def compare_report(period_ticks: int, compare: int) -> list[str]:
    lines = [f"한 주기 {period_ticks}틱 (카운터 0 ~ {period_ticks - 1}), 비교값 {compare}"]
    for rule in CompareRule:
        levels = pwm_levels(period_ticks, compare, rule)
        lines.append(f"  {rule.value:<30}: {''.join(map(str, levels))} → HIGH {sum(levels)}틱 = 듀티 {sum(levels) / period_ticks * 100:g}%")
    return lines + [f"'<' 규칙: 0%는 비교값 0, 100%는 비교값 {period_ticks}. {period_ticks}단계 카운터인데 값은 0 ~ {period_ticks}의 "
                    f"{period_ticks + 1}가지가 필요하다",
                    f"'<=' 규칙: 비교값 0이어도 1틱은 HIGH라 0%를 낼 수 없다 (최소 {1 / period_ticks * 100:g}%)",
                    "그래서 '완전히 켜기·끄기' 값이 라이브러리·버전마다 다를 수 있다 (본문 22절의 버전 주의). 실제 규칙은 칩 사양으로 확인한다"]


# --- 본문 14절: 주파수와 단계 수 ---
def pwm_frequency_hertz(counter_hertz: float, period_ticks: int) -> float:
    """PWM 주파수 = 카운터 클록 ÷ 한 주기 카운트 수."""
    require_positive(counter_hertz=counter_hertz)
    require_whole(1, period_ticks=period_ticks)
    return counter_hertz / period_ticks


def steps_report(counter_hertz: float, counts: Sequence[int]) -> list[str]:
    lines = [f"카운터 클록 {frequency_text(counter_hertz)} (본문 14절의 고정 카운터)"]
    for count in counts:
        frequency = pwm_frequency_hertz(counter_hertz, count)
        lines.append(f"  한 주기 {count:>5}틱 → {frequency:>12,.2f} Hz, 듀티 조정 단위 {100 / count:.3g}%, "
                     f"{math.log2(count):.3g}비트 상당")
    return lines + ["주파수를 올리려면 한 주기 틱 수를 줄여야 하고, 그만큼 듀티를 거칠게 나눈다. 카운터 클록이 정해져 있으면 둘을 함께 얻을 수 없다",
                    "실제 ESP32 LEDC는 클록 선택·분주·비트 수에 따라 가능한 조합이 다르다 (본문 14절). 이전 차시 Lab 3도 같은 관계를 80MHz에서 본다"]


def levels_report() -> list[str]:
    full_scale = 2 ** LECTURE_PWM_BITS
    period = 1 / LECTURE_PWM_HERTZ
    lines = [f"본문 22절: {LECTURE_PWM_HERTZ:g}Hz, {LECTURE_PWM_BITS}비트 → 한 주기 {full_scale}단계, 주기 {time_text(period)}"]
    for level in LECTURE_LEDC_LEVELS:
        ratio = level / full_scale
        lines.append(f"  duty = {level:>3} → {ratio * 100:5.2f}%, HIGH {time_text(ratio * period) if level else '0 s':>8}, "
                     f"이상적 평균 {SUPPLY_VOLTS * ratio:.3f} V (순간 전압은 0V 또는 3.3V)")
    return lines + ["'<' 규칙이라면 완전 ON은 256이다. 본문 22절의 4.0 버전 설명(완전 ON = 256)과 같은 계산이다. 3.x에서의 동작은 그 버전 문서로 확인한다",
                    "delay(1000)은 HIGH·LOW를 만들지 않는다. 그동안 파형은 주변장치가 만든다 (본문 22, 29절)"]


# --- 본문 15절: 소프트웨어 PWM과 하드웨어 PWM ---
@dataclass(frozen=True)
class PwmEdges:
    rising: np.ndarray
    falling: np.ndarray

    def periods(self) -> np.ndarray:
        """연속 상승 에지 간격. 실수 나눗셈의 마지막 자리 차이가 '지터'로 보이지 않게 1ps 단위로 반올림한다."""
        return np.round(np.diff(self.rising), PICOSECOND_DECIMALS)

    def duties(self) -> np.ndarray:
        return (self.falling[:-1] - self.rising[:-1]) / self.periods()

    def level_at(self, times: np.ndarray) -> np.ndarray:
        rises = np.searchsorted(self.rising, times, side="right")
        falls = np.searchsorted(self.falling, times, side="right")
        return (rises > falls).astype(int)


def hardware_pwm_edges(frequency: float, duty: float, cycles: int, counter_hertz: float) -> PwmEdges:
    """카운터가 만드는 PWM: 에지는 카운터 틱에 맞춰 정확히 반복된다 (주기·비교값은 정수 틱으로 반올림)."""
    require_positive(frequency=frequency, counter_hertz=counter_hertz)
    require_whole(1, cycles=cycles)
    if not 0 <= duty <= 1:
        raise ValueError(f"duty는 0~1: {duty}")
    period_ticks = max(1, round(counter_hertz / frequency))
    compare = round(duty * period_ticks)
    starts = np.arange(cycles) * period_ticks / counter_hertz
    return PwmEdges(starts, starts + compare / counter_hertz)


def software_pwm_edges(frequency: float, duty: float, cycles: int, random: np.random.Generator,
                       mean_delay: float = ASSUMED_SOFTWARE_DELAY_SECONDS) -> PwmEdges:
    """반복문 하나가 시각을 확인해 핀을 바꾸는 PWM: 에지마다 늦게 도는 시간(지수 분포)과 가끔 끼어드는 다른 작업이 더해진다.
    반복문은 하나라서 에지는 순서대로만 생긴다: 앞 에지가 늦으면 다음 에지는 그보다 앞설 수 없다."""
    require_positive(frequency=frequency)
    require_non_negative(mean_delay=mean_delay)
    require_whole(1, cycles=cycles)
    if not 0 <= duty <= 1:
        raise ValueError(f"duty는 0~1: {duty}")
    period = 1 / frequency
    edge_count = 2 * cycles
    base = random.exponential(mean_delay, edge_count) if mean_delay > 0 else np.zeros(edge_count)
    interrupted = random.random(edge_count) < ASSUMED_INTERRUPTION_PROBABILITY
    delays = base + interrupted * random.uniform(*ASSUMED_INTERRUPTION_SECONDS, edge_count)
    scheduled = (np.arange(cycles)[:, None] * period + np.array([0.0, duty * period])).ravel()   # 상승, 하강, 상승, ...
    edges = np.empty(edge_count)
    previous = -math.inf
    for index in range(edge_count):
        previous = max(float(scheduled[index]), previous) + float(delays[index])
        edges[index] = previous
    return PwmEdges(edges[0::2], edges[1::2])


def jitter_lines(name: str, edges: PwmEdges) -> str:
    periods = edges.periods()
    duties = edges.duties()
    return (f"{name}: 주기 {time_text(float(periods.min()))} ~ {time_text(float(periods.max()))} "
            f"(흔들림 폭 {time_text(float(periods.max() - periods.min()))}), 듀티 {duties.min() * 100:.1f} ~ {duties.max() * 100:.1f}%")


def jitter_report(duty: float, seed: int) -> list[str]:
    hardware = hardware_pwm_edges(LECTURE_PWM_HERTZ, duty, JITTER_CYCLES, LECTURE_COUNTER_HERTZ)
    software = software_pwm_edges(LECTURE_PWM_HERTZ, duty, JITTER_CYCLES, np.random.default_rng(seed))
    return [f"{LECTURE_PWM_HERTZ:g}Hz, 듀티 {duty * 100:g}%, {JITTER_CYCLES}주기. 소프트웨어 지연은 평균 {time_text(ASSUMED_SOFTWARE_DELAY_SECONDS)}, "
            f"{ASSUMED_INTERRUPTION_PROBABILITY * 100:g}% 확률로 {time_text(ASSUMED_INTERRUPTION_SECONDS[0])}~"
            f"{time_text(ASSUMED_INTERRUPTION_SECONDS[1])} 끼어듦 (가정, seed {seed})",
            jitter_lines("하드웨어 (1MHz 카운터)", hardware), jitter_lines("소프트웨어 (반복문)", software),
            "하드웨어 PWM은 CPU가 다른 일을 해도 주변장치가 파형을 유지한다. 그래도 클록 품질·분주 오차·설정 변경 시점의 제약은 남는다 (본문 15절)",
            "Raspberry Pi 4는 하드웨어 PWM 두 채널을 GPIO12·13·18·19에 낼 수 있다(보드 문서로 확인). "
            "Python 라이브러리의 PWM이 소프트웨어 방식인지는 실물 실습에서 확인한다"]


# --- 본문 12, 16절: 순간 전압, 평균, LED 밝기 ---
def filtered_ripple_volts(supply_volts: float, duty: float, frequency: float, tau: float) -> tuple[float, float]:
    """RC 필터 출력이 정상 상태에서 오르내리는 범위 (최솟값, 최댓값). 평균은 duty × supply_volts."""
    require_positive(supply_volts=supply_volts, frequency=frequency, tau=tau)
    if not 0 <= duty <= 1:
        raise ValueError(f"duty는 0~1: {duty}")
    period = 1 / frequency
    rise = math.exp(-duty * period / tau)
    fall = math.exp(-(1 - duty) * period / tau)
    highest = supply_volts * (1 - rise) / (1 - rise * fall)
    return highest * fall, highest


def filtered_trace(times: np.ndarray, levels: np.ndarray, supply_volts: float, tau: float) -> np.ndarray:
    """0V에서 시작하는 RC 필터 출력 (구간마다 입력이 일정하다고 보고 정확히 계산)."""
    require_positive(tau=tau)
    output = np.empty(times.shape)
    volts = 0.0
    output[0] = volts
    for index in range(1, len(times)):
        target = supply_volts * levels[index - 1]
        volts = target + (volts - target) * math.exp(-(times[index] - times[index - 1]) / tau)
        output[index] = volts
    return output


def perceived_lightness_percent(duty: float) -> float:
    """CIE 1976 L*로 근사한 '느끼는 밝기'(0~100). 빛의 양이 듀티에 비례한다고 가정한다 (설명용 모델)."""
    if not 0 <= duty <= 1:
        raise ValueError(f"duty는 0~1: {duty}")
    if duty <= CIE_LINEAR_LIMIT:
        return 903.3 * duty
    return 116 * duty ** (1 / 3) - 16


def duty_for_lightness(lightness_percent: float) -> float:
    """perceived_lightness_percent의 역함수."""
    if not 0 <= lightness_percent <= 100:
        raise ValueError(f"밝기는 0~100: {lightness_percent}")
    if lightness_percent <= 903.3 * CIE_LINEAR_LIMIT:
        return lightness_percent / 903.3
    return ((lightness_percent + 16) / 116) ** 3


def average_report(duty: float, taus: Sequence[float]) -> list[str]:
    lines = [f"{SUPPLY_VOLTS:g}V, {LECTURE_PWM_HERTZ:g}Hz, 듀티 {duty * 100:g}%: 핀은 {SUPPLY_VOLTS:g}V와 0V를 오간다. "
             f"평균은 {duty * SUPPLY_VOLTS:.3g}V이지만 그 전압이 계속 나오는 것이 아니다 (본문 12절)"]
    for tau in taus:
        low, high = filtered_ripple_volts(SUPPLY_VOLTS, duty, LECTURE_PWM_HERTZ, tau)
        lines.append(f"  RC 시간 상수 {time_text(tau)} 필터 뒤: {low:.3f} ~ {high:.3f} V (흔들림 {(high - low) * 1000:.0f} mV)")
    lightness = perceived_lightness_percent(duty)
    return lines + [f"LED: 듀티 {duty * 100:g}% → 느끼는 밝기 약 {lightness:.0f}% (CIE L* 모델). "
                    f"절반 밝기(50%)로 느끼려면 듀티 약 {duty_for_lightness(50) * 100:.1f}% (본문 16절)",
                    "LED에는 전류 제한 저항을 두고, 모터처럼 큰 부하는 GPIO에 직접 연결하지 않는다 (본문 16, 18절)"]


# --- 본문 17절: 서보 펄스 ---
def servo_duty_percent(pulse: float, period: float) -> float:
    require_positive(period=period)
    require_non_negative(pulse=pulse)
    if pulse > period:
        raise ValueError(f"펄스 {time_text(pulse)}가 주기 {time_text(period)}보다 길다")
    return pulse / period * 100


def servo_report(bits_list: Sequence[int]) -> list[str]:
    period = LECTURE_SERVO_PERIOD_SECONDS
    lines = [f"서보: {time_text(period)}마다 펄스 (본문 17절)"]
    for pulse in LECTURE_SERVO_PULSES:
        lines.append(f"  HIGH {time_text(pulse)} → 듀티 {servo_duty_percent(pulse, period):g}%")
    span = LECTURE_SERVO_PULSES[-1] - LECTURE_SERVO_PULSES[0]
    for bits in bits_list:
        require_whole(1, bits=bits)
        step = period / 2 ** bits
        positions = span / step
        lines.append(f"  {bits:>2}비트, 50Hz: 한 단계 {time_text(step)} → 1.0~2.0ms 사이 {positions:.4g}단계, "
                     f"약 {ASSUMED_SERVO_DEGREES / positions:.3g}°씩 (1.0~2.0ms ↔ 0~180° 가정)")
    return lines + ["서보는 '듀티비'보다 'HIGH 시간'을 위치 명령으로 읽는다. 주기의 대부분은 LOW이므로 듀티 분해능이 거칠면 위치가 거칠다",
                    "서보 전원은 GPIO에서 공급하지 않는다. 알맞은 전원과 공통 GND가 필요하다 (본문 17절)"]


# --- 그림 ---
def draw_compare_eight_ticks(figure: Figure) -> list[str]:
    counter_axes, below_axes, up_to_axes = figure.subplots(3, 1, sharex=True, height_ratios=[1.4, 1, 1])
    periods = 3
    ticks = np.arange(periods * LECTURE_PERIOD_TICKS + 1)
    counts = ticks % LECTURE_PERIOD_TICKS
    counter_axes.step(ticks, counts, where="post", color="tab:green")
    counter_axes.axhline(LECTURE_COMPARE - 0.5, color="tab:orange", linestyle="--", label=f"compare = {LECTURE_COMPARE}")
    for tick in ticks[:-1]:
        counter_axes.text(tick + 0.5, counts[tick] + 0.25, str(counts[tick]), ha="center", fontsize=7)
    counter_axes.set_ylabel("counter")
    counter_axes.set_ylim(-0.5, 8.5)
    counter_axes.legend(fontsize=8, loc="upper right")
    for axes, rule in ((below_axes, CompareRule.BELOW), (up_to_axes, CompareRule.UP_TO)):
        levels = pwm_levels(LECTURE_PERIOD_TICKS, LECTURE_COMPARE, rule) * periods
        axes.step(ticks, [*levels, levels[-1]], where="post", color="tab:purple")
        axes.set_yticks([0, 1], ["LOW", "HIGH"])
        axes.set_ylim(-0.2, 1.3)
        axes.set_title(f"{rule.value}: duty {duty_ratio(LECTURE_PERIOD_TICKS, LECTURE_COMPARE, rule) * 100:g}%", fontsize=9, loc="left")
    up_to_axes.set_xlabel("Timer ticks (8 ticks = one PWM period)")
    for axes in (counter_axes, below_axes, up_to_axes):
        axes.set_xticks(range(0, periods * LECTURE_PERIOD_TICKS + 1, 2))
        axes.grid(alpha=0.3)
    return compare_report(LECTURE_PERIOD_TICKS, LECTURE_COMPARE)[:5]


def draw_frequency_versus_steps(figure: Figure) -> list[str]:
    axes = figure.subplots()
    counts = np.unique(np.round(np.logspace(1, 5, 300)).astype(int))
    for counter_hertz, color, label in ((LECTURE_COUNTER_HERTZ, "tab:blue", "1 MHz counter (lecture section 14)"),
                                        (FAST_COUNTER_HERTZ, "tab:gray", "80 MHz counter (for comparison)")):
        axes.loglog(counter_hertz / counts, 100 / counts, color=color, label=label)
    for count in LECTURE_COUNTS:
        frequency = LECTURE_COUNTER_HERTZ / count
        axes.plot(frequency, 100 / count, "o", color="tab:blue")
        axes.annotate(f"{count} ticks: {frequency:,.2f} Hz, step {100 / count:.2g}%", (frequency, 100 / count),
                      textcoords="offset points", xytext=(8, -12), fontsize=8)
    axes.set_xlabel("PWM frequency (Hz): faster to the right")
    axes.set_ylabel("Smallest duty change (%): coarser upward")
    axes.set_title("With a fixed counter clock, a faster PWM gets coarser duty steps", fontsize=10)
    axes.grid(alpha=0.3, which="both")
    axes.legend(loc="upper left", fontsize=8)
    return steps_report(LECTURE_COUNTER_HERTZ, LECTURE_COUNTS)[1:4]


def draw_software_versus_hardware(figure: Figure) -> list[str]:
    wave_axes, histogram_axes = figure.subplots(1, 2, width_ratios=[1.5, 1])
    duty = 0.25
    hardware = hardware_pwm_edges(LECTURE_PWM_HERTZ, duty, JITTER_CYCLES, LECTURE_COUNTER_HERTZ)
    software = software_pwm_edges(LECTURE_PWM_HERTZ, duty, JITTER_CYCLES, np.random.default_rng(JITTER_SEED))
    period = 1 / LECTURE_PWM_HERTZ
    phase = np.linspace(-0.1 * period, 0.6 * period, 1500)
    for cycle in range(0, 60):
        times = cycle * period + phase
        wave_axes.plot(phase / MICRO, software.level_at(times) + 1.4, color="tab:red", alpha=0.08)
        wave_axes.plot(phase / MICRO, hardware.level_at(times), color="tab:blue", alpha=0.08)
    wave_axes.set_yticks([0, 1, 1.4, 2.4], ["0", "1", "0", "1"])
    wave_axes.text(phase[-1] / MICRO, 2.25, "software", ha="right", color="tab:red")
    wave_axes.text(phase[-1] / MICRO, 0.85, "hardware", ha="right", color="tab:blue")
    wave_axes.set_xlabel("Time within one period (us): 60 periods drawn on top of each other")
    wave_axes.set_title("Each period overlaid: edges that move show jitter", fontsize=10)
    wave_axes.grid(alpha=0.3)
    histogram_axes.hist(software.periods() / MICRO, bins=40, color="tab:red", alpha=0.7, label="software")
    histogram_axes.axvline(float(hardware.periods()[0]) / MICRO, color="tab:blue", linewidth=3, label="hardware (all equal)")
    histogram_axes.set_xlabel("Measured period (us), target 1000 us")
    histogram_axes.set_ylabel(f"Periods (of {JITTER_CYCLES - 1})")
    histogram_axes.legend(fontsize=8)
    histogram_axes.grid(alpha=0.3)
    return jitter_report(duty, JITTER_SEED)[1:3]


def draw_instant_versus_average(figure: Figure) -> list[str]:
    rows = figure.subplots(len(ASSUMED_TAU_SECONDS) + 1, 1, sharex=True)
    duty = 0.5
    period = 1 / LECTURE_PWM_HERTZ
    times = np.linspace(0, 40 * period, 20001)
    levels = hardware_pwm_edges(LECTURE_PWM_HERTZ, duty, 41, LECTURE_COUNTER_HERTZ).level_at(times)
    rows[0].plot(times / MILLI, levels * SUPPLY_VOLTS, color="tab:purple", linewidth=0.8)
    rows[0].set_title("Pin voltage: only 0 V or 3.3 V, never 1.65 V", fontsize=9, loc="left")
    for axes, tau in zip(rows[1:], ASSUMED_TAU_SECONDS):
        axes.plot(times / MILLI, filtered_trace(times, levels, SUPPLY_VOLTS, tau), color="tab:green")
        low, high = filtered_ripple_volts(SUPPLY_VOLTS, duty, LECTURE_PWM_HERTZ, tau)
        axes.set_title(f"After an RC filter, time constant {time_text(tau)}: settles to {low:.2f} ~ {high:.2f} V", fontsize=9, loc="left")
    for axes in rows:
        axes.axhline(duty * SUPPLY_VOLTS, color="gray", linestyle=":", linewidth=1)
        axes.set_ylabel("V")
        axes.set_ylim(-0.2, 3.6)
        axes.grid(alpha=0.3)
    rows[-1].set_xlabel("Time (ms), 1 kHz, duty 50%; dotted line = 1.65 V average")
    return average_report(duty, ASSUMED_TAU_SECONDS)[:3]


def draw_led_perceived_brightness(figure: Figure) -> list[str]:
    axes = figure.subplots()
    duties = np.linspace(0, 1, 501)
    axes.plot(duties * 100, [perceived_lightness_percent(float(duty)) for duty in duties], color="tab:orange",
              label="perceived lightness (CIE L* model)")
    axes.plot([0, 100], [0, 100], color="gray", linestyle="--", label="if perception were linear")
    half = duty_for_lightness(50)
    axes.plot([half * 100, half * 100, 0], [0, 50, 50], color="tab:blue", linestyle=":")
    axes.plot([50, 50, 0], [0, perceived_lightness_percent(0.5), perceived_lightness_percent(0.5)], color="tab:red", linestyle=":")
    axes.annotate(f"duty {half * 100:.1f}% looks half as bright", (half * 100, 50), xytext=(30, 30), fontsize=9,
                  arrowprops={"arrowstyle": "->"})
    axes.annotate(f"duty 50% looks about {perceived_lightness_percent(0.5):.0f}%", (50, perceived_lightness_percent(0.5)),
                  xytext=(55, 62), fontsize=9, arrowprops={"arrowstyle": "->"})
    for level in LECTURE_LEDC_LEVELS[1:]:
        ratio = level / 2 ** LECTURE_PWM_BITS
        axes.plot(ratio * 100, perceived_lightness_percent(ratio), "o", color="black", markersize=4)
    axes.set_xlabel("PWM duty (%)  (black dots: lecture section 22 levels 64, 128, 192)")
    axes.set_ylabel("Perceived brightness (%)")
    axes.legend(fontsize=8, loc="lower right")
    axes.grid(alpha=0.3)
    return [f"듀티 {level / 256 * 100:g}% (duty = {level}) → 느끼는 밝기 약 {perceived_lightness_percent(level / 256):.0f}%"
            for level in LECTURE_LEDC_LEVELS[1:]] + [f"절반 밝기로 느끼려면 듀티 약 {half * 100:.1f}% (가정한 모델, 본문 16절)"]


def draw_servo_pulses(figure: Figure) -> list[str]:
    wave_axes, step_axes = figure.subplots(1, 2, width_ratios=[1.5, 1])
    period = LECTURE_SERVO_PERIOD_SECONDS
    times = np.linspace(0, 2 * period, 8001)
    for row, pulse in enumerate(LECTURE_SERVO_PULSES):
        levels = (np.mod(times, period) < pulse).astype(float)
        wave_axes.plot(times / MILLI, levels + 1.5 * row, color=("tab:blue", "tab:green", "tab:red")[row])
        wave_axes.text(2 * period / MILLI + 0.4, 1.5 * row + 0.4,
                       f"{pulse / MILLI:g} ms = {servo_duty_percent(pulse, period):g}%", fontsize=8)
    wave_axes.set_yticks([])
    wave_axes.set_xlim(0, 2 * period / MILLI + 8)
    wave_axes.set_xlabel("Time (ms): pulse every 20 ms")
    wave_axes.set_title("Same period, different HIGH time = different position", fontsize=10)
    wave_axes.grid(alpha=0.3, axis="x")
    bits_list = (8, 10, 12, 14, 16)
    span = LECTURE_SERVO_PULSES[-1] - LECTURE_SERVO_PULSES[0]
    degrees = [ASSUMED_SERVO_DEGREES / (span / (period / 2 ** bits)) for bits in bits_list]
    step_axes.bar([str(bits) for bits in bits_list], degrees, color="tab:purple")
    step_axes.set_yscale("log")
    step_axes.set_xlabel("PWM resolution at 50 Hz (bits)")
    step_axes.set_ylabel("Smallest angle step (deg, 1.0~2.0 ms = 0~180 assumed)")
    for index, value in enumerate(degrees):
        step_axes.text(index, value * 1.1, f"{value:.3g}", ha="center", fontsize=8)
    step_axes.grid(alpha=0.3, axis="y")
    return servo_report((8, 16))[1:6]


FIGURES: dict[str, FigureEntry] = {
    "compare-8-ticks": FigureEntry("13", "8틱 카운터와 비교값 3은 어떤 파형을 만드는가?", draw_compare_eight_ticks, (11, 6),
                                   "ideal compare model"),
    "frequency-vs-steps": FigureEntry("14", "1MHz 카운터로 PWM 주파수를 올리면 듀티 단위는?", draw_frequency_versus_steps, (10, 5),
                                      "ideal 1 MHz counter"),
    "software-vs-hardware-pwm": FigureEntry("15", "소프트웨어 PWM과 하드웨어 PWM의 주기는 얼마나 흔들리는가?",
                                            draw_software_versus_hardware, (13, 4.8), "assumed software delays"),
    "instant-vs-average": FigureEntry("12, 16", "50% PWM은 1.65V인가?", draw_instant_versus_average, (12, 6.5), "ideal RC filter"),
    "led-perceived-brightness": FigureEntry("16", "듀티 50%는 밝기 50%로 보이는가?", draw_led_perceived_brightness, (9, 5.5),
                                            "CIE L* model, not a measurement"),
    "servo-pulses": FigureEntry("17", "서보의 펄스 폭과 듀티비는 어떻게 다른가?", draw_servo_pulses, (13, 4.6),
                                "typical teaching values, servo models differ"),
}


# --- explore ---
def redraw_explorer(plot_axes: list[Axes], values: Mapping[str, float]) -> list[str]:
    duty_wanted = values["duty-percent"] / 100
    frequency_wanted = values["pwm-hertz"]
    counter = values["counter-megahertz"] * 1e6
    tau = values["tau-ms"] * MILLI
    delay = values["software-delay-us"] * MICRO
    period_ticks = max(1, round(counter / frequency_wanted))
    compare = round(duty_wanted * period_ticks)
    frequency = pwm_frequency_hertz(counter, period_ticks)
    duty = compare / period_ticks
    period = 1 / frequency
    hardware = hardware_pwm_edges(frequency, duty, 60, counter)
    software = software_pwm_edges(frequency, duty, 60, np.random.default_rng(JITTER_SEED), delay)
    wave_axes, filter_axes = plot_axes
    shown = np.linspace(0, 4 * period, 4000)
    wave_axes.step(shown / MILLI, hardware.level_at(shown) * SUPPLY_VOLTS, where="post", color="tab:blue", label="hardware")
    wave_axes.step(shown / MILLI, software.level_at(shown) * SUPPLY_VOLTS + 4, where="post", color="tab:red", label="software (+4 V)")
    wave_axes.set_title("Pin voltage: hardware (counter) and software (loop) PWM", fontsize=9, loc="left")
    wave_axes.legend(fontsize=7, loc="upper right")
    long_times = np.linspace(0, 60 * period, 12000)
    filtered = filtered_trace(long_times, hardware.level_at(long_times), SUPPLY_VOLTS, tau)
    filter_axes.plot(long_times / MILLI, filtered, color="tab:green")
    filter_axes.axhline(duty * SUPPLY_VOLTS, color="gray", linestyle=":")
    filter_axes.set_ylim(-0.2, 3.6)
    filter_axes.set_xlabel("Time (ms)")
    filter_axes.set_title("After the RC filter (starts from 0 V)", fontsize=9, loc="left")
    for axes in plot_axes:
        axes.grid(alpha=0.3)
    low, high = filtered_ripple_volts(SUPPLY_VOLTS, duty, frequency, tau)
    periods = software.periods()
    return [f"Ticks/period {period_ticks}", f"Compare      {compare}", f"Real freq    {frequency_text(frequency)}",
            f"Real duty    {duty * 100:.2f} %", f"Duty step    {100 / period_ticks:.3g} %", "",
            f"Average      {duty * SUPPLY_VOLTS:.3f} V", f"Ripple       {(high - low) * 1000:.0f} mV",
            f"LED looks    {perceived_lightness_percent(duty):.0f} %", f"Servo-equiv  HIGH {time_text(duty * period)}", "",
            "Software period", f"  {time_text(float(periods.min()))} ~", f"  {time_text(float(periods.max()))}"]


EXPLORE_TITLE = "PWM explorer: counter clock, frequency, duty, RC average (ideal models, assumed software delay)"


# --- animate ---
def build_compare_scene(figure: Figure, values: Mapping[str, float]) -> tuple[SceneUpdate, int]:
    compare = whole_from_float("compare", values["compare"])
    levels = pwm_levels(LECTURE_PERIOD_TICKS, compare)
    total_ticks = ANIMATION_PERIODS * LECTURE_PERIOD_TICKS
    frame_count = total_ticks * ANIMATION_SUBFRAMES
    grid = figure.add_gridspec(2, 2, width_ratios=[3, 1], bottom=0.17, top=0.9, hspace=0.5, wspace=0.15)
    cells_axes = figure.add_subplot(grid[0, 0])
    wave_axes = figure.add_subplot(grid[1, 0])
    lamp_axes = figure.add_subplot(grid[:, 1])
    cells = []
    for count in range(LECTURE_PERIOD_TICKS):
        cell = Rectangle((count, 0), 0.9, 0.9, facecolor="white", edgecolor="black")
        cells_axes.add_patch(cell)
        cells_axes.text(count + 0.45, 0.45, str(count), ha="center", va="center", fontsize=11)
        cells.append(cell)
    cells_axes.axvline(compare - 0.05, color="tab:orange", linewidth=3)
    cells_axes.text(compare - 0.05, 1.05, f"compare = {compare}", ha="center", color="tab:orange", fontsize=9)
    cells_axes.set_xlim(-0.2, LECTURE_PERIOD_TICKS + 0.2)
    cells_axes.set_ylim(-0.2, 1.3)
    cells_axes.set_axis_off()
    cells_axes.set_title("counter value (yellow = now). Pin is HIGH while counter < compare", fontsize=9, loc="left")
    ticks = np.arange(total_ticks + 1)
    pin = [levels[tick % LECTURE_PERIOD_TICKS] for tick in range(total_ticks)]
    wave_axes.step(ticks, [*pin, pin[-1]], where="post", color="tab:purple", alpha=0.15)
    trace = wave_axes.step([], [], where="post", color="tab:purple", linewidth=2)[0]
    wave_axes.set_xlim(0, total_ticks)
    wave_axes.set_ylim(-0.2, 1.3)
    wave_axes.set_yticks([0, 1], ["LOW 0 V", "HIGH 3.3 V"])
    wave_axes.set_xlabel("Timer ticks")
    wave_axes.grid(alpha=0.3)
    lamp_axes.set_xlim(0, 2)
    lamp_axes.set_ylim(0, 3)
    lamp_axes.set_axis_off()
    lamp = Circle((1, 1.7), 0.6, facecolor="white", edgecolor="black", linewidth=2)
    lamp_axes.add_patch(lamp)
    lamp_axes.text(1, 0.6, "LED (average\nbrightness)", ha="center", fontsize=8)

    def update(frame: int) -> list[str]:
        tick = frame // ANIMATION_SUBFRAMES
        count = tick % LECTURE_PERIOD_TICKS
        for index, cell in enumerate(cells):
            cell.set_facecolor("gold" if index == count else "white")
        shown = tick + 1
        trace.set_data(ticks[:shown + 1], [*pin[:shown], pin[shown - 1]])
        average = sum(pin[:shown]) / shown
        lamp.set_facecolor((1.0, 0.85, 0.0, 0.15 + 0.85 * average))
        level = levels[count]
        return [f"tick {tick:>2}   counter {count}   {'<' if count < compare else '>='} compare {compare} → pin "
                f"{'HIGH' if level else 'LOW '}   HIGH so far {sum(pin[:shown])}/{shown} ticks = {average * 100:5.1f} %",
                f"Duty {sum(levels)}/{LECTURE_PERIOD_TICKS} = {sum(levels) / LECTURE_PERIOD_TICKS * 100:g} % (lecture section 13). "
                "Simulation; no PWM hardware is touched."]

    return update, frame_count


ANIMATION_TITLE = "An 8-tick counter meets the compare value: hardware PWM, slowed down (simulation)"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PWM 비교값·주파수·평균·서보 (시뮬레이션)")
    commands = parser.add_subparsers(dest="command_name", required=True)
    compare = commands.add_parser("compare", help="본문 13절 8틱 PWM")
    compare.add_argument("--period-ticks", type=int, default=LECTURE_PERIOD_TICKS)
    compare.add_argument("--compare", type=int, default=LECTURE_COMPARE)
    steps = commands.add_parser("steps", help="본문 14절 표")
    steps.add_argument("--counter-hertz", type=float, default=LECTURE_COUNTER_HERTZ)
    steps.add_argument("--counts", type=int, nargs="+", default=list(LECTURE_COUNTS))
    commands.add_parser("levels", help="본문 22절 듀티 값")
    jitter = commands.add_parser("jitter", help="소프트웨어 vs 하드웨어 PWM")
    jitter.add_argument("--duty-percent", type=float, default=25.0)
    jitter.add_argument("--seed", type=int, default=JITTER_SEED)
    average = commands.add_parser("average", help="순간 전압과 RC 평균, LED 밝기")
    average.add_argument("--duty-percent", type=float, default=50.0)
    average.add_argument("--tau-ms", type=float, nargs="+", default=[tau / MILLI for tau in ASSUMED_TAU_SECONDS])
    servo = commands.add_parser("servo", help="본문 17절 서보 펄스")
    servo.add_argument("--bits", type=int, nargs="+", default=[8, 16])
    add_explore_command(commands, EXPLORE_CONTROLS)
    add_animate_command(commands, ANIMATION_CONTROLS, "8틱 카운터와 비교값을 느리게 본다 (--save면 GIF)")
    add_figure_commands(commands, DEFAULT_OUTPUT)
    return parser


def main(arguments: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(arguments)
    try:
        if options.command_name == "compare":
            print("\n".join(compare_report(options.period_ticks, options.compare)))
        elif options.command_name == "steps":
            print("\n".join(steps_report(options.counter_hertz, options.counts)))
        elif options.command_name == "levels":
            print("\n".join(levels_report()))
        elif options.command_name == "jitter":
            print("\n".join(jitter_report(options.duty_percent / 100, options.seed)))
        elif options.command_name == "average":
            print("\n".join(average_report(options.duty_percent / 100, [tau * MILLI for tau in options.tau_ms])))
        elif options.command_name == "servo":
            print("\n".join(servo_report(options.bits)))
        elif options.command_name == "explore":
            print(run_explore_command(options, EXPLORE_TITLE, 2, EXPLORE_CONTROLS, redraw_explorer))
        elif options.command_name == "animate":
            print(run_animate_command(options, ANIMATION_TITLE, ANIMATION_CONTROLS, build_compare_scene))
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
