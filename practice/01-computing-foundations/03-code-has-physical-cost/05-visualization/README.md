# 숫자를 그림으로 바꾸면 무엇이 보이는가 — 실습

**1장 Computing Foundations · 모듈 3 코드는 추상적이지만, 비용은 물리적이다 · 4시수**

> 본문에서 "그림은 확인할 지점을 찾아 주지만, 원인을 판정하지는 않는다"는 것을 배웠다.
> 실습에서는 **그리기 전에 원본을 남기고 결측·보간·시간을 점검하고(Lab 1), 질문에 맞는 그림을 고르고 그림이 숨기는 것을 비교하고(Lab 2), 앞 차시의 한 시간치 기록을 그림으로 다시 보고(Lab 3), 그림 한 장의 메모리·시간 비용과 줄여 그리는 방법을 측정한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 원본 열을 남긴 채 계산용 열을 만들고, 결측·보간·점검 표시를 한 표에 기록할 수 있다. (Lab 1)
2. `interpolate`의 `limit`, `limit_area`, 위치 기준과 시간 기준의 차이를 예측하고, 긴 결측 구간을 채우지 않는 보간을 작성할 수 있다. (Lab 1)
3. 시간 변화·그룹 비교·분포·관계·두 축의 조합에 맞는 그림을 고르고, 축 단위·0에서 시작하는 축·색 기준·추정값 표시를 갖춘 그림을 그릴 수 있다. (Lab 2)
4. 0으로 채우기, 급등 삭제, 축 자르기, 구간 수, 이동평균, 색 범위가 그림의 인상을 어떻게 바꾸는지 숫자로 보일 수 있다. (Lab 2, 3)
5. 단위·기록 끊김·서서히 변하는 값이 그림에서 어떻게 보이는지 확인하고, 그림에서 확인한 사실과 아직 모르는 것을 나눠 보고할 수 있다. (Lab 3)
6. 해상도와 점의 개수가 메모리와 시간을 정하고, 줄여 그리는 방법에 따라 급등이 사라질 수 있음을 측정값으로 보일 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (전처리와 시각화 기초). Lab 4는 측정 비교의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·pandas·Matplotlib. Windows·macOS PC에서도 같게 동작한다 |
| 외부 패키지 | NumPy, pandas (4차시부터), **Matplotlib** (이번 차시부터). 아래 "준비 사항"의 버전에서 검증했다. 설치는 강사 안내에 따른다 |
| 물리 장비 구동 | 없음. 모든 온도·습도는 본문과 같은 **설명용 가상 데이터**다. 30℃, 50℃는 '확인 대상' 조건이고 실제 설비의 안전 기준이 아니다 |
| 화면 | 그림은 창을 띄우지 않고 PNG 파일로 저장한다 (`plt.show()`를 쓰지 않는다). 모니터 없는 장비에서도 실행된다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`preprocess_exercises.py`, `chart_exercises.py`)을 실제로 실행한다(`python3 파일.py`와 같다). 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기와 테스트가 기대값과 그림의 요구 사항을 확인한다 |
| 이전 차시 도구 재사용 | Lab 1 점검기는 모듈 3 · 1차시 Lab 2의 `exercise_checker.py`를, Lab 3은 모듈 3 · 4차시 Lab 3의 `interpret_log.py`와 기록 파일을 불러 쓴다. 두 파일은 바꾸지 않았다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 02~09, 14, 19, 20절 복습 → **Lab 1** 전처리 예측, 전처리 연습 문제 | worksheet 1번, `preprocess_exercises.py` |
| 2 | 본문 03, 04, 10~18절 복습 → **Lab 2** 비교 그림, 그림 연습 문제 | worksheet 2번, `chart_exercises.py` |
| 3 | 본문 21절 복습 → **Lab 3** 한 시간치 기록을 그림으로, 보고서 한 단락 | worksheet 3번 |
| 4 | **Lab 4** 그림의 비용 측정 → 본문 23, 24절 정리 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-preprocessing`](lab1-preprocessing/) | 그리기 전에 무엇을 남기고, 무엇을 채우지 말아야 하는가? | `preprocess_lab.py`, `check_preprocessing.py` |
| 2 | [`lab2-chart-choice`](lab2-chart-choice/) | 이 질문에는 어떤 그림이 맞고, 그 그림은 무엇을 숨기는가? | `chart_lab.py`, `check_charts.py` |
| 3 | [`lab3-factory-charts`](lab3-factory-charts/) | 표에서 놓친 것이 그림에서 보이는가, 그림이 새로 만든 착시는 없는가? | `plot_factory_log.py` |
| 4 | [`lab4-chart-cost`](lab4-chart-cost/) | 그림 한 장은 메모리와 시간을 얼마나 쓰고, 줄여 그리면 무엇을 잃는가? | `chart_cost.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. `preprocess_exercises.py`, `chart_exercises.py`와 worksheet를 제출한다. 그림(`figures/`)은 저장소에 올리지 않는다. 필요하면 worksheet에 숫자와 함께 설명한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, pandas, Matplotlib | `python3 -c "import numpy, pandas, matplotlib; print(numpy.__version__, pandas.__version__, matplotlib.__version__)"` | 1~4 |
| 그림 보기 (파일 탐색기, VS Code, 이미지 뷰어) | — | 2, 3 |
| 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../01-python-control-flow/) | 같은 상위 폴더에 있는지 확인 | 1 |
| 모듈 3 · 4차시 폴더 [`04-numpy-pandas`](../04-numpy-pandas/) | 같은 상위 폴더에 있는지 확인 | 3 |

