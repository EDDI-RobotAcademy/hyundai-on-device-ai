"""Lab 2 연습 문제: LSB, 이상적 코드, 코드 구간의 가운데 전압, SAR 탐색 (본문 09~14, 22절).

확인: python3 check_quantization_exercises.py
규칙
- 전압은 V다. bits는 1~24의 int다 (bool은 안 된다). nan·inf는 ValueError (math.isfinite).
- 모델은 0 ~ reference_volts를 2^bits개의 같은 폭 구간으로 나눈 이상적인 ADC다 (본문 11, 12절).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def lsb_volts(reference_volts: float, bits: int) -> float:
    """1 LSB = reference_volts / 2^bits (본문 11절).

    예: (3.3, 12) → 약 0.000806, (3.3, 8) → 약 0.012891
    reference_volts는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def adc_code(volts: float, reference_volts: float, bits: int) -> int:
    """이상적 코드 = 내림(volts ÷ LSB). 0보다 작으면 0, 최대 코드(2^bits - 1)보다 크면 최대 코드 (본문 12, 15, 22절).

    예: (1.65, 3.3, 12) → 2048, (3.3, 3.3, 12) → 4095 (4096이 아니다), (-0.2, 3.3, 12) → 0
    int를 돌려준다.
    """
    raise NotImplementedError


def code_midpoint_volts(code: int, reference_volts: float, bits: int) -> float:
    """코드 구간의 가운데 전압 = (code + 0.5) × LSB (본문 13절). 이 값으로 되돌리면 오차는 ±0.5 LSB 안이다.

    예: (0, 3.3, 3) → 0.20625, (2048, 3.3, 12) → 약 1.6504
    code는 0 ~ 2^bits - 1의 int여야 한다 (bool은 안 된다). 아니면 ValueError.
    """
    raise NotImplementedError


def successive_approximation_codes(volts: float, reference_volts: float, bits: int) -> list[int]:
    """SAR ADC가 시험하는 코드 목록 (본문 14절).

    가장 큰 비트부터 하나씩: 지금까지 남긴 코드에 그 비트를 1로 더한 '시험 코드'를 만들고,
    volts ≥ 시험 코드 × LSB 이면 그 비트를 남기고, 아니면 버린다. 시험한 코드를 순서대로 모두 돌려준다 (길이 = bits).
    예: (1.65, 3.3, 3) → [4, 6, 5]  (4는 남기고, 6과 5는 버린다 → 최종 코드 4)
        (1.0, 3.3, 4) → [8, 4, 6, 5]
    """
    raise NotImplementedError
