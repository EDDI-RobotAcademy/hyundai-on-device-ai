# Lab 3 · 빠른 버스가 곧 빠른 시스템은 아니다: 버스 비교, 신호선, 지연 예산, 처리량

**본문 01, 09, 10, 21, 23, 25절 · 1시수**

UART·I²C·SPI는 한 기술의 느린 판과 빠른 판이 아니라 **서로 다른 설계 선택**이다(본문 09, 27절).
- 장치가 늘면 필요한 선의 수가 다르게 는다.
- 클록이 빨라도 전체 시스템이 빨라진다는 보장은 없다(본문 10, 23절).

이 Lab에서 하는 것:
- 본문 09절 비교표를 보고, 장치 수에 따라 신호선이 몇 개 필요한지 센다.
- 같은 바이트를 UART·I²C·SPI로 옮기는 선 위 시간을 비교한다.
- 센서 한 번 읽기를 단계별로 나누어, SPI 클록을 두 배로 올렸을 때 전체가 얼마나 줄어드는지 계산한다(본문 23절).
- 화면처럼 큰 데이터를 계속 옮기면 결과가 어떻게 달라지는지 비교한다.

**시뮬레이션 전용**이다. 모든 시간은 계산값이며 실제 Raspberry Pi나 Jetson에서 잰 값이 아니다(본문 10, 23절).

## 숫자의 출처

- 다음은 **본문 값**이다.
  - 1MHz에서 3바이트 24µs(본문 10절)
  - 센서 변환 10ms 대 SPI 전송 0.05ms(본문 23절의 교육용 가상 예시). 이 Lab은 본문 19절의 500kHz로 3바이트 = 0.048ms를 쓴다.
  - 09절 비교표, 21절 장치별 인터페이스 표, 25절 오해
- 다음은 **앞 차시 모델**이다(E2-04 Lab 4 `bus_timing_lab.py`).
  - UART 8N1: 바이트마다 10비트
  - I²C 레지스터 읽기: START·주소·레지스터·ACK·Sr·STOP을 포함한 비트 수
- 다음은 **설명용 가정**이다.
  - 운영체제 요청 0.1ms, 트랜잭션 시작·종료 0.02ms, 계산·기록 0.2ms
  - UART 115200 baud, I²C 400kHz, 최대 클록이 100kHz인 느린 SPI 주변장치
  - 240×240 RGB565 디스플레이(한 화면 115,200바이트), 640×480 RAW10 30fps 카메라
  - 신호선 수는 컨트롤러 쪽 신호선만 센다(GND·전원 제외). UART는 장치마다 따로 연결하는 점대점으로 본다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `bus_choice_lab.py` | `compare`, `wires`, `same-data`, `latency`, `throughput`, `choose` 계산. `explore`: SPI 클록·바이트 수·변환 시간·소프트웨어 시간 슬라이더 창. `animate`: 클록 K와 2K의 경주. `draw`: 그림 6개 |
| `choice_exercises.py` | **연습 문제** (학습자가 작성): SPI 신호선 수, 전체 배율, 화면 전송 상한 |
| `check_choice_exercises.py` | 연습 문제 점검기 |
| `test_bus_choice_lab.py` | 도구 테스트 |

E2-04 Lab 4(`../../04-uart-i2c-communication/lab4-bus-speed-and-system/`)의 계산을 불러 쓴다. 저장소 구조를 그대로 둔다.

## 1. 계산

```bash
python3 bus_choice_lab.py compare
python3 bus_choice_lab.py wires
python3 bus_choice_lab.py same-data
python3 bus_choice_lab.py latency
python3 bus_choice_lab.py throughput
python3 bus_choice_lab.py choose
```

