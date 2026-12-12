"""필터 설계 판정의 이름 (본문 22절). 연습 문제, 점검기, 도구가 함께 쓴다."""

from __future__ import annotations

from enum import Enum


class FilterVerdict(Enum):
    MEETS_BOTH = "meets_both"                                    # 마감 안에 반응하고 잡음도 충분히 줄인다
    TOO_SLOW = "too_slow"                                        # 잡음은 줄지만 마감을 넘긴다
    TOO_LITTLE_NOISE_REDUCTION = "too_little_noise_reduction"    # 빠르지만 잡음이 많이 남는다
    NEITHER = "neither"                                          # 두 조건을 동시에 만족하는 τ가 없다 (1차 RC의 한계)
