"""Lab 3 연습 문제: 함수 만들기 — 입력은 매개변수로, 결과는 return으로 (본문 13~20절).

각 함수의 `raise NotImplementedError` 줄을 지우고 작성한다. 함수 이름과 괄호 안의 이름은 바꾸지 않는다.
점검: python3 check_functions.py
흐름 확인: 맨 아래 예시 줄의 # 을 지우고 python3 ../lab2-names-and-objects/trace_objects.py function_exercises.py

규칙:
- 결과는 print가 아니라 return으로 돌려준다. 점검기는 return된 값만 본다.
- 함수 바깥의 전역 이름을 바꾸지 않는다. 필요한 값은 매개변수로 받는다.
"""


def count_label(detections: list[dict], target: str) -> int:
    """detections 중 "label"이 target인 항목의 개수를 돌려준다 (본문 20절).

    예: count_label([{"label": "car", ...}, {"label": "person", ...}, {"label": "car", ...}], "car") → 2
    """
    raise NotImplementedError


def make_detection(label: str, confidence: float = 1.0) -> dict:
    """{"label": label, "confidence": confidence} 딕셔너리를 새로 만들어 돌려준다 (본문 16절 기본값).

    예: make_detection("car", 0.9) → {"label": "car", "confidence": 0.9}
        make_detection("car") → {"label": "car", "confidence": 1.0}
    """
    raise NotImplementedError


def add_item(item: str, items: list[str] | None = None) -> list[str]:
    """items 끝에 item을 추가한 리스트를 돌려준다. items를 주지 않으면 **호출할 때마다 새 리스트**에 추가한다 (본문 16절).

    예: add_item("car") → ["car"], 그다음 add_item("person") → ["person"]  (["car", "person"]이 아니다)
        data = ["bike"]; add_item("car", data) → ["bike", "car"], 그 뒤 data도 ["bike", "car"]
    """
    raise NotImplementedError


def half_resolution(resolution: tuple[int, int]) -> tuple[int, int]:
    """(가로, 세로) 해상도를 각각 절반으로 줄인 **새 튜플**을 돌려준다. 나눗셈은 // 로 한다 (본문 07절).

    예: half_resolution((1920, 1080)) → (960, 540)
    """
    raise NotImplementedError


def reading_range(readings: list[float]) -> tuple[float, float] | None:
    """(가장 작은 값, 가장 큰 값) 튜플을 돌려준다. 빈 리스트면 None. 받은 리스트의 순서를 바꾸지 않는다.

    예: reading_range([27, 31, 25, 29]) → (25, 31)
    주의: readings.sort()는 받은 리스트 자체를 정렬해 버린다 (본문 19절).
    """
    raise NotImplementedError


# 흐름을 따라가 보고 싶을 때 아래 줄의 # 을 지운다
# print(add_item("car"), add_item("person"))
