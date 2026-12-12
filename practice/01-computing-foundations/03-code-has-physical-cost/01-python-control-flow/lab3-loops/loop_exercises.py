"""Lab 3 연습 문제: 반복문 (본문 13~19절).

각 함수의 `raise NotImplementedError` 줄을 지우고 작성한다. 함수 이름과 괄호 안의 이름은 바꾸지 않는다.
점검: python3 check_loops.py
흐름 확인: 맨 아래 예시 줄의 # 을 지우고 python3 ../lab2-conditions-and-trace/trace_flow.py loop_exercises.py

읽는 법: `readings: list[float]`는 "실수(float)들이 담긴 목록(list)", `-> int | None`은 "정수 또는 None을 돌려준다".
"""


def count_label(labels: list[str], target: str) -> int:
    """labels에서 target과 같은 항목이 몇 개인지 돌려준다 (본문 18절).

    예: count_label(["car", "person", "car"], "car") → 2
    """
    raise NotImplementedError


def count_at_or_above(readings: list[float], threshold: float) -> int:
    """readings 중 threshold 이상인 값의 개수를 돌려준다 (본문 19, 21절).

    예: count_at_or_above([27, 31, 35, 29], 30) → 2
    """
    raise NotImplementedError


def first_at_or_above(readings: list[float], threshold: float) -> int | None:
    """threshold 이상인 첫 값의 위치(0부터 센다)를 돌려준다. 그런 값이 없으면 None (본문 16절 break).

    예: first_at_or_above([27, 31, 35], 30) → 1, first_at_or_above([27, 28], 30) → None
    찾은 뒤에는 나머지를 볼 필요가 없다.
    """
    raise NotImplementedError


def sum_valid_readings(readings: list[float | None]) -> float:
    """None(측정 실패)은 건너뛰고 나머지 값의 합을 돌려준다 (본문 16절 continue).

    예: sum_valid_readings([1.5, None, 2.0]) → 3.5, 값이 하나도 없으면 0.0
    """
    raise NotImplementedError


def checks_until_ready(states: list[str]) -> int | None:
    """장치 상태를 앞에서부터 하나씩 확인한다. "ready"를 처음 만날 때까지 몇 번 확인했는지 돌려준다.
    "ready"가 끝내 없으면 None (본문 15, 17절 while).

    예: checks_until_ready(["booting", "booting", "ready"]) → 3 ("ready"를 확인한 것까지 센다)
    while로 작성한다. 목록이 끝나면 멈춰야 한다.
    """
    raise NotImplementedError


# 흐름을 따라가 보고 싶을 때 아래 줄의 # 을 지운다
# print(first_at_or_above([27, 31, 35], 30))
