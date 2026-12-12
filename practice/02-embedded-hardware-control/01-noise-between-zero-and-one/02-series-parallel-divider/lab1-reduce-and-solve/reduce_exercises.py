"""Lab 1 연습 문제: 묶어서 줄이고, 다시 펼쳐 계산한다 (본문 03~07, 14, 22절의 네 단계).

확인: python3 check_reduce_exercises.py
회로는 network_model.py의 Resistor, Series, Parallel로 받는다. 묶음 안에 묶음이 있을 수 있다 (재귀).
규칙
- 숫자는 기본 단위(V, A, Ω)다. nan·inf는 ValueError (math.isfinite).
- 0 이하의 저항, 부품이 하나도 없는 Series/Parallel은 ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""

from network_model import Network, Parallel, Resistor, Series


def equivalent_resistance_ohms(network: Network) -> float:
    """회로 전체를 저항 하나로 바꾼 값 (네 단계 중 ②).

    - Resistor: 그 저항값
    - Series: 부품마다 구한 값의 합
    - Parallel: 1 ÷ (부품마다 구한 값의 역수의 합)
    예: Series((R1 1kΩ, Parallel((R2 2kΩ, R3 2kΩ)))) → 2000.0
    """
    raise NotImplementedError


def element_values(network: Network, voltage_volts: float) -> dict[str, tuple[float, float]]:
    """network 양 끝에 voltage_volts를 걸었을 때 저항마다 (양단 전압 V, 전류 A) (네 단계 중 ③, ④).

    - 먼저 전체 전류 = voltage_volts ÷ 합성 저항 (③)
    - Series: 모든 부품에 같은 전류. 부품마다 전압 = 전류 × 그 부품의 합성 저항
    - Parallel: 모든 부품에 같은 전압. 부품마다 전류 = 전압 ÷ 그 부품의 합성 저항
    - 묶음 안의 묶음은 같은 방법으로 다시 펼친다 (④)
    - 결과는 {"R1": (전압, 전류), ...}. 같은 label이 두 번 나오면 ValueError
    예: R1 + (R2 ∥ R3)에 5V → {"R1": (2.5, 0.0025), "R2": (2.5, 0.00125), "R3": (2.5, 0.00125)}
    """
    raise NotImplementedError
