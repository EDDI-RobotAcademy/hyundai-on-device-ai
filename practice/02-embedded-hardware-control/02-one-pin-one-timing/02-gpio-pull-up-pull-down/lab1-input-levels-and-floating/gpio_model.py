"""이번 차시 Lab 1~4가 함께 쓰는 GPIO 계산: 논리 레벨 판정, 떠 있는 핀의 결합 잡음, 풀업·풀다운 핀 전압, 상승 시간, 단위 표기.

- 모든 함수는 계산만 한다. Raspberry Pi의 GPIO·레지스터·장치 파일에 접근하지 않는다 (시뮬레이션 전용).
- 전압은 V, 전류는 A, 저항은 Ω, 정전용량은 F, 시간은 초(s)로 받는다. 화면 표기만 mA·kΩ·pF처럼 바꾼다.
- 아래 'ASSUMED_' 값은 설명용 가정이다. 특정 칩의 데이터시트 값이 아니다 (본문 03, 09절: 실제 값은 데이터시트를 따른다).
- 잘못된 입력(nan, inf, bool, 범위 밖)은 ValueError로 거절한다. 검사 함수는 이전 차시 Lab 1의 clock_model을 그대로 쓴다.
"""

from __future__ import annotations

import cmath
import enum
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "01-clock-pll-timing" / "lab1-clock-source-and-pll"))
from clock_model import require_finite, require_non_negative, require_positive, time_text  # noqa: E402,F401  (다시 내보낸다)

SUPPLY_VOLTS = 3.3                      # Raspberry Pi 일반 GPIO의 3.3V 논리 (본문 03, 15절)
ASSUMED_INPUT_LOW_MAXIMUM_VOLTS = 0.8   # VIL 가정값 (설명용. 실제 값은 칩 데이터시트)
ASSUMED_INPUT_HIGH_MINIMUM_VOLTS = 2.0  # VIH 가정값 (설명용)
ASSUMED_INTERNAL_PULL_OHMS = 50e3       # 내부 풀 저항 가정값 (설명용. 칩·온도·전압에 따라 다르다)
ASSUMED_NODE_CAPACITANCE_FARADS = 10e-12     # 핀 + 짧은 배선의 정전용량 가정값
ASSUMED_COUPLING_CAPACITANCE_FARADS = 0.1e-12  # 근처 교류 배선·손과 핀 사이 기생 결합 가정값
MAINS_HERTZ = 60.0                      # 국내 상용 전원 주파수
MAINS_PEAK_VOLTS = 220.0 * math.sqrt(2)  # 220 V rms의 최댓값 ≈ 311 V


class PullMode(enum.Enum):
    """입력 핀의 기본 전압을 무엇이 정하는가. 버튼 배선은 풀 방향의 반대쪽이다 (본문 05~07절)."""
    NONE = "none"   # 아무도 정하지 않는다 (플로팅). 이 실습에서는 버튼이 GND 쪽에 있다고 본다
    UP = "up"       # 저항 → 3.3V, 버튼 → GND (Active-Low)
    DOWN = "down"   # 저항 → GND, 버튼 → 3.3V (Active-High)

    @classmethod
    def from_slider(cls, value: float) -> PullMode:
        """슬라이더 0/1/2 → NONE/UP/DOWN."""
        modes = {0.0: cls.NONE, 1.0: cls.UP, 2.0: cls.DOWN}
        if value not in modes:
            raise ValueError(f"pull은 0(none), 1(up), 2(down): {value!r}")
        return modes[value]


# --- 논리 레벨 ---
def require_thresholds(input_low_maximum: float, input_high_minimum: float) -> None:
    require_finite(input_low_maximum=input_low_maximum, input_high_minimum=input_high_minimum)
    if not input_low_maximum < input_high_minimum:
        raise ValueError(f"VIL({input_low_maximum})은 VIH({input_high_minimum})보다 작아야 한다")


