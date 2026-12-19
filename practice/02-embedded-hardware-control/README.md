# 2장 · 가설에 전원을 꽂는다 (Embedded Systems & Hardware Control)

1장에서 "이 장비에서 이 작업이 될지"를 판단했다면, 2장에서는 그 판단을 **전압·전류·타이밍·통신 신호를 다루는 실제 회로와 장치**로 옮긴다. 코드가 맞아도 회로가 틀리면 아무 일도 일어나지 않거나, 장치가 상한다.

## 모듈 1 · 0과 1 사이에는 잡음이 산다 — `01-noise-between-zero-and-one`

| 차시 | 폴더 | 제목 | 상태 |
| --- | --- | --- | --- |
| 01 | [`01-voltage-current-resistance`](01-noise-between-zero-and-one/01-voltage-current-resistance/) | 전기는 추측으로 다루지 않는다 - 전압, 전류, 저항, 옴의 법칙 | 작성됨 |
| 02 | [`02-series-parallel-divider`](01-noise-between-zero-and-one/02-series-parallel-divider/) | 회로에는 반드시 이유가 있다 - 직렬·병렬 회로, 분압, 회로 해석 | 작성됨 |
| 03 | [`03-rc-time-constant-filtering`](01-noise-between-zero-and-one/03-rc-time-constant-filtering/) | 신호를 그대로 믿으면 안 되는 이유 - RC 회로, 시정수, 필터링 | 작성됨 |
| 04 | [`04-adc-sampling-quantization`](01-noise-between-zero-and-one/04-adc-sampling-quantization/) | 아날로그를 숫자로 바꾸는 대가 - ADC, 샘플링, 양자화 | 작성됨 |
| 05 | [`05-pwm-duty-signal-analysis`](01-noise-between-zero-and-one/05-pwm-duty-signal-analysis/) | 켜고 끄는 것만으로 제어가 된다 - PWM, 듀티비, 신호 분석 | 작성됨 |
| 06 | [`06-noise-filter-sensor-measurement`](01-noise-between-zero-and-one/06-noise-filter-sensor-measurement/) | 노이즈는 제거가 아니라 관리의 대상이다 - 필터 실험, 센서 측정 | 작성됨 |

