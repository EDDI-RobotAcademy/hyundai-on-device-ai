# Lab 4 · 빠르기만 하면 좋은가: 상승 시간, 오버헤드, 센서 주기, 핀 번호, 센서 → Pi → ESP32

**본문 11, 18~20, 23, 24, 26, 28, 29절 · 1시수**

400kHz I²C가 초당 400,000비트의 센서 값을 주지는 않는다(본문 23절). 다음 세 가지가 실제 속도를 정한다.
- **선의 전기적 성질**: 풀업과 배선 정전용량이 SCL이 올라가는 시간을 정한다.
- **프로토콜의 오버헤드**: 주소·ACK·START/STOP도 시간을 쓴다.
- **센서의 측정 주기**: 센서가 새 값을 만드는 간격보다 자주 읽어도 새 값은 늘지 않는다.

이 Lab에서 하는 것:
- 풀업 R과 정전용량 C로 상승 시간을 계산하고, 100kHz·400kHz에서 HIGH에 닿는지 본다.
- 버스 비트 중 데이터의 비율과 몇 Hz까지 읽을 수 있는지 계산한다.
- 본문 26절 구성(MPU-6050 → Raspberry Pi → ESP32 → PWM)의 시간 예산을 나눠 본다.
- Raspberry Pi 4의 BCM 번호와 물리 핀 번호를 구분하고, 받은 두 바이트를 바르게 해석한다.

**시뮬레이션 전용**이다. I²C·UART·GPIO·센서에 접근하지 않는다.

## 숫자의 출처

- 다음은 **본문 값**이다.
  - 100kHz(Standard-mode)·400kHz(Fast-mode) (본문 18절)
  - 센서 100Hz → 10ms (본문 23절)
  - Raspberry Pi 4 핀: 3.3V 1번, SDA1 GPIO2 3번, SCL1 GPIO3 5번, GND 6번, TXD GPIO14 8번, RXD GPIO15 10번 (본문 20절)
- 다음은 **I²C 규격(NXP UM10204)에서 가져온 값**이다. 수업 전에 원문으로 확인한다.
  - 상승 시간(30%→70%) 한계: Standard-mode 1000ns, Fast-mode 300ns
  - HIGH 판정 0.7 VDD
  - LOW 출력 0.4V에서 3mA
- 다음은 **데이터시트로 확인할 값**이다.
  - MPU-6050의 14바이트 연속 읽기(가속도 6 + 온도 2 + 자이로 6)
  - ±2g 설정에서 16384 LSB/g
  - 데이터 레지스터는 높은 바이트가 먼저
  - Raspberry Pi 4 40핀 헤더의 나머지 핀(공식 핀아웃 문서)
- 다음은 **설명용 가정**이다.
  - 풀업·정전용량 조합(10kΩ·200pF, 4.7kΩ·100pF, 2.2kΩ·100pF)
  - 모듈 풀업 10kΩ 두 개
  - START·Sr·STOP을 각각 1비트 시간으로 센 것. 클록 늘이기·바이트 사이 쉼은 넣지 않았다.
  - 센서 FIFO 1024바이트
  - 판단 1ms, ESP32 해석 0.2ms
  - 명령 `FAN:75\n`, ESP32 PWM 1kHz
- 상승 모델은 장치가 선을 놓는 순간 0V에서 RC로 충전한다고 본다. 하강은 즉시로 보고 SCL 듀티는 50%로 단순화했다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `bus_timing_lab.py` | `rise-time`, `pull-up`, `overhead`, `rate`, `system`, `pins`, `interpret` 계산. `explore`: 풀업·정전용량·클록 슬라이더 창. `animate`: 온도 변화 → PWM까지의 단계. `draw`: 그림 6개 |
| `bus_exercises.py` | **연습 문제** (학습자가 작성): 상승 시간, 읽기 비트 수, 부호 있는 16비트 |
| `check_bus_exercises.py` | 연습 문제 점검기 |
| `test_bus_timing_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 bus_timing_lab.py rise-time
python3 bus_timing_lab.py pull-up
python3 bus_timing_lab.py overhead
python3 bus_timing_lab.py rate
python3 bus_timing_lab.py system
python3 bus_timing_lab.py pins
python3 bus_timing_lab.py interpret
python3 bus_timing_lab.py interpret --high 0xC0 --low 0x00
```

