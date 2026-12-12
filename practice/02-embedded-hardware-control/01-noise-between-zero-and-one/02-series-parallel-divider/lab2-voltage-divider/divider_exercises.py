"""Lab 2 연습 문제: 분압과 부하 효과 (본문 10, 11, 13절).

확인: python3 check_divider_exercises.py
회로: Vin ─ top_ohms(R₁) ─ Vout ─ bottom_ohms(R₂) ─ GND. Vout은 GND 기준이다.
규칙
- 숫자는 기본 단위(V, Ω)다. nan·inf는 ValueError (math.isfinite).
- 저항은 0보다 커야 한다. 아니면 ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def divider_output_volts(input_volts: float, top_ohms: float, bottom_ohms: float) -> float:
    """출력에 아무것도 연결하지 않았을 때의 Vout = Vin × R₂ / (R₁ + R₂) (본문 11절).

    예: (3.3, 10000, 10000) → 1.65, (3.3, 10000, 1000) → 0.3
    """
    raise NotImplementedError


def loaded_output_volts(input_volts: float, top_ohms: float, bottom_ohms: float, load_ohms: float) -> float:
    """출력과 GND 사이에 load_ohms 부하를 연결했을 때의 Vout (본문 13절).

    부하는 아래쪽 저항과 병렬이다: R₂ ∥ R_load를 구한 뒤 분압 공식에 넣는다.
    예: (3.3, 10000, 10000, 10000) → 1.1
    load_ohms도 0보다 큰 유한한 숫자여야 한다 (부하가 없으면 divider_output_volts를 쓴다).
    """
    raise NotImplementedError


def bottom_resistor_for_output_ohms(input_volts: float, top_ohms: float, target_output_volts: float) -> float:
    """위쪽 저항이 top_ohms일 때 부하 없는 Vout이 target_output_volts가 되는 아래쪽 저항 (분압 공식을 R₂로 푼다).

    R₂ = R₁ × Vout / (Vin - Vout)
    예: (3.3, 10000, 1.65) → 10000.0, (5.0, 10000, 3.3) → 19411.76...
    목표 전압은 0보다 크고 Vin보다 작아야 한다 (그 밖은 두 저항으로 만들 수 없다). 아니면 ValueError.
    input_volts는 0보다 커야 한다.
    """
    raise NotImplementedError
