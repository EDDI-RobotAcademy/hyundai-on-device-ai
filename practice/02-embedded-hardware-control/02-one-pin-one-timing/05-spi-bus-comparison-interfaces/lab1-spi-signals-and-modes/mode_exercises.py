"""Lab 1 연습 문제: SPI 모드 번호와 CPOL·CPHA, 읽는 에지, 이론 전송 시간 (본문 05, 06, 10절).

확인: python3 check_mode_exercises.py
규칙
- 숫자 인자에 bool(True/False)은 받지 않는다 → ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def mode_settings(mode: int) -> tuple[int, int]:
    """SPI 모드 번호(0~3) → (CPOL, CPHA) (본문 06절 표).

    모드 번호 = CPOL × 2 + CPHA.
    예: 0 → (0, 0),  2 → (1, 0)
    mode가 0~3의 정수가 아니면 ValueError.
    """
    raise NotImplementedError


def sample_edge(mode: int) -> str:
    """이 모드에서 수신 측이 데이터를 읽는 클록 에지: "rising" 또는 "falling" (본문 05, 06절).

    표를 외우지 말고 규칙으로 만든다: CPOL이 유휴 레벨을, CPHA가 첫 번째(0)·두 번째(1) 에지를 정한다.
    예: 0 → "rising",  1 → "falling"
    mode가 0~3의 정수가 아니면 ValueError.
    """
    raise NotImplementedError


def wire_time_microseconds(clock_hertz: float, byte_count: int) -> float:
    """단일 데이터선 SPI에서 byte_count바이트를 클록으로 밀어내는 이론 시간(µs) (본문 05, 10절).

    1클록 = 1비트, 1바이트 = 8비트. 호출·CS 제어·드라이버 시간은 넣지 않는다.
    예: (1_000_000, 3) → 24.0
    clock_hertz가 0보다 큰 숫자가 아니거나 byte_count가 1 이상의 정수가 아니면 ValueError.
    """
    raise NotImplementedError
