"""분압 측정값 판정의 이름 (본문 20, 22절). 연습 문제, 점검기, 도구가 함께 쓴다."""

from __future__ import annotations

from enum import Enum


class ReadingVerdict(Enum):
    WITHIN_TOLERANCE = "within_tolerance"           # 부품 허용오차로 설명된다
    NEAR_ZERO = "near_zero"                         # GND 쪽에 붙었거나 위쪽 경로가 끊겼다
    NEAR_SUPPLY = "near_supply"                     # Vin 쪽에 붙었거나 아래쪽(GND) 경로가 끊겼다
    LOWER_THAN_EXPECTED = "lower_than_expected"     # 부하·측정기·저항값·위치를 의심한다
    HIGHER_THAN_EXPECTED = "higher_than_expected"   # 저항값·위치를 의심한다


NEAR_RAIL_FRACTION = 0.02   # Vin의 2% 이내면 0V 또는 Vin에 '붙은' 것으로 본다 (이 실습의 판정 기준)

SUSPECTED_CAUSES: dict[ReadingVerdict, tuple[str, ...]] = {
    ReadingVerdict.WITHIN_TOLERANCE: ("계산과 맞다. 이 값을 이후 측정의 예상값(baseline)으로 기록한다",),
    ReadingVerdict.NEAR_ZERO: ("위쪽 저항이 빠졌거나 다른 줄에 꽂혔다 (경로 단절)", "Vout이 GND와 붙었다 (단락)",
                               "전원이 꺼졌거나 측정 리드가 Vout이 아닌 곳에 있다"),
    ReadingVerdict.NEAR_SUPPLY: ("아래쪽 저항이 GND 줄에 이어지지 않았다 (분할된 전원 레일 등)", "Vout이 Vin과 붙었다",
                                 "검정 리드가 GND가 아닌 곳에 있다"),
    ReadingVerdict.LOWER_THAN_EXPECTED: ("출력에 부하가 연결되어 아래쪽 저항과 병렬이 되었다 (부하 효과)",
                                         "측정기 입력 저항이 고저항 분압에 부하로 작용했다", "위아래 저항이 바뀌었다",
                                         "저항값을 잘못 읽었다 (Ω·kΩ, 색 띠)"),
    ReadingVerdict.HIGHER_THAN_EXPECTED: ("위아래 저항이 바뀌었다", "저항값을 잘못 읽었다 (Ω·kΩ, 색 띠)", "전원 전압이 예상과 다르다"),
}
