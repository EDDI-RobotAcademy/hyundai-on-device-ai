"""Lab 3 연습 문제: LED 전류, 5V 신호 분압, Open-Drain 공유선의 값 (본문 11, 12, 19절).

확인: python3 check_output_exercises.py
규칙
- 전압 V, 저항 Ω, 전류 A. nan·inf, bool(숫자 자리)은 ValueError.
- 인자로 받은 리스트를 바꾸지 않는다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def led_current_amps(supply_volts: float, forward_volts: float, resistance_ohms: float) -> float:
    """출력 → 저항 → LED → GND 회로의 전류 = (V - Vf) / R (본문 11절, 이상적 LED·이상적 출력).

    예: (3.3, 2.0, 330) → 약 0.00394 (3.94 mA), (3.3, 3.0, 330) → 약 0.000909
    순방향 전압이 전원 이상이면 LED가 켜지지 않는다고 보고 0.0을 돌려준다: (3.3, 3.3, 330) → 0.0
    전압·저항은 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def divider_output_volts(input_volts: float, top_ohms: float, bottom_ohms: float) -> float:
    """분압 출력 = V_in × R_bottom / (R_top + R_bottom). R_top은 신호 쪽, R_bottom은 GND 쪽 (본문 19절, 모듈 1 · 2차시).

    예: (5.0, 10000, 15000) → 3.0, (5.0, 10000, 20000) → 약 3.33
    input_volts는 0 이상, 저항은 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def open_drain_line_level(pulls_low: list[bool]) -> int:
    """Open-Drain 공유선의 논리 값: 하나라도 LOW로 당기면(True) 0, 아무도 안 당기면 풀업 때문에 1 (본문 12절).

    예: [False, False] → 1, [False, True] → 0, [] → 1 (연결된 장치가 없어도 풀업이 HIGH로 만든다)
    각 원소는 bool이어야 한다 (0, 1, None은 ValueError).
    """
    raise NotImplementedError