| 명령 | 핵심 결과 |
| --- | --- |
| `compare` | 클록·신호선·장치 구분·ACK·전이중·연결 규모·대표 활용 |
| `wires` | 장치 8개: UART 16(포트 8개), I²C 2, SPI 11 |
| `same-data` | 3바이트: UART 260.4µs, I²C 142.5µs(57비트), SPI 1MHz 24µs, SPI 100kHz 240µs |
| `latency` | 500kHz 10.37ms → 1MHz 10.34ms: **0.23%** 줄어든다. 변환 10ms가 96% 이상 |
| `latency --spi-hertz 8e6` | 클록을 아무리 올려도 10.32ms 아래로는 내려가지 않는다 |
| `throughput` | 한 화면: 1MHz 921.6ms, 8MHz 115.2ms, 32MHz 28.8ms. 카메라(가정)는 92.16Mbit/s |
| `choose` | 로그 UART/USB 시리얼, MPU-6050 I²C, MCP3008 SPI, LCD SPI, Camera Module V2 CSI, 웹캠 USB |
| `wires --devices 0` | 종료 코드 2 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 bus_choice_lab.py explore
python3 bus_choice_lab.py explore --conversion-milliseconds 0 --software-milliseconds 0 --snapshot figures/wire-only.png
```

- 위: 지금 클록과 두 배 클록에서 한 번 읽기의 단계별 막대(회색 변환, 파랑 소프트웨어, 주황 SPI)
- 아래: 클록에 따른 전체 시간(검정)과 선 위 시간(주황)
- 오른쪽 칸: 선 위 시간, 전체 시간, 선 위 시간 비율, 클록 두 배의 효과, 가장 긴 단계

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 | `whole read 0.23 % shorter`, 병목 `sensor conversion` |
| Sensor conversion 0, Software overhead 0 | `whole read 50.00 % shorter`: 이제 버스만 남았다 |
| Bytes per read 64, SPI clock 100 | 병목이 SPI로 바뀌는 조건을 찾는다 |
| Software overhead만 2로 | 운영체제·계산 시간이 SPI보다 큰 경우 |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 bus_choice_lab.py animate
python3 bus_choice_lab.py animate --clock-kilohertz 1000 --save figures/clock-race.gif
```

두 경주를 함께 본다.
- 위: 센서 한 번 읽기(3바이트). 두 막대가 거의 동시에 끝난다.
- 아래: 화면 한 장(115,200바이트, 가정). 두 배 클록이 절반 시간에 끝난다.

두 패널은 시간 축이 다르다. 상태 줄에 각 패널이 실제보다 몇 배 느리게 재생되는지 나온다.

## 4. 그림 (`draw`)

```bash
python3 bus_choice_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `bus-comparison-table` | 09 | 본문 비교표 |
| `signal-wires-vs-devices` | 09 | 장치 수에 따른 신호선 수 |
| `same-data-wire-time` | 09, 10 | 3바이트·14바이트, 버스별 선 위 시간 |
| `latency-budget` | 10, 23 | 500kHz·1MHz·8MHz의 단계별 지연과 확대 그림 |
| `bandwidth-bound-transfer` | 21, 23 | 센서 읽기(평평함)와 화면 전송(클록에 반비례) |
| `edge-ai-interface-map` | 21 | 소형 Edge AI 장치의 부품별 인터페이스 |

## 5. 연습 문제

```bash
python3 check_choice_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `spi_signal_wires` | 10 | 공유 세 선 + 장치마다 CS |
| `whole_read_speedup` | 10 | 클록 배율은 선 위 시간에만 적용된다 |
| `frames_per_second_limit` | 10 | 클록 ÷ (바이트 × 8) |

## 생각해 볼 것

- 본문 25절 "SPI 클록을 올리면 전체 AI FPS도 비례해서 오른다"를 `latency`와 `throughput`의 결과로 반박하거나 조건을 붙여 본다.
- `same-data`에서 SPI 100kHz가 UART 115200보다 빠른가 느린가? '가장 빠른 버스'라는 말에는 무엇이 빠져 있는가?
