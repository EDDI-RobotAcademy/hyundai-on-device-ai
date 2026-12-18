"""Lab 4 연습 문제: 변화 세기, 안정 시간 디바운스, BCM 번호 → 헤더 물리 번호 (본문 13, 15절).

확인: python3 check_button_exercises.py
규칙
- 논리 값 목록은 0/1 정수만 담는다 (bool, None, 2 등은 ValueError).
- 인자로 받은 리스트를 바꾸지 않는다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""

# Raspberry Pi 40핀 헤더: 물리 번호 → 기능 (본문 15절). 이 표를 그대로 사용한다.
HEADER_PIN_NAMES = {
    1: "3V3", 2: "5V", 3: "GPIO2", 4: "5V", 5: "GPIO3", 6: "GND", 7: "GPIO4", 8: "GPIO14", 9: "GND", 10: "GPIO15",
    11: "GPIO17", 12: "GPIO18", 13: "GPIO27", 14: "GND", 15: "GPIO22", 16: "GPIO23", 17: "3V3", 18: "GPIO24", 19: "GPIO10",
    20: "GND", 21: "GPIO9", 22: "GPIO25", 23: "GPIO11", 24: "GPIO8", 25: "GND", 26: "GPIO7", 27: "GPIO0", 28: "GPIO1",
    29: "GPIO5", 30: "GND", 31: "GPIO6", 32: "GPIO12", 33: "GPIO13", 34: "GND", 35: "GPIO19", 36: "GPIO16", 37: "GPIO26",
    38: "GPIO20", 39: "GND", 40: "GPIO21",
}


def count_changes(levels: list[int]) -> int:
    """앞 값과 다른 값이 나온 횟수 (바운스가 만든 '가짜 사건'의 수를 세는 데 쓴다).

    예: [1, 1, 0, 0] → 1, [1, 0, 1, 0, 0] → 3, [] → 0, [1] → 0
    """
    raise NotImplementedError


def debounce_levels(levels: list[int], stable_samples: int) -> list[int]:
    """안정 시간 디바운스: 출력은 첫 값으로 시작하고, 새 값이 stable_samples번 연속으로 나오면 그때부터 출력이 바뀐다.

    예: ([1, 0, 1, 0, 0, 0, 1, 1], 3) → [1, 1, 1, 1, 1, 0, 0, 0]
        (인덱스 3부터 0이 이어져 3번째 0인 인덱스 5에서 출력이 0이 된다. 인덱스 1의 0은 1번뿐, 뒤의 1은 2번뿐이라 무시)
    stable_samples == 1이면 입력과 같다. 빈 목록은 빈 목록.
    stable_samples는 1 이상의 정수 (bool 아님). 아니면 ValueError.
    """
    raise NotImplementedError


def physical_pin_for(bcm_number: int) -> int:
    """BCM GPIO 번호 → 헤더 물리 번호. 위의 HEADER_PIN_NAMES에서 "GPIO<번호>"를 찾는다.

    예: 17 → 11, 27 → 13, 2 → 3
    헤더에 없는 번호(예: 28, -1)나 정수가 아닌 값(bool, "17")은 ValueError.
    """
    raise NotImplementedError
