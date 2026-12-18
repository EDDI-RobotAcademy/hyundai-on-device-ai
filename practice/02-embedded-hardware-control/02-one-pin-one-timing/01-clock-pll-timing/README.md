# MCU의 시간은 누가 결정하는가 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 2 핀 하나, 타이밍 하나가 시스템을 바꾼다 · 4시수**

> 본문에서 "MCU는 시간을 느끼지 않는다. 일정한 주기로 반복되는 신호를 세어 시간을 계산한다"라고 배웠다.
> 실습에서는 그 신호를 **느린 애니메이션**으로 눈에 보이게 하고, **슬라이더 창**으로 설정을 바꿔 본다. 그리고 과정의 타깃 장비인 **Raspberry Pi에서 실제 클록과 실제 주기 루프의 시간을 잰다**. 네 Lab이 각각 하나씩 묻는다.
> - Lab 1: 클록은 어디서 와서 어떻게 나뉘는가? 내 Raspberry Pi는 지금 어떤 클록으로 돌고 있는가?
> - Lab 2: "1ms"는 어떤 클록을 몇 번 세어 만드는가? 무엇이 그 1ms를 틀리게 하는가?
> - Lab 3: PWM과 UART의 시간은 어느 클록에 달려 있고, 클록이 몇 % 틀리면 무엇이 깨지는가?
> - Lab 4: 정확한 클록이 있어도 남는 시간 문제(지터·드리프트·마감)는 무엇이고, Raspberry Pi에서는 실제로 얼마인가?

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 주파수와 주기를 서로 바꿀 수 있다(40MHz → 25ns). 한 수정 발진기가 PLL·선택·분주를 거쳐 CPU·주변장치·저속 클록으로 나뉘는 클록 트리를 그릴 수 있다. PLL이 위상 비교와 피드백으로 목표 주파수에 "잠기는" 과정과, 이득이 지나치면 잠기지 않는 이유를 말할 수 있다. 클록 주기와 명령 실행 시간이 다른 이유를 말할 수 있다. Raspberry Pi에서 CPU 클록·시간원·펌웨어가 알려 주는 클록을 읽고, 클록 도메인이 여럿임을 보일 수 있다. (Lab 1)
2. 타이머 입력 클록·분주비·카운트로 알람 간격을 계산하고, 본문 20절의 숫자를 재현할 수 있다. CPU 클록으로 잘못 계산하면 3배가 틀린다는 것, 카운트 규칙(오프바이원), 나누어떨어지지 않는 주기(32.768kHz로 1ms)가 장시간 오차를 만든다는 것을 숫자로 보일 수 있다. (Lab 2)
3. PWM 주파수와 듀티 분해능이 같은 카운터를 나눠 쓴다는 것을 계산할 수 있다. UART 8N1의 비트·프레임 시간을 계산할 수 있다. 송신 클록 오차가 비트 중앙 샘플을 밀어 깨진 문자나 프레이밍 오류를 만드는 과정을 보일 수 있다. Raspberry Pi의 PL011 분수 분주와, 코어 클록에 묶인 mini UART의 차이를 계산으로 설명할 수 있다. (Lab 3)
4. 지터와 드리프트를 구분해 숫자로 나타낼 수 있다(20ppm → 하루 1.728초). 처리 시간의 합으로 마감 초과를 판정할 수 있다. 반복문 지연이 CPU 클록에 따라 바뀌는 이유와, 타임스탬프 없이 샘플 수로 시간을 가정하면 생기는 오차를 설명할 수 있다. Raspberry Pi에서 세 방식의 주기 루프를 실제로 재고, 늦음이 쌓이는 방식과 쌓이지 않는 방식을 구분할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (클록·분주·타이머·주변장치 타이밍의 계산·시뮬레이션·시각화) + 읽기 전용 측정(Lab 1·4의 Raspberry Pi 도구) |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·Matplotlib. 계산·그림·창은 Windows·macOS PC에서도 같게 동작한다. 측정 도구의 숫자는 장비마다 다르다 |
| 외부 패키지 | NumPy, Matplotlib (모듈 1과 같다). GIF 저장은 Matplotlib에 딸려 설치되는 Pillow를 쓴다. 새 패키지는 없다 |
| 물리 장비 구동 | **없음.** GPIO·PWM·UART·시리얼 포트·센서·LED에 접근하지 않는다. 애니메이션의 LED는 화면 속 그림이다. ESP32 코드는 넣지 않았다 |
| Raspberry Pi 읽기 | `pi_clock_probe.py`는 `/proc`·`/sys`의 클록 정보 파일을 **읽기만** 하고, `--vcgencmd`를 줄 때만 `vcgencmd measure_clock`을 실행한다. `periodic_loop_probe.py`는 시계를 읽고 쉬기만 한다(`busy` 방식은 측정 동안 CPU 한 코어를 100% 쓴다). 클록·governor·`config.txt`·UART 설정을 바꾸지 않는다. root가 필요 없다 |
| 숫자의 출처 | 본문 숫자(40MHz, 80/160/240MHz, 80MHz ÷ 80 × 1000, 115200 8N1, 20ppm, 2+1+1+1ms)는 그대로 쓴다. 다음은 모두 **설명용 가정**이며 특정 칩·보드의 사양이나 측정값이 아니다.<br>· PLL 배수 12와 장난감 PLL 루프, 내부 RC 1% (Lab 1)<br>· 32.768kHz 예와 두 카운트 규칙 (Lab 2)<br>· PWM 카운터 80MHz, Raspberry Pi UART 클록 48MHz, 코어 클록 250·400MHz (Lab 3)<br>· 지연 분포, 통신 대기, 반복당 사이클, 읽기 루프 간격, 자이로 속도, FreeRTOS tick 주기 (Lab 4)<br>Raspberry Pi의 실제 클록 값은 저장소에 적지 않았다. 학습자가 그 보드에서 읽는다 |
| 공식 식 | PL011 보율 분주(ARM PL011 문서), mini UART 보율(BCM2835 계열 주변장치 문서), `pdMS_TO_TICKS`(FreeRTOS 정의)를 계산에 썼다. 모델·칩마다 다를 수 있으므로 내 보드의 문서로 확인한다 |
| 본문 20·21절 코드 | 20절 Python 계산은 Lab 2 `timer`가 같은 숫자를 낸다(본문 코드도 이 PC에서 실행해 같은 숫자를 확인했다). 21절 ESP-IDF C 예제는 저장소에 넣지 않았고 실행하지 않았다. 같은 질문("100ms 쉬기를 요청하면 실제로 얼마인가")을 Lab 4 `periodic_loop_probe.py sleep`이 Raspberry Pi에서 잰다 |
| 실물 회로 | 강사가 진행할 때만 한다. Raspberry Pi GPIO는 3.3V 로직이다. 오실로스코프·로직 애널라이저를 쓸 때는 프로브 기준점과 GND를 먼저 확인하고, 전원을 끈 상태에서 배선을 점검한다(본문 22절) |
| 화면 | `draw`는 창 없이 PNG로 저장한다. `explore`·`animate`는 화면이 있을 때만 창을 띄운다. 창을 띄울 수 없으면 조용히 넘어가지 않고 종료 코드 3과 안내를 낸다. 그때는 `explore --snapshot 파일.png` 또는 `animate --save 파일.gif`를 쓴다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다. 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 도구 재사용 | 모듈 1의 다음 도구를 그대로 불러 쓴다. 이번 차시에서 바꾸지 않았다.<br>· 1차시 Lab 1: `circuit_check.py`(점검 틀), `figure_tool.py`(그림 저장)<br>· 5차시 Lab 1: `explorer_tool.py`(슬라이더 창)<br>이번 차시 안에서는 Lab 1의 `clock_model.py`(계산)와 `animation_tool.py`(느린 애니메이션)를 다른 Lab이 불러 쓴다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~05, 08, 17, 18절 → **Lab 1** 클록의 출발점, Raspberry Pi 클록 읽기 | worksheet 0·1번, `clock_exercises.py` |
| 2 | 본문 06, 07, 09, 20, 26절 → **Lab 2** 분주기와 하드웨어 타이머 | worksheet 2번, `timer_exercises.py` |
| 3 | 본문 11, 12, 16, 22절 → **Lab 3** PWM·UART와 Raspberry Pi UART | worksheet 3번, `peripheral_exercises.py` |
| 4 | 본문 10, 13~15, 19, 21, 23~25, 27절 → **Lab 4** 지터·드리프트·마감, Raspberry Pi 루프 측정 → 정리 | worksheet 4·5번, `timing_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-clock-source-and-pll`](lab1-clock-source-and-pll/) | 클록은 어디서 와서 어떻게 나뉘는가? | `clock_lab.py`, `pi_clock_probe.py`, `check_clock_exercises.py` |
| 2 | [`lab2-divider-and-timer`](lab2-divider-and-timer/) | 1ms는 어떤 클록을 몇 번 세어 만드는가? | `timer_lab.py`, `check_timer_exercises.py` |
| 3 | [`lab3-pwm-and-uart-timing`](lab3-pwm-and-uart-timing/) | 주변장치의 시간은 어느 클록에 달려 있는가? | `peripheral_timing_lab.py`, `check_peripheral_exercises.py` |
| 4 | [`lab4-jitter-drift-deadline`](lab4-jitter-drift-deadline/) | 정확한 클록으로도 남는 시간 문제는 무엇인가? | `timing_quality_lab.py`, `periodic_loop_probe.py`, `check_timing_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)·스냅샷 PNG·GIF·측정 CSV는 저장소에 올리지 않는다.

### 느린 애니메이션으로 보기 (`animate`)

나노초·마이크로초에 일어나는 일을 수백만 배 느리게 그린다.

```bash
python3 lab1-clock-source-and-pll/clock_lab.py animate                     # 수정 → PLL → CPU·주변장치 클록, 에지 세기
python3 lab2-divider-and-timer/timer_lab.py animate                        # 타이머가 세고 → 알람 → 화면 속 LED
python3 lab3-pwm-and-uart-timing/peripheral_timing_lab.py animate --error-percent 6   # UART 한 프레임, 송신 클록 +6%
```

창을 닫으면 끝난다. 창이 없는 장비에서는 `--save figures/이름.gif`로 저장한다.

### 슬라이더 창으로 만져 보기 (`explore`)

```bash
python3 lab1-clock-source-and-pll/clock_lab.py explore                     # 기준·배수·루프 이득·시작 오차 → PLL 잠금
python3 lab2-divider-and-timer/timer_lab.py explore                        # CPU·타이머 입력·분주·카운트·원하는 간격 → 알람
python3 lab3-pwm-and-uart-timing/peripheral_timing_lab.py explore          # PWM 주파수·듀티, UART 클록 오차·바이트
python3 lab4-jitter-drift-deadline/timing_quality_lab.py explore           # 지터·처리 시간·통신 대기·클록 ppm → 마감 초과
```

모니터 없이 SSH로 접속했거나 화면 백엔드가 없으면 다음 메시지가 나오고 종료 코드는 3이다.

```text
실행 환경: 화면 창을 띄울 수 없는 환경이다 (Matplotlib 백엔드 agg). explore --snapshot 파일.png 로 저장하거나 draw 명령을 쓴다
```

Raspberry Pi 데스크톱에서 창이 뜨지 않으면 임의로 패키지를 설치하지 말고 강사에게 알린다.

### Raspberry Pi에서 재기

```bash
python3 lab1-clock-source-and-pll/pi_clock_probe.py --vcgencmd --samples 10
python3 lab4-jitter-drift-deadline/periodic_loop_probe.py loop --plot figures/loop.png
python3 lab4-jitter-drift-deadline/periodic_loop_probe.py sleep --milliseconds 100
```

결과는 worksheet에 **장비 이름과 함께** 적는다. PC에서 얻은 숫자는 Raspberry Pi 결과로 옮겨 적지 않는다.

### 그림 한눈에 보기 (`draw`)

```bash
python3 lab1-clock-source-and-pll/clock_lab.py draw all
python3 lab2-divider-and-timer/timer_lab.py draw all
python3 lab3-pwm-and-uart-timing/peripheral_timing_lab.py draw all
python3 lab4-jitter-drift-deadline/timing_quality_lab.py draw all
```

그림 21장이 각 Lab 폴더의 `figures/`에 저장된다. 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, Matplotlib | `python3 -c "import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)"` | 1~4 |
| 화면 백엔드 (`explore`·`animate` 창을 쓸 때만) | `python3 -c "import matplotlib.pyplot as p; print(p.get_backend())"` → `agg`가 아니면 창을 띄울 수 있다 | 1~4 |
| `vcgencmd` (선택) | `vcgencmd version` — Raspberry Pi OS에만 있다. 없으면 `--vcgencmd` 없이 실행한다 | 1 |
| 모듈 1 · 1차시 폴더 [`01-voltage-current-resistance`](../../01-noise-between-zero-and-one/01-voltage-current-resistance/) | 저장소에 함께 있는지 확인 | 1~4 점검기·그림 |
| 모듈 1 · 5차시 폴더 [`05-pwm-duty-signal-analysis`](../../01-noise-between-zero-and-one/05-pwm-duty-signal-analysis/) | 저장소에 함께 있는지 확인 | 1~4 `explore`·`animate` |
| 1장 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../../../01-computing-foundations/03-code-has-physical-cost/01-python-control-flow/) | 모듈 1 · 1차시 점검기가 불러 쓴다 | 1~4 점검기 |

**검증한 환경:** Windows 11 PC의 Python 3.12.16, NumPy 2.5.5, Matplotlib 3.11.2 (Pillow 13.0.0). `explore`·`animate` 창은 같은 PC의 TkAgg 백엔드로 띄워 동작을 확인했다. 두 측정 도구도 이 PC에서 실행했다(cpufreq 항목은 `보고되지 않음`). **Raspberry Pi OS·Jetson Linux에서는 아직 실행하지 않았다.** ESP32 실행, 오실로스코프·로직 애널라이저 측정은 이 저장소의 검증 범위에 없다.

`import matplotlib`이 `ModuleNotFoundError`로 끝나면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../../01-computing-foundations/README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-clock-source-and-pll -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-divider-and-timer -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-pwm-and-uart-timing -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-jitter-drift-deadline -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. 테스트가 확인하는 것은 다음과 같다.
- 본문 02절(25ns, 4.167ns), 12절(8.68µs, 86.8µs), 14절(1.728초), 15절(5ms, 2ms 초과), 20절(실행 결과 네 줄)을 그대로 재현하는가
- 슬라이더 창과 애니메이션을 화면 없이(Agg) 만들어, 값을 바꾸면 숫자가 함께 바뀌는가. GIF 저장
- Raspberry Pi 클록 읽기를 **가짜 `/sys` 폴더와 가짜 `vcgencmd`** 로 시험한다. 없는 항목을 0이 아니라 `보고되지 않음`으로 내는가
- 주기 루프 측정기를 **가짜 시계**로 시험한다. relative는 늦음이 쌓이고 absolute·busy는 쌓이지 않는가
- 테스트 중에는 창을 띄우지 않는다

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 1초마다 깜빡이는 LED | Lab 2 `animate` (화면 속 LED) |
| 02 Clock, 주기와 주파수 | Lab 1 `period`, `period-and-frequency`, `period_seconds`, `frequency_hertz` |
| 03 RC 발진기와 수정 발진기 | Lab 1 `rc-vs-crystal` |
| 04 40MHz로 240MHz 만들기 | Lab 1 `pll`, `clock-tree`, `animate`, `pll_output_hertz` |
| 05 PLL | Lab 1 `lock`, `pll-lock`, `explore` |
| 06 분주기 | Lab 2 `divide`, `divider-waveforms`, `inexact-period`, `divided_hertz` |
| 07 클록 영역 | Lab 1 `clock-tree`, `pi_clock_probe.py --vcgencmd`, Lab 2 `wrong-clock-domain`, Lab 3 `pi-uart-clocks` |
| 08 클록 주기 ≠ 명령 시간 | Lab 1 `cycles-are-not-instructions` |
| 09 하드웨어 타이머 | Lab 2 `timer`, `timer-counts-to-1ms`, `off-by-one`, `explore`, `alarm_period_seconds` |
| 10 Busy Wait와 타이머 | Lab 4 `busy-wait-vs-timer`, `periodic_loop_probe.py` busy |
| 11 PWM | Lab 3 `pwm`, `pwm-period-and-duty`, `pwm-frequency-vs-resolution`, `explore`, `pwm_resolution_bits` |
| 12 UART 보율 | Lab 3 `uart`, `receive`, `uart-8n1-frame`, `uart-clock-error`, `animate`, `uart_frame_seconds`, `last_sample_offset_bits` |
| 13 센서 측정 시점 | Lab 4 `sampling`, `timestamps-matter`, `interval_spread_seconds` |
| 14 지터와 드리프트 | Lab 4 `drift`, `jitter-vs-drift`, `drift-per-day`, `explore`, `periodic_loop_probe.py`, `drift_seconds` |
| 15 Deadline | Lab 4 `deadline`, `deadline-budget`, `explore`, `deadline_slack_seconds` |
| 16 클록과 전력 | Lab 4 `power`, `busy-wait-vs-timer`, Lab 1 `pi_clock_probe.py --samples`, Lab 3 `mini-uart` |
| 17 Sleep과 RTC | Lab 1 `clock-tree`(저속 영역), Lab 2 `inexact-period` |
| 18 ESP32 클록 트리 | Lab 1 `clock-tree` (ESP32 예와 Raspberry Pi 개념도) |
| 19 시간 API 세 가지 | Lab 4 `tick`, `tick-delay`, `periodic_loop_probe.py` |
| 20 Python 계산 예제 | Lab 2 `timer` (같은 숫자) |
| 21 ESP32 경과 시간 코드 | Lab 4 `periodic_loop_probe.py sleep` (같은 질문을 Raspberry Pi에서) |
| 22 실제 타이밍 확인 | Lab 3 `uart-clock-error`, Lab 4 측정기, worksheet 4번 진단 표 |
| 23 센서부터 LED까지 | Lab 4 `deadline-budget`, worksheet 5번 Q3 |
| 24 더 빠른 클록이 정답은 아니다 | Lab 1 `cycles-are-not-instructions`, Lab 4 `power`, worksheet 5번 Q4 |
| 25 헷갈리는 개념 | worksheet 5번 Q2 |
| 26 개념 확인 | worksheet 5번 Q1 |
| 27 정리 | worksheet 5번 Q5 |

## 이전·다음 차시와의 연결

- **모듈 1 · 4차시 ["아날로그를 숫자로 바꾸는 대가"](../../01-noise-between-zero-and-one/04-adc-sampling-quantization/README.md)** 와 **6차시 ["노이즈는 제거가 아니라 관리의 대상이다"](../../01-noise-between-zero-and-one/06-noise-filter-sensor-measurement/README.md)** 에서는 "20Hz로 읽는다"를 가정했다. 이번 차시는 그 간격을 누가 어떻게 지키는지(타이머), 얼마나 흔들리는지(지터)를 본다.
- **모듈 1 · 5차시 ["켜고 끄는 것만으로 제어가 된다"](../../01-noise-between-zero-and-one/05-pwm-duty-signal-analysis/README.md)** 의 PWM 주기·듀티 분해능을, 이번 Lab 3은 그것을 만드는 카운터와 클록에서 다시 본다. 슬라이더 창 도구도 5차시에서 가져왔다.
- **1장 모듈 1 · 3차시(캐시)**, **모듈 2 · 2차시(스케줄링)·3차시(인터럽트)** 가 Lab 1 `cycles-are-not-instructions`와 Lab 4 측정기의 지터로 다시 이어진다(본문 08절).
- **다음 차시 ["GPIO는 단순한 스위치가 아니다 — 입출력 회로·풀업·풀다운"](../02-gpio-pull-up-pull-down/README.md)** 에서는 클록을 기준으로 동작하는 MCU가 실제 핀에 HIGH·LOW를 내는 부분, 외부 회로와 만나는 지점으로 넘어간다.
