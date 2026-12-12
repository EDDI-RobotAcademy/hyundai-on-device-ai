"""Lab 2 연습 문제: 처리 FPS, 지연, 빠진 프레임을 시각 기록에서 계산한다 (본문 09, 19, 21, 22절).

시각은 모두 정수 ms다 (예: 프로그램이 시작한 뒤 몇 ms). 받은 리스트는 바꾸지 않는다.
확인: python3 check_timing.py
"""


def serial_fps_limit(processing_ms: float) -> float:
    """한 장씩 차례로 처리할 때 1초에 끝낼 수 있는 최대 프레임 수, 소수 첫째 자리로 반올림 (본문 22절: 50 → 20.0).

    processing_ms가 0 이하이면 ValueError.
    """
    raise NotImplementedError


def measured_fps(finished_ms: list[int]) -> float:
    """처리가 끝난 시각들로 잰 처리 FPS, 소수 첫째 자리로 반올림.

    n개의 시각이 있으면 간격은 n-1개다: (n-1) / (마지막 - 처음) 초.
    시각이 2개보다 적거나, 앞 시각보다 크지 않은 시각이 있으면 ValueError.
    """
    raise NotImplementedError


def latencies_ms(captured_ms: list[int], shown_ms: list[int]) -> list[int]:
    """같은 순서의 프레임마다 (화면에 보인 시각 − 촬영 시각).

    두 리스트의 길이가 다르거나, 촬영보다 먼저 보인 프레임이 있으면 ValueError.
    """
    raise NotImplementedError


def dropped_frames(processed_indices: list[int], total_frames: int) -> list[int]:
    """0 ~ total_frames-1 중 처리 기록에 없는 프레임 번호 (작은 것부터).

    processed_indices가 증가 순서가 아니거나(같은 번호 두 번 포함), 범위를 벗어난 번호가 있으면 ValueError.
    """
    raise NotImplementedError
