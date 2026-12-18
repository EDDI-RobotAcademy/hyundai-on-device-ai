# 노이즈는 제거가 아니라 관리의 대상이다 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 1 0과 1 사이에는 잡음이 산다 · 4시수**

> 본문에서 "노이즈를 없애는 것이 목표가 아니다. 중요한 신호를 놓치지 않으면서, 잘못된 판단을 줄이는 것이 목표다"라고 배웠다.
> 실습에서는 같은 합성 데이터를 숫자, 그림, **슬라이더 창**으로 만지며 그 말을 확인한다. 네 Lab이 각각 하나씩 묻는다.
> - Lab 1: 흔들림·튐·편향·드리프트는 평균·표준편차·편향을 어떻게 바꾸는가?
> - Lab 2: 숫자가 되기 전에 막아야 하는 잡음은 무엇이고, RC는 무엇을 맞바꾸는가?
> - Lab 3: 이동평균·중앙값·EMA는 흔들림을 줄이는 대가로 얼마나 늦어지는가?
> - Lab 4: 흔들리는 값으로 경보를 켤 때, 깜박임과 늦음과 가짜 경보를 어떻게 다루는가?

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 측정값을 평균·표본 표준편차(N-1)·편향으로 요약할 수 있다. 무작위 잡음·순간 튐·편향·드리프트·양자화가 그 숫자를 각각 어떻게 바꾸는지 그림으로 보일 수 있다. 평균을 많이 내면 흩어짐은 줄지만 편향은 남는다는 것, 정밀도와 정확도가 다르다는 것을 숫자로 설명할 수 있다. (Lab 1)
2. 샘플링 속도에서 보이는 주파수(에일리어싱)를 계산할 수 있다. 숫자가 된 뒤의 필터로는 접혀 들어온 간섭을 진짜 느린 변화와 구별할 수 없다는 것을 보일 수 있다. RC 저역통과의 차단 주파수와 통과 비율을 계산할 수 있고, 아날로그 센서 경로와 I²C IMU 경로에서 필터가 붙는 곳을 구분할 수 있다. (Lab 2)
3. 인과적 이동평균·이동 중앙값·EMA를 직접 구현할 수 있다. 같은 데이터에서 흔들림·반응 시간·튐의 영향·보관하는 값의 수를 함께 비교할 수 있다. 본문 20절의 표를 재현하고, "표준편차가 가장 작다 = 가장 좋은 필터"가 아닌 이유를 말할 수 있다. (Lab 3)
4. 단일 임계값의 채터링과 히스테리시스를 구현하고 전환 횟수로 비교할 수 있다. 표시 경로와 경보 경로를 나누는 이유를 가짜 경보·경보 지연의 숫자로 설명할 수 있다. MPU-6050 가속도 원시값을 g로 환산하고, 정지한 센서의 평균이 0이 아닌 이유를 설명할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (측정 통계·필터·판단 규칙의 계산·시뮬레이션·시각화) |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·Matplotlib. Windows·macOS PC에서도 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (1~5차시와 같다). 새 패키지는 없다. SciPy를 쓰지 않는다. 슬라이더 창(`explore`)은 5차시의 Matplotlib 위젯 도구를 그대로 쓴다 |
| 물리 장비 구동 | **없음.** 모든 도구는 계산과 그림만 한다. ESP32·MPU-6050·I²C 버스·ADC·센서·LED·릴레이에 접근하지 않는다. `machine` 모듈을 불러오지 않는다 |
| 숫자의 출처 | 온도·전압·가속도는 모두 고정 seed로 만든 **합성 데이터**이며 실측값이 아니다. Lab 1~4의 기본 온도 데이터는 본문 16·20절과 설정·seed가 같아서, 같은 NumPy에서는 본문 20절의 표가 그대로 나온다. RC는 **이상적 1차 모델**(3차시 `rc_model.py`)이다. 다음 값은 모두 **설명용 가정**이며 특정 보드·부품의 사양이나 측정값이 아니다.<br>· 60.1Hz 0.3V 전원 간섭과 0.1Hz 느린 센서 전압 (Lab 2)<br>· 29.5 → 30.5°C 상승과 잡음 σ 0.2°C, 과열 시나리오(10초부터 25 → 33°C), 3샘플 연속 경보 조건, 가속도 잡음 σ 0.004g (Lab 4) |
| 안전 정책 | 경보 기준(30°C, 30.4/29.6°C)은 본문의 예시다. 실제 과열·안전 경보의 기준·지속 시간·센서 고장 시 동작은 이 실습에서 정하지 않는다(위험 분석과 현장 정책의 몫) |
| 본문 19절 코드 | ESP32 + MPU-6050 MicroPython 예제는 이 저장소에 넣지 않았고 실행하지 않았다. 같은 환산(바이트 → signed 16비트 → ÷16384)만 Lab 4에서 장비 없이 계산한다 |
| 실물 회로 | 강사가 진행할 때만 한다. ESP32 GPIO·ADC에 5V를 그냥 연결하지 않는다. ADC 입력 범위·감쇠·보정은 칩·보드·펌웨어 버전의 공식 문서로 확인한다. I²C 데이터 선(SDA/SCL)에 RC 필터를 달지 않는다 (본문 05, 18절) |
| 화면 | `draw`는 창 없이 PNG로 저장한다. 모니터 없는 장비에서도 실행된다. `explore`는 화면이 있을 때만 창을 띄운다. 창을 띄울 수 없으면 조용히 넘어가지 않고 종료 코드 3과 안내를 낸다. 그때는 `explore --snapshot 파일.png`로 같은 화면을 저장한다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다. 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 차시 도구 재사용 | 다음 도구를 그대로 불러 쓴다. 이번 차시에서 바꾸지 않았다.<br>· 1차시 Lab 1: `circuit_check.py`(점검 틀), `figure_tool.py`(그림 저장)<br>· 3차시 Lab 1: `rc_model.py`(RC 식·시뮬레이션)<br>· 5차시 Lab 1: `explorer_tool.py`(슬라이더 창)<br>이번 차시 안에서는 Lab 1의 `sensor_model.py`(합성 온도·통계)와 Lab 3의 `digital_filters.py`(세 필터·지표)를 다른 Lab이 불러 쓴다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~04, 06절 → **Lab 1** 흔들림과 편향 | worksheet 1번, `spread_exercises.py` |
| 2 | 본문 05, 07, 08, 18절 → **Lab 2** 샘플링과 ADC 앞 RC | worksheet 2번, `front_end_exercises.py` |
| 3 | 본문 09~13, 16, 20, 22절 → **Lab 3** 세 필터 | worksheet 3번, `smoothing_exercises.py` |
| 4 | 본문 14, 15, 17, 19, 21, 23~26절 → **Lab 4** 판단 규칙 → 정리 | worksheet 4·5번, `decision_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-spread-and-bias`](lab1-spread-and-bias/) | 무엇이 흔들리고 무엇이 틀렸는가? | `noise_lab.py`, `check_spread_exercises.py` |
| 2 | [`lab2-sampling-and-rc`](lab2-sampling-and-rc/) | 숫자가 되기 전에 무엇을 막아야 하는가? | `front_end_lab.py`, `check_front_end_exercises.py` |
| 3 | [`lab3-three-filters`](lab3-three-filters/) | 흔들림을 줄이는 대가는 얼마의 지연인가? | `smoothing_lab.py`, `check_smoothing_exercises.py` |
| 4 | [`lab4-deciding-with-noise`](lab4-deciding-with-noise/) | 흔들리는 값으로 어떻게 판단하는가? | `decision_lab.py`, `check_decision_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)과 스냅샷 PNG는 저장소에 올리지 않는다.

### 슬라이더 창으로 만져 보기 (`explore`)

```bash
python3 lab1-spread-and-bias/noise_lab.py explore            # 잡음·편향·드리프트·튐·양자화 → 평균, 표준편차, 편향
python3 lab2-sampling-and-rc/front_end_lab.py explore        # 간섭 주파수·샘플링·R·C → 접혀 보이는 주파수, RC가 막는 정도
python3 lab3-three-filters/smoothing_lab.py explore          # 이동평균 N·중앙값 N·EMA α·잡음 → 흔들림, 반응 시간, 튐
python3 lab4-deciding-with-noise/decision_lab.py explore     # 히스테리시스 띠·잡음·EMA → 전환 횟수, 처음 켜진 시각
```

창 아래의 슬라이더를 끌면 그림과 오른쪽 숫자가 바로 바뀐다. 창을 닫으면 명령이 끝난다. 시작값은 옵션으로 줄 수 있다(예: `smoothing_lab.py explore --window 15 --alpha 0.1`).

모니터 없이 SSH로 접속했거나 화면 백엔드가 없으면 다음 메시지가 나오고 종료 코드는 3이다.

```text
실행 환경: 화면 창을 띄울 수 없는 환경이다 (Matplotlib 백엔드 agg). explore --snapshot 파일.png 로 저장하거나 draw 명령을 쓴다
```

이때는 같은 화면을 PNG로 저장해 본다.

```bash
python3 lab3-three-filters/smoothing_lab.py explore --window 15 --snapshot figures/window15.png
```

Raspberry Pi 데스크톱에서 창이 뜨지 않으면 임의로 패키지를 설치하지 말고 강사에게 알린다.

### 그림 한눈에 보기 (`draw`)

```bash
python3 lab1-spread-and-bias/noise_lab.py draw all
python3 lab2-sampling-and-rc/front_end_lab.py draw all
python3 lab3-three-filters/smoothing_lab.py draw all
python3 lab4-deciding-with-noise/decision_lab.py draw all
```

그림 19장이 각 Lab 폴더의 `figures/`에 저장된다. 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, Matplotlib | `python3 -c "import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)"` | 1~4 |
| 화면 백엔드 (`explore` 창을 쓸 때만) | `python3 -c "import matplotlib.pyplot as p; print(p.get_backend())"` → `agg`가 아니면 창을 띄울 수 있다 | 1~4 `explore` |
| 1차시 폴더 [`01-voltage-current-resistance`](../01-voltage-current-resistance/) | 저장소에 함께 있는지 확인 | 1~4 점검기·그림 |
| 3차시 폴더 [`03-rc-time-constant-filtering`](../03-rc-time-constant-filtering/) | 저장소에 함께 있는지 확인 | 2 (RC 식) |
| 5차시 폴더 [`05-pwm-duty-signal-analysis`](../05-pwm-duty-signal-analysis/) | 저장소에 함께 있는지 확인 | 1~4 `explore` |
| 1장 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../../../01-computing-foundations/03-code-has-physical-cost/01-python-control-flow/) | 1차시 점검기가 불러 쓴다 | 1~4 점검기 |

**검증한 환경:** Windows 11 PC의 Python 3.12.16, NumPy 2.5.5, Matplotlib 3.11.2. `explore` 창은 같은 PC의 TkAgg 백엔드로 띄워 슬라이더 동작을 확인했다. Raspberry Pi OS·Jetson Linux에서는 아직 실행하지 않았다. ESP32 ADC·MPU-6050·실제 센서 측정은 이 저장소의 검증 범위에 없다.

본문 20절 표의 숫자는 NumPy의 난수 생성기 결과다. NumPy 버전이 다르면 마지막 자리가 조금 다를 수 있다(본문의 주의와 같다). `import matplotlib`이 `ModuleNotFoundError`로 끝나면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../../01-computing-foundations/README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-spread-and-bias -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-sampling-and-rc -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-three-filters -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-deciding-with-noise -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. 테스트가 확인하는 것은 다음과 같다.
- 본문 06절(평균 25.0°C), 08절(4.82Hz), 09절(0.10초·0.70초), 10절(32.4와 25.2), 14절(전환 3번), 20절(표준편차·반응 시간 표)을 그대로 재현하는가
- 필터가 미래 값을 쓰지 않는가(마지막 값을 바꿔도 앞의 출력이 같은가)
- 슬라이더 창은 화면 없이(Agg) 만들어, 슬라이더 값을 바꾸면 숫자와 그림이 함께 바뀌는가
- 테스트 중에는 창을 띄우지 않는다

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 고정한 센서의 흔들림 | Lab 1 `measured-vs-reference`, `stats` |
| 02 노이즈란 | Lab 1 `four-kinds`, `explore` |
| 03 네 가지 현상 | Lab 1 `four-kinds`, `explore` |
| 04 어느 단계에서 흔들리는가 | worksheet 4번 진단 표 |
| 05 아날로그 필터와 디지털 필터 | Lab 2 `rc-before-adc`, `two-sensor-paths` |
| 06 평균·표준편차·편향 | Lab 1 `stats`, `average`, `spread-histogram`, `averaging-keeps-bias`, `precision-vs-accuracy`, 연습 3개 |
| 07 샘플링과 에일리어싱 | Lab 2 `alias`, `alias-8hz-at-10hz`, `rc-before-adc`, `explore`, `alias_frequency_hertz` |
| 08 RC 저역통과 | Lab 2 `rc`, `rc-frequency-response`, `explore`, `rc_cutoff_hertz`, `rc_gain_ratio` |
| 09 이동평균 | Lab 3 `window`, `moving-average-3-vs-15`, `moving_average` |
| 10 중앙값 | Lab 3 `spike`, `median-vs-spike`, `moving_median` |
| 11 EMA | Lab 3 `ema-010-vs-065`, `exponential_moving_average` |
| 12 세 필터 비교 | Lab 3 `three-filters-same-data`, `explore` |
| 13 잡음 감소와 지연 | Lab 3 `step-delay`, Lab 4 `separate-paths` |
| 14 채터링 | Lab 4 `alarm`, `chattering-single-threshold`, `count_transitions` |
| 15 히스테리시스 | Lab 4 `alarm`, `hysteresis-band`, `explore`, `hysteresis_states` |
| 16 숫자로 검증 | Lab 3 `compare`, `spread-and-reaction` |
| 17 기록할 정보 | Lab 4 `imu-at-rest`, worksheet 0번·5번 Q3 |
| 18 ESP32 ADC와 I²C | Lab 2 `two-sensor-paths` |
| 19 MPU-6050 읽기 구조 | Lab 4 `imu`, `imu-at-rest`, `acceleration_g` (장비 없이 환산만) |
| 20 Python 예제 | Lab 3 `compare` (같은 숫자) |
| 21 용도별 접근 | Lab 4 `separate-paths`, worksheet 5번 Q2 |
| 22 해석할 때 확인할 것 | Lab 3 `window`, worksheet 3번 |
| 23 실패처럼 보이는 경우 | worksheet 4번 진단 표 |
| 24 무엇을 측정하는가 | worksheet 5번 Q4 |
| 25 개념 확인 | worksheet 5번 Q1 |
| 26 기억할 것 | worksheet 5번 Q5 |

## 이전·다음 차시와의 연결

- **3차시 ["신호를 그대로 믿으면 안 되는 이유"](../03-rc-time-constant-filtering/README.md)** 에서 RC의 시정수와 차단 주파수를 배웠다. 이번 Lab 2는 같은 RC를 ADC 앞에 두고, 샘플링과 함께 무엇을 막는지 본다.
- **4차시 ["아날로그를 숫자로 바꾸는 대가"](../04-adc-sampling-quantization/README.md)** 의 에일리어싱·양자화가 이번 Lab 1(`four-kinds`의 양자화)과 Lab 2(접혀 들어온 간섭)의 출발점이다.
- **5차시 ["켜고 끄는 것만으로 제어가 된다"](../05-pwm-duty-signal-analysis/README.md)** Lab 2의 `noise-and-threshold`(문턱 하나의 가짜 에지)와 이번 Lab 4의 채터링·히스테리시스는 같은 문제다. 슬라이더 창 도구도 5차시에서 가져왔다.
- **다음 차시 ["MCU의 시간은 누가 결정하는가"](../../02-one-pin-one-timing/01-clock-pll-timing/README.md)** (모듈 2 · 1차시)에서는 클록·타이머·PLL로 넘어간다. 이번 차시에서 "20Hz로 읽는다"고 가정한 샘플링 간격을 누가 어떻게 지키는지가 다음 질문이다.
