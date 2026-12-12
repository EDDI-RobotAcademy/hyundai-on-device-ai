"""Lab 1 연습 문제: 시정수와 계단 응답 (본문 05~08절).

확인: python3 check_time_constant_exercises.py
규칙
- 숫자는 기본 단위(Ω, F, s, V)다. 10µF는 10e-6 F다. nan·inf는 ValueError (math.isfinite).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다 (math.exp, math.log).
"""


def time_constant_seconds(resistance_ohms: float, capacitance_farads: float) -> float:
    """τ = R × C. 둘 다 0보다 커야 한다. 아니면 ValueError.

    예: (3300, 10e-6) → 0.033 (33ms, 본문 06절)
    """
    raise NotImplementedError


def capacitor_volts(final_volts: float, initial_volts: float, time_constant_seconds: float,
                    elapsed_seconds: float) -> float:
    """입력이 바뀐 뒤 elapsed_seconds가 지났을 때의 커패시터(출력) 전압.

    V(t) = final + (initial - final) × e^(-t/τ)
    - 충전: (3.3, 0, 0.033, 0.033) → 약 2.086 (1τ에 63.2%, 본문 07절)
    - 방전: (0, 3.3, 0.033, 0.033) → 약 1.214 (1τ에 남은 36.8%)
    τ는 0보다 커야 하고, elapsed_seconds는 0 이상이어야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def time_to_reach_fraction_seconds(time_constant_seconds: float, fraction: float) -> float:
    """최종 변화량의 fraction(0 이상 1 미만)에 도달하는 시간 = -τ × ln(1 - fraction).

    예: (0.033, 0.95) → 약 0.0989 (약 3τ, 본문 07, 08절)
    fraction이 1이면 이상적인 RC는 영원히 도달하지 못하므로 ValueError. 0 미만, 1 이상, τ ≤ 0도 ValueError.
    """
    raise NotImplementedError
