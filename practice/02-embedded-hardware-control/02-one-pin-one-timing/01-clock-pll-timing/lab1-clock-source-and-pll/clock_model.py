"""이번 차시 Lab 1~4가 함께 쓰는 클록 계산: 주기·주파수, 분주, 사각파, 단위 표기, 장난감 PLL.

- 모든 함수는 계산만 한다. 장비·GPIO·레지스터에 접근하지 않는다.
- 주파수는 Hz, 시간은 초(s)로 받는다. 화면 표기만 MHz·µs처럼 바꾼다.
- 잘못된 입력(0 이하, nan, inf, bool, 정수 자리에 실수)은 ValueError로 거절한다.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

PLL_LOCK_TOLERANCE = 1e-3          # 출력/목표 주파수 차이 0.1% 안에 머무르면 잠겼다고 본다 (장난감 모델의 기준)
PLL_LOCK_HOLD_CYCLES = 20          # 그 상태가 기준 클록 20주기 이상 이어져야 한다
PLL_INTEGRAL_RATIO = 0.25          # 적분 이득 = 비례 이득² × 0.25 (진동 없이 빨리 붙도록 고른 설명용 값)


def require_finite(**values: float) -> None:
    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{name}은(는) 유한한 숫자여야 한다: {value!r}")


def require_positive(**values: float) -> None:
    require_finite(**values)
    for name, value in values.items():
        if value <= 0:
            raise ValueError(f"{name}은(는) 0보다 커야 한다: {value!r}")


def require_non_negative(**values: float) -> None:
    require_finite(**values)
    for name, value in values.items():
        if value < 0:
            raise ValueError(f"{name}은(는) 0 이상이어야 한다: {value!r}")


def require_whole(minimum: int, **values: int) -> None:
    """정수(bool 제외)이고 minimum 이상인가. 분주비·카운트는 정수여야 한다."""
    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name}은(는) 정수여야 한다: {value!r}")
        if value < minimum:
            raise ValueError(f"{name}은(는) {minimum} 이상이어야 한다: {value!r}")


def whole_from_float(name: str, value: float) -> int:
    """명령줄·슬라이더에서 온 12.0 같은 값을 정수로 바꾼다. 12.5처럼 정수가 아니면 거절한다."""
    require_finite(**{name: value})
    if not float(value).is_integer():
        raise ValueError(f"{name}은(는) 정수여야 한다: {value!r}")
    return int(value)


def period_seconds(frequency_hertz: float) -> float:
    """T = 1 / f (본문 02절)."""
    require_positive(frequency_hertz=frequency_hertz)
    return 1 / frequency_hertz


def frequency_hertz(period: float) -> float:
    """f = 1 / T (본문 02절)."""
    require_positive(period_seconds=period)
    return 1 / period


def divided_hertz(input_hertz: float, divisor: int) -> float:
    """f_out = f_in / N (본문 06절). N은 1 이상의 정수."""
    require_positive(input_hertz=input_hertz)
    require_whole(1, divisor=divisor)
    return input_hertz / divisor


def pll_output_hertz(reference_hertz: float, multiplier: int, divider: int = 1) -> float:
    """잠긴 PLL의 결과 관계만 나타낸 식: 기준 × 배수 ÷ 분주 (본문 04, 05절). 실제 칩 내부 경로가 아니다."""
    require_positive(reference_hertz=reference_hertz)
    require_whole(1, multiplier=multiplier, divider=divider)
    return reference_hertz * multiplier / divider


def square_wave(elapsed_seconds: np.ndarray, frequency: float, duty_ratio: float = 0.5) -> np.ndarray:
    """0/1 사각파. 시각 0에서 HIGH로 시작한다 (상승 에지가 k/f에 있다)."""
    require_positive(frequency=frequency)
    if not 0 <= duty_ratio <= 1:
        raise ValueError(f"duty_ratio는 0~1: {duty_ratio}")
    phase = np.mod(np.asarray(elapsed_seconds, dtype=float) * frequency, 1.0)
    return (phase < duty_ratio).astype(float)


def rising_edges_until(elapsed_seconds: float, frequency: float) -> int:
    """시각 0부터 elapsed_seconds까지(포함) 지난 상승 에지 수. 시각 0의 에지도 센다."""
    require_positive(frequency=frequency)
    require_non_negative(elapsed_seconds=elapsed_seconds)
    return int(math.floor(elapsed_seconds * frequency + 1e-9)) + 1


def time_text(seconds: float) -> str:
    """1e-3 → '1 ms', 4.1667e-9 → '4.167 ns'. 유효 숫자 4자리."""
    magnitude = abs(seconds)
    for limit, scale, unit in ((1.0, 1.0, "s"), (1e-3, 1e3, "ms"), (1e-6, 1e6, "µs"), (0.0, 1e9, "ns")):
        if magnitude >= limit:
            return f"{seconds * scale:.4g} {unit}"
    return f"{seconds * 1e9:.4g} ns"


def frequency_text(hertz: float) -> str:
    """240e6 → '240 MHz', 32768 → '32.77 kHz'. 유효 숫자 4자리."""
    magnitude = abs(hertz)
    for limit, scale, unit in ((1e9, 1e-9, "GHz"), (1e6, 1e-6, "MHz"), (1e3, 1e-3, "kHz")):
        if magnitude >= limit:
            return f"{hertz * scale:.4g} {unit}"
    return f"{hertz:.4g} Hz"


# --- 장난감 PLL (본문 05절의 '비교 → 조정 → 피드백'을 숫자로 보이기 위한 모델) ---
@dataclass(frozen=True)
class PllTrace:
    """기준 클록 한 주기마다 기록한 값. 실제 칩의 PLL 회로·잠금 시간이 아니다."""
    output_ratio: np.ndarray        # 출력 주파수 / 목표 주파수 (1이면 목표)
    phase_error_cycles: np.ndarray  # 기준 위상 - 분주된 피드백 위상 (기준 클록 주기 단위)
    lock_cycle: int | None          # 잠긴 것으로 본 첫 기준 주기 번호. 끝까지 못 잠기면 None


def simulate_pll(start_offset_ratio: float, loop_gain: float, cycles: int = 400) -> PllTrace:
    """분주된 피드백과 기준의 위상 차이를 보고 발진 주파수를 고치는 이산 루프.

    start_offset_ratio: 루프가 움직이기 전 발진기의 오차 (-0.1이면 목표보다 10% 느림)
    loop_gain: 위상 차이 1주기당 주파수 보정량 (목표 대비 비율). 크면 빨리 붙지만 지나치면 흔들린다.
    배수 N과 기준 주파수는 결과의 단위만 바꾸므로 비율로 계산한다 (출력/N이 기준과 비교된다).
    """
    require_finite(start_offset_ratio=start_offset_ratio)
    require_positive(loop_gain=loop_gain)
    require_whole(PLL_LOCK_HOLD_CYCLES, cycles=cycles)
    if not -0.9 < start_offset_ratio < 0.9:
        raise ValueError(f"start_offset_ratio는 -0.9 ~ 0.9: {start_offset_ratio}")
    free_running = 1 + start_offset_ratio
    integral_gain = PLL_INTEGRAL_RATIO * loop_gain ** 2
    ratio = free_running
    reference_phase = feedback_phase = accumulated_error = 0.0
    ratios = np.empty(cycles)
    errors = np.empty(cycles)
    for cycle in range(cycles):
        reference_phase += 1.0
        feedback_phase += ratio
        error = reference_phase - feedback_phase
        accumulated_error += error
        ratio = free_running + loop_gain * error + integral_gain * accumulated_error
        ratios[cycle] = ratio
        errors[cycle] = error
    return PllTrace(ratios, errors, first_locked_cycle(ratios))


def first_locked_cycle(output_ratio: np.ndarray) -> int | None:
    """그 뒤로 끝까지 |비율 - 1| < 0.1%인 첫 주기. 마지막 20주기 안에서 처음 들어왔다면 아직 판단하지 않는다(None)."""
    inside = np.abs(output_ratio - 1) < PLL_LOCK_TOLERANCE
    outside = np.flatnonzero(~inside)
    first = 0 if outside.size == 0 else int(outside[-1]) + 1
    return first if len(output_ratio) - first >= PLL_LOCK_HOLD_CYCLES else None
