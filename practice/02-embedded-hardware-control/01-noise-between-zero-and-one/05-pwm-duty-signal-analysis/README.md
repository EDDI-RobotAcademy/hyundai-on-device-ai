# 켜고 끄는 것만으로 제어가 된다 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 1 0과 1 사이에는 잡음이 산다 · 4시수**

> 본문에서 "PWM의 강력함은 전압을 바꾸지 않고도 시간을 설계할 수 있다는 데 있다"고 배웠다.
> 실습에서는 그 시간 구조를 숫자, 그림, **슬라이더 창**으로 직접 만져 본다. 네 Lab이 각각 하나씩 묻는다.
> - Lab 1: 주기·듀티비·평균은 무엇인가?
> - Lab 2: 파형에서 그 숫자를 어떻게 읽어 내고, 무엇이 읽기를 망치는가?
> - Lab 3: 듀티를 얼마나 세밀하게 만들 수 있고, RC로 평균을 꺼내면 무엇을 맞바꾸는가?
> - Lab 4: LED·모터·서보·카메라는 같은 펄스를 어떻게 다르게 받아들이는가?

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 주파수와 듀티비에서 주기 → ON → OFF → 평균 순서로 계산하고, "50% PWM의 핀 전압은 1.65V가 아니다"를 그림으로 보일 수 있다. 주파수와 듀티비가 서로 다른 정보라는 것을 250Hz·1000Hz 50% 비교로 설명할 수 있다. (Lab 1)
2. 파형의 주기·HIGH 시간에서 주파수·듀티비·평균을 읽고, 평균이 "면적 ÷ 시간"이라는 것을 설명할 수 있다. 문턱으로 0/1을 판정해 에지를 찾는 과정을 직접 구현한다. 잡음·느린 에지·지터가 측정을 어떻게 망치는지, 평균값 하나로는 주파수를 알 수 없는 이유를 말할 수 있다. (Lab 2)
3. 카운터 비트 수로 듀티 단계를 구하고, 같은 타이머에서 PWM 주파수를 올리면 해상도가 줄어드는 이유를 계산할 수 있다. PWM·ADC·DAC를 구분하고, RC 평활에서 τ가 리플과 응답 시간을 동시에 바꾸는 것을 숫자로 보일 수 있다. 측정 위치(핀/RC 뒤)에 따라 파형이 다르게 보이는 이유를 설명할 수 있다. (Lab 3)
4. LED 전류에서 PWM이 바꾸는 것은 전류의 크기가 아니라 흐르는 시간이라는 것을 계산으로 보일 수 있다. 밝기 인지·카메라·모터가 듀티비에 비례하지 않는 이유를 그림의 가정과 함께 설명할 수 있다. 서보는 펄스 폭을 명령으로 읽는다는 것, 센서값이 프로그램의 판단을 거쳐 듀티비가 된다는 것을 설명할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (PWM의 계산·시뮬레이션·시각화) |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·Matplotlib. Windows·macOS PC에서도 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (1~4차시와 같다). 새 패키지는 없다. 슬라이더 창(`explore`)은 Matplotlib의 위젯과 화면 백엔드(예: TkAgg)를 쓴다 |
| 물리 장비 구동 | **없음.** 모든 도구는 계산과 그림만 한다. GPIO·LED·모터·서보·ESP32·오실로스코프·로직 분석기에 접근하지 않는다. `gpiozero`를 불러오지 않는다 |
| 숫자의 출처 | PWM은 순간에 바뀌는 **이상적 직각 파형**, RC는 **이상적 1차 모델**(3차시 `rc_model.py`, 부하 없음)이다. Lab 2의 캡처(잡음·상승 시간·지터)는 고정 seed로 만든 **합성 데이터**이고 크기는 **설명용 가정**이다. 다음 값도 모두 **설명용 가정**이며, 특정 보드·부품의 사양이나 측정값이 아니다. 타이머 클록 80MHz(Lab 3), LED 순방향 전압 2.0V(본문 09절의 예시)·밝기 인지 모델(CIE L*)·카메라 행 시간 20µs·모터 기동 듀티 20%·서보 1.0~2.0ms → 0~180°(Lab 4). 온도는 본문 23절의 **가상 데이터**다 |
| 본문 21·22절 코드 | Raspberry Pi `gpiozero.PWMLED` 예제와 ESP32 `ledcAttach`/`ledcWrite` 예제는 이 저장소에 넣지 않았고 실행하지 않았다. 실물로 해 볼 때는 강사 안내에 따라 보드 핀맵·라이브러리 버전·공식 문서를 먼저 확인한다 |
| 실물 회로 | 강사가 진행할 때만 한다. GPIO는 3.3V 논리용이다. 5V 신호를 넣거나 모터처럼 큰 전류가 필요한 부하를 직접 연결하지 않는다. LED에는 직렬 저항이 필요하다. 모터는 별도 전원의 드라이버를 거친다. 접지형 오실로스코프의 그라운드 클립은 회로의 GND에만 연결한다 (본문 09~11절) |
| 화면 | `draw`는 창 없이 PNG로 저장한다. 모니터 없는 장비에서도 실행된다. `explore`는 화면이 있을 때만 창을 띄운다. 창을 띄울 수 없으면 조용히 넘어가지 않고 종료 코드 3과 안내를 낸다. 그때는 `explore --snapshot 파일.png`로 같은 화면을 저장한다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다. 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 차시 도구 재사용 | 1차시 Lab 1의 `circuit_check.py`(점검 틀)·`figure_tool.py`(그림 저장), 3차시 Lab 1의 `rc_model.py`(PWM 파형·RC 계산·리플 식)를 그대로 불러 쓴다. 이번 차시에서 바꾸지 않았다. PWM 식(`pwm_model.py`)과 슬라이더 창 도구(`explorer_tool.py`)는 Lab 1에 두고 Lab 2~4가 불러 쓴다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~07, 13, 20절 → **Lab 1** 주기와 듀티비 | worksheet 1번, `duty_exercises.py` |
| 2 | 본문 11, 12, 18, 21, 28절 → **Lab 2** 파형 읽기 | worksheet 2번, `signal_exercises.py` |
| 3 | 본문 14~17, 22, 24절 → **Lab 3** 해상도와 평활 | worksheet 3번, `filter_exercises.py` |
| 4 | 본문 08~10, 19, 23, 25~29절 → **Lab 4** 부하가 읽는 것 → 정리 | worksheet 4·5번, `load_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-period-and-duty`](lab1-period-and-duty/) | 주기·듀티비·평균은 무엇이고, 핀 전압과 무엇이 다른가? | `duty_lab.py`, `check_duty_exercises.py` |
| 2 | [`lab2-reading-the-signal`](lab2-reading-the-signal/) | 파형에서 숫자를 어떻게 읽고, 무엇이 읽기를 망치는가? | `signal_lab.py`, `check_signal_exercises.py` |
| 3 | [`lab3-resolution-and-smoothing`](lab3-resolution-and-smoothing/) | 듀티를 얼마나 세밀하게 만들고, RC 평활은 무엇을 맞바꾸는가? | `filter_lab.py`, `check_filter_exercises.py` |
| 4 | [`lab4-what-the-load-reads`](lab4-what-the-load-reads/) | LED·모터·서보·카메라는 같은 펄스를 어떻게 받아들이는가? | `load_lab.py`, `check_load_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)과 스냅샷 PNG는 저장소에 올리지 않는다.

### 슬라이더 창으로 만져 보기 (`explore`)

```bash
python3 lab1-period-and-duty/duty_lab.py explore              # 주파수·듀티비 → 파형, 주기, ON/OFF, 평균
python3 lab2-reading-the-signal/signal_lab.py explore         # 잡음·지터·상승 시간·문턱 → 측정이 어떻게 틀리는가
python3 lab3-resolution-and-smoothing/filter_lab.py explore   # 주파수·듀티비·τ → RC 출력의 리플과 응답 시간
python3 lab4-what-the-load-reads/load_lab.py explore          # 펄스 폭·주기 → 평균 전압 vs 서보 각도
```

창 아래의 슬라이더를 끌면 그림과 오른쪽 숫자가 바로 바뀐다. 창을 닫으면 명령이 끝난다. 시작값은 옵션으로 줄 수 있다(예: `duty_lab.py explore --frequency-hertz 500 --duty-percent 60`).

모니터 없이 SSH로 접속했거나 화면 백엔드가 없으면 다음 메시지가 나오고 종료 코드는 3이다.

```text
실행 환경: 화면 창을 띄울 수 없는 환경이다 (Matplotlib 백엔드 agg). explore --snapshot 파일.png 로 저장하거나 draw 명령을 쓴다
```

이때는 같은 화면을 PNG로 저장해 본다.

```bash
python3 lab3-resolution-and-smoothing/filter_lab.py explore --tau-milliseconds 20 --snapshot figures/tau20.png
```

Raspberry Pi 데스크톱에서 창이 뜨지 않으면 임의로 패키지를 설치하지 말고 강사에게 알린다.

### 그림 한눈에 보기 (`draw`)

```bash
python3 lab1-period-and-duty/duty_lab.py draw all
python3 lab2-reading-the-signal/signal_lab.py draw all
python3 lab3-resolution-and-smoothing/filter_lab.py draw all
python3 lab4-what-the-load-reads/load_lab.py draw all
```

그림 21장이 각 Lab 폴더의 `figures/`에 저장되고, 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, Matplotlib | `python3 -c "import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)"` | 1~4 |
| 화면 백엔드 (`explore` 창을 쓸 때만) | `python3 -c "import matplotlib.pyplot as p; print(p.get_backend())"` → `agg`가 아니면 창을 띄울 수 있다 | 1~4 `explore` |
| 1차시 폴더 [`01-voltage-current-resistance`](../01-voltage-current-resistance/) | 저장소에 함께 있는지 확인 | 1~4 점검기·그림 |
| 3차시 폴더 [`03-rc-time-constant-filtering`](../03-rc-time-constant-filtering/) | 저장소에 함께 있는지 확인 | 1~4 (PWM 파형·RC 식) |
| 1장 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../../../01-computing-foundations/03-code-has-physical-cost/01-python-control-flow/) | 1차시 점검기가 불러 쓴다 | 1~4 점검기 |

**검증한 환경:** Windows 11 PC의 Python 3.12.16, NumPy 2.5.5, Matplotlib 3.11.2. `explore` 창은 같은 PC의 TkAgg 백엔드로 띄워 슬라이더 동작을 확인했다. Raspberry Pi OS·Jetson Linux에서는 아직 실행하지 않았다. 실제 GPIO PWM·ESP32 LEDC·오실로스코프 측정은 이 저장소의 검증 범위에 없다.

`import matplotlib`이 `ModuleNotFoundError`로 끝나면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../../01-computing-foundations/README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-period-and-duty -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-reading-the-signal -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-resolution-and-smoothing -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-what-the-load-reads -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. 테스트가 확인하는 것은 다음과 같다.
- 본문 20절(PC 예제)과 23절(가상 온도 → PWM)의 출력을 그대로 재현하는가
- 슬라이더 창은 화면 없이(Agg) 만들어, 슬라이더 값을 바꾸면 숫자와 그림이 함께 바뀌는가
- 테스트 중에는 창을 띄우지 않는다

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 두 상태로 밝기 조절 | Lab 1 `five-duties`, `explore` |
| 02 ON·OFF·주기 | Lab 1 `duty-25-timeline` |
| 03 주기와 주파수 | Lab 1 `calculate`, `period_seconds` |
| 04 듀티비 | Lab 1 `duty-25-timeline`, `duty_percent` |
| 05 0·25·50·75·100% | Lab 1 `five-duties` |
| 06 같은 듀티비, 다른 주파수 | Lab 1 `same-duty-two-frequencies` |
| 07 평균 전압 | Lab 1 `average-is-not-instant`, `average_volts` |
| 08 LED 밝기와 카메라 | Lab 4 `duty-vs-perceived`, `camera-banding` |
| 09 LED 회로와 전류 | Lab 4 `led`, `led-current-by-duty`, `led_current_amperes` |
| 10 모터와 드라이버 | Lab 4 `motor-not-proportional` |
| 11 오실로스코프로 보기 | Lab 2 `scope-1khz-30` |
| 12 파형에서 숫자 읽기 | Lab 2 `read`, `read-500hz-60` |
| 13 계산 순서 | Lab 1 `calculate`, `on_off_seconds` |
| 14 듀티 해상도 | Lab 3 `three-bit-steps`, `frequency-vs-resolution`, `resolution`, `largest_resolution_bits` |
| 15 PWM ≠ ADC ≠ DAC | Lab 3 `adc-pwm-dac` |
| 16 RC로 평활한 PWM | Lab 3 `smooth`, `rc-35-percent`, `explore` |
| 17 평활과 응답 속도 | Lab 3 `tau-tradeoff`, `explore`, `settling_seconds` |
| 18 측정기마다 다른 결과 | Lab 2 `three-instruments`, `noise-and-threshold`, `explore` |
| 19 서보 펄스 | Lab 4 `servo`, `servo-pulses`, `explore`, `servo_duty_percent` |
| 20 PC 실행 예제 | Lab 1 `simulate` (같은 출력) |
| 21 Raspberry Pi PWMLED | Lab 2 `software-vs-hardware-timing`, worksheet 5번 Q3 (읽고 해석만) |
| 22 ESP32 LEDC | Lab 3 `count`, `duty_from_count`, worksheet 5번 Q3 (읽고 해석만) |
| 23 센서값 → PWM | Lab 4 `fan`, `temperature-to-duty`, `duty_for_temperature` |
| 24 핀과 필터 출력 | Lab 3 `pin-vs-after-filter` |
| 25 설정대로 동작하지 않을 때 | worksheet 4번 진단 표 |
| 26 오해 | worksheet 5번 Q2 |
| 27 하나로 연결 | worksheet 5번 Q4 |
| 28 개념 확인 | Lab 2 `read`, worksheet 5번 Q1 |
| 29 결론 | worksheet 5번 Q5 |

## 이전·다음 차시와의 연결

- **3차시 ["신호를 그대로 믿으면 안 되는 이유"](../03-rc-time-constant-filtering/README.md)** Lab 3의 `pwm-smoothing`에서 PWM을 RC로 평활해 보았다. 이번 Lab 3은 같은 RC 식으로 τ·주파수·듀티비를 바꿔 가며 리플과 응답 시간의 맞바꿈을 본다.
- **4차시 ["아날로그를 숫자로 바꾸는 대가"](../04-adc-sampling-quantization/README.md)** 는 전압 → 숫자(ADC)였다. 이번 차시는 반대 방향, 숫자 → 시간 구조(PWM)다. Lab 3의 `adc-pwm-dac`가 둘을 나란히 놓는다. Lab 2의 샘플 간격·문턱 판정은 4차시의 샘플링·양자화와 같은 질문이다.
- **다음 차시 ["노이즈는 제거가 아니라 관리의 대상이다"](../06-noise-filter-sensor-measurement/README.md)** 에서는 필터링·측정·신뢰성을 연결한다. Lab 2의 `noise-and-threshold`(가짜 에지)와 `software-vs-hardware-timing`(지터)이 그 출발점이다.
