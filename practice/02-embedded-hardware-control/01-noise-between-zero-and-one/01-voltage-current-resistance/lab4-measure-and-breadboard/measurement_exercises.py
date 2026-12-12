"""Lab 4 연습 문제: 계산이 만든 '예상 범위'와 멀티미터 연결 판단 (본문 13, 14, 21절).

확인: python3 check_measurement_exercises.py
규칙
- 숫자는 기본 단위(V, A, Ω)와 퍼센트(%)다. nan·inf는 ValueError (math.isfinite).
- 범위는 (작은 값, 큰 값) 튜플로 돌려준다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""

from meter_model import Connection, MeterVerdict, Quantity


def resistance_range_ohms(nominal_ohms: float, tolerance_percent: float) -> tuple[float, float]:
    """표시값과 허용오차로 실제 저항이 있을 수 있는 범위를 구한다 (본문 13절).

    - (nominal × (1 - tolerance/100), nominal × (1 + tolerance/100))
    - nominal_ohms가 0 이하이면 ValueError
    - tolerance_percent가 0보다 작거나 100 이상이면 ValueError
    예: resistance_range_ohms(330, 5) → (313.5, 346.5)
    """
    raise NotImplementedError


def current_range_amperes(supply_volts: float, nominal_ohms: float, tolerance_percent: float) -> tuple[float, float]:
    """저항 하나에 supply_volts가 걸릴 때, 허용오차 때문에 생기는 전류의 예상 범위 (본문 21절).

    - 저항이 가장 클 때 전류가 가장 작다. 순서에 주의한다
    - supply_volts가 0보다 작으면 ValueError (이 함수는 0 이상의 전압만 다룬다)
    - 저항·허용오차 규칙은 resistance_range_ohms와 같다
    예: current_range_amperes(3.3, 330, 5) → (0.009523..., 0.010526...)
    """
    raise NotImplementedError


def judge_meter_setup(quantity: Quantity, connection: Connection, circuit_is_powered: bool) -> MeterVerdict:
    """멀티미터를 이렇게 연결하면 어떻게 되는지 판단한다 (본문 14절, 20절 오해 6).

    아래 규칙을 위에서부터 차례로 적용한다.
    1. 저항 측정인데 회로에 전원이 켜져 있다 → DO_NOT_MEASURE_POWERED
    2. 전류 측정을 병렬로 연결했다 → SHORT_CIRCUIT_RISK (전원이 꺼져 있어도: 켜는 순간 단락이다)
    3. 올바른 연결 — 전압은 병렬, 전류는 직렬, 저항은 (전원을 끈 회로에서) 병렬
       - 전압·전류인데 전원이 꺼져 있다 → MISLEADING_READING (0이 나오지만 회로 고장이라는 뜻이 아니다)
       - 그 밖에는 → SAFE_TO_MEASURE
    4. 나머지 (전압을 직렬로, 저항을 직렬로) → MISLEADING_READING
    저항의 '병렬'은 부품 양 끝에 프로브를 댄다는 뜻이다. 가능하면 부품을 회로에서 떼어 잰다 (본문 14절).
    """
    raise NotImplementedError
