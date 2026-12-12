"""Lab 2 연습 문제: 조건문 (본문 07, 09~12절).

각 함수의 `raise NotImplementedError` 줄을 지우고 작성한다. 함수 이름과 괄호 안의 이름은 바꾸지 않는다.
점검: python3 check_conditions.py
흐름 확인: 맨 아래 예시 줄의 # 을 지우고 python3 trace_flow.py condition_exercises.py

읽는 법: `def grade(score: int) -> str:`는 "score로 정수(int)를 받아 문자열(str)을 돌려준다"는 뜻이다.
`: int`, `-> str` 표시는 실행을 바꾸지 않는다. 사람(과 도구)에게 자료형을 알려 주는 메모다.
"""


def pass_or_retry(score: int) -> str:
    """score가 60 이상이면 "통과", 아니면 "재도전"을 돌려준다 (본문 10절).

    예: pass_or_retry(75) → "통과", pass_or_retry(59) → "재도전"
    """
    raise NotImplementedError


def grade(score: int) -> str:
    """90 이상 "A", 80 이상 "B", 그 밖에는 "C"를 돌려준다 (본문 10절 elif).

    예: grade(85) → "B"
    """
    raise NotImplementedError


def temperature_status(temperature: float, sensor_ok: bool) -> str:
    """센서 상태와 온도로 메시지를 정한다 (본문 12절).

    - sensor_ok가 False이면 온도와 상관없이 "센서 점검"
    - 센서가 정상이고 temperature가 30 이상이면 "고온 경고"
    - 그 밖에는 "정상"
    예: temperature_status(32, True) → "고온 경고", temperature_status(35, False) → "센서 점검"
    """
    raise NotImplementedError


def next_year_age(age_text: str) -> int:
    """input()으로 받은 나이 글자(str)를 받아 내년 나이(int)를 돌려준다 (본문 07절).

    예: next_year_age("20") → 21   (문자열 "21"이 아니라 정수 21)
    """
    raise NotImplementedError


# 흐름을 따라가 보고 싶을 때 아래 줄의 # 을 지운다
# print(temperature_status(32, True))
