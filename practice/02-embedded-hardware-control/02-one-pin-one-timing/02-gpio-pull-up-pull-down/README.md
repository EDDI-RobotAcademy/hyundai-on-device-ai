# GPIO는 단순한 스위치가 아니다 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 2 핀 하나, 타이밍 하나가 시스템을 바꾼다 · 4시수**

> 본문에서 "GPIO는 소프트웨어 명령 하나가 아니라, 전압·전류·시간을 함께 고려해야 하는 시스템 접점"이라고 배웠다.
> 이 실습은 **Raspberry Pi를 가정한 시뮬레이션**이다. 다음을 화면 속에서 숫자·그림·느린 애니메이션·슬라이더 창으로 본다.
> - 떠 있는 핀
> - 풀 저항
> - Open-Drain 공유선
> - 접점 바운스
> - 부팅 중 핀 상태
>
> 실물 Raspberry Pi에서 버튼과 LED를 연결하는 실습은 **다음 실물 실습**에서 한다. 이 차시에서는 GPIO에 접근하지 않는다. 네 Lab이 각각 하나씩 묻는다.
> - Lab 1: 아무것도 연결하지 않은 입력은 왜 0이 아닌가? 몇 V부터 HIGH인가?
> - Lab 2: 풀업·풀다운은 기본값을 어떻게 정하고, 저항 값은 무엇을 바꾸는가? 0이 읽혔는데 왜 "눌림"인가?
> - Lab 3: 출력 1은 언제나 3.3V인가? 여러 장치가 한 선을 나눠 쓰려면? LED·5V 센서·모터는 어떻게 연결하는가?
> - Lab 4: 한 번 누른 버튼이 왜 여러 번 눌린 것으로 보이는가? `Button(17)`은 어느 핀인가? 프로그램이 시작하기 전에도 핀은 안전한가?

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. **(Lab 1)** 입력 핀이 전압을 보고 0·1을 판단하는 회로임을 설명할 수 있다.
   - VIL·VIH 사이 구간은 어느 쪽도 보장되지 않는다.
   - 떠 있는 핀은 근처 배선의 잡음 때문에 0과 1을 번갈아 읽는다. 풀 저항으로 묶으면 그 잡음이 사라진다. 그 이유를 결합 정전용량과 저항으로 계산해 보일 수 있다.
2. **(Lab 2)** 풀업(Active-Low)과 풀다운(Active-High) 회로에서 버튼을 누를 때·뗄 때의 핀 전압과 저항 전류를 계산할 수 있다(10kΩ → 330µA).
   - 저항이 없으면 단락인 이유를 설명할 수 있다.
   - 저항 값이 작을 때와 클 때 무엇을 잃는지 말할 수 있다(전류·전력 vs 상승 시간·누설·잡음).
   - 내부 풀과 외부 풀의 차이를 말할 수 있다.
3. **(Lab 3)** Push-Pull과 Open-Drain을 구분하고, Open-Drain 공유선이 wired-AND로 동작하는 이유를 보일 수 있다.
   - 풀업 값과 선 정전용량으로 상승 시간을 계산해 I²C 한계와 비교할 수 있다.
   - LED 직렬 저항으로 전류를 계산할 수 있다(330Ω → 3.94mA).
   - 5V 신호를 분압으로 낮출 때의 전압과 느려짐을 계산할 수 있다.
   - 모터·릴레이에 드라이버가 필요한 이유를 전류로 설명할 수 있다.
