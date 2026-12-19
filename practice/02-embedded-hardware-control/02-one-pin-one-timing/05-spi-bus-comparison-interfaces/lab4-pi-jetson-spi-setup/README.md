# Lab 4 · 같은 40핀, 다른 설정: Raspberry Pi 4와 Jetson Orin Nano의 SPI

**본문 12~16, 19, 20, 22, 24, 25절 · 1시수**

Raspberry Pi 4와 Jetson Orin Nano Developer Kit은 SPI0 신호를 **같은 물리 핀 위치(19·21·23·24·26)**에 둔다. 하지만 SPI를 켜는 방법, Linux가 보여 주는 장치 파일 이름은 같다고 보장되지 않는다(본문 14, 15, 24절).

이 Lab에서 하는 것:
- 두 보드의 SPI0 핀을 그리고, 물리 핀·BCM GPIO·Linux 버스·장치 채널 번호를 구분한다(본문 20절).
- 활성화 → 재부팅 → `ls -l /dev/spidev*`의 가상 결과를 본다.
- `xfer2()` 한 번이 Python에서 핀까지 내려갔다가 돌아오는 계층을 따라간다(본문 16절).
- 가상 SPI 포트로 본문 19절의 흐름(`open` → `xfer2` → 코드)을 장치 없이 재현하고, 본문 22절의 장애를 하나씩 만들어 본다.

**시뮬레이션 전용**이다.
- SPI 장치 파일·GPIO·MCP3008에 접근하지 않는다.
- `raspi-config`, `jetson-io.py`, `apt` 명령과 본문 19절 코드는 이 저장소에 넣지 않았고 실행하지 않았다.
- `SimulatedSpiPort`는 `spidev`가 아니다. 이름만 비슷하게 맞춘 연습용 객체다.

## 숫자의 출처

- 다음은 **본문 값**이다. 실제 배선 전에는 공식 문서로 다시 확인한다.
  - Raspberry Pi 4 SPI0: 19 MOSI(GPIO10), 21 MISO(GPIO9), 23 SCLK(GPIO11), 24 CE0(GPIO8), 26 CE1(GPIO7), GND 예: 6
  - Jetson Orin Nano Developer Kit J12: 19 SPI0_MOSI, 21 SPI0_MISO, 23 SPI0_SCK, 24 SPI0_CS0*, 26 SPI0_CS1*, GND 예: 6. 3.3V 신호
  - Raspberry Pi에서 보통 보이는 `/dev/spidev0.0`, `/dev/spidev0.1`
  - 본문 19절의 `open(0, 0)`, 500kHz, Mode 0. `ADC 코드: 564`는 예시 형식이다.
- 다른 J12 핀은 그리지 않았다. NVIDIA 핀아웃 문서로 확인한다.
- Raspberry Pi의 나머지 40핀 이름은 E2-04 Lab 4의 핀 표를 다시 쓴다(공식 핀아웃 문서로 확인).
- 다음은 **설명용 가정**이다.
  - Jetson에서 SPI를 켠 뒤 보이는 버스 번호를 1로 둔다(`--jetson-bus`로 바꿀 수 있다). 실제 번호는 보드·JetPack·Device Tree에 따라 다르므로 `ls -l /dev/spidev*`로 확인한다.
  - 설정 저장 뒤 재부팅 전에는 장치 파일이 보이지 않는다고 본다.
  - CE1에는 MCP3008이 아닌 디스플레이가 있다고 본다(Lab 2와 같은 버스).
  - 최대 클록을 넘으면 '한 비트 늦게 읽는다'로 표현한다. 실제 증상은 배선·전압·장치에 따라 다르다.
- 다음은 **MCP3008 데이터시트로 확인할 값**이다.
  - 지원 SPI 모드 0과 3
  - 최대 클록(VDD 2.7V에서 1.35MHz로 가정, 전원 전압마다 다르다)
  - 응답의 널 비트(세 바이트 중 rx[1]의 비트 2)가 0이라는 점

## 파일

| 파일 | 역할 |
| --- | --- |
| `board_spi_lab.py` | `pins`, `numbers`, `setup`, `stack`, `read`, `diagnose`, `boards` 계산. `explore`: 보드·설정 단계·여는 버스·CS·모드·클록 슬라이더 창. `animate`: `xfer2()` 한 번의 여정. `draw`: 그림 6개 |
| `board_exercises.py` | **연습 문제** (학습자가 작성): 장치 파일 이름 해석, 장치 파일 찾기, 포트로 MCP3008 읽기 |
| `check_board_exercises.py` | 연습 문제 점검기 (가상 포트 포함) |
| `test_board_spi_lab.py` | 도구 테스트 |

Lab 2의 가상 MCP3008과 E2-04 Lab 4의 핀 표를 불러 쓴다. 저장소 구조를 그대로 둔다.

## 1. 계산

