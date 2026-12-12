# 데이터는 수집보다 해석이 어렵다 — 실습

**1장 Computing Foundations · 모듈 3 코드는 추상적이지만, 비용은 물리적이다 · 4시수**

> 본문에서 "NumPy는 계산을 위한 배열, pandas는 해석을 위한 표"라는 것을 배웠다.
> 실습에서는 **배열의 모양·방향·자료형을 예측하고 배열 연산으로 문제를 풀고(Lab 1), 글자가 섞인 센서 기록을 표로 정제하고 센서별로 요약하고(Lab 2), 한 시간치 가상 기록에서 사실과 추측을 가르고(Lab 3), 벡터화·dtype·복사·행 반복의 비용을 측정한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 배열의 `shape`, `ndim`, `size`, `dtype`을 예측하고, `axis`로 줄인 결과의 모양을 말할 수 있다. (Lab 1)
2. list와 배열의 연산 차이, Boolean Mask, 브로드캐스팅을 쓰고, 정사각형 배열에서 방향이 틀려도 오류가 나지 않는 경우를 찾을 수 있다. (Lab 1)
3. CSV를 읽은 열이 계산할 수 있는 상태인지 확인하고, 변환 실패를 결측으로 표시하되 원본 기록을 남길 수 있다. (Lab 2)
4. `loc`/`iloc`, `groupby`, `count`/`size`, 평균/중앙값, 이동평균을 쓰고 그 결과가 무엇을 뜻하는지 말할 수 있다. (Lab 2)
5. 결측값·이상값·단위·기록 끊김·서서히 변하는 값을 구분하고, "확인된 사실"과 "현장에서 확인할 것"을 나눠 보고할 수 있다. (Lab 3)
6. 원소 수에 따라 벡터화의 이득이 달라지고, 자료형과 복사가 메모리와 시간을 정한다는 것을 측정값으로 보일 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (NumPy·pandas 기초, 데이터 정제와 해석). Lab 4는 측정 비교의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·pandas. Windows·macOS PC에서도 같게 동작한다 |
| 외부 패키지 | **NumPy, pandas** (이 과정에서 처음 쓰는 외부 패키지). 아래 "준비 사항"의 버전에서 검증했다. 설치는 강사 안내에 따른다 |
| 물리 장비 구동 | 없음. 모든 온도는 본문과 같은 **설명용 가상 데이터**다. 50℃는 "확인 대상" 조건이고 실제 설비의 안전 기준이 아니다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`array_exercises.py`, `table_exercises.py`)을 실제로 실행한다(`python3 파일.py`와 같다). 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기와 테스트가 기대값을 확인한다 |
| 이전 차시 도구 재사용 | 점검기는 모듈 3 · 1차시 Lab 2의 `exercise_checker.py`를 불러 쓴다. 이번 차시를 위해 NumPy 배열과 pandas 표를 비교하는 기능을 더했다. 그 파일 자체는 NumPy·pandas 없이도 동작한다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 02~11절 복습 → **Lab 1** 배열 예측, 배열 연습 문제 | worksheet 1번, `array_exercises.py` |
| 2 | 본문 12~19절 복습 → **Lab 2** 표 예측, 정제·요약 연습 문제 | worksheet 2번, `table_exercises.py` |
| 3 | 본문 21절 복습 → **Lab 3** 한 시간치 기록 해석, 보고서 한 단락 | worksheet 3번 |
| 4 | **Lab 4** 배열 연산의 비용 측정 → 본문 24절 개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-arrays`](lab1-arrays/) | 이 배열은 어떤 모양이고, 어느 방향으로 계산되는가? | `array_lab.py`, `check_arrays.py` |
| 2 | [`lab2-tables`](lab2-tables/) | 읽어 온 표는 바로 계산할 수 있는 상태인가? | `table_lab.py`, `check_tables.py` |
| 3 | [`lab3-interpretation`](lab3-interpretation/) | 이 숫자는 무엇을 말하고, 무엇을 말하지 않는가? | `interpret_log.py` |
| 4 | [`lab4-arrays-have-cost`](lab4-arrays-have-cost/) | 배열 연산은 언제 빠르고, 무엇을 대가로 내는가? | `array_cost.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. `array_exercises.py`, `table_exercises.py`와 worksheet를 제출한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, pandas | `python3 -c "import numpy, pandas; print(numpy.__version__, pandas.__version__)"` | 1~4 |
| 코드 편집기 (VS Code, Thonny, nano 등) | — | 1, 2 |
| 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../01-python-control-flow/) | 같은 상위 폴더에 있는지 확인 | 1, 2 |

