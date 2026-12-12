"""Lab 4 연습 문제: 계산값을 예상 범위로 만들고, 측정값과 비교하고, 발열을 확인한다 (본문 16, 17, 20, 22절).

확인: python3 check_reading_exercises.py
분압 회로: Vin ─ top_ohms ─ Vout ─ bottom_ohms ─ GND.
규칙
- 숫자는 기본 단위(V, Ω, W)다. nan·inf는 ValueError (math.isfinite).
- 저항은 0보다 커야 한다. 허용오차(%)는 0 이상 100 미만이다. 아니면 ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""

from reading_model import NEAR_RAIL_FRACTION, ReadingVerdict  # noqa: F401  (연습 문제에서 쓴다)


def divider_output_range_volts(input_volts: float, top_ohms: float, bottom_ohms: float,
                               tolerance_percent: float) -> tuple[float, float]:
    """두 저항이 각자 ±tolerance_percent 안에서 어긋날 때 부하 없는 Vout의 (최솟값, 최댓값).

    - 가장 낮은 Vout: 위쪽은 가장 크게, 아래쪽은 가장 작게
    - 가장 높은 Vout: 위쪽은 가장 작게, 아래쪽은 가장 크게
    예: (3.3, 10000, 10000, 5) → (1.5675, 1.7325), 허용오차 0이면 (1.65, 1.65)
    input_volts는 0 이상이어야 한다.
    """
    raise NotImplementedError


def classify_divider_reading(measured_volts: float, input_volts: float, top_ohms: float, bottom_ohms: float,
                             tolerance_percent: float) -> ReadingVerdict:
    """측정한 Vout을 판정한다. 아래 순서대로 처음 맞는 것을 돌려준다.

    1. divider_output_range_volts 범위 안(경계 포함) → WITHIN_TOLERANCE
    2. measured ≤ Vin × NEAR_RAIL_FRACTION → NEAR_ZERO
    3. measured ≥ Vin × (1 - NEAR_RAIL_FRACTION) → NEAR_SUPPLY
    4. 범위보다 낮다 → LOWER_THAN_EXPECTED
    5. 범위보다 높다 → HIGHER_THAN_EXPECTED
    예: (1.10, 3.3, 10000, 10000, 5) → LOWER_THAN_EXPECTED (10kΩ 부하, 본문 13절)
    input_volts는 0보다 커야 한다. measured_volts는 유한한 숫자여야 한다 (음수는 리드를 바꿔 낀 것이므로 ValueError).
    """
    raise NotImplementedError


def elements_over_rating(element_values: dict[str, tuple[float, float]], rating_watts: float) -> list[str]:
    """저항마다 (전압 V, 전류 A)를 받아 소비 전력 |V × I|가 정격 rating_watts보다 큰 저항 이름을 이름순으로 (본문 17절).

    element_values는 Lab 1 element_values()가 돌려주는 모양이다. 인자 딕셔너리를 바꾸지 않는다.
    예: ({"R1": (5.0, 0.005), "R2": (12.0, 0.03)}, 0.25) → ["R2"]   (25mW, 360mW)
    rating_watts는 0보다 커야 한다. 값 안의 nan·inf도 ValueError. 빈 딕셔너리면 [].
    """
    raise NotImplementedError
