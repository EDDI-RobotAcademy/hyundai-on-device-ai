# 회로에는 반드시 이유가 있다 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 1 0과 1 사이에는 잡음이 산다 · 4시수**

> 본문에서 "부품의 값만으로 회로가 결정되지 않는다. 무엇을 어디에 연결했는지가 전류의 경로와 전압의 분포를 바꾼다"고 배웠다.
> 실습에서는 같은 부품을 다르게 이었을 때 달라지는 것을 **그림으로 본다.** 회로를 연결 구조로 적어 묶고 펼치며 KCL·KVL로 검산하고(Lab 1), 분압과 부하 효과를 보고(Lab 2), 센서의 저항 변화가 분압과 ADC를 거쳐 프로그램의 숫자가 되는 과정을 따라가고(Lab 3), 계산값을 예상 범위로 바꿔 측정값을 판정한다(Lab 4).

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 회로를 부품 위치가 아니라 연결(직렬·병렬 묶음)로 적고, 합성 저항 → 전체 전류 → 저항마다 전압·전류 순서로 계산할 수 있다. 같은 1kΩ·2kΩ의 직렬과 병렬에서 같은 것과 다른 것을 말할 수 있다. (Lab 1)
2. 계산 결과를 KCL(노드에서 들어옴 = 나감)과 KVL(한 바퀴 돌면 0)로 검산할 수 있다. 전압의 숫자는 기준점에 따라 바뀌고 두 점의 차이는 바뀌지 않음을 보일 수 있다. (Lab 1)
3. 분압 공식을 쓰고 R₂로 풀어 목표 전압의 저항을 고를 수 있다. 위아래를 바꾸면 Vout이 바뀌는 이유를 설명할 수 있다. (Lab 2)
4. 분압 출력에 연결한 부하가 아래쪽 저항과 병렬이 되어 Vout을 낮춤을 계산하고, 분압이 전원 공급 장치가 아닌 이유와 저항 크기의 절충(낭비 전류 ↔ 부하에 대한 민감도)을 말할 수 있다. (Lab 2)
5. 온도·빛 → 센서 저항 → 분압 Vout → ADC 숫자 → 해석의 단계를 따라가며, 센서 위치·고정 저항·ADC 비트 수가 결과를 어떻게 바꾸는지 설명할 수 있다. Raspberry Pi 4에 내장 범용 ADC가 없다는 점을 안다. (Lab 3)
6. 계산값을 허용오차 범위로 바꾸고 측정값을 판정해 먼저 의심할 원인(부하, 측정기, 위치, 저항값, 연결)을 고를 수 있다. 저항의 소비 전력을 정격과 비교할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (회로 해석의 계산과 시각화) |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·Matplotlib. Windows·macOS PC에서도 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (1차시와 같다). 새 패키지는 없다 |
| 물리 장비 구동 | **없음.** 모든 도구는 계산과 그림만 한다. GPIO·ADC·계측기·전원에 접근하지 않는다 |
| 숫자의 출처 | 그림과 계산은 이상적인 저항·전원·도선의 **이론값**이다. 서미스터(25°C 10kΩ, B 3950K)·광센서 모델, 측정기 입력 저항 10MΩ·1MΩ은 **설명용 가정값**이다. 허용오차 그림의 저항 묶음은 **합성 값**(seed 2026)이다. ADC는 특정 칩이 아닌 이상적인 N비트 변환기다. 어느 것도 특정 부품의 사양이나 측정값이 아니다 |
| 측정값 입력 | Lab 4 `diagnose`의 측정값은 사용자가 직접 입력한 숫자다. 도구가 측정하지 않는다 |
| 실물 회로 | 강사가 실물 측정을 진행할 때만 한다. 저전압·전류 제한 전원, 전원을 끈 상태에서 배선 확인, 전류 모드로 전원 양단에 대지 않기 (본문 16절). 가정용 교류 전원은 다루지 않는다 |
| 화면 | 그림은 창을 띄우지 않고 PNG 파일로 저장한다. 모니터 없는 장비에서도 실행된다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다(`python3 파일.py`와 같다). 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 차시 도구 재사용 | 1차시 Lab 1의 `circuit_check.py`(점검 틀), `figure_tool.py`(그림 저장), 1차시 Lab 3의 E12 표준값을 불러 쓴다. `circuit_check.py`에는 딕셔너리 결과 비교를, `figure_tool.py`에는 100만 이상 숫자의 정수 표기를 더했다 (1차시 테스트로 회귀 확인) |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~09절 → **Lab 1** `solve` → 그림 → 연습 문제 | worksheet 1번, `reduce_exercises.py` |
| 2 | 본문 10~14절 → **Lab 1** 혼합 회로·기준점 / **Lab 2** 분압과 부하 효과 | worksheet 2번, `divider_exercises.py` |
| 3 | 본문 19절 → **Lab 3** 센서 → ADC → 숫자 | worksheet 3번, `sensor_exercises.py` |
| 4 | 본문 15~17, 20, 22~24절 → **Lab 4** 예상 범위와 판정, 발열 → 정리 | worksheet 4·5번, `reading_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-reduce-and-solve`](lab1-reduce-and-solve/) | 같은 부품을 다르게 이으면 무엇이 바뀌고, 계산이 맞는지 어떻게 확인하는가? | `circuit_lab.py`, `check_reduce_exercises.py` |
| 2 | [`lab2-voltage-divider`](lab2-voltage-divider/) | 분압 출력은 왜 연결한 장치에 따라 바뀌는가? | `divider_lab.py`, `check_divider_exercises.py` |
| 3 | [`lab3-sensor-divider`](lab3-sensor-divider/) | 온도는 어떤 단계를 거쳐 프로그램의 숫자가 되는가? | `sensor_lab.py`, `check_sensor_exercises.py` |
| 4 | [`lab4-real-versus-ideal`](lab4-real-versus-ideal/) | 측정값이 계산과 다를 때 무엇부터 의심하는가? | `reading_lab.py`, `check_reading_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)은 저장소에 올리지 않는다.

### 그림 한눈에 보기

```bash
python3 lab1-reduce-and-solve/circuit_lab.py draw all
python3 lab2-voltage-divider/divider_lab.py draw all
python3 lab3-sensor-divider/sensor_lab.py draw all
python3 lab4-real-versus-ideal/reading_lab.py draw all
```

그림 18장이 각 Lab 폴더의 `figures/`에 저장되고, 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, Matplotlib | `python3 -c "import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)"` | 1~4 |
| 1차시 폴더 [`01-voltage-current-resistance`](../01-voltage-current-resistance/) | 저장소에 함께 있는지 확인 | 1~4 점검기·그림 |
| 1장 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../../../01-computing-foundations/03-code-has-physical-cost/01-python-control-flow/) | 1차시 점검기가 불러 쓴다 | 1~4 점검기 |

**검증한 환경:** Windows 11 PC의 Python 3.12.16, NumPy 2.5.5, Matplotlib 3.11.2. Raspberry Pi OS·Jetson Linux에서는 아직 실행하지 않았다. 실물 회로·멀티미터·ADC 측정은 이 저장소의 검증 범위에 없다.

`import matplotlib`이 `ModuleNotFoundError`로 끝나면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../../01-computing-foundations/README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-reduce-and-solve -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-voltage-divider -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-sensor-divider -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-real-versus-ideal -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. Lab 1 테스트는 노드 해석(연립방정식)과 '묶어서 줄이기'가 무작위 회로 200개에서 같은 답을 내는지도 확인한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 같은 저항, 다른 결과 | Lab 1 `same-parts-two-ways` |
| 02 회로도는 연결의 지도, 노드 | Lab 1 `network_model.py`(연결로 적기), `solve`의 노드 전압 |
| 03, 04 직렬: 같은 전류 | Lab 1 `solve series`, `same-parts-two-ways` 왼쪽 |
| 05, 06 병렬: 같은 전압, 더 작은 합성 저항 | Lab 1 `solve parallel`, `parallel-below-minimum` |
| 07 직렬·병렬 비교 | Lab 1 `same-parts-two-ways`, `equivalent_resistance_ohms` |
| 08 KCL | Lab 1 `kcl-split`, `solve`의 KCL 줄 |
| 09 KVL | Lab 1 `kvl-walk`, `solve`의 KVL 줄 |
| 10 분압 | Lab 2 `calc`, `swap-position`, `divider_output_volts` |
| 11 분압 공식과 표 | Lab 2 `bottom-sweep`, `design`, `bottom_resistor_for_output_ohms` |
| 12 기준점 | Lab 1 `node-potentials` |
| 13 부하 효과 | Lab 2 `loading-curve`, `ratio-not-values`, `loaded_output_volts`, Lab 4 `meter-loading` |
| 14 혼합 회로 | Lab 1 `solve mixed`, `reduction-steps`, `element_values` |
| 15 브레드보드 | Lab 4 `symptom-ladder`의 "다른 줄", "GND에 닿지 않음". 연결 그룹 판정은 1차시 Lab 4 `breadboard_lab.py` |
| 16 멀티미터 | Lab 4 `meter-loading`. 연결 방식 판정은 1차시 Lab 4 `judge_meter_setup` |
| 17 정격 전력 | Lab 4 `power-check`, `elements_over_rating` |
| 18 LED | 1차시 Lab 3 (`led_lab.py calc --supply-volts 3.3 --forward-volts 2.0 --ohms 330` → 3.94mA) |
| 19 센서와 분압, ADC | Lab 3 전체 |
| 20 다르게 동작하는 이유 | Lab 4 `diagnose`, `symptom-ladder`, `classify_divider_reading` |
| 21 Python 계산 | Lab 1 `solve`, Lab 2 `calc` (계산만 한다) |
| 22 해석 순서 | Lab 1 `reduction-steps`, Lab 4 `tolerance-spread`(예상값 → 범위) |
| 23 헷갈리는 개념 | worksheet 5번 Q2 |
| 24 개념 확인 | worksheet 5번 Q1, Lab 1 `same-parts-two-ways` |
| 25 정리 | worksheet 5번 Q4 |

## 이전·다음 차시와의 연결

- **1차시 ["전기는 추측으로 다루지 않는다"](../01-voltage-current-resistance/README.md)** 의 Lab 2 `series-ladder` 가운데 점(1.98V)이 이번 차시 분압의 첫 예다. 1차시 Lab 4의 브레드보드 판정과 허용오차 범위가 이번 Lab 4의 출발점이다.
- **다음 차시 ["신호를 그대로 믿으면 안 되는 이유"](../03-rc-time-constant-filtering/README.md) (RC 회로·시정수·필터링)** 에서는 시간에 따라 변하는 신호를 다룬다. Lab 3의 서미스터 Vout은 지금은 온도마다 한 값이지만, 실제로는 흔들리고 잡음이 섞인다.
