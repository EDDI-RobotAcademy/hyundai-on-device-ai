"""Lab 3 연습 문제: PWM 분해능, UART 프레임 시간, 클록 오차에 따른 마지막 샘플의 밀림 (본문 11, 12절).

확인: python3 check_peripheral_exercises.py
규칙
- 주파수·보율은 Hz(baud), 시간은 초(s)다. 비트 수는 정수(int)다.
- nan·inf, bool, 범위 밖 값은 ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def pwm_resolution_bits(source_hertz: float, pwm_hertz: float) -> int:
    """카운터 하나 모델의 최대 듀티 분해능 (본문 11절).

    한 주기의 카운트 수 = source_hertz / pwm_hertz. 그 안에 들어가는 가장 큰 2^b의 b를 int로 돌려준다.
    예: (80e6, 1000) → 16 (80000카운트), (80e6, 20e3) → 11 (4000), (80e6, 1e6) → 6 (80), (1024.0, 1.0) → 10
    두 값은 0보다 커야 한다. 카운트 수가 2보다 작으면(1비트도 못 만든다) ValueError.
    힌트: math.log2. 2의 거듭제곱에서 계산 오차로 한 비트 작아지지 않게 주의한다.
    """
    raise NotImplementedError


def uart_frame_seconds(baud: float, data_bits: int, parity_bits: int, stop_bits: int) -> float:
    """UART 한 프레임의 순수 신호 시간 = (시작 1 + 데이터 + 패리티 + 정지) / baud (본문 12절).

    예: (115200, 8, 0, 1) → 10 / 115200 ≈ 86.8µs, (9600, 8, 1, 1) → 11 / 9600, (115200, 7, 1, 2) → 11 / 115200
    baud는 0보다 커야 한다. data_bits 5~9, parity_bits 0~1, stop_bits 1~2의 정수(int)가 아니면 ValueError.
    """
    raise NotImplementedError


def last_sample_offset_bits(clock_error_ratio: float, frame_bits: int) -> float:
    """비트 중앙에서 읽는 수신기의 마지막 샘플이 송신 비트 기준으로 얼마나 밀리는가 = (frame_bits - 0.5) × clock_error_ratio.

    clock_error_ratio는 송신 클록이 빠른 비율이다 (0.03이면 3% 빠름, -0.03이면 3% 느림). 결과도 부호를 가진다.
    예: (0.03, 10) → 0.285, (0.06, 10) → 0.57 (반 비트를 넘었다), (-0.05, 10) → -0.475, (0.0, 10) → 0.0
    clock_error_ratio는 -0.5보다 크고 0.5보다 작아야 한다. frame_bits는 2 이상의 정수. 아니면 ValueError.
    """
    raise NotImplementedError
