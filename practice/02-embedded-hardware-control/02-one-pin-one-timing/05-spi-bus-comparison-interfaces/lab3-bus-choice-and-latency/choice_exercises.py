"""Lab 3 연습 문제: SPI 신호선 수, 클록을 올렸을 때 전체가 빨라지는 배율, 화면 전송의 상한 (본문 09, 10, 23절).

확인: python3 check_choice_exercises.py
규칙
- 숫자 인자에 bool(True/False)은 받지 않는다 → ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def spi_signal_wires(device_count: int) -> int:
    """주변장치 device_count개를 SPI 하나에 연결할 때 컨트롤러 쪽 신호선 수 (GND·전원 제외).

    SCLK·MOSI·MISO는 모두가 공유하고, CS는 장치마다 하나다.
    예: 1 → 4, 2 → 5
    device_count가 1 이상의 정수가 아니면 ValueError.
    """
    raise NotImplementedError


def whole_read_speedup(fixed_milliseconds: float, wire_milliseconds: float, clock_factor: float) -> float:
    """클록을 clock_factor배로 올렸을 때 한 번 읽기 전체가 몇 배 빨라지는가.

    fixed_milliseconds: 클록과 상관없는 시간(변환·운영체제·계산). wire_milliseconds: 지금 클록에서 선 위 시간.
    클록이 clock_factor배가 되면 선 위 시간만 1/clock_factor가 된다.
    예: (10.0, 0.05, 2) → 10.05 / 10.025 ≈ 1.0025 (본문 23절)
    두 시간이 0 이상의 숫자가 아니거나, 둘 다 0이거나, clock_factor가 0보다 큰 숫자가 아니면 ValueError.
    """
    raise NotImplementedError


def frames_per_second_limit(frame_bytes: int, clock_hertz: float) -> float:
    """데이터선 하나의 SPI로 frame_bytes바이트 화면을 쉬지 않고 보낼 때 초당 화면 수의 상한.

    예: (115200, 8_000_000) → 8.680555…
    frame_bytes가 1 이상의 정수가 아니거나 clock_hertz가 0보다 큰 숫자가 아니면 ValueError.
    """
    raise NotImplementedError
