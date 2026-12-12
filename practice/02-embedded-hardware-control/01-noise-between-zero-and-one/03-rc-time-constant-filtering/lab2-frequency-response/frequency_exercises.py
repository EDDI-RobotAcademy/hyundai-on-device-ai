"""Lab 2 연습 문제: 차단 주파수와 주파수별 진폭 비율 (본문 09, 10, 12절).

확인: python3 check_frequency_exercises.py
규칙
- 숫자는 기본 단위(Ω, F, Hz)다. nan·inf는 ValueError (math.isfinite).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다 (math.pi, math.sqrt, math.log10).
"""


def cutoff_frequency_hertz(resistance_ohms: float, capacitance_farads: float) -> float:
    """fc = 1 / (2π × R × C). 둘 다 0보다 커야 한다. 아니면 ValueError.

    예: (3300, 10e-6) → 약 4.823 (본문 09절)
    """
    raise NotImplementedError


def lowpass_amplitude_ratio(frequency_hertz: float, cutoff_hertz: float) -> float:
    """RC 저역통과의 출력 진폭 ÷ 입력 진폭 = 1 / √(1 + (f / fc)²) (본문 10절).

    예: (0.5, 4.82) → 약 0.995, (4.82, 4.82) → 약 0.707, (50, 4.82) → 약 0.096
    frequency_hertz는 0 이상(0은 직류), cutoff_hertz는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def highpass_amplitude_ratio(frequency_hertz: float, cutoff_hertz: float) -> float:
    """RC 고역통과의 진폭 비율 = (f / fc) / √(1 + (f / fc)²) (본문 12절).

    예: (0, 4.82) → 0.0 (직류는 통과하지 못한다), (4.82, 4.82) → 약 0.707
    입력 규칙은 lowpass_amplitude_ratio와 같다.
    """
    raise NotImplementedError


def amplitude_ratio_decibels(amplitude_ratio: float) -> float:
    """진폭 비율을 데시벨로: 20 × log10(비율).

    예: 0.7071 → 약 -3.01 dB, 0.1 → -20 dB, 1 → 0 dB
    비율은 0보다 커야 한다 (0은 -무한대 dB). 아니면 ValueError.
    """
    raise NotImplementedError
