"""저항 회로를 '연결 구조'로 적는 이름들 (본문 02, 07, 14, 22절). 연습 문제, 점검기, 도구가 함께 쓴다.

- Resistor: 저항 하나 (label은 "R1"처럼 회로 안에서 하나뿐인 이름)
- Series: parts를 한 경로에 차례로 잇는다 (같은 전류)
- Parallel: parts의 양 끝을 같은 두 노드에 잇는다 (같은 전압)
예: 본문 14절의 혼합 회로 R1 + (R2 ∥ R3)
    Series((Resistor("R1", 1000.0), Parallel((Resistor("R2", 2000.0), Resistor("R3", 2000.0)))))
부품을 그림에서 어디에 놓았는지가 아니라 어떤 노드끼리 이었는지를 적는다 (본문 07절).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union


@dataclass(frozen=True)
class Resistor:
    label: str
    resistance_ohms: float


@dataclass(frozen=True)
class Series:
    parts: tuple[Network, ...]


@dataclass(frozen=True)
class Parallel:
    parts: tuple[Network, ...]


Network = Union[Resistor, Series, Parallel]


def describe(network: Network) -> str:
    """사람이 읽는 연결 표기: R1 + (R2 ∥ R3)."""
    if isinstance(network, Resistor):
        return network.label
    joiner = " + " if isinstance(network, Series) else " ∥ "
    inner = [describe(part) if isinstance(part, Resistor) else f"({describe(part)})" for part in network.parts]
    return joiner.join(inner)


def resistor_list(network: Network) -> list[Resistor]:
    """회로 안의 저항을 적힌 순서대로."""
    if isinstance(network, Resistor):
        return [network]
    return [resistor for part in network.parts for resistor in resistor_list(part)]


LECTURE_SERIES = Series((Resistor("R1", 1000.0), Resistor("R2", 2000.0)))                       # 본문 03, 04절 (5V)
LECTURE_PARALLEL = Parallel((Resistor("R1", 1000.0), Resistor("R2", 2000.0)))                   # 본문 05, 06절 (5V)
LECTURE_MIXED = Series((Resistor("R1", 1000.0),
                        Parallel((Resistor("R2", 2000.0), Resistor("R3", 2000.0)))))           # 본문 14절 (5V)
LECTURE_DIVIDER = Series((Resistor("R1", 10000.0), Resistor("R2", 10000.0)))                    # 본문 10절 (3.3V)
