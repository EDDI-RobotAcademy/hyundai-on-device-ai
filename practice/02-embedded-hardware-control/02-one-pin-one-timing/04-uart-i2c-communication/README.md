# 디바이스는 어떻게 대화하는가 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 2 핀 하나, 타이밍 하나가 시스템을 바꾼다 · 4시수**

> 본문에서 "선을 연결했다고 대화가 시작되는 것은 아니다. 같은 전압, 같은 타이밍, 같은 데이터 규칙을 이해해야 통신이 성립한다"고 배웠다.
> 이 실습은 **Raspberry Pi를 가정한 시뮬레이션**이다. UART와 I²C가 선 위에서 무엇을 하는지 숫자·그림·느린 애니메이션·슬라이더 창으로 본다.
>
> 이 차시에서는 시리얼 포트·I²C 버스·GPIO·센서에 접근하지 않는다. 실물 Raspberry Pi에 센서와 보드를 연결하는 실습은 **다음 실물 실습**에서 한다. 네 Lab이 각각 하나씩 묻는다.
> - Lab 1: UART 문자 하나는 선 위에서 어떻게 보이고, Baud가 어긋나면 무엇을 읽는가?
> - Lab 2: 바이트만 나르는 UART에서 메시지·오류·버퍼·배선은 누가 책임지는가?
> - Lab 3: 두 선을 함께 쓰는 I²C에서 주소·ACK·레지스터는 어떻게 오가고, 주소가 겹치면 어떻게 되는가?
> - Lab 4: 버스 속도·풀업·오버헤드·센서 주기는 실제 데이터 속도와 시스템 지연을 어떻게 정하는가?

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. **(Lab 1)** `A` = 0x41이 8N1 프레임에서 `0 | 1 0 0 0 0 0 1 0 | 1`로 나가는 이유(시작 비트, LSB부터, 정지 비트)를 설명할 수 있다(본문 05절).
   - 9600·115200 baud의 비트 시간과 약 960·11,520 Byte/s를 계산할 수 있다(본문 06절).
   - 수신기가 자기 시계로 비트 가운데를 읽기 때문에 Baud가 어긋나면 글자가 깨진다는 것을 시뮬레이션으로 보일 수 있다.
2. **(Lab 2)** `4F 4B 0A`의 의미는 프로그램의 데이터 형식이 정한다는 것을 설명할 수 있다(본문 07절).
   - 줄바꿈으로 메시지 경계를 되찾고, 체크섬으로 바뀐 비트를 잡는 방법과 그 한계를 말할 수 있다.
   - 수신 버퍼 넘침과 배선·전압·설정 문제를 본문 24절 순서로 좁힐 수 있다.
3. **(Lab 3)** 오픈 드레인과 풀업, 7비트 주소 0x68과 첫 바이트 0xD0·0xD1을 구분할 수 있다(본문 11, 13절).
   - WHO_AM_I 읽기의 9단계에서 SDA를 누가 잡는지 말할 수 있다(본문 16절).
   - ACK가 값의 정확성을 보증하지 않는다는 것을 주소 충돌로 보일 수 있다(본문 14, 17절).