**검증한 버전:** Windows PC의 Python 3.12.16, NumPy 2.5.5, pandas 3.1.2 (PyPI에서 설치, 의존성 python-dateutil 4.0.0, tzdata 2026.6). Raspberry Pi OS·Jetson Linux에 설치된 버전에서는 아직 실행하지 않았다.

| 버전 차이 | 영향 |
| --- | --- |
| pandas 2 이하 | 글자 열의 dtype이 `str`이 아니라 `object`로 보이고, 오류 메시지 문구가 다르다. Lab 2 점검기의 기대 표는 pandas 3의 `str` 자료형으로 만들었으므로 **pandas 2에서는 점검기가 불러와지지 않거나 글자 열이 있는 사례가 "다름"으로 나올 수 있다** (pandas 2에서는 실행하지 않았다) |
| NumPy 1.x | 배열 값 하나가 `np.int64(10)`이 아니라 `10`으로 보인다. Windows의 기본 정수 dtype이 `int32`다 |

`import numpy`가 `ModuleNotFoundError`로 끝나면 패키지가 설치되지 않은 것이다 (모듈 3 · 3차시 Lab 1). 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-arrays -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-tables -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-interpretation -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-arrays-have-cost -v` | 모든 테스트 OK (측정 포함, 약 12초) |
| 배열 연습 점검 | `python3 lab1-arrays/check_arrays.py` | 모두 통과, 종료 코드 0 |
| 표 연습 점검 | `python3 lab2-tables/check_tables.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 숫자가 모였다고 정보가 아니다 | Lab 3 전체 |
| 02 list와 NumPy, pandas | Lab 1 3구역, Lab 4 1단계 |
| 03·04 `ndarray`, `shape`, `ndim`, `size` | Lab 1 1구역 |
| 05 인덱스와 슬라이스 | Lab 1 2구역, Lab 4 3단계 |
| 06 list와 배열의 연산, 벡터화 | Lab 1 3구역, Lab 4 1·4단계 |
| 07 합계·평균·표준편차 | Lab 1 4구역 |
| 08 `axis` | Lab 1 4구역, `sensor_means`, `count_at_or_above` |
| 09 Boolean Mask | Lab 1 5구역, `readings_at_or_above` |
| 10 브로드캐스팅 | Lab 1 6구역, `apply_offsets` |
| 11 `dtype` | Lab 1 7구역, `frame_bytes`, `normalize_pixels`, Lab 4 2단계 |
| 12 DataFrame과 Series | Lab 2 1구역 |
| 13 CSV | Lab 2 2구역, `sensor_log.csv` |
| 14 `loc`와 `iloc` | Lab 2 3구역, `rows_to_check` |
| 15 결측값 | Lab 2 4구역, `parse_temperatures`, `unparsed_records`, Lab 3 1·3단계 |
| 16 이상값 | Lab 2 5구역, Lab 3 4단계 |
| 17 `groupby` | Lab 2 6구역, `sensor_summary`, Lab 3 2단계 |
| 18 시계열과 이동평균 | Lab 2 7구역, Lab 3 5단계 |
| 19 평균과 중앙값 | Lab 2 5구역, Lab 3 2·4단계 |
| 20 NumPy와 pandas의 연결 | Lab 4 4단계 |
| 21 통합 예제 | Lab 2 연습 문제(같은 기록), Lab 3 |
| 22 Raspberry Pi·Jetson과 메모리 | Lab 1 7구역, Lab 4 2단계 |
| 23 자주 헷갈리는 개념 | worksheet 5번 Q2 |
| 24 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **모듈 3 · 2차시**의 "이름과 객체"가 NumPy의 슬라이스(뷰)에서 다시 나온다. 받은 배열·표를 바꾸지 않는 문제도 같은 생각이다.
- **모듈 3 · 3차시**에서 `parse_temperature`는 잘못된 입력을 **거절**했다. 이번에는 한 값이 잘못되어도 전체를 버리지 않고 **결측으로 표시하고 원본을 남긴다**. 무엇을 고를지는 분석 목적이 정한다.
- **모듈 1 · 2차시 "메모리는 공간이 아니라 비용이다"** 의 영상 버퍼 크기 계산이 Lab 1 `frame_bytes`, Lab 4 2단계로 이어진다.
- **다음 차시 ["숫자를 그림으로 바꾸면 무엇이 보이는가"](../05-visualization/)** 에서는 Lab 3의 기록을 그래프로 그린다. 표에서는 찾기 어려웠던 A의 서서히 오르는 변화와 B의 기록 끊김이 그림에서 어떻게 보이는지 비교한다.