```bash
python3 board_spi_lab.py pins
python3 board_spi_lab.py pins --board jetson-orin-nano
python3 board_spi_lab.py numbers
python3 board_spi_lab.py setup --progress enabled
python3 board_spi_lab.py setup --board jetson-orin-nano
python3 board_spi_lab.py stack
python3 board_spi_lab.py read
python3 board_spi_lab.py read --board jetson-orin-nano
python3 board_spi_lab.py diagnose
python3 board_spi_lab.py boards
```

| 명령 | 핵심 결과 |
| --- | --- |
| `pins` | 물리 핀 19 = GPIO10. BCM GPIO19는 물리 핀 35 |
| `pins --board jetson-orin-nano` | 같은 위치, 다른 표기(SPI0_MOSI 등). 3.3V 신호 |
| `numbers` | 물리 핀 19, `/dev/spidev0.0` → `open(0, 0)`, MCP3008 채널 0 → `[1, 128, 0]` |
| `setup --progress enabled` | 재부팅 전: `No such file or directory` |
| `setup --board jetson-orin-nano` | `/dev/spidev1.0 /dev/spidev1.1`(가정한 버스 번호) |
| `read` | `xfer2([1, 128, 0]) → [0, 2, 52]`, `ADC 코드: 564` |
| `read --board jetson-orin-nano` | Pi 코드의 `open(0, 0)`이 실패한다. `--bus 1`이면 564 |
| `read --chip-select 1` | `FF FF FF`: 널 비트가 1이라 MCP3008의 응답이 아니다 |
| `read --mode 2` | 값은 564지만 `timing-unreliable` |
| `read --speed-hertz 4e6` | `80 01 1A`, 한 비트씩 밀린 값 |
| `diagnose` | 사례 A, A′, B, C, D와 5V: 증상, 계층, 확인할 것, 가상 재현 |
| `boards` | 본문 24절 비교표 |
| `read --channel 9` | 종료 코드 2 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 board_spi_lab.py explore
python3 board_spi_lab.py explore --board-number 1 --snapshot figures/jetson-open-fails.png
```

- 위: Python에서 MCP3008까지의 계층. 초록 = 통과, 빨강 = 문제가 생긴 계층
- 아래: `xfer2()`가 돌려준 세 바이트
- 오른쪽 칸: 보드, 설정 단계, 가상 `ls` 결과, `open()` 인자, 모드·클록, 결과

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 | `Result: code 564` |
| Board 1 | `open() failed`: `/dev/spidev0.0`이 없다 |
| Board 1에서 open(bus, ...) 1 | 다시 564. 번호는 목록에서 찾는다 |
| Setup 1 | 설정은 했지만 재부팅 전: 장치 파일이 없다 |
| open(..., cs) 1 | `not an MCP3008 reply` |
| spi.mode 1 또는 2, max_speed_hz 2000 | `unreliable`: 어느 계층이 빨강인가? |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 board_spi_lab.py animate
python3 board_spi_lab.py animate --board-number 1 --save figures/jetson-xfer2.gif
```

요청이 계층을 내려가고(노란 칸), SPI 컨트롤러가 24클록 동안 MOSI·MISO 비트를 옮긴 뒤, 받은 바이트가 다시 올라온다. 끝에서 `ADC code: 564`. Jetson은 가정한 버스 번호로 연다.

## 4. 그림 (`draw`)

```bash
python3 board_spi_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `pi-spi0-pins` | 12 | Raspberry Pi 4 40핀에서 SPI0 다섯 핀과 GND |
| `jetson-j12-spi-pins` | 14 | Jetson J12의 같은 위치(본문에 나온 핀만) |
| `three-kinds-of-numbers` | 20 | 세 계층의 '0번' |
| `setup-flow-pi-vs-jetson` | 13, 15 | raspi-config와 jetson-io의 흐름, 장치 파일 |
| `python-to-pins-stack` | 16 | `xfer2()` 아래의 계층 |
| `spi-fault-diagnosis` | 22 | 사례별로 먼저 볼 계층과 가상 재현 |

## 5. 연습 문제

```bash
python3 check_board_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `parse_spidev_path` | 10 | `/dev/spidevB.C` → `(B, C)`. 형식이 다르면 거절 |
| `find_spidev_path` | 10 | 목록에 없으면 `FileNotFoundError`. `spidev10`과 `spidev1`을 구분 |
| `read_adc_code` | 10 | 명령 → `xfer2` → 널 비트 확인 → 코드. 점검기의 가상 포트로만 확인한다 |

## 생각해 볼 것

- 실물 실습에서 Jetson의 `ls -l /dev/spidev*` 결과를 받았다. `find_spidev_path`를 어떻게 쓰면 Pi 코드를 버스 번호만 바꿔 재사용할 수 있는가?
- `read_adc_code`가 널 비트를 확인해도 잡지 못하는 장애는 무엇인가? (`diagnose`의 사례 C·D를 근거로)