def logic_level(volts: float, input_low_maximum: float = ASSUMED_INPUT_LOW_MAXIMUM_VOLTS,
                input_high_minimum: float = ASSUMED_INPUT_HIGH_MINIMUM_VOLTS) -> int | None:
    """VIL 이하 → 0, VIH 이상 → 1, 그 사이 → None (어느 쪽으로 읽힐지 보장되지 않는다, 본문 03절)."""
    require_finite(volts=volts)
    require_thresholds(input_low_maximum, input_high_minimum)
    if volts <= input_low_maximum:
        return 0
    if volts >= input_high_minimum:
        return 1
    return None


def level_text(level: int | None) -> str:
    return {0: "LOW (0)", 1: "HIGH (1)", None: "보장되지 않음"}[level]


def read_samples(volts: np.ndarray, input_low_maximum: float, input_high_minimum: float,
                 random: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """여러 번 읽은 값. 보장되지 않는 구간에서는 0과 1이 제멋대로 나온다고 모델링한다 (seed로 재현).
    돌려주는 값: (읽은 비트 0/1, 보장되지 않는 구간이었는가)."""
    require_thresholds(input_low_maximum, input_high_minimum)
    samples = np.asarray(volts, dtype=float)
    undefined = (samples > input_low_maximum) & (samples < input_high_minimum)
    bits = np.where(samples >= input_high_minimum, 1, 0)
    bits = np.where(undefined, random.integers(0, 2, samples.shape), bits)
    return bits.astype(int), undefined


def count_changes(bits: np.ndarray) -> int:
    values = np.asarray(bits)
    return int(np.count_nonzero(values[1:] != values[:-1])) if values.size > 1 else 0


# --- 떠 있는 핀과 결합 잡음 (본문 04절) ---
def coupling_transfer(resistance_ohms: float | None, coupling_farads: float, node_farads: float,
                      frequency_hertz: float) -> complex:
    """교류 배선 전압 → 핀 전압의 비율. 핀은 node_farads로 GND에, resistance_ohms로 레일에 묶여 있다.
    v_pin / v_source = jωCcR / (1 + jω(C + Cc)R). 저항이 없으면(None) 정전용량 분압 Cc / (C + Cc)."""
    require_non_negative(coupling_farads=coupling_farads)
    require_positive(node_farads=node_farads, frequency_hertz=frequency_hertz)
    if resistance_ohms is None:
        return complex(coupling_farads / (coupling_farads + node_farads))
    require_positive(resistance_ohms=resistance_ohms)
    angular = 2 * math.pi * frequency_hertz
    return 1j * angular * coupling_farads * resistance_ohms / (1 + 1j * angular * (node_farads + coupling_farads) * resistance_ohms)


def coupled_ripple_volts(resistance_ohms: float | None, coupling_farads: float = ASSUMED_COUPLING_CAPACITANCE_FARADS,
                         node_farads: float = ASSUMED_NODE_CAPACITANCE_FARADS, source_peak_volts: float = MAINS_PEAK_VOLTS,
                         frequency_hertz: float = MAINS_HERTZ) -> float:
    """핀에 실리는 결합 잡음의 최댓값(V). 저항이 작을수록(단단히 묶을수록) 작다."""
    require_non_negative(source_peak_volts=source_peak_volts)
    return source_peak_volts * abs(coupling_transfer(resistance_ohms, coupling_farads, node_farads, frequency_hertz))


@dataclass(frozen=True)
class PinCondition:
    """핀 전압 시뮬레이션 조건. floating_center_volts는 떠 있는 핀의 평균 전압(정해지지 않는 값을 하나 골라 둔 가정)."""
    pull: PullMode
    resistance_ohms: float = ASSUMED_INTERNAL_PULL_OHMS
    coupling_farads: float = ASSUMED_COUPLING_CAPACITANCE_FARADS
    node_farads: float = ASSUMED_NODE_CAPACITANCE_FARADS
    floating_center_volts: float = 1.4
    supply_volts: float = SUPPLY_VOLTS


def pin_voltage_trace(elapsed_seconds: np.ndarray, condition: PinCondition) -> np.ndarray:
    """버튼을 누르지 않은 입력 핀의 전압. 평균(풀 방향의 레일, 플로팅이면 가정값) + 60Hz 결합 잡음.
    핀의 보호 다이오드가 레일 밖으로 나가지 못하게 잡는다고 보고 0 ~ 3.3V로 자른다 (장난감 모델)."""
    resistance = None if condition.pull is PullMode.NONE else condition.resistance_ohms
    transfer = coupling_transfer(resistance, condition.coupling_farads, condition.node_farads, MAINS_HERTZ)
    center = {PullMode.NONE: condition.floating_center_volts, PullMode.UP: condition.supply_volts,
              PullMode.DOWN: 0.0}[condition.pull]
    phase = cmath.phase(transfer) if transfer != 0 else 0.0
    ripple = MAINS_PEAK_VOLTS * abs(transfer) * np.sin(2 * math.pi * MAINS_HERTZ * np.asarray(elapsed_seconds, dtype=float) + phase)
    return np.clip(center + ripple, 0.0, condition.supply_volts)


# --- 풀업·풀다운 버튼 회로 (본문 05~08절) ---
def pin_volts(pull: PullMode, pressed: bool, resistance_ohms: float, leakage_amps: float = 0.0,
              supply_volts: float = SUPPLY_VOLTS) -> float | None:
    """버튼 상태별 핀 전압 (이상적 스위치). 입력 누설 전류는 풀 저항에 I×R만큼 전압을 떨어뜨린다.
    NONE에서 버튼이 열려 있으면 None (정해지지 않음, 본문 04절)."""
    require_positive(resistance_ohms=resistance_ohms, supply_volts=supply_volts)
    require_non_negative(leakage_amps=leakage_amps)
    drop = min(leakage_amps * resistance_ohms, supply_volts)
    if pull is PullMode.UP:
        return 0.0 if pressed else supply_volts - drop
    if pull is PullMode.DOWN:
        return supply_volts if pressed else drop
    return 0.0 if pressed else None


def pressed_current_amps(pull: PullMode, resistance_ohms: float, supply_volts: float = SUPPLY_VOLTS) -> float:
    """버튼을 눌렀을 때 풀 저항에 흐르는 전류 = V / R (본문 08절: 3.3V / 10kΩ = 0.33mA). 풀이 없으면 0."""
    require_positive(resistance_ohms=resistance_ohms, supply_volts=supply_volts)
    return 0.0 if pull is PullMode.NONE else supply_volts / resistance_ohms


def rise_time_seconds(resistance_ohms: float, capacitance_farads: float, threshold_volts: float,
                      supply_volts: float = SUPPLY_VOLTS) -> float:
    """버튼을 뗀 뒤 0V에서 threshold까지 걸리는 시간 = RC × ln(V / (V - V_th)) (모듈 1 · 3차시 RC 충전)."""
    require_positive(resistance_ohms=resistance_ohms, capacitance_farads=capacitance_farads, supply_volts=supply_volts)
    require_finite(threshold_volts=threshold_volts)
    if not 0 < threshold_volts < supply_volts:
        raise ValueError(f"threshold는 0과 {supply_volts}V 사이: {threshold_volts}")
    return resistance_ohms * capacitance_farads * math.log(supply_volts / (supply_volts - threshold_volts))


# --- 표기 ---
def scaled_text(value: float, unit: str, scales: tuple[tuple[float, str], ...]) -> str:
    magnitude = abs(value)
    for limit, prefix in scales:
        if magnitude >= limit:
            return f"{value / limit:.4g} {prefix}{unit}"
    return f"{value:.4g} {unit}"


def volts_text(volts: float) -> str:
    return f"{volts:.3g} V" if abs(volts) >= 1 or volts == 0 else scaled_text(volts, "V", ((1e-3, "m"), (1e-6, "µ"), (1e-9, "n")))


def amps_text(amps: float) -> str:
    return "0 A" if amps == 0 else scaled_text(amps, "A", ((1.0, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n")))


def ohms_text(ohms: float) -> str:
    return scaled_text(ohms, "Ω", ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1.0, "")))


def farads_text(farads: float) -> str:
    return "0 F" if farads == 0 else scaled_text(farads, "F", ((1e-6, "µ"), (1e-9, "n"), (1e-12, "p"), (1e-15, "f")))


def watts_text(watts: float) -> str:
    return "0 W" if watts == 0 else scaled_text(watts, "W", ((1.0, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n")))
