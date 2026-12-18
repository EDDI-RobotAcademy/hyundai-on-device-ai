"""Lab 1 연습 문제: 논리 레벨 판정, 떠 있는 핀의 결합 전압, 노이즈 여유 (본문 03, 04절).

확인: python3 check_level_exercises.py
규칙
- 전압은 V, 정전용량은 F다. nan·inf, bool은 ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def logic_level(volts: float, input_low_maximum: float, input_high_minimum: float) -> int | None:
    """입력 전압을 읽은 값으로 바꾼다 (본문 03절).

    volts ≤ VIL(input_low_maximum) → 0, volts ≥ VIH(input_high_minimum) → 1, 그 사이 → None (보장되지 않음).
    예: (0.5, 0.8, 2.0) → 0, (3.3, 0.8, 2.0) → 1, (1.65, 0.8, 2.0) → None, (0.8, 0.8, 2.0) → 0 (경계는 포함)
    VIL이 VIH보다 작지 않으면 ValueError.
    """
    raise NotImplementedError


def coupled_amplitude_volts(source_peak_volts: float, coupling_farads: float, node_farads: float) -> float:
    """아무 데도 연결하지 않은 핀에 근처 교류가 싣는 전압의 최댓값 = 전원 최댓값 × Cc / (Cc + C) (본문 04절, 정전용량 분압).

    Cc: 핀과 교류 배선 사이 기생 정전용량, C: 핀과 GND 사이 정전용량.
    예: (311.13, 0.1e-12, 10e-12) → 약 3.08 (핀이 0V와 3.3V 사이를 오간다), (311.13, 0.0, 10e-12) → 0.0
    source_peak_volts·coupling_farads는 0 이상, node_farads는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def noise_margins_volts(output_high_minimum: float, output_low_maximum: float,
                        input_high_minimum: float, input_low_maximum: float) -> tuple[float, float]:
    """보내는 쪽 출력 규격과 받는 쪽 입력 규격 사이의 여유 (HIGH 여유, LOW 여유) = (VOH - VIH, VIL - VOL).

    예: (3.0, 0.3, 2.0, 0.8) → (1.0, 0.5), (1.8, 0.2, 2.0, 0.8) → (-0.2, 0.6)  (음수: HIGH가 보장되지 않는 조합)
    output_low_maximum < output_high_minimum, input_low_maximum < input_high_minimum이 아니면 ValueError.
    """
    raise NotImplementedError
