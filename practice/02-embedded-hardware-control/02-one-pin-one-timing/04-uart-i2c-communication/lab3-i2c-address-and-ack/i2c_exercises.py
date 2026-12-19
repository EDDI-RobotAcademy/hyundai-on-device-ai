"""Lab 3 연습 문제: I²C 첫 바이트 만들기·나누기, 오픈 드레인 버스의 레벨 (본문 11, 13절).

확인: python3 check_i2c_exercises.py
규칙
- 주소·바이트·비트는 정수다. bool(True/False)은 받지 않는다 → ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def address_byte(address: int, read_write_bit: int) -> int:
    """7비트 장치 주소와 R/W 비트(0 쓰기, 1 읽기)로 전송상의 첫 바이트를 만든다 (본문 13절).

    예: (0x68, 0) → 0xD0, (0x68, 1) → 0xD1
    address가 0~0x7F의 정수가 아니거나 read_write_bit이 0·1이 아니면 ValueError.
    (0xD0을 address로 넘기는 것은 흔한 실수다. 7비트를 넘으므로 거절한다.)
    """
    raise NotImplementedError


def split_address_byte(first_byte: int) -> tuple[int, int]:
    """address_byte의 반대: 첫 바이트를 (7비트 주소, R/W 비트)로 나눈다.

    예: 0xD1 → (0x68, 1)
    first_byte가 0~255의 정수가 아니면 ValueError.
    """
    raise NotImplementedError


def bus_level(device_outputs: list[int]) -> int:
    """풀업 저항이 있는 오픈 드레인 선의 레벨. 각 장치의 출력은 0(LOW로 당김) 또는 1(놓음)이다 (본문 11절).

    예: [1, 1] → 1, [1, 0] → 0
    아무 장치도 없으면(빈 리스트) 풀업이 선을 HIGH로 만든다.
    0·1이 아닌 값이 있으면 ValueError.
    """
    raise NotImplementedError
