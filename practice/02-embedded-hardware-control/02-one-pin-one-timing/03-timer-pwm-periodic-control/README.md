# 정밀한 제어는 타이밍에서 시작된다 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 2 핀 하나, 타이밍 하나가 시스템을 바꾼다 · 4시수**

> 본문에서 "정밀한 제어는 빠른 MCU에서 시작되지 않는다. 언제 움직여야 하는지를 정의하고, 실제로 그 시각에 움직이는지 확인하는 데서 시작된다"고 배웠다.
> 이 실습은 **Raspberry Pi를 가정한 시뮬레이션**이다. 다음을 화면 속에서 숫자·그림·느린 애니메이션·슬라이더 창으로 본다.
> - 타이머·인터럽트
> - 주기 실행
> - PWM
> - 측정
>
> 이 차시에서는 GPIO·PWM 주변장치·계측기에 접근하지 않는다. 실물 Raspberry Pi에서 PWM 파형을 내고 재는 실습은 **다음 실물 실습**에서 한다. 네 Lab이 각각 하나씩 묻는다.
> - Lab 1: 타이머는 어떻게 1ms를 세고, 알람이 울린 뒤 CPU는 언제 반응하는가?
> - Lab 2: `delay()` 대신 시각을 확인하면 무엇이 달라지고, 놓친 주기는 어떻게 처리하는가?
> - Lab 3: 비교값 하나로 PWM을 어떻게 만들고, 주파수·단계 수·흔들림·부하는 무엇을 바꾸는가?
> - Lab 4: 설정한 타이밍이 실제로 맞는지 어떻게 재고, 센서 → 판단 → PWM은 얼마나 걸리는가?

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. **(Lab 1)** 80MHz ÷ 80 = 1MHz, 1틱 1µs, 10ms = 10,000틱을 계산할 수 있다(본문 24절).
   - 카운터 폭이 정해져 있을 때 분주를 키우면 더 길게 세지만 거칠어진다는 것을 보일 수 있다.
   - 알람 시각과 ISR 시작 시각이 다른 이유, 긴 ISR이 알람을 잃게 하고 일반 코드를 멈추게 하는 과정을 시뮬레이션으로 설명할 수 있다.
2. **(Lab 2)** `delay()`가 같은 흐름의 다른 일을 막는 것을 숫자로 보일 수 있다(2.5초 동안 센서 읽기 1번 vs 249번).
   - 본문 11절의 뺄셈 방식이 `millis()` 순환을 건너서도 맞는 이유를 설명할 수 있다.
   - 놓친 주기의 처리 방식 셋(`previous = now`, `+= PERIOD`, 건너뛰기)의 차이와 쓰임을 말할 수 있다.
   - Period·Execution Time·Deadline을 구분할 수 있다.
3. **(Lab 3)** 카운터·비교값으로 듀티를 계산할 수 있다(8틱·비교값 3 → 37.5%).
   - 고정 카운터 클록에서 PWM 주파수와 듀티 단계 수가 맞바뀐다는 것을 본문 14절 표로 보일 수 있다.
   - 소프트웨어 PWM과 하드웨어 PWM의 흔들림을 비교할 수 있다.
   - PWM 평균 전압, LED 밝기, 서보 펄스 폭, 모터 드라이버의 필요성을 설명할 수 있다.
