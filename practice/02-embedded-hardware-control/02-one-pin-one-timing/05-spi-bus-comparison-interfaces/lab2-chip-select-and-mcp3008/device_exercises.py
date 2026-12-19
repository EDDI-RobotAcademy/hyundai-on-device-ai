"""Lab 2 연습 문제: MCP3008 명령 바이트, 받은 세 바이트에서 10비트 코드, 코드를 전압으로 (본문 17, 18절).

확인: python3 check_device_exercises.py
규칙
- 숫자 인자에 bool(True/False)은 받지 않는다 → ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def mcp3008_command(channel: int) -> list[int]:
    """MCP3008 단일 입력 채널을 읽기 위해 보낼 세 바이트 (본문 18절).

    [1, (8 + channel) << 4, 0]
    예: 0 → [1, 128, 0]
    channel이 0~7의 정수가 아니면 ValueError.
    """
    raise NotImplementedError


def mcp3008_code(received: list[int]) -> int:
    """받은 세 바이트에서 10비트 코드(0~1023)를 꺼낸다 (본문 18절).

    rx[1]의 아래 2비트가 위쪽 2비트(B9 B8), rx[2]가 아래 8비트(B7~B0)다. 나머지 비트는 값이 정해지지 않았을 수 있다.
    예: [0x00, 0x02, 0x34] → 564
    세 개가 아니거나, 0~255의 정수가 아닌 값이 있으면 ValueError. 받은 리스트를 바꾸지 않는다.
    """
    raise NotImplementedError


def code_to_volts(code: int, reference_volts: float) -> float:
    """10비트 코드 → 입력 전압(V). Vin = code × Vref / 1024 (MCP3008 데이터시트의 식, 수업 전 확인).

    예: (564, 3.3) → 약 1.8176
    code가 0~1023의 정수가 아니거나 reference_volts가 0보다 큰 숫자가 아니면 ValueError.
    """
    raise NotImplementedError
