"""Lab 4 연습 문제: /dev/spidevB.C 해석, 장치 파일 찾기, 포트로 MCP3008 읽기 (본문 13, 15, 19, 20, 22절).

확인: python3 check_board_exercises.py
규칙
- 숫자 인자에 bool(True/False)은 받지 않는다 → ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
- 실제 SPI 장치를 열지 않는다. read_adc_code의 port는 점검기가 넘겨주는 가상 포트다.
"""

DEVICE_PREFIX = "/dev/spidev"


def parse_spidev_path(path: str) -> tuple[int, int]:
    """'/dev/spidevB.C' → (B, C). B는 Linux SPI 버스 번호, C는 칩 선택 번호 (본문 13절).

    예: '/dev/spidev0.1' → (0, 1)
    B와 C는 0 이상의 10진수 숫자만 허용한다. 형식이 다르거나 문자열이 아니면 ValueError.
    """
    raise NotImplementedError


def find_spidev_path(paths: list[str], bus: int, chip_select: int) -> str:
    """보이는 장치 파일 목록(ls -l /dev/spidev* 결과)에서 bus.chip_select 장치 파일을 찾는다.

    예: (['/dev/spidev0.0', '/dev/spidev0.1'], 0, 1) → '/dev/spidev0.1'
    목록에 없으면 FileNotFoundError: 버스 번호를 가정하지 않는다 (본문 15절, Jetson).
    목록에 장치 파일 형식이 아닌 항목이 있거나 bus·chip_select가 0 이상의 정수가 아니면 ValueError.
    받은 목록을 바꾸지 않는다.
    """
    raise NotImplementedError


def read_adc_code(port, channel: int) -> int:
    """이미 열린 port로 MCP3008 단일 입력 채널을 한 번 읽어 10비트 코드를 돌려준다 (본문 18, 19절).

    port.xfer2(보낼 바이트 리스트)는 같은 길이의 받은 바이트 리스트를 돌려준다.
    - 보낼 바이트: [1, (8 + channel) << 4, 0]
    - 코드: rx[1]의 아래 2비트와 rx[2]
    - 받은 바이트가 세 개가 아니거나, 널 비트(rx[1]의 비트 2, 0x04)가 1이면 MCP3008의 응답이 아니다 → ValueError
    channel이 0~7의 정수가 아니면 xfer2를 부르기 전에 ValueError.
    """
    raise NotImplementedError