| 명령 | 핵심 결과 |
| --- | --- |
| `rise-time` | 10kΩ·200pF: t_r 1.695µs. 100kHz에서는 0.7 VDD에 닿지만 한계 1µs를 넘고, 400kHz에서는 HIGH 구간 1.25µs 안에 닿지 못한다. 4.7kΩ·100pF: 398.2ns로 100kHz는 한계 안, 400kHz 한계 300ns는 초과. 2.2kΩ·100pF: 186.4ns로 둘 다 한계 안 |
| `pull-up` | 100pF에서 아래 한계 967Ω, 위 한계 100kHz 11.8kΩ·400kHz 3.54kΩ. 모듈 10kΩ 두 개가 병렬이면 5kΩ |
| `overhead` | WHO_AM_I 1바이트: 39비트 중 데이터 8(20.5%). MPU 14바이트: 156비트 중 112(71.8%). UART `FAN:75\n`: 70비트 중 56(80.0%). 14바이트 읽기는 100kHz 1.56ms, 400kHz 390µs |
| `rate` | 14바이트를 1000Hz로 읽으면 100kHz 버스 사용률 156%로 따라가지 못하고, 400kHz는 39%. 센서는 100Hz라 1000Hz로 읽어도 새 값은 10%다. 센서가 1000Hz로 만들고 100kHz로 모두 가져와야 하면 초당 359개씩 쌓여 FIFO(가정)가 0.20초 만에 넘친다 |
| `system` | I²C 400kHz + UART 115200: 최소 2.198ms, 최대 13.2ms. I²C 100kHz + UART 9600: 최소 10.05ms, 최대 21.05ms. 빠른 구성에서는 '다음 샘플까지 기다림' 10ms가 가장 크다 |
| `pins` | GPIO2 → 물리 핀 3, GPIO3 → 5, GPIO14 → 8, GPIO15 → 10. 물리 핀 2는 5V다 |
| `interpret` | 0x40 0x00: 16384 → +1.0000g. 순서를 바꾸면 64 → +0.0039g |
| `interpret --high 0xC0 --low 0x00` | 부호 있음 −16384 → −1g. 부호 없이 읽으면 49152 → +3g |

## 2. 슬라이더 창 (`explore`)

```bash
python3 bus_timing_lab.py explore
python3 bus_timing_lab.py explore --snapshot figures/rise-explore.png
```

- 왼쪽: SCL 파형(점선 = 이상적인 사각파, 파선 = 0.3·0.7 VDD)
- 오른쪽 칸: t_r, HIGH 구간, 0.7 VDD까지 걸리는 시간, 규격 한계, 이 C에서의 풀업 범위

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (4.7kΩ, 100pF, 400kHz) | t_r 398ns, `Reaches HIGH`, Fm 한계 `over` |
| Pull-up 2.2 | t_r 186ns, Sm·Fm 모두 `OK` |
| Pull-up 10, capacitance 200 | `NEVER reaches HIGH`. 400kHz 위 한계가 1.77kΩ으로 내려간다 |
| 위 상태에서 clock 100 | HIGH 구간 5000ns라 닿기는 하지만 Sm 한계 `over` |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 bus_timing_lab.py animate
python3 bus_timing_lab.py animate --i2c-kilohertz 100 --uart-baud 9600 --save figures/system-slow.gif
```

온도가 바뀐 순간부터 단계별 막대가 차례로 찬다: 센서 샘플 대기 → I²C 읽기 → 판단 → UART 명령 → ESP32 해석 → 다음 PWM 주기.
- 기본값(400kHz, 115200)은 `total 9 ms`
- 100kHz·9600은 `total 17 ms`

샘플 대기 6.5ms는 이 예의 가정이다.

## 4. 그림 (`draw`)

```bash
python3 bus_timing_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `rise-time-comparison` | 18 | 세 조합의 SCL을 100kHz·400kHz에서 비교, 0.7 VDD선 |
| `pull-up-window` | 11, 18 | 정전용량별 풀업의 아래·위 한계, 병렬 모듈 풀업 |
| `protocol-overhead` | 23 | 데이터·시작/끝·주소·ACK 비트의 비율 |
| `bus-utilization` | 23 | 읽기 횟수별 버스 사용률, 센서 100Hz선 |
| `system-latency-budget` | 26 | 두 구성의 최악 시간 예산을 단계별로 |
| `pi-header-pins` | 20 | 40핀 헤더에서 본문 20절 핀 강조, GPIO2 ≠ 물리 핀 2 |

## 5. 연습 문제

```bash
python3 check_bus_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `rise_time_ns` | 10 | ln(0.7/0.3) × R × C. pF·ns 단위 변환. 상수를 반올림하면 점검기가 다르다고 한다 |
| `i2c_read_bits` | 10 | 이 Lab의 모델: 1바이트 39비트, 14바이트 156비트 |
| `combine_signed_16` | 10 | 높은 바이트 먼저, 2의 보수. 0x80 0x00은 −32768 |

## 안전 메모 (다음 실물 실습)

- 센서 모듈의 풀업이 어느 전압(3.3V/5V)에 연결되어 있는지 먼저 확인한다. Raspberry Pi 핀에 5V 풀업을 연결하지 않는다.
- 핀을 꽂기 전에 물리 핀 번호를 다시 센다. 물리 핀 2·4는 5V다.

## 생각해 볼 것

- `system`의 빠른 구성에서 가장 큰 몫은 통신이 아니라 샘플 대기였다. 지연을 줄이려면 무엇을 바꿔야 하는가?
- I²C 센서 네 개를 연결할 때 필요한 신호선 수를 본문 10절의 버스 방식으로 센다. 그 핀들을 `pi-header-pins` 그림에서 찾는다.
