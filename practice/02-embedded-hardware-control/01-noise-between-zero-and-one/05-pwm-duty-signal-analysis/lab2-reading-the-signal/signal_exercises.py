"""Lab 2 연습 문제: 캡처한 전압에서 PWM을 읽어 내는 로직 분석기 흉내 (본문 11, 12, 18절).

확인: python3 check_signal_exercises.py
규칙
- 리스트를 받고 리스트·튜플을 돌려준다 (NumPy 없이). 받은 리스트를 바꾸지 않는다.
- 시간은 샘플 번호(0부터)로 센다. 샘플 사이 시간은 1 / sample_hertz 초다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def logic_levels(volts: list[float], threshold_volts: float) -> list[bool]:
    """각 전압이 문턱 이상이면 True(HIGH), 아니면 False(LOW).

    예: ([0.0, 3.3, 1.65, 1.64], 1.65) → [False, True, True, False]
    threshold_volts나 volts 안에 nan·inf가 있으면 ValueError (망가진 샘플을 HIGH/LOW로 판정하지 않는다).
    """
    raise NotImplementedError


def rising_edges(levels: list[bool]) -> list[int]:
    """LOW(False) 바로 다음에 HIGH(True)가 된 샘플의 번호 목록.

    예: ([False, False, True, True, False, True]) → [2, 5]
    처음부터 HIGH인 0번 샘플은 앞이 없으므로 에지가 아니다.
    levels 안에 bool이 아닌 값(0, 1 같은 int 포함)이 있으면 ValueError.
    """
    raise NotImplementedError


def measure_pwm(levels: list[bool], sample_hertz: float) -> tuple[float, float]:
    """(주파수 Hz, 듀티비 %)를 튜플로 돌려준다. 첫 상승 에지부터 마지막 상승 에지까지의 완전한 주기만 쓴다.

    주파수 = 주기 개수 / 그 구간의 시간,  듀티비 = 그 구간에서 HIGH인 샘플 비율 × 100
    예: 10000Hz로 찍은 [F, F] + ([T]*3 + [F]*7) * 4 → 상승 에지 2, 12, 22, 32 → (1000.0, 30.0)
    상승 에지가 2개보다 적으면(0%, 100%, 너무 짧은 캡처) 주기를 잴 수 없으므로 ValueError.
    sample_hertz는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError
