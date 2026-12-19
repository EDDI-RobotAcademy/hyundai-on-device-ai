"""Lab 4 연습 문제: I²C 상승 시간, 레지스터 읽기의 비트 수, 두 바이트를 부호 있는 16비트 값으로 (본문 18, 23, 24절).

확인: python3 check_bus_exercises.py
규칙
- 숫자 인자에 bool(True/False)은 받지 않는다 → ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
- 필요한 모듈(math 등)은 직접 import한다.
"""


def rise_time_ns(pull_up_ohms: float, capacitance_pf: float) -> float:
    """풀업 R(Ω)과 버스 정전용량 C(pF)로 30%→70% 상승 시간(ns)을 구한다 (본문 18절).

    t_r = ln(0.7 / 0.3) × R × C.  상수는 0.8473처럼 반올림하지 말고 math.log(0.7 / 0.3)을 쓴다.
    단위에 주의한다: pF = 1e-12 F, ns = 1e-9 s.
    예: (4700, 100) → 약 398.23
    R 또는 C가 0보다 큰 숫자가 아니면 ValueError.
    """
    raise NotImplementedError


def i2c_read_bits(byte_count: int) -> int:
    """레지스터에서 byte_count바이트를 읽는 데 드는 비트 시간 (Lab 4 모델, 본문 16·23절의 흐름).

    START, (주소+W 8비트 + ACK), (레지스터 8비트 + ACK), Repeated START, (주소+R 8비트 + ACK),
    읽는 바이트마다 (8비트 + ACK 또는 NACK), STOP.  START·Repeated START·STOP은 각각 1비트 시간으로 센다.
    예: 1 → 39
    byte_count가 1 이상의 정수가 아니면 ValueError.
    """
    raise NotImplementedError


def combine_signed_16(high_byte: int, low_byte: int) -> int:
    """높은 바이트가 먼저 오는 두 바이트를 부호 있는 16비트 정수(2의 보수, −32768~32767)로 만든다 (본문 24절 6단계).

    예: (0x40, 0x00) → 16384,  (0xC0, 0x00) → −16384
    두 값 중 하나라도 0~255의 정수가 아니면 ValueError.
    """
    raise NotImplementedError
