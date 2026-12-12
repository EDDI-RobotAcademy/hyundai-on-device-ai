"""Lab 2 연습 문제: 질문에 맞는 그림을 그린다 (본문 04, 09~16, 18~20절).

각 함수는 받은 axes(그림의 한 칸) 위에 그리기만 한다. plt.show(), plt.figure(), savefig는 쓰지 않는다.
점검기가 그림을 들여다보고 요구 사항을 확인한다. 확인: python3 check_charts.py [--save 폴더]
규칙: 받은 Series/DataFrame은 바꾸지 않는다. 글자는 영어로 적는다 (한글 글꼴이 없는 장비가 많다).
"""

import pandas as pd
from matplotlib.axes import Axes


def draw_temperature_line(axes: Axes, record: pd.DataFrame) -> None:
    """시간에 따른 온도 (본문 09, 11, 20절).

    record의 열: timestamp, temp_raw, temp_C, temp_plot, is_interpolated, needs_review (Lab 1 preprocessing_record의 결과)
    - 선: 가로 timestamp(실제 기록 시각), 세로 temp_plot. 측정한 점에 marker="o". 결측(NaN)은 그대로 두어 선이 끊기게 한다
    - 보간한 점(is_interpolated): axes.plot(..., linestyle="none", marker=...)으로 "o"가 아닌 다른 모양을 겹쳐 그린다
    - 점검 대상(needs_review): axes.scatter로 temp_C 위치에 빨간색(color="red") 점을 그린다
    - 가로축 이름(예: "Time"), 세로축 이름에 단위 "(C)", 범례(legend)
    """
    raise NotImplementedError


def draw_sensor_means(axes: Axes, means: pd.Series) -> None:
    """센서별 평균 비교 (본문 12, 18절).

    means: 인덱스는 센서 이름, 값은 평균 온도
    - 센서마다 막대 하나, 가로축 눈금 글자는 센서 이름 (means의 순서 그대로)
    - 세로축은 0에서 시작한다 (set_ylim으로 자르지 않는다)
    - 막대 위에 값을 소수 둘째 자리로 적는다 (예: "24.50". axes.bar_label을 쓸 수 있다)
    - 가로축 이름, 세로축 이름에 단위 "(C)"
    """
    raise NotImplementedError


def draw_distribution(axes: Axes, values: pd.Series, bins: int) -> None:
    """값이 어디에 몰렸는가 (본문 13절).

    - 결측을 뺀 값으로 히스토그램을 bins개의 구간으로 그린다
    - 숫자가 하나도 없으면 빈 그림을 그리지 말고 ValueError (0개짜리 분포와 '데이터 없음'은 다르다)
    - 가로축 이름에 단위 "(C)", 세로축 이름에 "Count"
    """
    raise NotImplementedError


def draw_sensor_heatmap(axes: Axes, table: pd.DataFrame) -> None:
    """어느 시각의 어느 센서가 다른가 (본문 16절).

    table: 행은 센서, 열은 시각 글자("10:00" 등), 값은 섭씨 온도 (NaN이 있을 수 있다)
    - axes.imshow로 표 전체를 하나의 색 기준으로 그린다 (센서마다 따로 나누거나 범위를 바꾸지 않는다)
    - 색 막대(colorbar)를 붙이고 이름에 단위 "(C)"를 적는다: axes.figure.colorbar(image, ax=axes, label=...)
    - 세로축 눈금 글자는 센서 이름, 가로축 눈금 글자는 시각 글자 (표의 순서 그대로)
    """
    raise NotImplementedError
