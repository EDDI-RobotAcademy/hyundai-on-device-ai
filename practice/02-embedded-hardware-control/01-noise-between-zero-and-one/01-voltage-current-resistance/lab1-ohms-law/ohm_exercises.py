"""Lab 1 연습 문제: 단위를 붙여 읽고, 옴의 법칙으로 계산한다 (본문 06, 07, 12, 22절).

확인: python3 check_ohm_exercises.py
규칙
- 계산 함수는 기본 단위(V, A, Ω, W)의 숫자를 받고 float로 돌려준다. 어떤 단위인지는 인자 이름에 적혀 있다.
- 전기적으로 뜻이 없는 입력은 계산하지 말고 ValueError로 거절한다. 0이나 None을 돌려주어 숨기지 않는다.
- nan, inf 같은 유한하지 않은 숫자도 ValueError로 거절한다 (math.isfinite).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def parse_quantity(text: str, unit_symbol: str) -> float:
    """'3mA', '4.7kΩ', '3.3 V' 같은 글자를 기본 단위의 숫자로 바꾼다 (본문 06절).

    - unit_symbol은 "V", "A", "Ω", "W" 중 하나다. 다른 글자면 ValueError
    - text의 끝은 unit_symbol이어야 한다. 다르면 ValueError ("3mA"를 전압으로 읽지 않는다)
    - 저항은 "Ω"(그리스 문자 오메가) 대신 "ohm"으로 적어도 된다 ("330ohm")
    - 단위 바로 앞의 접두어: "u" 또는 "µ" 또는 "μ" = 0.000001, "m" = 0.001, "k" = 1000, "M" = 1000000
      대소문자를 구별한다. "m"과 "M"은 10억 배 차이다. "K"는 접두어가 아니다
    - 숫자와 단위 사이의 빈칸은 허용한다 ("10 mA")
    - 단위가 없는 숫자("330"), 숫자가 없는 글자("mA"), 모르는 접두어("10KΩ")는 ValueError
    예: parse_quantity("3mA", "A") → 0.003,  parse_quantity("4.7kΩ", "Ω") → 4700.0
    """
    raise NotImplementedError


def calculate_current_amperes(voltage_volts: float, resistance_ohms: float) -> float:
    """저항 양단 전압과 저항값으로 전류를 구한다: I = V ÷ R (본문 07절 사례 A).

    - resistance_ohms가 0 이하이면 ValueError. 0Ω은 단락이라 이 식으로 전류를 정할 수 없다
    - 전압이 음수이면 전류도 음수다 (방향이 반대라는 뜻)
    예: calculate_current_amperes(3.3, 330) → 0.01
    """
    raise NotImplementedError


def calculate_voltage_volts(current_amperes: float, resistance_ohms: float) -> float:
    """저항에 흐르는 전류와 저항값으로 저항 양단 전압을 구한다: V = I × R (본문 07절 사례 B).

    - resistance_ohms가 0 이하이면 ValueError
    예: calculate_voltage_volts(0.005, 680) → 3.4
    """
    raise NotImplementedError


def calculate_resistance_ohms(voltage_volts: float, current_amperes: float) -> float:
    """저항 양단 전압과 전류로 저항값을 구한다: R = V ÷ I (본문 07절 사례 C).

    - current_amperes가 0이면 ValueError. 전류가 흐르지 않으면(열린 회로) 저항을 정할 수 없다
    - 전압과 전류의 부호가 반대여서 저항이 음수로 나오면 ValueError (이 실습의 저항은 수동 소자다)
    예: calculate_resistance_ohms(5.0, 0.010) → 500.0
    """
    raise NotImplementedError


def calculate_power_watts(voltage_volts: float, current_amperes: float) -> float:
    """부품 양단 전압과 그 부품에 흐르는 전류로 전력을 구한다: P = V × I (본문 12절).

    예: calculate_power_watts(3.3, 0.01) → 0.033  (33 mW)
    """
    raise NotImplementedError
