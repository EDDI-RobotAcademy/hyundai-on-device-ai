"""온도 프로그램의 실행 흐름: 입력을 읽고, rules로 검사·분류하고, 결과를 출력한다 (본문 04, 07, 20절).

실행: python3 main.py   (sample_readings.txt를 읽는다)
점검: python3 ../check_project.py

할 일:
1. summarize를 작성한다 (rules의 함수를 import해서 쓴다. 판단 기준을 이 파일에 다시 쓰지 않는다).
2. 이 파일을 **직접 실행할 때만** main()이 호출되도록 맨 아래에 두 줄을 쓴다 (본문 07절).
   다른 파일이 `import main`을 할 때는 아무것도 출력되지 않아야 한다.
"""

from __future__ import annotations

from pathlib import Path

from rules import read_readings

SAMPLE_READINGS_FILE = Path(__file__).with_name("sample_readings.txt")


def summarize(readings: list[str]) -> list[str]:
    """입력마다 결과 한 줄을 만들어 리스트로 돌려준다. 출력(print)은 하지 않는다 (본문 15절: 돌려주면 테스트할 수 있다).

    - 받아들인 입력:   f"{temperature:.1f}℃ → {status}"        예: "52.0℃ → 주의"
    - 거절된 입력:     f"{raw!r} → 입력 무시: {error}"          예: "'오류' → 입력 무시: 온도 값은 숫자여야 합니다."
    거절된 입력이 있어도 나머지 입력은 계속 처리한다 (본문 20절).
    """
    raise NotImplementedError


def main() -> None:
    for line in summarize(read_readings(SAMPLE_READINGS_FILE)):
        print(line)