**검증한 버전:** Windows PC의 Python 3.12.16, NumPy 2.5.5, pandas 3.1.2, Matplotlib 3.11.2 (PyPI에서 설치, Matplotlib의 의존성 contourpy 1.4.0, cycler 0.12.1, fonttools 4.69.1, kiwisolver 1.5.1, packaging 26.4, pillow 13.0.0, pyparsing 3.3.3). Raspberry Pi OS·Jetson Linux에 설치된 버전에서는 아직 실행하지 않았다.

| 버전 차이 | 영향 |
| --- | --- |
| pandas 2 이하 | 글자 열이 `object`, 날짜 열이 `datetime64[ns]`로 보일 수 있다. Lab 1 점검기의 기대 표는 pandas 3에서 만들었으므로 **pandas 2에서는 `preprocessing_record` 사례가 "다름"으로 나올 수 있다** (pandas 2에서는 실행하지 않았다) |
| Matplotlib 3.9 이전 | `boxplot(tick_labels=...)`가 없다 (`labels=`였다). Lab 2 `boxplot`, Lab 3 `distribution`이 오류로 끝날 수 있다 (실행하지 않았다) |

`import matplotlib`이 `ModuleNotFoundError`로 끝나면 패키지가 설치되지 않은 것이다. 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-preprocessing -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-chart-choice -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-factory-charts -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-chart-cost -v` | 모든 테스트 OK (측정 포함) |
| 전처리 연습 점검 | `python3 lab1-preprocessing/check_preprocessing.py` | 모두 통과, 종료 코드 0 |
| 그림 연습 점검 | `python3 lab2-chart-choice/check_charts.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 숫자 열두 개가 말해 주지 않는 것 | Lab 1·2의 기록 (`lecture_record`) |
| 02 수집 → 점검 → 전처리 → 시각화 → 해석 | Lab 1 → Lab 2 → Lab 3 |
| 03 NumPy·pandas·Matplotlib, 그래프를 읽기 전 네 가지 | Lab 2 연습 문제의 축 이름·단위 요구 |
| 04 질문에 따라 그림을 고른다 | Lab 2 연습 문제 4개 |
| 05·07 원본과 `to_numeric` | Lab 1 1구역, `preprocessing_record` |
| 06 점검 항목 (자료형, 결측, 중복, 시간) | Lab 1 4구역, `timing_problems`, Lab 3 `gaps` |
| 08 결측은 0이 아니다 | Lab 1 2구역, Lab 2 `fill-zero` |
| 09 보간 | Lab 1 3구역, `fill_short_gaps`, Lab 2 `interpolated` |
| 10 이상값 | Lab 2 `spike`, Lab 3 `distribution` |
| 11 선 그래프와 실제 시각 | Lab 2 `real-time`, `draw_temperature_line`, Lab 3 `gaps` |
| 12 막대그래프 | Lab 2 `bar-axis`, `draw_sensor_means` |
| 13 히스토그램 | Lab 1 7구역, Lab 2 `bins`, `draw_distribution` |
| 14 평균과 중앙값, 상자그림 | Lab 1 5구역, `summary_numbers`, Lab 2 `boxplot`, Lab 3 `distribution` |
| 15 산점도 | Lab 2 `scatter`, Lab 3 `relation` |
| 16 히트맵 | Lab 2 `heatmap`, `draw_sensor_heatmap`, Lab 3 `heatmap` |
| 17 이동평균 | Lab 1 6구역, Lab 2 `rolling`, Lab 3 `rolling`, Lab 4 3번 |
| 18 축 설정 | Lab 2 `bar-axis` |
| 19 원본과 가공본 | `preprocessing_record` |
| 20 통합 예제 | Lab 1·2의 기록과 점검 조건 30℃, Lab 4 1번 (9×4인치) |
| 21 그래프가 대답한 것과 못한 것 | Lab 3 보고서 |
| 22 엣지 AI에서 | Lab 4 |
| 23 자주 틀리는 해석 | worksheet 5번 Q2 |
| 24 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **모듈 3 · 4차시**의 결측·이상값·단위·이동평균을 그림으로 다시 본다. Lab 3은 그 차시 Lab 3의 기록을 그대로 쓴다.
- **모듈 3 · 4차시 Lab 1**의 `frame_bytes`(가로 × 세로 × 채널 × 바이트)가 Lab 4 1번의 그림 버퍼 크기 계산과 같다.
- **다음 차시 ["이미지는 결국 행렬이다"](../06-image-is-matrix/README.md)** 에서는 Lab 2·3의 히트맵처럼 숫자 표를 색으로 그리던 것을 거꾸로, 카메라 영상(숫자 배열)을 자르고 더하고 필터링한다.
