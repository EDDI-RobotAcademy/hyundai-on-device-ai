"""Lab 3 연습 문제: LED 전류 제한 저항, 저항의 전력, 4색 띠 읽기 (본문 11~13절).

확인: python3 check_led_exercises.py
규칙
- 숫자는 기본 단위(V, A, Ω, W)다. nan·inf는 ValueError (math.isfinite).
- LED는 본문 11절처럼 "켜져 있는 동안 양단 전압이 forward_volts로 일정하다"는 단순한 모델로 계산한다.
  실제 LED의 전압·전류 관계는 곡선이고 종류·온도마다 다르다. 실제 값은 부품 사양서로 확인한다.
- 받은 리스트를 바꾸지 않는다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def led_current_amperes(supply_volts: float, forward_volts: float, resistance_ohms: float) -> float:
    """전원 - 저항 - LED 직렬 회로의 전류 (본문 11절).

    - 저항 양단 전압 = supply_volts - forward_volts, 전류 = 저항 양단 전압 ÷ resistance_ohms
    - supply_volts가 forward_volts 이하이면 0.0 (이 모델에서는 LED를 켤 전압이 남지 않는다)
    - resistance_ohms가 0 이하이면 ValueError (저항 없이 연결: 이 모델로 전류를 정할 수 없다 — 손상 위험)
    - forward_volts가 0 이하이면 ValueError (LED 모델이 아니다)
    예: led_current_amperes(3.3, 2.0, 470) → 0.002765957...  (약 2.8mA)
    """
    raise NotImplementedError


def minimum_series_resistance_ohms(supply_volts: float, forward_volts: float, maximum_current_amperes: float) -> float:
    """LED 전류가 maximum_current_amperes를 넘지 않게 하는 가장 작은 직렬 저항 (본문 11, 17절).

    - (supply_volts - forward_volts) ÷ maximum_current_amperes
    - maximum_current_amperes가 0 이하이면 ValueError
    - supply_volts가 forward_volts 이하이면 ValueError (저항으로 맞출 문제가 아니다: 전압이 모자란다)
    - forward_volts가 0 이하이면 ValueError
    예: minimum_series_resistance_ohms(3.3, 2.0, 0.005) → 260.0
    """
    raise NotImplementedError


def resistor_power_watts(current_amperes: float, resistance_ohms: float) -> float:
    """저항에서 열로 바뀌는 전력: P = I² × R (본문 12절).

    - resistance_ohms가 0 이하이면 ValueError
    예: resistor_power_watts(0.01, 330) → 0.033
    """
    raise NotImplementedError


DIGIT_COLORS = ("black", "brown", "red", "orange", "yellow", "green", "blue", "violet", "grey", "white")   # 0~9


def decode_four_bands(colors: list[str]) -> tuple[float, float]:
    """4색 띠 저항을 읽어 (저항값 Ω, 허용오차 %)를 돌려준다 (본문 13절).

    - colors는 소문자 영어 색 이름 4개: [첫 숫자, 둘째 숫자, 배수, 허용오차]
    - 숫자 띠: DIGIT_COLORS의 위치가 숫자다 (black 0 ... white 9). gold·silver는 숫자 띠가 될 수 없다
    - 배수 띠: 숫자 색이면 10의 (그 숫자)제곱, gold는 0.1, silver는 0.01
    - 허용오차 띠: brown 1, red 2, green 0.5, blue 0.25, violet 0.1, grey 0.05, gold 5, silver 10 (%)
    - 4개가 아니거나, 모르는 색이거나, 그 자리에 올 수 없는 색이면 ValueError
    예: decode_four_bands(["orange", "orange", "brown", "gold"]) → (330.0, 5.0)
    """
    raise NotImplementedError
