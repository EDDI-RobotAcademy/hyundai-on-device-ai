# 통신 방식에는 선택의 이유가 있다 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 2 핀 하나, 타이밍 하나가 시스템을 바꾼다 · 4시수**

> 본문에서 "좋은 시스템 설계는 가장 빠른 통신을 고르는 일이 아니라 목적에 맞는 통신을 고르는 일에서 시작된다"고 배웠다.
> 이 실습은 **Raspberry Pi 4와 Jetson Orin Nano를 가정한 시뮬레이션**이다. SPI가 선 위에서 무엇을 하는지, 버스마다 무엇이 다른지, 두 보드에서 SPI를 켜고 여는 과정이 어떻게 다른지 숫자·그림·느린 애니메이션·슬라이더 창으로 본다.
>
> 이 차시에서는 SPI 장치 파일·GPIO·MCP3008·Jetson에 접근하지 않는다. 실물 보드에 부품을 연결하는 실습은 **다음 실물 실습**에서 한다. 네 Lab이 각각 하나씩 묻는다.
> - Lab 1: SPI는 어떻게 보내면서 동시에 받고, 모드가 다르면 무엇을 읽는가?
> - Lab 2: 공통 주소가 없는 SPI에서 장치는 어떻게 고르고, MCP3008의 세 바이트는 어떻게 읽는가?
> - Lab 3: 클록이 빠르면 시스템도 빠른가? 버스는 무엇을 기준으로 고르는가?
> - Lab 4: 같은 40핀인 Raspberry Pi와 Jetson에서 SPI를 켜고 여는 길은 어떻게 다른가?

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. **(Lab 1)** SCLK·MOSI·MISO·CS의 방향을 말하고, 클록 8번 동안 `10101100`이 나가면서 다른 바이트가 들어오는 전이중 교환을 설명할 수 있다(본문 03, 04절).
   - Mode 0~3의 CPOL·CPHA와 읽는 에지를 표 없이 규칙 하나로 말할 수 있다(본문 06절).
   - 양쪽 모드가 다르면 한 비트씩 밀리거나 '운 좋게 맞는' 값이 나온다는 것을 시뮬레이션으로 보일 수 있다(본문 22절 사례 C).
   - 1MHz에서 3바이트 24µs를 계산하고, 그것이 이론 하한임을 말할 수 있다(본문 05, 10절).
2. **(Lab 2)** Active-Low CS로 장치를 고르고, 둘을 동시에 고르면 MISO가 부딪힌다는 것을 I²C와 비교해 설명할 수 있다(본문 07절).
   - SPI의 '주소'가 장치가 정한 데이터 필드라는 것을 플래시·ADC·디스플레이 예로 말할 수 있다(본문 08절).
   - `[1, 128, 0]`과 `[0x00, 0x02, 0x34]` → 564를 비트 단위로 따라갈 수 있다(본문 18절).
   - '모두 0xFF'의 서로 다른 원인을 구분할 수 있다(본문 22절 사례 B).
3. **(Lab 3)** UART·I²C·SPI를 클록·신호선·장치 구분·ACK·전이중·연결 규모로 비교할 수 있다(본문 09절).
   - 변환 10ms 대 SPI 0.05ms에서 클록을 두 배로 올려도 전체가 거의 줄지 않는 이유를 계산으로 보일 수 있다(본문 23절).
   - 처리량이 병목인 경우(화면·영상)와 구분하고, 부품이 지원하는 인터페이스부터 고른다는 원칙을 말할 수 있다(본문 21, 25절).
