# 신호를 그대로 믿으면 안 되는 이유 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 1 0과 1 사이에는 잡음이 산다 · 4시수**

> 본문에서 "값이 흔들린다고 전부 고장 난 것은 아니다. 어떤 변화를 남기고 어떤 변화를 줄일지 회로가 결정한다"고 배웠다.
> 실습에서는 RC 필터가 **시간축**과 **주파수축**에서 하는 일을 그림으로 본다. 계단 입력을 늦게 따라가는 모습과 시정수(Lab 1), 주파수마다 다르게 남는 진폭(Lab 2), 잡음 제거·PWM 평활·부하 효과와 그 대가인 지연(Lab 3), 샘플링이 만드는 가짜 느린 신호와 요구사항으로 τ를 고르는 법(Lab 4)을 다룬다.

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. τ = RC를 계산하고, 1·2·3·5τ에 출력이 최종값의 63.2·86.5·95.0·99.3%임을 그림으로 보일 수 있다. "33ms면 끝난다"가 틀린 이유를 말할 수 있다. 고역통과 출력이 변화만 전하는 모습을 설명할 수 있다. (Lab 1)
2. fc = 1/(2πRC)와 진폭 비율 식으로 0.5Hz·4.82Hz·50Hz가 얼마나 남는지 계산하고, 차단 주파수를 넘어도 0이 되지 않으며 출력이 늦어진다는 점을 보일 수 있다. R을 키우면 fc가 낮아짐을 설명할 수 있다. (Lab 2)
3. 잡음 섞인 신호를 RC에 통과시켜 남은 잡음과 지연을 함께 평가하고, τ를 키울 때의 절충을 숫자로 말할 수 있다. PWM의 평균과 리플, 부하가 바꾸는 최종 전압과 속도를 계산할 수 있다. (Lab 3)
4. 샘플링이 빠른 잡음을 느린 가짜 신호로 바꾸는 에일리어싱을 보이고, 왜 ADC **앞**의 필터가 필요한지 설명할 수 있다. 마감과 허용 잡음으로 τ 범위를 구하고, 범위가 없으면 1차 RC로 풀 수 없다고 판단할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (RC 회로와 필터의 계산·시뮬레이션·시각화) |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·Matplotlib. Windows·macOS PC에서도 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (1·2차시와 같다). 새 패키지는 없다 |
| 물리 장비 구동 | **없음.** 모든 도구는 계산과 그림만 한다. GPIO·PWM 출력·ADC·오실로스코프·전원에 접근하지 않는다 |
| 숫자의 출처 | 그림과 계산은 이상적인 저항·커패시터·전원의 **이론값**이다. 센서 신호와 잡음은 본문 20절 식으로 만든 **합성 데이터**다. 샘플링은 이상적인 순간 측정이다. 20ms 마감, 1초 마감, "50Hz를 10% 이하로"는 본문 08절의 예를 바탕으로 이 실습에서 정한 **설명용 요구사항**이다. 어느 것도 측정값이 아니다 |
| 실물 회로 | 강사가 진행할 때만 한다. 저전압 DC, 전해 커패시터의 극성·정격 전압 확인, 계측기 입력 범위·접지 확인 (본문 17절). 가정용 교류 전원은 다루지 않는다 |
| 디지털 통신선 | I²C(SDA·SCL) 같은 디지털 신호선에는 이번 RC 저역통과를 넣지 않는다 (본문 14, 23절) |
| 화면 | 그림은 창을 띄우지 않고 PNG 파일로 저장한다. 모니터 없는 장비에서도 실행된다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다. 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 차시 도구 재사용 | 1차시 Lab 1의 `circuit_check.py`(점검 틀), `figure_tool.py`(그림 저장)를 그대로 불러 쓴다. 이번 차시에서 바꾸지 않았다. RC 식은 Lab 1의 `rc_model.py` 한 곳에 두고 Lab 2~4 도구가 불러 쓴다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~08, 12절 → **Lab 1** 시정수와 계단 응답 | worksheet 1번, `time_constant_exercises.py` |
| 2 | 본문 09~12, 19, 24절 → **Lab 2** 주파수 응답 | worksheet 2번, `frequency_exercises.py` |
| 3 | 본문 11, 13, 16, 18, 20절 → **Lab 3** 잡음·PWM·부하 | worksheet 3번, `smoothing_exercises.py` |
| 4 | 본문 14, 15, 17, 21~23절 → **Lab 4** 샘플링과 설계 → 정리 | worksheet 4·5번, `sampling_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-time-constant`](lab1-time-constant/) | 출력은 얼마나 늦게 따라가고, 33ms 뒤에는 어디쯤인가? | `rc_step_lab.py`, `check_time_constant_exercises.py` |
| 2 | [`lab2-frequency-response`](lab2-frequency-response/) | 느린 변화와 빠른 잡음은 각각 얼마나 남는가? | `frequency_lab.py`, `check_frequency_exercises.py` |
| 3 | [`lab3-noise-and-pwm`](lab3-noise-and-pwm/) | 잡음을 줄인 대가로 무엇을 잃는가? | `smoothing_lab.py`, `check_smoothing_exercises.py` |
| 4 | [`lab4-sampling-and-design`](lab4-sampling-and-design/) | 샘플링 뒤에는 왜 되돌릴 수 없고, τ는 무엇으로 고르는가? | `sampling_lab.py`, `check_sampling_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)은 저장소에 올리지 않는다.

### 그림 한눈에 보기

```bash
python3 lab1-time-constant/rc_step_lab.py draw all
python3 lab2-frequency-response/frequency_lab.py draw all
python3 lab3-noise-and-pwm/smoothing_lab.py draw all
python3 lab4-sampling-and-design/sampling_lab.py draw all
```

그림 18장이 각 Lab 폴더의 `figures/`에 저장되고, 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다). Lab 3 그림은 수만 개 샘플을 계산하므로 Raspberry Pi에서는 몇 초 걸릴 수 있다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, Matplotlib | `python3 -c "import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)"` | 1~4 |
| 1차시 폴더 [`01-voltage-current-resistance`](../01-voltage-current-resistance/) | 저장소에 함께 있는지 확인 | 1~4 점검기·그림 |
| 1장 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../../../01-computing-foundations/03-code-has-physical-cost/01-python-control-flow/) | 1차시 점검기가 불러 쓴다 | 1~4 점검기 |

**검증한 환경:** Windows 11 PC의 Python 3.12.16, NumPy 2.5.5, Matplotlib 3.11.2. Raspberry Pi OS·Jetson Linux에서는 아직 실행하지 않았다. 실물 RC 회로·오실로스코프·ADC 측정은 이 저장소의 검증 범위에 없다.

`import matplotlib`이 `ModuleNotFoundError`로 끝나면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../../01-computing-foundations/README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-time-constant -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-frequency-response -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-noise-and-pwm -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-sampling-and-design -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. 테스트는 시뮬레이션(본문 20절의 반복 계산)이 정확한 지수식과 같은지, PWM 리플 식이 시뮬레이션과 같은지도 확인한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01, 02 신호와 잡음 | Lab 3 `sensor-noise` |
| 03 R과 C | Lab 1 `why-not-instant` |
| 04 저역통과 회로 | Lab 1 `step-response`, Lab 2 `bode-lowpass` |
| 05 늦게 오르는 이유, Q = CV | Lab 1 `why-not-instant` |
| 06, 07 시정수, 63·86·95·99% | Lab 1 `calc`, `step-response`, `time_constant_seconds`, `capacitor_volts` |
| 08 R·C가 크면? 20ms 마감 | Lab 1 `rc-comparison`, Lab 3 `tradeoff`, Lab 4 `design-window` |
| 09 차단 주파수, -3dB | Lab 2 `calc`, `bode-lowpass`, `cutoff_frequency_hertz` |
| 10 0.5·4.82·50Hz | Lab 2 `three-sines`, `lowpass_amplitude_ratio` |
| 11 시간축으로 본 필터 | Lab 2 `three-sines`, Lab 3 `sensor-noise` |
| 12 고역통과 | Lab 1 `highpass-step`, Lab 2 `lowpass-vs-highpass`, `highpass_amplitude_ratio` |
| 13 PWM과 RC | Lab 3 `pwm`, `pwm-smoothing`, `pwm_average_volts` |
| 14 ADC 앞의 필터, 보드별 차이, I²C | Lab 4 `anti-aliasing`, worksheet 5번 Q3 |
| 15 에일리어싱 | Lab 4 `alias`, `aliasing-9hz`, `alias-map`, `alias_frequency_hertz` |
| 16 부하 | Lab 3 `load`, `loaded-output`, `loaded_final_volts` |
| 17 멀티미터와 오실로스코프 | worksheet 4번 (멀티미터로 보이지 않는 것) |
| 18 소프트웨어 평균 | Lab 3 `rc-vs-moving-average`, `moving_average_samples`, Lab 4 `anti-aliasing` |
| 19 코드로 계산 | Lab 2 `calc` |
| 20 파형 시뮬레이션 | Lab 3 `sensor-noise`, `rc_filter_samples` |
| 21 이상할 때 | worksheet 4번 |
| 22 설계는 선택 | Lab 4 `design`, `design-window`, `judge_filter_design` |
| 23 오해 | worksheet 5번 Q2 |
| 24 개념 확인 | worksheet 5번 Q1, Lab 2 `resistor-moves-cutoff` |
| 25 결론 | worksheet 5번 Q4 |

## 이전·다음 차시와의 연결

- **2차시 ["회로에는 반드시 이유가 있다"](../02-series-parallel-divider/README.md)** 의 분압과 부하 효과가 이번 Lab 3 `loaded-output`에서 다시 나온다. 정상 상태에서는 커패시터 전류가 0이라 R과 부하가 분압을 이룬다. 2차시 Lab 3의 ADC 계단이 이번 Lab 4 샘플링의 짝이다.
- **다음 차시 ["아날로그를 숫자로 바꾸는 대가"](../04-adc-sampling-quantization/README.md) (ADC·샘플링·양자화)** 에서는 샘플링 속도와 해상도, 양자화 오차를 다룬다. Lab 4의 `alias-map`이 그 출발점이다.
