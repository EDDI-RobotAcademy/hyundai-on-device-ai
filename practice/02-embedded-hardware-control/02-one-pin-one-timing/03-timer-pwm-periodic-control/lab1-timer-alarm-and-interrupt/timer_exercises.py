"""Lab 1 연습 문제: 필요한 틱 수, 자동 재시작 카운터, ISR이 시작하는 시각 (본문 04, 05, 06, 24절).

확인: python3 check_timer_exercises.py
규칙
- 정수 자리(분주, 틱)에 bool·실수(80.0)를 넣으면 ValueError.
- 인자로 받은 리스트를 바꾸지 않는다.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다.
"""


def ticks_for_period(source_hertz: float, prescaler: int, period_seconds: float) -> int:
    """입력 클록 source_hertz를 prescaler로 나눈 타이머가 period_seconds를 만들려면 몇 틱을 세야 하는가 (본문 24절).

    예: (80_000_000, 80, 0.01) → 10000, (80_000_000, 80, 0.0001) → 100
    틱 수가 정수가 아니면(예: 1.5틱) 반올림하지 말고 ValueError. 실수 계산 오차는 1e-9 비율까지 정수로 본다.
    source_hertz, period_seconds는 0보다 큰 숫자, prescaler는 1 이상의 정수. 아니면 ValueError.
    """
    raise NotImplementedError


def counter_after(elapsed_ticks: int, reload_ticks: int) -> int:
    """자동 재시작 카운터: 0부터 세다가 reload_ticks에 닿으면 0으로 돌아간다. elapsed_ticks틱 뒤의 카운터 값 (본문 05절).

    예: (2500, 1000) → 500, (1000, 1000) → 0, (999, 1000) → 999
    elapsed_ticks는 0 이상의 정수, reload_ticks는 1 이상의 정수 (bool 아님). 아니면 ValueError.
    """
    raise NotImplementedError


def isr_start_times(alarm_times_us: list[float], isr_duration_us: float) -> list[float]:
    """ISR은 한 번에 하나만 실행된다. 각 알람의 ISR은 '알람 시각'과 '앞 ISR이 끝난 시각' 중 늦은 쪽에 시작한다 (본문 06절).

    예: ([0, 1000, 2000], 20) → [0, 1000, 2000]
        ([0, 1000, 2000], 1200) → [0, 1200, 2400]   (ISR이 알람 간격보다 길면 시작이 점점 밀린다)
    알람을 놓치는 경우는 생각하지 않는다. 진입 시간도 0으로 본다.
    alarm_times_us는 0 이상 숫자의 오름차순(같은 값 허용) 목록, isr_duration_us는 0 이상의 숫자. bool은 숫자가 아니다. 아니면 ValueError.
    """
    raise NotImplementedError
