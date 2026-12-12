"""Lab 2 연습 문제: 에일리어싱 주파수, RC 차단 주파수, RC 통과 비율 (본문 07, 08절).

확인: python3 check_front_end_exercises.py
규칙
- 주파수는 Hz, 저항은 Ω, 커패시턴스는 F(패럿)다. 10µF는 10e-6이다.
- nan·inf는 ValueError (math.isfinite). bool은 숫자로 받지 않는다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def alias_frequency_hertz(signal_hertz: float, sample_hertz: float) -> float:
    """sample_hertz로 샘플링한 signal_hertz 정현파가 샘플에서 몇 Hz처럼 보이는가 (본문 07절).

    r = signal_hertz를 sample_hertz로 나눈 나머지 (math.fmod), 보이는 주파수 = min(r, sample_hertz - r)
    예: (8, 10) → 2.0, (2, 10) → 2.0, (60, 20) → 0.0, (50, 20) → 10.0
    signal_hertz는 0 이상, sample_hertz는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def rc_cutoff_hertz(resistance_ohms: float, capacitance_farads: float) -> float:
    """1차 RC 저역통과의 차단 주파수 fc = 1 / (2πRC) (본문 08절).

    예: (3300, 10e-6) → 4.8228... Hz
    두 값은 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def rc_gain_ratio(frequency_hertz: float, cutoff_hertz: float) -> float:
    """이상적 1차 RC 저역통과에서 출력 진폭 / 입력 진폭 = 1 / √(1 + (f / fc)²).

    예: (fc, fc) → 0.7071... (-3dB), (0, fc) → 1.0, (10 × fc, fc) → 0.0995...
    frequency_hertz는 0 이상, cutoff_hertz는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError
