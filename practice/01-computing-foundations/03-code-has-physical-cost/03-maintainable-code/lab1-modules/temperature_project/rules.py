"""온도 입력을 검사하고 상태로 분류하는 규칙 (본문 04, 12, 20절).

이 파일은 **판단 규칙**만 담는다. 화면 출력(print)이나 실행 시작 코드는 main.py에 둔다.
각 함수의 `raise NotImplementedError` 줄을 지우고 작성한다. 함수 이름과 괄호 안의 이름은 바꾸지 않는다.
- Lab 1: classify_temperature
- Lab 2: parse_temperature, read_readings
점검: python3 ../check_project.py

기준값은 아래 상수에 **한 번만** 적는다. 함수 안에 50, 70 같은 숫자를 다시 쓰지 않는다 (본문 05절).
온도와 기준은 설명용 가상 값이다. 실제 설비의 안전 기준이 아니다.
"""

from __future__ import annotations

from pathlib import Path

WARNING_THRESHOLD_CELSIUS = 50.0     # 이 값 이상이면 "주의"
DANGER_THRESHOLD_CELSIUS = 70.0      # 이 값 이상이면 "위험"
MINIMUM_ACCEPTED_CELSIUS = -40.0     # 이 범위 밖의 입력은 받아들이지 않는다 (양 끝 포함)
MAXIMUM_ACCEPTED_CELSIUS = 150.0


def classify_temperature(temperature: float) -> str:
    """온도를 "정상", "주의", "위험" 중 하나로 분류한다 (본문 04, 16절).

    DANGER_THRESHOLD_CELSIUS 이상이면 "위험", WARNING_THRESHOLD_CELSIUS 이상이면 "주의", 나머지는 "정상".
    예: classify_temperature(53.2) → "주의"
    """
    raise NotImplementedError


def parse_temperature(raw: str) -> float:
    """입력 글자 raw를 섭씨 온도(float)로 바꾼다. 받아들일 수 없으면 ValueError를 발생시킨다 (본문 12, 20절).

    - 숫자로 바꿀 수 없으면 (None 같은 자료형 문제 포함):
      ValueError("온도 값은 숫자여야 합니다.")  ← 원래 예외를 `from`으로 연결한다
    - nan, inf처럼 유한하지 않은 수: ValueError("유효한 유한 숫자가 아닙니다.")
    - MINIMUM_ACCEPTED_CELSIUS ~ MAXIMUM_ACCEPTED_CELSIUS 밖 (양 끝은 받아들인다):
      ValueError("허용 범위(-40~150℃)를 벗어났습니다.")
    예: parse_temperature("52") → 52.0, parse_temperature("오류") → ValueError
    """
    raise NotImplementedError


def read_readings(path: str | Path) -> list[str]:
    """파일에서 입력을 한 줄에 하나씩 읽어 리스트로 돌려준다 (본문 14절).

    - 줄 앞뒤 공백과 줄바꿈은 지우고, 빈 줄은 건너뛴다. 숫자로 바꾸지는 않는다 (그건 parse_temperature의 일).
    - `with open(path, encoding="utf-8") as file:` 로 연다.
    - 파일이 없으면 FileNotFoundError가 그대로 호출한 쪽으로 가게 둔다 (여기서 잡지 않는다).
    예: 파일 내용 "23.5\\n52\\n\\n 70 \\n" → ["23.5", "52", "70"]
    """
    raise NotImplementedError
