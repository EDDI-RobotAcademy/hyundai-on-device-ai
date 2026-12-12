"""Lab 2 연습 문제: 직렬과 병렬 (본문 09, 10절).

확인: python3 check_network_exercises.py
규칙
- 저항 목록 resistances_ohms는 Ω 단위 숫자의 list다. 받은 리스트를 바꾸지 않는다 (append, sort, 원소 대입 금지).
- 다음은 계산하지 말고 ValueError로 거절한다:
  빈 목록, 0 이하의 저항 (0Ω 가지는 단락이라 이 실습의 식으로 다룰 수 없다), nan·inf (math.isfinite)
- 결과는 기본 단위(Ω, V, A)다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def series_resistance_ohms(resistances_ohms: list[float]) -> float:
    """직렬 합성 저항: R1 + R2 + ... (본문 09절).

    예: series_resistance_ohms([220, 330]) → 550
    """
    raise NotImplementedError


def parallel_resistance_ohms(resistances_ohms: list[float]) -> float:
    """병렬 합성 저항: 1 ÷ (1/R1 + 1/R2 + ...) (본문 10절).

    예: parallel_resistance_ohms([1000, 1000]) → 500.0  (각 저항보다 작다)
    """
    raise NotImplementedError


def series_voltage_drops_volts(supply_volts: float, resistances_ohms: list[float]) -> list[float]:
    """직렬로 이은 저항마다 걸리는 전압을 목록 순서대로 돌려준다 (본문 09절).

    전원 전압 supply_volts가 저항 목록 전체의 양 끝에 걸린다고 본다.
    모든 저항에 같은 전류가 흐르므로, 먼저 전류를 구하고 저항마다 V = I × R을 쓴다.
    supply_volts가 nan·inf이면 ValueError.
    예: series_voltage_drops_volts(3.3, [220, 330]) → [1.32, 1.98]  (합은 3.3)
    """
    raise NotImplementedError


def parallel_branch_currents_amperes(supply_volts: float, resistances_ohms: list[float]) -> list[float]:
    """병렬로 이은 가지마다 흐르는 전류를 목록 순서대로 돌려준다 (본문 10절).

    모든 가지의 양 끝에 같은 전압 supply_volts가 걸린다.
    supply_volts가 nan·inf이면 ValueError.
    예: parallel_branch_currents_amperes(3.3, [1000, 1000]) → [0.0033, 0.0033]  (전원 전류는 합 6.6mA)
    """
    raise NotImplementedError