4. **(Lab 4)** 접점 바운스를 플로팅과 구분하고, 디바운스 방식(주기 읽기·안정 시간·무시 시간)의 장단점을 시뮬레이션 결과로 비교할 수 있다.
   - BCM 번호와 헤더 물리 번호를 바꿀 수 있다.
   - 본문 16절 코드가 회로·설정이 맞을 때와 틀릴 때 어떻게 동작하는지 예측할 수 있다.
   - 부팅 중 핀 상태를 외부 회로로 정해야 하는 이유를 말할 수 있다.

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (GPIO 입력·출력 회로의 계산·시뮬레이션·시각화) |
| Runtime Profile | Raspberry Pi를 **가정한** 시뮬레이션. 도구는 Python 3.10+와 NumPy·Matplotlib으로 PC(Windows·macOS·Linux)와 Raspberry Pi OS에서 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (모듈 1과 같다). GIF 저장은 Matplotlib에 딸려 설치되는 Pillow를 쓴다. 새 패키지는 없다. **gpiozero를 불러오지 않는다** |
| 물리 장비 구동 | **없음.** GPIO·I²C·LED·버튼·모터에 접근하지 않는다. 애니메이션의 버튼·LED·헤더는 화면 속 그림이다. 실물 Raspberry Pi 실습은 다음 실물 실습 차시에서 한다 |
| 숫자의 출처 | 본문의 숫자는 그대로 쓴다: 3.3V, 10kΩ → 0.33mA, 330Ω·2.0V → 3.94mA, GPIO17·27, 물리 1·6·11·13번, `bounce_time=0.03`. 다음은 모두 **설명용 가정**이며 특정 칩의 사양이 아니다. 실제 값은 데이터시트·보드 문서로 확인한다.<br>· VIL 0.8V, VIH 2.0V, 내부 풀 50kΩ, 결합 0.1pF, 핀 10pF (Lab 1·2)<br>· 배선 50pF, 누설 1µA, 배선 0.1Ω (Lab 2)<br>· 핀 한계 16mA, 구동 저항 30Ω, 공유선 100pF, 릴레이 70mA, 모터 500mA (Lab 3)<br>· 바운스 모델, 부팅 3초, 부팅 중 내부 풀업 (Lab 4)<br>I²C 상승 시간 한계(1000ns·300ns)는 I²C 규격, GPIO2·3의 보드 풀업 1.8kΩ은 보드 문서로 확인할 값이다 |
| 본문 16절 코드 | gpiozero 코드는 저장소에 넣지 않았고 실행하지 않았다. 같은 논리(풀업 버튼 → `when_pressed`/`when_released` → LED)를 Lab 4 `virtual-run`·`animate`가 가상 핀으로 시뮬레이션한다. `bounce_time`은 설명용 모델이며 라이브러리 버전에 따라 실제 동작이 다를 수 있다 |
| 본문 17·18절 ESP32 | 18절 ESP-IDF C 예제는 저장소에 넣지 않았고 실행하지 않았다. 17절(입력 전용 핀, Strapping Pin)은 worksheet 4번에서 개념으로 다룬다 |
| 실물 회로 | 이 차시에는 없다. 다음 실물 실습에서는 Raspberry Pi GPIO가 3.3V 논리이고 5V를 견디지 못한다는 것, 전원을 끈 상태에서 배선을 점검한다는 것(본문 22절)을 먼저 지킨다 |
| 화면 | `draw`는 창 없이 PNG로 저장한다. `explore`·`animate`는 화면이 있을 때만 창을 띄운다. 창을 띄울 수 없으면 조용히 넘어가지 않고 종료 코드 3과 안내를 낸다. 그때는 `explore --snapshot 파일.png` 또는 `animate --save 파일.gif`를 쓴다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다. 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 도구 재사용 | 다음 도구를 그대로 불러 쓴다. 이번 차시에서 바꾸지 않았다.<br>· 모듈 1 · 1차시 Lab 1: `circuit_check.py`(점검 틀), `figure_tool.py`(그림 저장)<br>· 모듈 1 · 5차시 Lab 1: `explorer_tool.py`(슬라이더 창)<br>· 모듈 2 · 1차시 Lab 1: `animation_tool.py`(느린 애니메이션), `clock_model.py`(입력 검사·단위 표기)<br>이번 차시 안에서는 Lab 1의 `gpio_model.py`를 다른 Lab이 불러 쓴다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~04, 25절 → **Lab 1** 논리 레벨과 플로팅 | worksheet 0·1번, `level_exercises.py` |
| 2 | 본문 05~09, 14, 23절 → **Lab 2** 풀업·풀다운·Active-Low | worksheet 2번, `pull_exercises.py` |
| 3 | 본문 10~12, 19, 20절 → **Lab 3** Push-Pull·Open-Drain·LED·5V·부하 | worksheet 3번, `output_exercises.py` |
| 4 | 본문 13, 15~18, 21, 22, 24, 26, 27절 → **Lab 4** 바운스·핀 번호·가상 실행·부팅 → 정리 | worksheet 4·5번, `button_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-input-levels-and-floating`](lab1-input-levels-and-floating/) | 연결하지 않은 입력은 0인가? | `input_lab.py`, `check_level_exercises.py` |
| 2 | [`lab2-pull-up-and-pull-down`](lab2-pull-up-and-pull-down/) | 풀 저항은 무엇을 정하고 무엇을 바꾸는가? | `pull_resistor_lab.py`, `check_pull_exercises.py` |
| 3 | [`lab3-output-drive-and-open-drain`](lab3-output-drive-and-open-drain/) | 출력 1은 언제나 3.3V인가? | `output_lab.py`, `check_output_exercises.py` |
| 4 | [`lab4-bounce-pins-and-boot`](lab4-bounce-pins-and-boot/) | 버튼 하나, LED 하나가 시스템이 되려면? | `button_system_lab.py`, `check_button_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)·스냅샷 PNG·GIF는 저장소에 올리지 않는다.

### 느린 애니메이션으로 보기 (`animate`)

```bash
python3 lab1-input-levels-and-floating/input_lab.py animate          # 떠 있는 핀 vs 풀업 핀을 1ms마다 읽기
python3 lab2-pull-up-and-pull-down/pull_resistor_lab.py animate      # 버튼 누름 → 핀 전압 → is_pressed → 화면 속 LED
python3 lab3-output-drive-and-open-drain/output_lab.py animate       # Open-Drain 장치 두 개가 한 선을 나눠 쓰기
python3 lab4-bounce-pins-and-boot/button_system_lab.py animate       # 가상 Raspberry Pi: Button(17) → LED(27)
```

창을 닫으면 끝난다. 창이 없는 장비에서는 `--save figures/이름.gif`로 저장한다.

### 슬라이더 창으로 만져 보기 (`explore`)

```bash
python3 lab1-input-levels-and-floating/input_lab.py explore          # 풀 방향·저항·결합·VIL/VIH → 잡음과 잘못 읽은 횟수
python3 lab2-pull-up-and-pull-down/pull_resistor_lab.py explore      # 풀 방향·저항·정전용량·누설 → 전류·회복 시간
python3 lab3-output-drive-and-open-drain/output_lab.py explore       # LED 저항·Vf·구동 저항, 공유선 풀업·정전용량
python3 lab4-bounce-pins-and-boot/button_system_lab.py explore       # 바운스 길이·읽기 간격·안정 시간·무시 시간
```

모니터 없이 SSH로 접속했거나 화면 백엔드가 없으면 다음 메시지가 나오고 종료 코드는 3이다.

```text
실행 환경: 화면 창을 띄울 수 없는 환경이다 (Matplotlib 백엔드 agg). explore --snapshot 파일.png 로 저장하거나 draw 명령을 쓴다
```

창이 뜨지 않으면 임의로 패키지를 설치하지 말고 강사에게 알린다.

### 그림 한눈에 보기 (`draw`)

```bash
python3 lab1-input-levels-and-floating/input_lab.py draw all
python3 lab2-pull-up-and-pull-down/pull_resistor_lab.py draw all
python3 lab3-output-drive-and-open-drain/output_lab.py draw all
python3 lab4-bounce-pins-and-boot/button_system_lab.py draw all
```

그림 19장이 각 Lab 폴더의 `figures/`에 저장된다. 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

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
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-input-levels-and-floating -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-pull-up-and-pull-down -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-output-drive-and-open-drain -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-bounce-pins-and-boot -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. 테스트가 확인하는 것은 다음과 같다.
- 본문 08절(0.33mA), 11절(3.94mA), 15절(GPIO17 → 물리 11번), 26절의 상황(풀업 + GND 버튼 → 누르면 0, `is_pressed` True)을 재현하는가
- 떠 있는 핀은 0과 1이 섞여 읽히고, 풀 저항으로 묶은 핀은 한 값으로 고정되는가
- 바운스 모델에서 raw는 사건이 늘고 디바운스는 2번이 되는가. 무시 시간이 바운스보다 짧으면 마지막 값을 놓치는 경우가 생기는가
- 슬라이더 창과 애니메이션을 화면 없이(Agg) 만들어, 값을 바꾸면 숫자가 함께 바뀌는가
- 점검기가 정답 예시는 모두 통과시키고, 일부러 틀린 변형은 잡아내는가
- 테스트 중에는 창을 띄우지 않는다

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 GPIO는 무엇을 연결하는가 | Lab 1 `input-vs-output` |
| 02 입력과 출력 | Lab 1 `input-vs-output` |
| 03 0과 1도 전압이다 | Lab 1 `level`, `logic-levels`, `logic_level` |
| 04 연결하지 않은 입력은 0이 아니다 | Lab 1 `coupling`, `floating-vs-pulled`, `ripple-vs-resistance`, `explore`, `animate`, `coupled_amplitude_volts` |
| 05 풀업 | Lab 2 `button --pull up`, `pull-up-pull-down`, `pressed-current` |
| 06 풀다운 | Lab 2 `button --pull down`, `pull-up-pull-down` |
| 07 풀업·풀다운 비교 | Lab 2 `pull-up-pull-down`, `active-low-meaning` |
| 08 풀 저항이 필요한 이유 | Lab 2 `choose`, `resistor-tradeoff`, `explore`, `pull_current_amps`, `rise_time_seconds` |
| 09 내부 저항과 외부 저항 | Lab 2 `internal-vs-external` |
| 10 출력은 HIGH/LOW만인가 | Lab 3 `push-pull-vs-open-drain`, `contention` |
| 11 LED와 부하 | Lab 3 `led`, `led-current`, `load-needs-driver`, `explore`, `led_current_amps` |
| 12 Open-Drain과 I²C | Lab 3 `bus`, `shared-bus`, `explore`, `animate`, `open_drain_line_level` |
| 13 접점 바운스 | Lab 4 `bounce`, `contact-bounce`, `debounce-methods`, `explore`, `count_changes`, `debounce_levels` |
| 14 Active-Low | Lab 2 `active-low-meaning`, `animate`, `button_pressed` |
| 15 Raspberry Pi 4 핀 번호 | Lab 4 `header`, `header-map`, `physical_pin_for`, Lab 3 `five-volt-input` |
| 16 Raspberry Pi 버튼·LED 코드 | Lab 4 `virtual-run`, `virtual-button-led`, `animate` (시뮬레이션) |
| 17 ESP32 핀 주의 | worksheet 4번 Q4 |
| 18 ESP32 코드 | 저장소에 넣지 않음 (실행하지 않음) |
| 19 5V 신호 | Lab 3 `divider`, `five-volt-input`, `divider_output_volts` |
| 20 모터·릴레이 | Lab 3 `load-needs-driver`, `contention` |
| 21 전원을 켜는 순간 | Lab 4 `boot`, `boot-glitch` |
| 22 입력이 이상하면 | worksheet 4번 진단 표 |
| 23 앞의 개념이 만나는 곳 | Lab 2 `rise_time_seconds`(RC), Lab 3 `divider`(분압), worksheet 5번 Q3 |
| 24 통합 사례 | Lab 4 `animate`, `virtual-button-led`, worksheet 5번 Q2 |
| 25 헷갈리는 개념 | Lab 1 `floating-vs-pulled`, worksheet 5번 Q4 |
| 26 개념 확인 | worksheet 5번 Q1 |
| 27 정리 | worksheet 5번 Q5 |

## 이전·다음 차시와의 연결

- **모듈 1 · 1~3차시(옴의 법칙·분압·RC)** 가 그대로 쓰인다(본문 23절). 풀업 전류는 옴의 법칙(Lab 2), 5V 신호 낮추기는 분압(Lab 3), 뗀 뒤 HIGH까지의 시간과 공유선 상승 시간은 RC 충전(Lab 2·3)이다.
- **모듈 1 · 6차시 ["노이즈는 제거가 아니라 관리의 대상이다"](../../01-noise-between-zero-and-one/06-noise-filter-sensor-measurement/README.md)** 의 결합 잡음과 이동 평균을, 이번 Lab 1(떠 있는 핀)과 Lab 4(디바운스)에서 디지털 입력으로 다시 본다.
- **이전 차시 ["MCU의 시간은 누가 결정하는가"](../01-clock-pll-timing/README.md)** 의 타이머·주기 읽기가, 이번 Lab 4에서 "버튼을 몇 ms마다 읽는가"로 이어진다.
- **다음 차시 ["정밀한 제어는 타이밍에서 시작된다 — 타이머·PWM·주기 제어"](../03-timer-pwm-periodic-control/README.md)** 에서는 핀의 상태뿐 아니라 그 상태를 얼마나 오래, 얼마나 자주 유지할지를 다룬다. 실물 Raspberry Pi에서 버튼·LED를 연결하는 실습은 별도의 실물 실습에서 한다.
