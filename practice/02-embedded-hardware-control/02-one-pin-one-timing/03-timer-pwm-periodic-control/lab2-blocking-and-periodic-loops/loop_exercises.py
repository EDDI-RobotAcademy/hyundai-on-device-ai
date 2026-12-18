"""Lab 2 연습 문제: 순환하는 millis()의 경과 시간, 주기 작업을 실행하는 두 방식 (본문 11절).

확인: python3 check_loop_exercises.py
규칙
- 시각과 주기는 ms 단위 정수다. bool·실수(10.0)는 ValueError.
- 인자로 받은 리스트를 바꾸지 않는다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""

MILLIS_LIMIT = 2 ** 32      # uint32_t millis()가 가질 수 있는 값의 개수 (0 ~ MILLIS_LIMIT - 1)


def elapsed_ms(now_ms: int, previous_ms: int) -> int:
    """본문 11절의 (uint32_t)(now - previous_ms): 32비트 부호 없는 뺄셈. 카운터가 한 바퀴 돌아도 경과 시간이 맞다.

    예: (1500, 1000) → 500, (100, 4294967196) → 200 (순환을 건넜다), (5, 5) → 0
    두 값 모두 0 ~ MILLIS_LIMIT - 1 사이의 정수 (bool 아님). 아니면 ValueError.
    """
    raise NotImplementedError


def run_times_reset_to_now(check_times_ms: list[int], period_ms: int) -> list[int]:
    """본문 11절 코드: 반복문이 check_times_ms의 시각마다 확인한다. previous는 0에서 시작한다.
    now - previous >= period_ms이면 실행하고 previous = now. 실행한 시각 목록을 돌려준다.

    예: ([0, 3, 6, 9, 12, 15, 18, 21, 24], 10) → [12, 24]
    check_times_ms는 0 이상 정수의 오름차순(같은 값 허용) 목록, period_ms는 1 이상의 정수. 아니면 ValueError.
    """
    raise NotImplementedError


def run_times_add_period(check_times_ms: list[int], period_ms: int) -> list[int]:
    """위와 같지만 실행한 뒤 previous += period_ms (격자를 지킨다. 늦은 만큼 다음 실행이 당겨진다).

    예: ([0, 3, 6, 9, 12, 15, 18, 21, 24], 10) → [12, 21]
        ([0, 5, 35, 36, 37, 45], 10) → [35, 36, 37, 45]   (35까지 멈췄다가 놓친 주기를 연달아 실행)
    입력 규칙은 run_times_reset_to_now와 같다.
    """
    raise NotImplementedError
