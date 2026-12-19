"""Lab 1 연습 문제: UART 8N1 프레임 만들기·읽기, Baud Rate로 바이트/초 구하기 (본문 04~06절).

확인: python3 check_uart_exercises.py
규칙
- 비트는 정수 0 또는 1이다. bool(True/False)은 비트로 받지 않는다 → ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def frame_bits_8n1(value: int) -> list[int]:
    """바이트 값 하나를 8N1 프레임의 비트 10개로 만든다. 선 위에 나가는 순서 그대로 돌려준다.

    순서: 시작 비트, 데이터 비트 8개(최하위 비트 D0부터), 정지 비트 (본문 04, 05절).
    예: 0x41('A') → 첫 비트는 시작 비트, 그다음 8개는 본문 05절의 순서다.
    value가 0~255의 정수가 아니면 ValueError.
    """
    raise NotImplementedError


def decode_frame_8n1(bits: list[int]) -> int:
    """frame_bits_8n1의 반대: 비트 10개를 받아 바이트 값을 돌려준다.

    비트가 10개가 아니거나, 0·1이 아닌 값이 있거나, 시작 비트·정지 비트 자리의 값이 규칙과 다르면 ValueError.
    (정지 비트가 틀린 것을 수신기는 '프레이밍 오류'로 알린다.)
    """
    raise NotImplementedError


def bytes_per_second(baud: float, bits_per_frame: int) -> float:
    """쉬지 않고 프레임을 이어 보낼 때의 이상적 최대 바이트/초 (본문 06절 표의 마지막 열).

    baud는 0보다 큰 숫자, bits_per_frame은 3 이상의 정수(시작 + 데이터 + 정지가 최소 3비트)다. 아니면 ValueError.
    """
    raise NotImplementedError