01~06차시는 Python 표준 라이브러리와 NumPy·Matplotlib만 쓰며, 1장 모듈 3 · 1차시 Lab 2의 `exercise_checker.py`를 점검기에서 불러 쓰므로 `practice/01-computing-foundations` 폴더를 함께 둔다. 02~06차시는 01차시 Lab 1의 점검 틀·그림 도구도 불러 쓰고, 04~06차시는 03차시 Lab 1의 RC 식도 불러 쓴다. 05·06차시의 `explore` 명령(06차시는 05차시 Lab 1의 슬라이더 창 도구를 불러 쓴다)은 화면이 있는 환경에서 슬라이더 창을 띄운다(창을 띄울 수 없으면 `--snapshot`으로 PNG 저장). 모든 도구는 계산과 그림만 하고 GPIO·ADC·계측기·전원에 접근하지 않는다([01차시 README](01-noise-between-zero-and-one/01-voltage-current-resistance/README.md#작업-분류)).

## 모듈 2 · 핀 하나, 타이밍 하나가 시스템을 바꾼다 — `02-one-pin-one-timing`

| 차시 | 폴더 | 제목 | 상태 |
| --- | --- | --- | --- |
| 01 | [`01-clock-pll-timing`](02-one-pin-one-timing/01-clock-pll-timing/) | MCU의 시간은 누가 결정하는가 - Clock, PLL, 타이밍 | 작성됨 |
| 02 | [`02-gpio-pull-up-pull-down`](02-one-pin-one-timing/02-gpio-pull-up-pull-down/) | GPIO는 단순한 스위치가 아니다 - 입출력 회로, 풀업, 풀다운 | 작성됨 |
| 03 | [`03-timer-pwm-periodic-control`](02-one-pin-one-timing/03-timer-pwm-periodic-control/) | 정밀한 제어는 타이밍에서 시작된다 - Timer, PWM, 주기 제어 | 작성됨 |
| 04 | [`04-uart-i2c-communication`](02-one-pin-one-timing/04-uart-i2c-communication/) | 디바이스는 어떻게 대화하는가 - UART, I2C 통신 | 작성됨 |
| 05 | [`05-spi-bus-comparison-interfaces`](02-one-pin-one-timing/05-spi-bus-comparison-interfaces/) | 통신 방식에는 선택의 이유가 있다 - SPI, 버스 비교, Jetson, RPi 인터페이스 | 작성됨 |

01차시는 모듈 1의 점검 틀·그림 도구(01차시 Lab 1)와 슬라이더 창 도구(05차시 Lab 1)를 불러 쓰므로 `01-noise-between-zero-and-one`과 `practice/01-computing-foundations` 폴더를 함께 둔다. 새로 생긴 `animate` 명령은 나노초 단위의 클록·타이머·UART 동작을 느린 애니메이션으로 보여 준다. 창을 띄울 수 없으면 `--save 파일.gif`로 저장하며, GIF 저장에는 Matplotlib과 함께 설치되는 Pillow를 쓴다. Raspberry Pi용 측정 도구 두 개(`pi_clock_probe.py`, `periodic_loop_probe.py`)는 클록 정보를 **읽고** 시계를 재기만 한다. GPIO·UART·클록 설정에 접근하지 않는다([01차시 README](02-one-pin-one-timing/01-clock-pll-timing/README.md#작업-분류)).

02차시는 Raspberry Pi를 **가정한 시뮬레이션만** 한다. GPIO에 접근하지 않고 gpiozero를 불러오지 않는다. 떠 있는 핀, 풀 저항, Open-Drain 공유선, 접점 바운스, 부팅 중 핀 상태를 계산·그림·슬라이더 창·느린 애니메이션으로 본다. 01차시의 `animation_tool.py`와 `clock_model.py`를 불러 쓰므로 `01-clock-pll-timing` 폴더를 함께 둔다. 실물 Raspberry Pi에서 버튼·LED를 연결하는 실습은 별도의 실물 실습에서 한다([02차시 README](02-one-pin-one-timing/02-gpio-pull-up-pull-down/README.md#작업-분류)).

03차시도 Raspberry Pi를 **가정한 시뮬레이션만** 한다. 타이머 레지스터·GPIO·PWM·계측기에 접근하지 않는다. 다음을 계산·그림·슬라이더 창·느린 애니메이션으로 본다.
- 타이머 알람과 ISR 지연
- `delay()`와 비차단 주기 실행
- 비교값 PWM과 LED·서보 부하
- 가상 로직 애널라이저 측정
- 센서 → 판단 → PWM 지연

02차시처럼 01차시의 `animation_tool.py`와 `clock_model.py`를 불러 쓴다. 본문의 Arduino-ESP32 코드는 저장소에 넣지 않았고 실행하지 않았다([03차시 README](02-one-pin-one-timing/03-timer-pwm-periodic-control/README.md#작업-분류)).

04차시도 Raspberry Pi를 **가정한 시뮬레이션만** 한다. 시리얼 포트·I²C 버스·GPIO·센서에 접근하지 않고 `pyserial`·`smbus2`를 불러오지 않는다. 다음을 계산·그림·슬라이더 창·느린 애니메이션으로 본다.
- UART 프레임과 Baud 불일치
- 메시지 경계·체크섬·수신 버퍼, 배선·전압 진단
- I²C 오픈 드레인·주소·ACK·WHO_AM_I·주소 충돌
- 풀업과 상승 시간, 통신 오버헤드, 센서 → Pi → ESP32 시간 예산

01차시의 `animation_tool.py`와 `clock_model.py`를 불러 쓴다. 본문의 MicroPython·`smbus2` 코드는 저장소에 넣지 않았고 실행하지 않았다([04차시 README](02-one-pin-one-timing/04-uart-i2c-communication/README.md#작업-분류)).

05차시는 Raspberry Pi 4와 Jetson Orin Nano를 **가정한 시뮬레이션만** 한다. SPI 장치 파일·GPIO·MCP3008·Jetson에 접근하지 않고 `spidev`를 불러오지 않는다. 다음을 계산·그림·슬라이더 창·느린 애니메이션으로 본다.
- SPI의 네 신호, 전이중 교환, Mode 0~3과 모드 불일치
- CS 선택과 MISO 충돌, 장치마다 다른 프레임, MCP3008 세 바이트 해석
- UART·I²C·SPI 비교, 신호선 수, 지연 예산과 처리량
- 두 보드의 SPI0 핀, 세 종류의 번호, 설정 흐름과 가상 `/dev/spidevB.C`, 장애 진단

01차시 도구와 04차시 Lab 4의 `bus_timing_lab.py`를 불러 쓴다. `raspi-config`·`jetson-io.py`·`apt` 명령과 본문의 `spidev` 코드는 저장소에 넣지 않았고 실행하지 않았다. Jetson에서 보이는 SPI 버스 번호는 시뮬레이션의 가정이다([05차시 README](02-one-pin-one-timing/05-spi-bus-comparison-interfaces/README.md#작업-분류)).

## 실물 회로와 장비

2장부터는 실물 회로를 다루는 차시가 생긴다. 저장소의 도구는 **장비 없이 실행되는 부분**(계산, 그림, 가상 장치)만 검증한다.

- 실물 배선·전원 투입·GPIO 출력은 **강사 안내가 있을 때만** 한다. 전원을 끈 상태에서 배선을 확인하고, 저전압(3.3V 등)에서 시작한다.
- Raspberry Pi GPIO는 3.3V 로직이다. 5V 신호를 직접 입력하지 않고, LED에는 전류 제한 저항을 넣고, 모터·릴레이를 핀 하나로 직접 구동하지 않는다(01차시 본문 17절).
- 가정용 교류 전원(220V)은 이 과정에서 다루지 않는다.
- 실물에서 잰 값과 이 저장소의 이론값·합성 값은 worksheet에 **구분해서** 적는다.

## 실습 환경

1장의 [공통 실습 환경](../01-computing-foundations/README.md#공통-실습-환경)과 [Windows에서 실행하기](../01-computing-foundations/README.md#windows에서-실행하기)를 그대로 따른다(`python3` → `python`, 한글 출력은 `$env:PYTHONUTF8 = '1'`).
