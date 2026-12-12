"""Lab 4 연습 문제: 상태 전환 횟수, 히스테리시스, MPU-6050 원시값 → g (본문 14, 15, 19절).

확인: python3 check_decision_exercises.py
규칙
- 상태는 bool(True = ON, False = OFF)의 list, 온도는 숫자(int, float)의 list다. 받은 list를 바꾸지 않는다.
- nan·inf가 있으면 ValueError (math.isfinite). 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def count_transitions(states: list[bool]) -> int:
    """이웃한 두 상태가 다른 횟수 (OFF→ON, ON→OFF 모두 센다).

    예: [False, True, False, True] → 3 (본문 14절의 채터링), [] → 0, [True] → 0
    bool이 아닌 값이 있으면 ValueError (0, 1도 bool이 아니다).
    """
    raise NotImplementedError


def hysteresis_states(values: list[float], on_celsius: float, off_celsius: float) -> list[bool]:
    """처음은 OFF. OFF일 때 값이 on_celsius 이상이면 ON, ON일 때 off_celsius 이하면 OFF, 그 사이는 이전 상태 유지 (본문 15절).

    예: ([29.9, 30.1, 29.8, 30.2], 30.4, 29.6) → [False, False, False, False]
        ([30.5, 30.0, 29.6, 30.0], 30.4, 29.6) → [True, True, False, False]
    on_celsius가 off_celsius보다 높지 않으면 ValueError.
    """
    raise NotImplementedError


def acceleration_g(high_byte: int, low_byte: int) -> float:
    """MPU-6050 한 축의 두 바이트 → 가속도(g). ±2g 설정에서 16384 LSB/g (본문 19절).

    1) 정수 = high_byte × 256 + low_byte (0~65535)
    2) 32768 이상이면 65536을 빼서 음수로 (2의 보수)
    3) 16384로 나눈다
    예: (0x40, 0x00) → 1.0, (0xC0, 0x00) → -1.0, (0xFF, 0xFF) → -0.00006103515625
    두 값은 0~255의 int여야 한다 (bool은 안 된다). 아니면 ValueError.
    """
    raise NotImplementedError