4. **(Lab 4)** 풀업·정전용량으로 상승 시간을 계산하고, 400kHz에서 HIGH에 닿지 못하는 조합을 찾을 수 있다(본문 18절).
   - 통신 오버헤드와 센서 주기 때문에 버스 속도 ≠ 데이터 속도임을 숫자로 보일 수 있다(본문 23절).
   - 센서(I²C) → Raspberry Pi → ESP32(UART) → PWM의 시간 예산을 단계별로 나눌 수 있다(본문 26절).
   - BCM GPIO 번호와 물리 핀 번호를 구분할 수 있다(본문 20절).

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (UART·I²C 프레임·버스·타이밍의 계산·시뮬레이션·시각화) |
| Runtime Profile | Raspberry Pi를 **가정한** 시뮬레이션. 도구는 Python 3.10+와 NumPy·Matplotlib으로 PC(Windows·macOS·Linux)와 Raspberry Pi OS에서 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (모듈 1과 같다). GIF 저장은 Matplotlib에 딸려 설치되는 Pillow를 쓴다. 새 패키지는 없다. `pyserial`·`smbus2`·`machine`(MicroPython)을 불러오지 않는다 |
| 물리 장비 구동 | **없음.** 시리얼 포트·I²C 버스·GPIO·MPU-6050·ESP32·로직 애널라이저에 접근하지 않는다. 애니메이션의 선·버스·장치는 화면 속 그림이다 |
| 숫자의 출처 | 본문의 숫자와 예는 그대로 쓴다.<br>· `A` = 0x41, 9600·115200 baud, 8N1 (Lab 1)<br>· `4F 4B 0A`, 본문 09절 증상 표, 24절 진단 순서 (Lab 2)<br>· 0x68·0x69, 0xD0·0xD1, WHO_AM_I 0x75 → 0x68, 16절 9단계 (Lab 3)<br>· 100·400kHz, 센서 100Hz, 20절 핀 표 (Lab 4)<br>다음은 **규격·데이터시트로 확인할 값**이다.<br>· I²C 상승 시간 한계 1000·300ns, 0.7 VDD, 0.4V·3mA (NXP UM10204)<br>· MPU-6050 14바이트 연속 읽기, ±2g 16384 LSB/g<br>· RS-232 전압 범위, Raspberry Pi 4 핀아웃의 나머지 핀<br>다음은 모두 **설명용 가정**이다. 특정 칩·센서·OS의 사양이 아니다.<br>· 수신기 모델 1/16비트 (Lab 1)<br>· 패킷 형식, 수신 버퍼 128바이트, 40ms 멈춤 (Lab 2)<br>· 가상 온도 센서 0x48, 가상 장치 B (Lab 3)<br>· 풀업·정전용량 조합, FIFO 1024바이트, 판단·해석 시간, 명령 메시지, PWM 1kHz (Lab 4) |
| 본문 21·22절 코드 | MicroPython(ESP32)·`smbus2`(Raspberry Pi) 코드는 저장소에 넣지 않았고 실행하지 않았다.<br>· I²C 스캔·WHO_AM_I 흐름은 Lab 3 `scan`·`whoami`가 가상 버스로 보여 준다.<br>· UART `TEMP:24.5\n` 전송은 Lab 1 `baud`·Lab 2 `framing`이 다룬다.<br>본문의 출력 예(`['0x68']`, `WHO_AM_I: 0x68`)와 같은 값이 나와도 장비에서 잰 결과가 아니다 |
| 안전 | 다음 실물 실습에서 지킬 것을 Lab 2·Lab 4 '안전 메모'에 적었다.<br>· 3.3V GPIO에 5V·RS-232 신호를 직접 연결하지 않음<br>· 따로 전원을 받는 보드끼리 VCC를 무조건 연결하지 않음, 공통 GND 확인<br>· 센서 모듈 풀업이 5V에 연결되어 있지 않은지 확인<br>· 물리 핀 번호를 다시 세기(2·4번은 5V) |
| 화면 | `draw`는 창 없이 PNG로 저장한다. `explore`·`animate`는 화면이 있을 때만 창을 띄운다. 창을 띄울 수 없으면 조용히 넘어가지 않고 종료 코드 3과 안내를 낸다. 그때는 `explore --snapshot 파일.png` 또는 `animate --save 파일.gif`를 쓴다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다. 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 도구 재사용 | 다음 도구를 그대로 불러 쓴다. 이번 차시에서 바꾸지 않았다.<br>· 모듈 1 · 1차시 Lab 1: `circuit_check.py`(점검 틀), `figure_tool.py`(그림 저장)<br>· 모듈 1 · 5차시 Lab 1: `explorer_tool.py`(슬라이더 창)<br>· 모듈 2 · 1차시 Lab 1: `animation_tool.py`(느린 애니메이션), `clock_model.py`(입력 검사·단위 표기)<br>Lab 2는 같은 차시 Lab 1의 `uart_frame_lab.py`를 불러 쓴다 |
| 이전 차시와 겹치지 않게 | 이전 차시에서 다룬 내용은 반복하지 않는다.<br>· [01차시](../01-clock-pll-timing/README.md): UART 비트 타이밍과 클록 오차<br>· [02차시](../02-gpio-pull-up-pull-down/README.md): Open-Drain 공유선의 전기적 모델<br>· [03차시](../03-timer-pwm-periodic-control/README.md): 센서 → PWM 파이프라인<br>이번 차시는 그 위의 **약속**을 본다: 프레임·수신기, 메시지 경계·체크섬, 주소·ACK·레지스터, 오버헤드·시스템 예산 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~06절 → **Lab 1** UART 프레임, Baud Rate, 수신기 | worksheet 0·1번, `uart_exercises.py` |
| 2 | 본문 07~09, 24절 → **Lab 2** 메시지 경계, 체크섬, 버퍼, 배선·전압 | worksheet 2번, `message_exercises.py` |
| 3 | 본문 10~17, 21, 22절 → **Lab 3** 오픈 드레인, 주소, ACK, WHO_AM_I, 충돌 | worksheet 3번, `i2c_exercises.py` |
| 4 | 본문 18~20, 23, 25~29절 → **Lab 4** 상승 시간, 오버헤드, 시스템 예산 → 정리 | worksheet 4·5번, `bus_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-uart-frame-and-baud`](lab1-uart-frame-and-baud/) | 클록선 없이 어떻게 비트를 읽는가? | `uart_frame_lab.py`, `check_uart_exercises.py` |
| 2 | [`lab2-uart-messages-and-wiring`](lab2-uart-messages-and-wiring/) | 바이트가 메시지가 되려면? | `uart_message_lab.py`, `check_message_exercises.py` |
| 3 | [`lab3-i2c-address-and-ack`](lab3-i2c-address-and-ack/) | ACK가 왔으면 값이 맞는가? | `i2c_bus_lab.py`, `check_i2c_exercises.py` |
| 4 | [`lab4-bus-speed-and-system`](lab4-bus-speed-and-system/) | 400kHz면 얼마나 빨리 데이터를 받는가? | `bus_timing_lab.py`, `check_bus_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)·스냅샷 PNG·GIF는 저장소에 올리지 않는다.

### 느린 애니메이션으로 보기 (`animate`)

```bash
python3 lab1-uart-frame-and-baud/uart_frame_lab.py animate          # 'A'가 비트 단위로 나가고 수신기가 가운데를 읽는다
python3 lab2-uart-messages-and-wiring/uart_message_lab.py animate   # 바이트가 수신 버퍼에 쌓이고 멈춤 동안 넘친다
python3 lab3-i2c-address-and-ack/i2c_bus_lab.py animate              # WHO_AM_I 읽기를 SCL 한 클록씩
python3 lab4-bus-speed-and-system/bus_timing_lab.py animate         # 온도 변화 → I²C → 판단 → UART → ESP32 → PWM
```

창을 닫으면 끝난다. 창이 없는 장비에서는 `--save figures/이름.gif`로 저장한다.

### 슬라이더 창으로 만져 보기 (`explore`)

```bash
python3 lab1-uart-frame-and-baud/uart_frame_lab.py explore          # 문자·Baud 오차·정지 비트·패리티 → 읽는 위치와 결과
python3 lab2-uart-messages-and-wiring/uart_message_lab.py explore   # Baud·읽기 주기·멈춤·버퍼 → 버퍼 채움과 손실
python3 lab3-i2c-address-and-ack/i2c_bus_lab.py explore              # 주소·AD0·두 번째 장치·레지스터·풀업 → 파형과 ACK·값
python3 lab4-bus-speed-and-system/bus_timing_lab.py explore         # 풀업·정전용량·클록 → SCL 상승과 규격 한계
```

모니터 없이 SSH로 접속했거나 화면 백엔드가 없으면 다음 메시지가 나오고 종료 코드는 3이다.

```text
실행 환경: 화면 창을 띄울 수 없는 환경이다 (Matplotlib 백엔드 agg). explore --snapshot 파일.png 로 저장하거나 draw 명령을 쓴다
```

창이 뜨지 않으면 임의로 패키지를 설치하지 말고 강사에게 알린다.

### 그림 한눈에 보기 (`draw`)

```bash
python3 lab1-uart-frame-and-baud/uart_frame_lab.py draw all
python3 lab2-uart-messages-and-wiring/uart_message_lab.py draw all
python3 lab3-i2c-address-and-ack/i2c_bus_lab.py draw all
python3 lab4-bus-speed-and-system/bus_timing_lab.py draw all
```

그림 23장이 각 Lab 폴더의 `figures/`에 저장된다. 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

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
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-uart-frame-and-baud -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-uart-messages-and-wiring -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-i2c-address-and-ack -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-bus-speed-and-system -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. 테스트가 확인하는 것은 다음과 같다.
- 본문 숫자를 재현하는가
  - 05절: `A` → `0100000101`
  - 06절: 104.17µs·960 Byte/s, 8.68µs·11,520 Byte/s
  - 07절: `4F 4B 0A`
  - 13절: 0xD0·0xD1
  - 16절: 9단계 순서와 `WHO_AM_I` 0x68
  - 20절: GPIO2·3·14·15 → 물리 핀 3·5·8·10
- 수신기는 같은 Baud에서 256가지 바이트를 모두 받고, +10%에서는 값과 정지 비트가 틀리는가. 프레임이 길면 허용 범위가 좁아지는가
- 줄바꿈 디코더는 어떤 조각으로 나뉘어 와도 메시지를 되찾는가. 체크섬은 비트 하나는 잡고, 합이 같은 두 비트는 놓치는가
- 버퍼 넘침, 진단 순서(앞 단계가 실패하면 뒤는 보류), 주소 충돌의 AND, NACK 사례가 맞는가
- I²C 파형에서 SCL이 HIGH인 동안 SDA가 바뀌는 곳은 START·Sr·STOP뿐인가
- 상승 시간·풀업 한계·오버헤드 비트 수·시스템 예산이 식과 맞는가
- 슬라이더 창과 애니메이션을 화면 없이(Agg) 만들어, 값을 바꾸면 숫자가 함께 바뀌는가
- 점검기가 정답 예시는 모두 통과시키고, 일부러 틀린 변형은 잡아내는가
- 테스트 중에는 창을 띄우지 않는다

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 센서는 어떻게 상태를 전달할까 | worksheet 0번 표, Lab 2 `wiring` |
| 02 병렬 vs 직렬 | Lab 1 `serial-vs-parallel` |
| 03 UART 연결 | Lab 2 `wiring`, `uart-wiring-cases`, 안전 메모 |
| 04 비동기의 뜻, 8N1 | Lab 1 `frame`, `uart-frame-letter-a`, `receiver-sampling`, `explore` |
| 05 파형으로 읽는 문자 | Lab 1 `frame`, `uart-frame-letter-a`, `animate`, `frame_bits_8n1`, `decode_frame_8n1` |
| 06 Baud Rate | Lab 1 `baud`, `baud-rate-comparison`, `bytes_per_second` |
| 07 바이트와 의미 | Lab 2 `bytes`, `framing`, `corrupt`, `bytes-vs-meaning`, `hex_text`, `split_lines`, `checksum8` |
| 08 전압 규격 | Lab 2 `signal-levels`, `wiring`(five-volt, rs-232), 안전 메모 |
| 09 UART 오류 | Lab 1 `mismatch`, `baud-mismatch-sweep`, Lab 2 `overrun`, `framing`, `wiring`, `explore`, `animate` |
| 10 I²C 버스 | Lab 3 `scan`, `device-vs-register-address` |
| 11 풀업과 오픈 드레인 | Lab 3 `open-drain`, `open-drain-wired-and`, `bus_level`, Lab 4 `pull-up`, `pull-up-window` |
| 12 START·STOP | Lab 3 `start-stop-conditions`, `animate` |
| 13 7비트 주소와 R/W | Lab 3 `address`, `address-byte-0x68`, `address_byte`, `split_address_byte` |
| 14 ACK·NACK | Lab 3 `nack`, `whoami --ad0 high`, `explore` |
| 15 장치 주소 vs 레지스터 주소 | Lab 3 `device-vs-register-address`, `explore` |
| 16 WHO_AM_I 읽기 | Lab 3 `whoami`, `whoami-transaction`, `animate` |
| 17 주소 충돌 | Lab 3 `conflict`, `address-conflict`, `scan`, `explore` |
| 18 속도와 상승 시간 | Lab 4 `rise-time`, `rise-time-comparison`, `explore`, `rise_time_ns` |
| 19 UART vs I²C | worksheet 5번 Q2 |
| 20 Raspberry Pi 4 핀 | Lab 4 `pins`, `pi-header-pins` |
| 21 ESP32 MicroPython 예시 | Lab 3 `scan`·`whoami`(가상 버스), worksheet 3번 Q3 (코드는 저장하지 않음, 실행하지 않음) |
| 22 Raspberry Pi `smbus2` 예시 | Lab 3 `whoami`, worksheet 3번 Q3 (코드는 저장하지 않음, 실행하지 않음) |
| 23 통신 속도 ≠ 처리 속도 | Lab 4 `overhead`, `rate`, `protocol-overhead`, `bus-utilization`, `i2c_read_bits` |
| 24 진단 순서 | Lab 2 `wiring`, Lab 4 `interpret`, `combine_signed_16`, worksheet 4번 진단 표 |
| 25 로직 애널라이저 | Lab 1 `animate`, Lab 3 `animate`·`whoami-transaction`, worksheet 4번 Q4 |
| 26 두 통신을 함께 | Lab 4 `system`, `system-latency-budget`, `animate` |
| 27 자주 틀리는 개념 | worksheet 5번 Q3 |
| 28 개념 확인 | worksheet 5번 Q1 |
| 29 정리 | worksheet 5번 Q4 |

## 이전·다음 차시와의 연결

- **이전 차시 ["MCU의 시간은 누가 결정하는가"](../01-clock-pll-timing/README.md)** 의 UART 비트 타이밍이 Lab 1에서 수신기 모델로 이어진다.
- **이전 차시 ["GPIO는 단순한 스위치가 아니다"](../02-gpio-pull-up-pull-down/README.md)** 의 풀업과 Open-Drain 공유선이 Lab 3·4의 I²C 버스로 이어진다.
- **이전 차시 ["정밀한 제어는 타이밍에서 시작된다"](../03-timer-pwm-periodic-control/README.md)** 의 센서 → 판단 → PWM 지연에 통신 단계가 더해져 Lab 4 `system`이 된다.
- **다음 차시 ["통신 방식에는 선택의 이유가 있다 — SPI, 버스 비교, Jetson, RPi 인터페이스"](../05-spi-bus-comparison-interfaces/README.md)** 에서 SPI를 배우고 UART·I²C·SPI를 비교한다.
- 실물 Raspberry Pi에서 UART·I²C 장치를 연결하고 로직 애널라이저로 확인하는 실습은 별도의 실물 실습에서 한다.