4. **(Lab 4)** 물리 핀 번호, Linux SPI 버스·CS 번호, 장치 내부 채널을 구분할 수 있다(본문 20절).
   - Raspberry Pi의 `raspi-config`와 Jetson의 `jetson-io.py`(pinmux·Device Tree) 흐름을 비교하고, Jetson의 버스 번호를 가정하지 않는 이유를 말할 수 있다(본문 13~15, 24절).
   - `xfer2()` 아래의 계층(spidev → 커널 → SPI 컨트롤러 → 핀)을 말할 수 있다(본문 16절).
   - 장애를 전기 → 버스 설정 → 프로토콜 → 소프트웨어 순서로 좁힐 수 있다(본문 22절).

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (SPI 신호·모드·장치 프레임·버스 비교·보드 설정의 계산·시뮬레이션·시각화) |
| Runtime Profile | Raspberry Pi 4와 Jetson Orin Nano Developer Kit을 **가정한** 시뮬레이션. 도구는 Python 3.10+와 NumPy·Matplotlib으로 PC(Windows·macOS·Linux)와 Raspberry Pi OS에서 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (모듈 1과 같다). GIF 저장은 Matplotlib에 딸려 설치되는 Pillow를 쓴다. 새 패키지는 없다. `spidev`·`smbus2`·`pyserial`·GPIO 라이브러리를 불러오지 않는다 |
| 물리 장비 구동 | **없음.** SPI 장치 파일·GPIO·MCP3008·디스플레이·플래시·Jetson에 접근하지 않는다. 애니메이션의 선·장치·포트는 화면 속 그림이다 |
| 숫자의 출처 | 본문의 숫자와 예는 그대로 쓴다.<br>· `10101100`, 1MHz 1µs·8µs·24µs, Mode 0~3 표 (Lab 1)<br>· `[1, (8 + ch) << 4, 0]`, `[0x00, 0x02, 0x34]` → 564, 10비트·8채널 (Lab 2)<br>· 09절 비교표, 21절 장치별 인터페이스, 23절 변환 10ms·SPI 0.05ms (Lab 3)<br>· 12·14절 핀 표, `/dev/spidev0.0`·`0.1`, 19절 `open(0, 0)`·500kHz·Mode 0, 20절 세 종류의 번호, 22절 사례 A~D, 24절 비교표 (Lab 4)<br>다음은 **데이터시트·공식 문서로 확인할 값**이다.<br>· MCP3008 변환식(1024 × Vin / Vref), 응답 비트 배치(널 비트), 차동 채널 쌍, 지원 모드 0·3, 최대 클록<br>· Raspberry Pi 4 핀아웃의 나머지 핀, Jetson J12의 나머지 핀<br>다음은 모두 **설명용 가정**이다. 특정 보드·OS·부품의 사양이 아니다.<br>· 주변장치가 돌려주는 0x69, 모드가 다를 때의 경계 읽기 판정 (Lab 1)<br>· 기준 3.3V와 채널 입력 전압, MISO 대기 레벨, 플래시 명령 0x03·내용, 디스플레이 D/C·0x2C, 두 번째 MCP3008 (Lab 2)<br>· 운영체제·트랜잭션·계산 시간, 느린 SPI 주변장치 100kHz, 240×240 디스플레이, 640×480 카메라 (Lab 3)<br>· **Jetson에서 SPI를 켠 뒤 보이는 버스 번호(기본 1)**, 재부팅 전에는 장치 파일이 없다는 모델, 고속 실패를 '한 비트 늦게 읽기'로 표현한 모델 (Lab 4) |
| 본문 13·15·19절 명령과 코드 | `sudo raspi-config`, `sudo /opt/nvidia/jetson-io/jetson-io.py`, `sudo apt install python3-spidev`, 본문 19절 `read_mcp3008.py`는 **저장소에 넣지 않았고 실행하지 않았다**.<br>· 19절의 흐름(`open` → `xfer2` → 코드)은 Lab 4 `read`와 `SimulatedSpiPort`가 가상 포트로 보여 준다.<br>· 18절 계산은 Lab 2 `mcp3008`·`decode`가 다룬다.<br>출력의 `ADC 코드: 564`는 가상 MCP3008이 낸 값이다. 장비에서 잰 결과가 아니다 |
| 안전 | 다음 실물 실습에서 지킬 것을 Lab 4 `diagnose`와 worksheet에 적었다.<br>· 3.3V GPIO(Raspberry Pi, Jetson 40핀)에 5V 논리 신호를 직접 연결하지 않음. 필요하면 레벨 시프터<br>· 값이 안 나온다고 높은 전압을 넣어 보지 않음<br>· 배선은 전원을 끈 상태에서, 공통 GND 확인, 물리 핀 번호를 다시 세기<br>· 같은 버스에서 CS 둘을 동시에 LOW로 두지 않음 |
| 화면 | `draw`는 창 없이 PNG로 저장한다. `explore`·`animate`는 화면이 있을 때만 창을 띄운다. 창을 띄울 수 없으면 조용히 넘어가지 않고 종료 코드 3과 안내를 낸다. 그때는 `explore --snapshot 파일.png` 또는 `animate --save 파일.gif`를 쓴다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다. 다른 사람이 보낸 파일을 넣지 않는다. Lab 4 점검기는 가상 포트만 넘긴다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 도구 재사용 | 다음 도구를 그대로 불러 쓴다. 이번 차시에서 바꾸지 않았다.<br>· 모듈 1 · 1차시 Lab 1: `circuit_check.py`(점검 틀), `figure_tool.py`(그림 저장)<br>· 모듈 1 · 5차시 Lab 1: `explorer_tool.py`(슬라이더 창)<br>· 모듈 2 · 1차시 Lab 1: `animation_tool.py`(느린 애니메이션), `clock_model.py`(입력 검사·단위 표기)<br>· 모듈 2 · 4차시 Lab 4: `bus_timing_lab.py`(I²C 읽기 비트 수, UART 8N1, Raspberry Pi 40핀 표)<br>이번 차시 안에서는 Lab 2가 Lab 1을, Lab 4가 Lab 2를 불러 쓴다 |
| 이전 차시와 겹치지 않게 | 이전 차시에서 다룬 내용은 반복하지 않는다.<br>· [02차시](../02-gpio-pull-up-pull-down/README.md): 풀업·풀다운의 전기적 모델<br>· [04차시](../04-uart-i2c-communication/README.md): UART 프레임, I²C 주소·ACK·상승 시간<br>이번 차시는 SPI 자체와 **선택**을 본다: 모드, CS, 장치가 정한 프레임, 버스 비교, 지연 예산, 보드별 설정 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~06, 10절 → **Lab 1** 네 신호, 전이중, 모드, 선 위의 시간 | worksheet 0·1번, `mode_exercises.py` |
| 2 | 본문 07, 08, 17, 18, 22절 → **Lab 2** CS, 장치별 프레임, MCP3008 | worksheet 2번, `device_exercises.py` |
| 3 | 본문 09~11, 21, 23, 25절 → **Lab 3** 버스 비교, 신호선, 지연 예산, 처리량 | worksheet 3번, `choice_exercises.py` |
| 4 | 본문 12~16, 19, 20, 22, 24~27절 → **Lab 4** 두 보드의 핀·설정·장치 파일·진단 → 정리 | worksheet 4·5번, `board_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-spi-signals-and-modes`](lab1-spi-signals-and-modes/) | 같은 클록에 보내고 받는다는 것은? | `spi_mode_lab.py`, `check_mode_exercises.py` |
| 2 | [`lab2-chip-select-and-mcp3008`](lab2-chip-select-and-mcp3008/) | 주소가 없으면 누구와 대화하는가? | `spi_device_lab.py`, `check_device_exercises.py` |
| 3 | [`lab3-bus-choice-and-latency`](lab3-bus-choice-and-latency/) | 클록을 두 배로 하면 두 배 빨라지는가? | `bus_choice_lab.py`, `check_choice_exercises.py` |
| 4 | [`lab4-pi-jetson-spi-setup`](lab4-pi-jetson-spi-setup/) | Pi 코드를 Jetson에서 그대로 쓸 수 있는가? | `board_spi_lab.py`, `check_board_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)·스냅샷 PNG·GIF는 저장소에 올리지 않는다.

### 느린 애니메이션으로 보기 (`animate`)

```bash
python3 lab1-spi-signals-and-modes/spi_mode_lab.py animate           # 한 바이트 교환을 에지 하나씩
python3 lab2-chip-select-and-mcp3008/spi_device_lab.py animate       # MCP3008 24클록, 10비트가 모이는 모습
python3 lab3-bus-choice-and-latency/bus_choice_lab.py animate        # 클록 K와 2K의 경주: 센서 읽기와 화면 전송
python3 lab4-pi-jetson-spi-setup/board_spi_lab.py animate            # xfer2() 한 번이 계층을 내려갔다 돌아온다
```

창을 닫으면 끝난다. 창이 없는 장비에서는 `--save figures/이름.gif`로 저장한다.

### 슬라이더 창으로 만져 보기 (`explore`)

```bash
python3 lab1-spi-signals-and-modes/spi_mode_lab.py explore           # 양쪽 모드·보낼 값·돌아올 값 → 파형과 받은 값
python3 lab2-chip-select-and-mcp3008/spi_device_lab.py explore       # 채널·전압·CS0·CS1·MISO 대기 레벨 → 받은 바이트
python3 lab3-bus-choice-and-latency/bus_choice_lab.py explore        # 클록·바이트·변환·소프트웨어 시간 → 지연 예산
python3 lab4-pi-jetson-spi-setup/board_spi_lab.py explore            # 보드·설정 단계·open 인자·모드·클록 → 막힌 계층
```

모니터 없이 SSH로 접속했거나 화면 백엔드가 없으면 다음 메시지가 나오고 종료 코드는 3이다.

```text
실행 환경: 화면 창을 띄울 수 없는 환경이다 (Matplotlib 백엔드 agg). explore --snapshot 파일.png 로 저장하거나 draw 명령을 쓴다
```

창이 뜨지 않으면 임의로 패키지를 설치하지 말고 강사에게 알린다.

### 그림 한눈에 보기 (`draw`)

```bash
python3 lab1-spi-signals-and-modes/spi_mode_lab.py draw all
python3 lab2-chip-select-and-mcp3008/spi_device_lab.py draw all
python3 lab3-bus-choice-and-latency/bus_choice_lab.py draw all
python3 lab4-pi-jetson-spi-setup/board_spi_lab.py draw all
```

그림 24장이 각 Lab 폴더의 `figures/`에 저장된다. 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, Matplotlib | `python3 -c "import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)"` | 1~4 |
| 화면 백엔드 (`explore`·`animate` 창을 쓸 때만) | `python3 -c "import matplotlib.pyplot as p; print(p.get_backend())"` → `agg`가 아니면 창을 띄울 수 있다 | 1~4 |
| 모듈 1 · 1차시 폴더 [`01-voltage-current-resistance`](../../01-noise-between-zero-and-one/01-voltage-current-resistance/) | 저장소에 함께 있는지 확인 | 1~4 점검기·그림 |
| 모듈 1 · 5차시 폴더 [`05-pwm-duty-signal-analysis`](../../01-noise-between-zero-and-one/05-pwm-duty-signal-analysis/) | 저장소에 함께 있는지 확인 | 1~4 `explore` |
| 모듈 2 · 1차시 폴더 [`01-clock-pll-timing`](../01-clock-pll-timing/) | 저장소에 함께 있는지 확인 | 1~4 `animate`·계산 |
| 모듈 2 · 4차시 폴더 [`04-uart-i2c-communication`](../04-uart-i2c-communication/) | 저장소에 함께 있는지 확인 | 3·4 |
| 1장 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../../../01-computing-foundations/03-code-has-physical-cost/01-python-control-flow/) | 모듈 1 · 1차시 점검기가 불러 쓴다 | 1~4 점검기 |

**검증한 환경:** Windows 11 PC의 Python 3.12.16, NumPy 2.5.5, Matplotlib 3.11.2 (Pillow 13.0.0). `explore`·`animate` 창은 같은 PC의 TkAgg 백엔드로 띄워 동작을 확인했다. **Raspberry Pi OS와 Jetson Linux에서는 아직 실행하지 않았다.** 이 차시는 시뮬레이션이라 장비 측정은 없다.

`import matplotlib`이 `ModuleNotFoundError`로 끝나면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../../01-computing-foundations/README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-spi-signals-and-modes -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-chip-select-and-mcp3008 -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-bus-choice-and-latency -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-pi-jetson-spi-setup -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. 테스트가 확인하는 것은 다음과 같다.
- 본문 숫자를 재현하는가
  - 06절: Mode 0~3의 CPOL·CPHA·읽는 에지
  - 10절: 1MHz 3바이트 24µs
  - 12·14절: 핀 표 (Raspberry Pi는 40핀 표와 맞는가)
  - 18절: `[1, 128, 0]`, `[0x00, 0x02, 0x34]` → 564
  - 23절: 500kHz → 1MHz에서 전체가 1% 미만으로 줄어드는가
- 같은 모드에서는 256가지 바이트 × 네 모드를 모두 바르게 주고받는가. 모드가 다르면 밀림·경계 읽기가 나오는가
- 8채널 × 여러 코드가 명령 → 응답 → 복원으로 돌아오는가. CS가 없거나 둘이면 대기 레벨·충돌이 나오는가
- 장치 파일이 설정 단계·보드에 따라 바뀌고, 가상 포트가 열기 전·닫은 뒤 호출을 거절하는가
- 슬라이더 창과 애니메이션을 화면 없이(Agg) 만들어, 값을 바꾸면 숫자가 함께 바뀌는가
- 점검기가 정답 예시는 모두 통과시키고, 일부러 틀린 변형은 잡아내는가
- 테스트 중에는 창을 띄우지 않는다

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 연결과 대화 | Lab 3 `compare`, worksheet 0번 |
| 02 UART·I²C를 떠올리기 | Lab 3 `compare`, `bus-comparison-table` |
| 03 네 가지 신호 | Lab 1 `signals`, `spi-four-signals` |
| 04 전이중 | Lab 1 `exchange`, `full-duplex-exchange`, `animate` |
| 05 클록과 에지, 1MHz | Lab 1 `mode0-waveform`, `wire-time`, `wire_time_microseconds` |
| 06 Mode 0~3 | Lab 1 `modes`, `four-modes`, `mismatch`, `mode-mismatch-matrix`, `explore`, `mode_settings`, `sample_edge` |
| 07 CS | Lab 2 `select`, `contention`, `chip-select-bus`, `miso-contention`, `explore` |
| 08 공통 주소가 없다 | Lab 2 `frames`, `device-defined-frames` |
| 09 UART·I²C·SPI 비교 | Lab 3 `compare`, `wires`, `same-data`, `bus-comparison-table`, `signal-wires-vs-devices`, `same-data-wire-time`, `spi_signal_wires` |
| 10 SPI가 빨라도 시스템은 느릴 수 있다 | Lab 1 `wire-time`, `wire-time-vs-clock`, Lab 3 `latency`, `latency-budget` |
| 11 빠른 신호의 물리적 제약 | Lab 4 `diagnose`(사례 D), worksheet 4번 |
| 12 Raspberry Pi 4 SPI0 핀 | Lab 4 `pins`, `pi-spi0-pins` |
| 13 Raspberry Pi에서 SPI 켜기 | Lab 4 `setup`, `setup-flow-pi-vs-jetson`, `parse_spidev_path` (명령은 실행하지 않음) |
| 14 Jetson Orin Nano J12 | Lab 4 `pins --board jetson-orin-nano`, `jetson-j12-spi-pins` |
| 15 Jetson-IO | Lab 4 `setup --board jetson-orin-nano`, `read --board jetson-orin-nano`, `find_spidev_path` (명령은 실행하지 않음) |
| 16 Python에서 SPI | Lab 4 `stack`, `python-to-pins-stack`, `animate` |
| 17 MCP3008 | Lab 2 `mcp3008`, `mcp3008-transaction` |
| 18 세 바이트 해석 | Lab 2 `mcp3008`, `decode`, `mcp3008-bit-assembly`, `animate`, `mcp3008_command`, `mcp3008_code`, `code_to_volts` |
| 19 Raspberry Pi 코드 | Lab 4 `read`, `SimulatedSpiPort`, `read_adc_code` (코드는 저장하지 않음, 실행하지 않음) |
| 20 세 종류의 번호 | Lab 4 `numbers`, `three-kinds-of-numbers` |
| 21 Edge AI 인터페이스 | Lab 3 `choose`, `throughput`, `edge-ai-interface-map`, `bandwidth-bound-transfer` |
| 22 장애 진단 | Lab 1 `mismatch`(C), Lab 2 `faults`, `all-ff-diagnosis`(B), Lab 4 `diagnose`, `spi-fault-diagnosis`, `explore` |
| 23 속도·지연·대역폭 | Lab 3 `latency`, `throughput`, `explore`, `animate`, `whole_read_speedup`, `frames_per_second_limit` |
| 24 Pi와 Jetson의 차이 | Lab 4 `boards`, `setup-flow-pi-vs-jetson`, `explore` |
| 25 자주 하는 오해 | worksheet 5번 Q3 |
| 26 개념 확인 | worksheet 5번 Q1 |
| 27 정리 | worksheet 5번 Q4 |

## 이전·다음 차시와의 연결

- **이전 차시 ["디바이스는 어떻게 대화하는가"](../04-uart-i2c-communication/README.md)** 의 UART 프레임과 I²C 주소·ACK·오버헤드가 Lab 3의 비교와 지연 계산으로 이어진다. Raspberry Pi 40핀 표도 Lab 4에서 다시 쓴다.
- **이전 차시 ["GPIO는 단순한 스위치가 아니다"](../02-gpio-pull-up-pull-down/README.md)** 의 풀업과 떠 있는 입력이 Lab 2의 MISO 대기 레벨로 이어진다.
- 본문의 다음 이야기는 MCU와 Linux 기반 보드의 역할 나누기다. 실물 Raspberry Pi·Jetson에 SPI 부품을 연결하는 실습은 별도의 실물 실습에서 한다.
