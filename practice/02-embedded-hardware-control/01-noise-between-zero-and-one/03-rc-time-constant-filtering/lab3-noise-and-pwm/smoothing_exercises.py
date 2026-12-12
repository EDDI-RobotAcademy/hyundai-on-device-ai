"""Lab 3 연습 문제: 샘플에 RC 필터 적용하기, 이동평균, PWM 평균, 부하가 걸린 최종 전압 (본문 13, 16, 18, 20절).

확인: python3 check_smoothing_exercises.py
규칙
- 숫자는 기본 단위(V, s, Ω)다. nan·inf는 ValueError (math.isfinite). 샘플 목록 안의 값도 마찬가지다.
- 받은 리스트를 바꾸지 않는다 (새 리스트를 만들어 돌려준다).
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def rc_filter_samples(samples: list[float], sample_period_seconds: float, time_constant_seconds: float) -> list[float]:
    """본문 20절의 계산을 리스트로: α = e^(-Δt/τ),
    filtered[0] = samples[0], filtered[i] = α × filtered[i-1] + (1 - α) × samples[i].

    예: ([0.0, 3.3, 3.3], 0.033, 0.033) → [0.0, 2.086..., 2.853...]  (Δt = τ이면 한 칸마다 63.2%씩 다가간다)
    빈 리스트는 []. Δt와 τ는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def moving_average_samples(samples: list[float], window: int) -> list[float]:
    """최근 window개 샘플의 평균. 앞부분은 있는 만큼만 평균한다 (결과 길이 = 입력 길이).

    예: ([1.0, 2.0, 3.0, 4.0], 2) → [1.0, 1.5, 2.5, 3.5]
    window는 1 이상의 int (bool은 안 된다). 아니면 ValueError. 빈 리스트는 [].
    """
    raise NotImplementedError


def pwm_average_volts(high_volts: float, duty_ratio: float) -> float:
    """PWM의 이상적인 시간 평균 전압 = HIGH 전압 × 듀티비 (본문 13절).

    예: (3.3, 0.30) → 0.99
    duty_ratio는 0 이상 1 이하, high_volts는 0 이상. 아니면 ValueError.
    """
    raise NotImplementedError


def loaded_final_volts(input_volts: float, series_ohms: float, load_ohms: float) -> float:
    """RC 저역통과 출력에 load_ohms 부하가 있을 때, 충분히 시간이 지난 뒤(정상 상태 DC)의 출력 (본문 16절).

    커패시터 전류가 0이 되므로 R과 부하가 분압을 이룬다: Vin × RL / (R + RL)
    예: (3.3, 3300, 10000) → 약 2.481
    저항은 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError
