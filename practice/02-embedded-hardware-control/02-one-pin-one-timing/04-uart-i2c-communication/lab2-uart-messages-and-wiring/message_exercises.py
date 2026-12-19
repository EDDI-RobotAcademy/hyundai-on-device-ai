"""Lab 2 연습 문제: 바이트를 16진수로 보기, 줄바꿈으로 메시지 나누기, 단순 체크섬 (본문 07, 09절).

확인: python3 check_message_exercises.py
규칙
- 입력은 bytes다. str(문자열)이나 리스트는 받지 않는다 → ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def hex_text(message: bytes) -> str:
    """바이트마다 두 자리 대문자 16진수, 사이에 공백 하나 (본문 07절 출력과 같다).

    예: b"OK\\n" → "4F 4B 0A",  b"" → ""
    """
    raise NotImplementedError


def split_lines(buffer: bytes) -> tuple[list[bytes], bytes]:
    """지금까지 받은 바이트를 줄바꿈(b"\\n", 0x0A)마다 나눈다. (완성된 메시지 목록, 아직 줄바꿈이 오지 않은 나머지)를 돌려준다.

    메시지에는 줄바꿈을 넣지 않는다. 나머지는 다음에 받을 바이트와 이어 붙일 부분이다.
    예: b"TEMP:24.5\\nTEMP:2" → ([b"TEMP:24.5"], b"TEMP:2")
    """
    raise NotImplementedError


def checksum8(payload: bytes) -> int:
    """모든 바이트 값의 합의 아래 8비트(0~255). Lab 2 패킷 형식이 쓰는 단순 체크섬이다.

    예: b"\\x01\\x02\\x03" → 6,  b"\\xff\\x01" → 0
    """
    raise NotImplementedError
