"""Lab 4 연습 문제: 전압 → 온도, 초당 원시 비트 수, 저장 바이트 수 (본문 21, 25절).

확인: python3 check_measurement_exercises.py
규칙
- 전압은 V, 온도는 °C, 시간은 s다. 개수(채널, 비트, 바이트)는 int다 (bool은 안 된다). nan·inf는 ValueError.
- 각 함수의 raise NotImplementedError 줄을 지우고 작성한다. 필요하면 맨 위에 import math를 더한다.
"""


def volts_to_celsius(volts: float, zero_celsius_volts: float, volts_per_celsius: float) -> float:
    """선형 아날로그 온도 센서의 전압을 온도로 바꾼다: (volts - zero_celsius_volts) / volts_per_celsius (본문 21절).

    예: (0.75, 0.50, 0.01) → 25.0 (교육용 가상 센서: 0°C에서 0.50V, 1°C마다 0.01V)
    volts_per_celsius는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def raw_bits_per_second(channels: int, sample_rate_hertz: float, bits_per_sample: int) -> float:
    """초당 원시 비트 수 = 채널 수 × 초당 샘플 수 × 샘플당 비트 수 (본문 25절).

    예: (1, 1000, 12) → 12000
    channels와 bits_per_sample은 1 이상의 int, sample_rate_hertz는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError


def stored_bytes(channels: int, sample_rate_hertz: float, seconds: float, bytes_per_sample: int,
                 timestamp_bytes: int) -> float:
    """실제로 저장하는 바이트 수. 한 시각마다 '타임스탬프 1개 + 채널마다 샘플 1개'를 한 줄로 저장한다고 본다.

    = sample_rate_hertz × seconds × (channels × bytes_per_sample + timestamp_bytes)
    예: (1, 1000, 1, 2, 0) → 2000 (12비트를 16비트 정수로 저장)
        (1, 1000, 1, 2, 8) → 10000 (8바이트 타임스탬프를 붙이면 5배)
    channels, bytes_per_sample은 1 이상의 int, timestamp_bytes는 0 이상의 int,
    sample_rate_hertz와 seconds는 0보다 커야 한다. 아니면 ValueError.
    """
    raise NotImplementedError