4. **(Lab 4)** 측정 시각으로 최대·평균 오차를 계산할 수 있다(본문 25절: 0.90ms, 0.375ms).
   - 같은 오차를 오프셋·드리프트·지터로 나눌 수 있다.
   - 설정값과 측정값(1000Hz vs 980.4Hz)을 구분하고, 샘플링 속도가 측정에 주는 한계를 말할 수 있다.
   - 센서 → 판단 → PWM 지연의 구성과, 센서 장애 때 시간 제한이 필요한 이유를 설명할 수 있다.

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (타이머·주기 실행·PWM·측정의 계산·시뮬레이션·시각화) |
| Runtime Profile | Raspberry Pi를 **가정한** 시뮬레이션. 도구는 Python 3.10+와 NumPy·Matplotlib으로 PC(Windows·macOS·Linux)와 Raspberry Pi OS에서 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (모듈 1과 같다). GIF 저장은 Matplotlib에 딸려 설치되는 Pillow를 쓴다. 새 패키지는 없다. GPIO 라이브러리를 불러오지 않는다 |
| 물리 장비 구동 | **없음.** 타이머 레지스터·GPIO·PWM·LED·서보·모터·센서·로직 애널라이저에 접근하지 않는다. 애니메이션의 LED·카운터·애널라이저는 화면 속 그림이다 |
| 숫자의 출처 | 본문의 숫자와 가상 사례는 그대로 쓴다.<br>· 80MHz ÷ 80, 1000틱, 본문 04절 표 (Lab 1)<br>· `delay(1000)`, 10·20·50ms, 12ms (Lab 2)<br>· 8틱·비교값 3, 1MHz ÷ 100·256·1000, 1.0·1.5·2.0ms / 20ms, LEDC 1000Hz·8비트·0·64·128·192 (Lab 3)<br>· 본문 09·10·23·25절 측정 예 (Lab 4)<br>다음은 모두 **설명용 가정**이다. 특정 칩·센서·라이브러리의 사양이 아니다.<br>· 16비트 카운터, ISR 20µs, 진입 2µs, 다른 작업 400µs / 3.7ms (Lab 1)<br>· 반복문 350µs, 작업 1ms, 35ms 멈춤, 작업 실행 시간 2·3·4ms (Lab 2)<br>· 소프트웨어 PWM 지연, RC 값, LED 밝기 모델(CIE L*), 서보 0~180° 대응 (Lab 3)<br>· 애널라이저 샘플링 속도, 센서 갱신 간격, 통신·판단 시간, 온도·듀티 규칙, 안전 출력 (Lab 4) |
| 본문 11·22절 코드 | Arduino-ESP32 코드는 저장소에 넣지 않았고 실행하지 않았다.<br>· 11절의 `millis()` 논리는 Lab 2가 가상 시각으로 시뮬레이션한다.<br>· 22절 LEDC 예의 숫자는 Lab 3 `levels`가 계산한다.<br>LEDC 비교 규칙과 "완전 ON" 값은 버전·칩 문서로 확인할 값이다 |
| 본문 21절 ESP32 주변장치 | worksheet 4번 Q4에서 개념으로 다룬다 |
| 안전 | 다음 실물 실습에서 지킬 것을 Lab 3 '안전 메모'와 Lab 4 '숫자의 출처'에 적었다.<br>· LED 전류 제한 저항<br>· 모터는 드라이버·별도 전원·공통 GND로 연결<br>· 서보 전원을 GPIO에서 공급하지 않음<br>· 센서 장애 시 안전 출력은 시스템 위험 분석으로 정함 |
| 화면 | `draw`는 창 없이 PNG로 저장한다. `explore`·`animate`는 화면이 있을 때만 창을 띄운다. 창을 띄울 수 없으면 조용히 넘어가지 않고 종료 코드 3과 안내를 낸다. 그때는 `explore --snapshot 파일.png` 또는 `animate --save 파일.gif`를 쓴다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다. 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 도구 재사용 | 다음 도구를 그대로 불러 쓴다. 이번 차시에서 바꾸지 않았다.<br>· 모듈 1 · 1차시 Lab 1: `circuit_check.py`(점검 틀), `figure_tool.py`(그림 저장)<br>· 모듈 1 · 5차시 Lab 1: `explorer_tool.py`(슬라이더 창)<br>· 모듈 2 · 1차시 Lab 1: `animation_tool.py`(느린 애니메이션), `clock_model.py`(입력 검사·단위 표기) |
| 이전 차시와 겹치지 않게 | [이전 차시](../01-clock-pll-timing/README.md)는 다음을 다뤘다.<br>· Lab 2: 분주·타이머의 정확도<br>· Lab 3: 80MHz PWM 분해능<br>· Lab 4: ppm 지터·드리프트·마감<br>이번 차시는 "센 다음에 일어나는 일"에 집중한다: 인터럽트 반응, 주기 실행 방식, 비교값 PWM과 부하, 측정과 파이프라인 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~06, 24절 → **Lab 1** 타이머·알람·인터럽트 | worksheet 0·1번, `timer_exercises.py` |
| 2 | 본문 07, 08, 11, 19, 20절 → **Lab 2** delay()와 millis(), 놓친 주기, 여러 주기 | worksheet 2번, `loop_exercises.py` |
| 3 | 본문 12~18, 22절 → **Lab 3** 비교값 PWM, 주파수와 단계, LED·서보·모터 | worksheet 3번, `pwm_exercises.py` |
| 4 | 본문 09, 10, 21, 23, 25~30절 → **Lab 4** 측정, 센서 → 판단 → PWM → 정리 | worksheet 4·5번, `measurement_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-timer-alarm-and-interrupt`](lab1-timer-alarm-and-interrupt/) | 알람은 정확한데 ISR은 언제 시작하는가? | `timer_interrupt_lab.py`, `check_timer_exercises.py` |
| 2 | [`lab2-blocking-and-periodic-loops`](lab2-blocking-and-periodic-loops/) | 기다리지 않고 주기를 지키려면? | `periodic_loop_lab.py`, `check_loop_exercises.py` |
| 3 | [`lab3-pwm-compare-and-loads`](lab3-pwm-compare-and-loads/) | 비교값 하나가 어떻게 밝기·위치·속도가 되는가? | `pwm_output_lab.py`, `check_pwm_exercises.py` |
| 4 | [`lab4-measuring-timing-and-pipeline`](lab4-measuring-timing-and-pipeline/) | 설정한 타이밍은 실제로 맞는가? | `timing_measurement_lab.py`, `check_measurement_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)·스냅샷 PNG·GIF는 저장소에 올리지 않는다.

### 느린 애니메이션으로 보기 (`animate`)

```bash
python3 lab1-timer-alarm-and-interrupt/timer_interrupt_lab.py animate        # 카운터 → 알람 → IRQ 플래그 → ISR → LED
python3 lab2-blocking-and-periodic-loops/periodic_loop_lab.py animate        # delay(1000) 보드 vs 시각 확인 보드
python3 lab3-pwm-compare-and-loads/pwm_output_lab.py animate                 # 8틱 카운터와 비교값 3 → 37.5%
python3 lab4-measuring-timing-and-pipeline/timing_measurement_lab.py animate # 가상 로직 애널라이저: 1000Hz 설정, 980.4Hz 측정
```

창을 닫으면 끝난다. 창이 없는 장비에서는 `--save figures/이름.gif`로 저장한다.

### 슬라이더 창으로 만져 보기 (`explore`)

```bash
python3 lab1-timer-alarm-and-interrupt/timer_interrupt_lab.py explore        # 분주·비교값·ISR 길이·다른 작업 → 지연·놓친 알람·CPU 시간
python3 lab2-blocking-and-periodic-loops/periodic_loop_lab.py explore        # 주기·반복문 시간·작업 시간·멈춤 → 세 방식의 실행과 밀림
python3 lab3-pwm-compare-and-loads/pwm_output_lab.py explore                 # 듀티·주파수·카운터 클록·RC·소프트웨어 지연
python3 lab4-measuring-timing-and-pipeline/timing_measurement_lab.py explore # 오프셋·드리프트·지터 → 평균 오차가 숨기는 것
```

모니터 없이 SSH로 접속했거나 화면 백엔드가 없으면 다음 메시지가 나오고 종료 코드는 3이다.

```text
실행 환경: 화면 창을 띄울 수 없는 환경이다 (Matplotlib 백엔드 agg). explore --snapshot 파일.png 로 저장하거나 draw 명령을 쓴다
```

창이 뜨지 않으면 임의로 패키지를 설치하지 말고 강사에게 알린다.

### 그림 한눈에 보기 (`draw`)

```bash
python3 lab1-timer-alarm-and-interrupt/timer_interrupt_lab.py draw all
python3 lab2-blocking-and-periodic-loops/periodic_loop_lab.py draw all
python3 lab3-pwm-compare-and-loads/pwm_output_lab.py draw all
python3 lab4-measuring-timing-and-pipeline/timing_measurement_lab.py draw all
```

그림 21장이 각 Lab 폴더의 `figures/`에 저장된다. 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, Matplotlib | `python3 -c "import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)"` | 1~4 |
| 화면 백엔드 (`explore`·`animate` 창을 쓸 때만) | `python3 -c "import matplotlib.pyplot as p; print(p.get_backend())"` → `agg`가 아니면 창을 띄울 수 있다 | 1~4 |
| 모듈 1 · 1차시 폴더 [`01-voltage-current-resistance`](../../01-noise-between-zero-and-one/01-voltage-current-resistance/) | 저장소에 함께 있는지 확인 | 1~4 점검기·그림 |
| 모듈 1 · 5차시 폴더 [`05-pwm-duty-signal-analysis`](../../01-noise-between-zero-and-one/05-pwm-duty-signal-analysis/) | 저장소에 함께 있는지 확인 | 1~4 `explore` |
| 모듈 2 · 1차시 폴더 [`01-clock-pll-timing`](../01-clock-pll-timing/) | 저장소에 함께 있는지 확인 | 1~4 `animate`·계산 |
| 1장 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../../../01-computing-foundations/03-code-has-physical-cost/01-python-control-flow/) | 모듈 1 · 1차시 점검기가 불러 쓴다 | 1~4 점검기 |

**검증한 환경:** Windows 11 PC의 Python 3.12.16, NumPy 2.5.5, Matplotlib 3.11.2 (Pillow 13.0.0). `explore`·`animate` 창은 같은 PC의 TkAgg 백엔드로 띄워 동작을 확인했다. **Raspberry Pi OS에서는 아직 실행하지 않았다.** 이 차시는 시뮬레이션이라 장비 측정은 없다.

`import matplotlib`이 `ModuleNotFoundError`로 끝나면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../../01-computing-foundations/README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-timer-alarm-and-interrupt -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-blocking-and-periodic-loops -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-pwm-compare-and-loads -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-measuring-timing-and-pipeline -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. 테스트가 확인하는 것은 다음과 같다.
- 본문 숫자를 재현하는가
  - 24절: 1,000,000Hz·1.0µs·10,000틱
  - 13절: 37.5%
  - 14절: 10,000·3,906.25·1,000Hz
  - 22절: 0·25·50·75%
  - 17절: 5·7.5·10%
  - 25절: 0.90·0.375ms
  - 23절: 980.4Hz
  - 10절: 4·40ms
- 긴 ISR은 알람을 잃고, `delay()`는 센서 읽기를 막는가. 덧셈 방식은 16비트 순환에서 연달아 실행되는가. 과부하 일정은 마감을 넘기는가
- 하드웨어 PWM의 주기는 흔들리지 않고, 소프트웨어 PWM은 흔들리되 에지 순서는 뒤집히지 않는가
- 가상 애널라이저는 샘플 간격만큼 거칠게 재는가. 센서 장애에서 시간 제한이 안전 출력을 내는가
- 슬라이더 창과 애니메이션을 화면 없이(Agg) 만들어, 값을 바꾸면 숫자가 함께 바뀌는가
- 점검기가 정답 예시는 모두 통과시키고, 일부러 틀린 변형은 잡아내는가
- 테스트 중에는 창을 띄우지 않는다

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 빠르게 vs 제시간에 | Lab 1 `interrupt-latency`, Lab 2 `blocking` |
| 02 시간을 센다는 것 | Lab 1 `timer-pipeline` |
| 03 타이머의 내부 | Lab 1 `timer-pipeline`, `animate` |
| 04 분주기 | Lab 1 `timer`, `ticks-for-periods`, `explore`, `ticks_for_period` |
| 05 카운터와 비교값 | Lab 1 `timer-pipeline`, `animate`, `counter_after` |
| 06 인터럽트 | Lab 1 `isr`, `interrupt-latency`, `long-isr`, `explore`, `animate`, `isr_start_times` |
| 07 `delay()` | Lab 2 `blocking`, `blocking-vs-nonblocking`, `animate` |
| 08 주기적인 센서 측정 | Lab 2 `blocking`, Lab 4 `staleness`, `sensor-staleness` |
| 09 Jitter | Lab 4 `errors`, `jitter-and-drift-examples`, `intervals` |
| 10 Drift | Lab 4 `errors`, `jitter-and-drift-examples`, Lab 2 `policy --stall-ms 0` |
| 11 시간 계산을 잘못하면 | Lab 2 `wrap`, `policy`, `millis-wraparound`, `missed-period-policies`, `explore`, `elapsed_ms`, `run_times_*` (코드는 저장하지 않음) |
| 12 PWM도 타이머가 만든다 | Lab 3 `average`, `instant-vs-average` |
| 13 비교값 | Lab 3 `compare`, `compare-8-ticks`, `animate`, `pwm_levels` |
| 14 주파수와 분해능 | Lab 3 `steps`, `frequency-vs-steps`, `explore`, `pwm_frequency_hertz` |
| 15 소프트웨어 vs 하드웨어 PWM | Lab 3 `jitter`, `software-vs-hardware-pwm`, `explore` |
| 16 LED 밝기 | Lab 3 `average`, `led-perceived-brightness` |
| 17 서보 펄스 폭 | Lab 3 `servo`, `servo-pulses`, `servo_duty_percent` |
| 18 DC 모터 드라이버 | Lab 3 '안전 메모', worksheet 3번 |
| 19 여러 주기 | Lab 2 `schedule`, `multi-rate-schedule` |
| 20 시작과 끝 | Lab 2 `schedule --sensor-work-ms 12`, `period-vs-execution`, Lab 4 `pipeline`(Latency) |
| 21 ESP32 타이밍 주변장치 | worksheet 4번 Q4 |
| 22 ESP32 LEDC 코드 | Lab 3 `levels` (코드는 저장하지 않음, 실행하지 않음) |
| 23 파형 측정 | Lab 4 `analyzer`, `logic-analyzer`, `animate`, `frequency_from_edges` |
| 24 Python 계산 | Lab 1 `timer` |
| 25 측정값으로 오차 읽기 | Lab 4 `errors`, `offset-drift-jitter`, `explore`, `error_summary` |
| 26 센서 → 판단 → PWM | Lab 4 `pipeline`, `fault`, `sensor-to-pwm-latency`, `sensor-fault-timeout` |
| 27 자주 발생하는 오류 | worksheet 4번 진단 표, Lab 1 `long-isr` |
| 28 용어 정리 | worksheet 5번 Q3 |
| 29 개념 확인 | worksheet 5번 Q1 |
| 30 정리 | worksheet 5번 Q5 |

## 이전·다음 차시와의 연결

- **이전 차시 ["MCU의 시간은 누가 결정하는가"](../01-clock-pll-timing/README.md)** 에서 클록이 얼마나 정확한지를 봤다. 이번에는 그 클록으로 무엇을 언제 하는지를 본다.
- **이전 차시 ["GPIO는 단순한 스위치가 아니다"](../02-gpio-pull-up-pull-down/README.md)** 의 LED 직렬 저항과 모터 드라이버가 이번 Lab 3의 PWM 부하로 이어진다. 디바운스의 "몇 ms마다 읽는가"는 Lab 2의 주기 실행으로 이어진다.
- **모듈 1 · 5차시 ["켜고 끄는 것만으로 제어가 된다"](../../01-noise-between-zero-and-one/05-pwm-duty-signal-analysis/README.md)** 의 듀티·평균 개념을 Lab 3이 카운터·비교값 수준에서 다시 본다.
- **다음 차시 ["디바이스는 어떻게 대화하는가 — UART, I²C 통신"](../04-uart-i2c-communication/README.md)** 에서는 MCU 내부의 시간이 아니라 장치 사이에서 클록과 데이터가 어떤 약속으로 전달되는지를 다룬다. 실물 Raspberry Pi에서 PWM·버튼·LED를 연결하는 실습은 별도의 실물 실습에서 한다.
