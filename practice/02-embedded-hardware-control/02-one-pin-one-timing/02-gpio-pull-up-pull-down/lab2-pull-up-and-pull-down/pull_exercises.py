"""Lab 2 연습 문제: 풀 저항 전류, 버튼을 뗀 뒤 HIGH까지 걸리는 시간, 읽은 값의 의미 (본문 05~08, 14절).

확인: python3 check_pull_exercises.py
규칙
- 전압 V, 저항 Ω, 정전용량 F, 시간 s, 전류 A. nan·inf, bool(숫자 자리)은 ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def pull_current_amps(supply_volts: float, resistance_ohms: float) -> float:
    """버튼을 눌러 풀 저항 양단에 전원 전압이 모두 걸릴 때의 전류 = V / R (본문 08절).

    예: (3.3, 10000) → 0.00033, (3.3, 1000) → 0.0033
    supply_volts는 0 이상, resistance_ohms는 0보다 커야 한다 (저항 0은 단락이므로 거절). 아니면 ValueError.
    """
    raise NotImplementedError


def rise_time_seconds(resistance_ohms: float, capacitance_farads: float, supply_volts: float, threshold_volts: float) -> float:
    """버튼을 뗀 뒤 핀이 0V에서 threshold까지 올라가는 시간 = R × C × ln(V / (V - V_th)) (모듈 1 · 3차시 RC 충전).

    예: (10000, 50e-12, 3.3, 2.0) → 약 4.658e-7 (0.47 µs)
    저항·정전용량·전원은 0보다 크고, 0 < threshold < supply여야 한다 (전원 이상이면 영원히 닿지 않는다). 아니면 ValueError.
    """
    raise NotImplementedError


def button_pressed(level: int, active_low: bool) -> bool:
    """읽은 값(0 또는 1)을 '눌림' 여부로 바꾼다 (본문 07, 14절).

    active_low가 True(풀업 + 버튼 → GND)면 0이 눌림, False(풀다운 + 버튼 → 3.3V)면 1이 눌림.
    예: (0, True) → True, (1, True) → False, (1, False) → True
    level은 정수 0 또는 1만 받는다 (True·2·0.0은 ValueError). active_low는 bool만 받는다 (1은 ValueError).
    """
    raise NotImplementedError
