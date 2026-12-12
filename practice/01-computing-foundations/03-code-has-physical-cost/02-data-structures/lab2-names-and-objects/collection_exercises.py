"""Lab 2 연습 문제: 컬렉션을 고르고, 받은 리스트를 바꿀지 말지 정한다 (본문 03~12, 19, 20절).

각 함수의 `raise NotImplementedError` 줄을 지우고 작성한다. 함수 이름과 괄호 안의 이름은 바꾸지 않는다.
점검: python3 check_collections.py
흐름 확인: 맨 아래 예시 줄의 # 을 지우고 python3 trace_objects.py collection_exercises.py

읽는 법: `list[dict]`는 "딕셔너리들이 담긴 리스트", `dict[str, int]`는 "키는 str, 값은 int인 딕셔너리".
탐지 결과(detection)는 본문 20절처럼 {"label": "car", "confidence": 0.92} 모양의 설명용 가상 데이터다.

점검기는 반환값뿐 아니라 **호출이 끝난 뒤 넘긴 리스트의 모습**도 확인한다.
문제마다 "받은 리스트를 바꾸지 않는다" 또는 "받은 리스트에 추가한다"를 지켜야 통과한다.
"""


def count_labels(detections: list[dict]) -> dict[str, int]:
    """종류(label)마다 몇 번 나왔는지 딕셔너리로 돌려준다. 받은 리스트는 바꾸지 않는다.

    예: count_labels([{"label": "car", ...}, {"label": "person", ...}, {"label": "car", ...}])
        → {"car": 2, "person": 1}
    힌트: 처음 나온 종류인지 확인한다 (`in`). 없는 키를 []로 읽으면 KeyError다 (본문 09절).
    """
    raise NotImplementedError


def unique_labels(detections: list[dict]) -> list[str]:
    """등장한 종류를 중복 없이, 가나다·알파벳 순 **리스트**로 돌려준다 (본문 10절).

    예: 위 예의 탐지 결과 → ["car", "person"]
    """
    raise NotImplementedError


def sensor_unit(sensor: dict) -> str:
    """센서 딕셔너리의 "unit" 값을 돌려준다. "unit" 키가 없으면 "단위 미설정" (본문 09절).

    예: sensor_unit({"name": "IMU", "unit": "m/s²", "value": 9.8}) → "m/s²"
        sensor_unit({"name": "temperature", "value": 27}) → "단위 미설정"
    """
    raise NotImplementedError


def add_detection(detections: list[dict], label: str, confidence: float) -> int:
    """받은 리스트 **끝에** {"label": label, "confidence": confidence}를 추가하고, 추가한 뒤의 개수를 돌려준다.

    이 함수는 받은 리스트를 **바꾸는 것이 목적**이다 (본문 19, 23절).
    예: data = []; add_detection(data, "car", 0.9) → 1, 그 뒤 data == [{"label": "car", "confidence": 0.9}]
    """
    raise NotImplementedError


def without_label(detections: list[dict], label: str) -> list[dict]:
    """label이 아닌 탐지 결과만 모은 **새 리스트**를 돌려준다. 받은 리스트는 바꾸지 않는다.

    예: without_label([car, car, person], "car") → [person]
    주의: 반복하고 있는 리스트에서 remove하면 항목을 건너뛴다 (examples/07_remove_while_looping.py).
    """
    raise NotImplementedError


# 흐름을 따라가 보고 싶을 때 아래 두 줄의 # 을 지운다
# data = [{"label": "car", "confidence": 0.92}]
# print(add_detection(data, "person", 0.88), data)
