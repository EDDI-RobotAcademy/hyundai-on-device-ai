"""멀티미터 연결 판단에 쓰는 이름들 (본문 14절). 연습 문제와 점검기가 함께 불러 쓴다.

실제 계측기를 다루는 코드가 아니다. "이렇게 연결하면 무엇이 일어나는가"를 말로 정리하기 위한 분류다.
"""

from __future__ import annotations

import enum


class Quantity(enum.Enum):
    VOLTAGE = "전압"
    CURRENT = "전류"
    RESISTANCE = "저항"


class Connection(enum.Enum):
    PARALLEL = "병렬 (측정할 부품의 양 끝 두 점에 프로브)"
    SERIES = "직렬 (경로를 끊고 그 사이에 계측기)"


class MeterVerdict(enum.Enum):
    SAFE_TO_MEASURE = "측정할 수 있다"
    SHORT_CIRCUIT_RISK = "단락 위험: 전류 모드의 낮은 내부 저항이 전원 양 끝을 잇는다"
    DO_NOT_MEASURE_POWERED = "측정하지 않는다: 저항 모드는 전원을 끈 회로에서만 쓴다"
    MISLEADING_READING = "원하는 값이 아니다: 회로가 멈추거나, 0이나 엉뚱한 값이 나온다"
