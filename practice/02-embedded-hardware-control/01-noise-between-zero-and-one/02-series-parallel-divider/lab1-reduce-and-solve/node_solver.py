"""노드 전압으로 저항 회로를 푼다 (본문 02, 08, 09절). Lab 1 연습 문제(묶어서 줄이기)와 **다른 방법**이다.

방법: 모르는 노드마다 "나가는 전류의 합 = 0"(KCL)을 세우고, 연립방정식을 NumPy로 푼다 (노드 해석).
- 전원은 GND와 source_node 사이의 이상적인 전압원 하나다
- 저항은 Branch(label, 시작 노드, 끝 노드, Ω). 전류는 시작 → 끝 방향이 양수
- 어느 쪽 전원에도 이어지지 않은 노드가 있으면 풀 수 없으므로 ValueError
이 파일은 계산만 한다. 실제 회로나 장치에 접근하지 않는다.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

import numpy as np

from network_model import Network, Parallel, Resistor, Series

GROUND = "GND"
SOURCE = "VIN"


@dataclass(frozen=True)
class Branch:
    label: str
    from_node: str
    to_node: str
    resistance_ohms: float


@dataclass(frozen=True)
class Solution:
    node_volts: dict[str, float]          # GND 기준
    branch_amperes: dict[str, float]      # from_node → to_node 방향이 양수
    supply_amperes: float                 # 전원이 source_node로 내보내는 전류


def to_branches(network: Network, top_node: str = SOURCE, bottom_node: str = GROUND) -> list[Branch]:
    """연결 구조를 노드 목록으로 바꾼다. 직렬 사이의 노드는 N1, N2, ... 로 이름 붙인다."""
    counter = iter(range(1, 10_000))

    def expand(part: Network, top: str, bottom: str) -> list[Branch]:
        if isinstance(part, Resistor):
            return [Branch(part.label, top, bottom, part.resistance_ohms)]
        if not part.parts:
            raise ValueError("부품이 없는 묶음")
        if isinstance(part, Parallel):
            return [branch for inner in part.parts for branch in expand(inner, top, bottom)]
        nodes = [top] + [f"N{next(counter)}" for _ in part.parts[:-1]] + [bottom]
        return [branch for inner, start, end in zip(part.parts, nodes, nodes[1:]) for branch in expand(inner, start, end)]

    return expand(network, top_node, bottom_node)


def solve(branches: Sequence[Branch], source_volts: float, source_node: str = SOURCE) -> Solution:
    if not math.isfinite(source_volts):
        raise ValueError(f"전원 전압이 유한한 숫자가 아니다: {source_volts}")
    labels = [branch.label for branch in branches]
    if len(set(labels)) != len(labels):
        raise ValueError("같은 이름의 저항이 두 번 있다")
    for branch in branches:
        if not math.isfinite(branch.resistance_ohms) or branch.resistance_ohms <= 0:
            raise ValueError(f"{branch.label}: 저항은 0보다 큰 유한한 숫자여야 한다")
    known = {GROUND: 0.0, source_node: float(source_volts)}
    unknown = sorted({node for branch in branches for node in (branch.from_node, branch.to_node)} - known.keys())
    position = {node: index for index, node in enumerate(unknown)}
    conductance = np.zeros((len(unknown), len(unknown)))
    injected = np.zeros(len(unknown))
    for branch in branches:
        siemens = 1.0 / branch.resistance_ohms
        for here, there in ((branch.from_node, branch.to_node), (branch.to_node, branch.from_node)):
            if here not in position:
                continue
            conductance[position[here], position[here]] += siemens
            if there in position:
                conductance[position[here], position[there]] -= siemens
            else:
                injected[position[here]] += siemens * known[there]
    try:
        solved = np.linalg.solve(conductance, injected) if unknown else np.zeros(0)
    except np.linalg.LinAlgError as error:
        raise ValueError("전원이나 GND와 이어지지 않은 노드가 있다 (떠 있는 노드)") from error
    node_volts = {**known, **{node: float(solved[position[node]]) for node in unknown}}
    branch_amperes = {branch.label: (node_volts[branch.from_node] - node_volts[branch.to_node]) / branch.resistance_ohms
                      for branch in branches}
    supply_amperes = sum(current if branch.from_node == source_node else -current
                         for branch, current in zip(branches, branch_amperes.values())
                         if source_node in (branch.from_node, branch.to_node))
    return Solution(node_volts, branch_amperes, supply_amperes)


def kcl_residuals_amperes(branches: Sequence[Branch], solution: Solution) -> dict[str, tuple[float, float]]:
    """노드마다 (들어오는 전류의 합, 나가는 전류의 합). 전원 노드는 전원 전류가 들어오고, GND로는 전원으로 돌아간다."""
    flows: dict[str, list[float]] = {}
    for branch in branches:
        current = solution.branch_amperes[branch.label]
        source, target = (branch.from_node, branch.to_node) if current >= 0 else (branch.to_node, branch.from_node)
        flows.setdefault(target, [0.0, 0.0])[0] += abs(current)
        flows.setdefault(source, [0.0, 0.0])[1] += abs(current)
    flows.setdefault(SOURCE, [0.0, 0.0])[0] += solution.supply_amperes
    flows.setdefault(GROUND, [0.0, 0.0])[1] += solution.supply_amperes
    return {node: (entering, leaving) for node, (entering, leaving) in flows.items()}


def loops_through_source(branches: Sequence[Branch], source_node: str = SOURCE) -> list[list[Branch]]:
    """전원 노드에서 GND까지 저항을 지나는 모든 경로 (전원과 합쳐 닫힌 회로 하나씩)."""
    paths: list[list[Branch]] = []

    def walk(node: str, visited: frozenset[str], used: list[Branch]) -> None:
        if node == GROUND:
            paths.append(list(used))
            return
        for branch in branches:
            for start, end in ((branch.from_node, branch.to_node), (branch.to_node, branch.from_node)):
                if start == node and end not in visited:
                    walk(end, visited | {end}, used + [Branch(branch.label, start, end, branch.resistance_ohms)])

    walk(source_node, frozenset({source_node}), [])
    return paths
