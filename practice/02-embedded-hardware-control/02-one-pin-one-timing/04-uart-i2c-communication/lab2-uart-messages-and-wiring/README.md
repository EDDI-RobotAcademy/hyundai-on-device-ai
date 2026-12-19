# Lab 2 · UART는 바이트만 나른다: 메시지 경계, 체크섬, 수신 버퍼, 배선·전압 진단

**본문 01, 03, 07~09, 24, 27절 · 1시수**

UART 하드웨어는 `4F 4B 0A`가 "OK"인지, 줄바꿈이 메시지 끝인지 모른다(본문 07절).
- 메시지의 경계와 내용 확인은 **프로그램이 정한 규칙**이 맡는다.
- 바이트가 도착하는지는 **배선·전압·설정**이 정한다.

이 Lab에서 하는 것:
- 같은 바이트를 여러 규칙으로 읽어 본다.
- `read()` 조각을 줄바꿈으로 메시지로 되돌린다.
- 비트 하나가 바뀐 메시지를 체크섬으로 잡는다.
- 수신 버퍼가 넘치는 순간을 본다.
- 본문 09·24절의 증상을 진단 순서대로 좁힌다.

**시뮬레이션 전용**이다. 시리얼 포트·GPIO에 접근하지 않는다. 위험한 전압(5V, RS-232)은 "연결하지 않는다"로만 다루고 시뮬레이션하지 않는다.

## 숫자의 출처

- 다음은 **본문 값**이다.
  - `b"OK\n"` → `4F 4B 0A` (본문 07절)
  - 3.3V GPIO UART, 5V 논리 UART, RS-232, USB가 서로 다른 전기 규격이라는 것 (본문 08절)
  - 본문 09절 증상 표, 본문 24절 진단 순서(전원 → 배선 → 전압 → 설정 → 응답 → 해석)
- 다음은 **설명용 가정**이다. 특정 칩·OS의 사양이 아니다.
  - 패킷 형식: 시작 바이트 0xAA, 길이, 내용, 합계 체크섬
  - 수신 버퍼 128바이트, 10ms마다 읽기, 100ms부터 40ms 동안 읽지 못함
  - 줄바꿈 없이 32바이트를 넘으면 버리는 상한
  - 바이트 순서 사례의 형식(24.5°C를 0.1°C 단위 정수 245로 보냄)
- RS-232 전압 범위(약 ±3~15V, 논리 1이 음전압)는 대표값이다. 실제 값은 규격·장치 문서로 확인한다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `uart_message_lab.py` | `bytes`, `framing`, `corrupt`, `overrun`, `wiring` 계산. `explore`: 수신 버퍼 슬라이더 창. `animate`: 바이트가 버퍼에 쌓이고 줄 단위로 읽히는 모습. `draw`: 그림 6개 |
| `message_exercises.py` | **연습 문제** (학습자가 작성): 16진수 표기, 줄바꿈으로 나누기, 합계 체크섬 |
| `check_message_exercises.py` | 연습 문제 점검기 |
| `test_uart_message_lab.py` | 도구 테스트 |

Lab 1의 `uart_frame_lab.py`(프레임·수신기 모델)를 불러 쓴다.

## 1. 계산

```bash
python3 uart_message_lab.py bytes
python3 uart_message_lab.py framing
python3 uart_message_lab.py corrupt
python3 uart_message_lab.py overrun
python3 uart_message_lab.py overrun --baud 9600
python3 uart_message_lab.py wiring
```

| 명령 | 핵심 결과 |
| --- | --- |
| `bytes` | `4F 4B 0A`. ASCII로는 `'OK\n'`, 10진수로는 `[79, 75, 10]`. 앞 2바이트를 16비트 정수로 읽으면 20299 또는 19279. 의미는 프로그램이 정한다 |
| `framing` | 구분자가 없으면 `read()` 조각이 `'TEMP:24'`, `'.5TEM'`처럼 잘린다. 줄바꿈이 있으면 `['TEMP:24.5', 'TEMP:24.6', 'TEMP:24.7']`로 되돌린다 |
| `corrupt` | `'2'→'6'` 비트 하나: 줄바꿈 규칙은 `'TEMP:64.5'`를 그대로 받고, 체크섬 패킷은 `bad checksum`. `'2'→'6'`과 `'5'→'1'`이 같이 바뀌면 합이 같아 체크섬도 놓친다(`'TEMP:64.1'`) |
| `overrun` | 115200 baud, 버퍼 128바이트, 10ms마다 읽기: 평소 최대 116/128로 손실 0. 40ms 동안 못 읽으면 448바이트를 잃는다(3455바이트 중) |
| `overrun --baud 9600` | 같은 멈춤에도 최대 48/128, 손실 0. 속도가 빠를수록 멈춤에 약하다 |
| `wiring` | 가상 사례 9개를 본문 24절 순서로 진단한다. 각 사례가 처음 실패하는 단계와 수신 쪽에서 보이는 것을 출력한다 |

`wiring`에서 처음 실패하는 단계:

| 사례 | 처음 실패 | 수신 쪽 |
| --- | --- | --- |
| `sender-off` | 1 전원 | 아무 바이트도 들어오지 않는다 |
| `tx-to-tx` | 2 배선 | 아무 바이트도 들어오지 않는다 |
| `ground-missing` | 2 배선 | 예측할 수 없다(시뮬레이션하지 않음) |
| `five-volt`, `rs-232` | 3 전압 | 연결하지 않는다(시뮬레이션하지 않음) |
| `baud-mismatch` (9600 → 115200) | 4 설정 | 10바이트가 0x00 34개로 보인다 |
| `baud-mismatch-small` (115200 → 124800) | 4 설정 | 10바이트가 다른 10바이트로 깨진다 |
| `byte-order` | 6 해석 | `F5 00`이 도착하지만 6272°C로 읽힌다 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 uart_message_lab.py explore
python3 uart_message_lab.py explore --snapshot figures/buffer-explore.png
```

- 위: 수신 버퍼에 쌓인 바이트(점선 = 버퍼 크기, 회색 = 읽지 못하는 구간)
- 아래: 잃은 바이트의 누적

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (115200, 10ms, 멈춤 40ms, 128B) | `Lost 448 B` |
| One stall 0 | `Peak 116 B`, `Lost 0 B` |
| Stall 0, reads every 20ms | 한 번에 230.4바이트가 쌓여 128바이트를 넘는다: `Lost 1535 B` |
| Buffer 512 | 멈춤 동안 461바이트가 와도 512에 가까워 `Lost 64 B`로 줄어든다 |
| Baud 9600 | `Peak 48 B`, `Lost 0 B` |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 uart_message_lab.py animate
python3 uart_message_lab.py animate --buffer-bytes 64 --save figures/buffer-64.gif
```

- 9600 baud로 `TEMP:..\n` 메시지가 계속 들어온다. 80~110ms에는 프로그램이 읽지 못한다.
- 위: 도착한 바이트(빨강 = 버퍼가 가득 차서 잃음)와 읽은 시각(▼)
- 가운데: 16바이트 버퍼 칸
- 아래: 줄바꿈으로 나눈 메시지와 깨진 메시지
- 기본값 끝에서 `lost 22`, 깨진 줄 `TEM25.5`. `--buffer-bytes 64`면 `lost 0`

## 4. 그림 (`draw`)

```bash
python3 uart_message_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `bytes-vs-meaning` | 05, 07 | `OK\n`의 글자·바이트·비트와 115200 baud 실제 파형 |
| `message-framing` | 07, 09 | `read()` 조각과 줄바꿈으로 나눈 메시지, 구분자가 없을 때 |
| `checksum-catches-flip` | 07, 09 | 비트가 바뀐 세 경우: 줄바꿈 규칙과 체크섬 패킷의 판정 |
| `receive-buffer-overrun` | 09 | 9600·115200 baud에서 40ms 멈춤 동안의 버퍼 채움과 손실 |
| `uart-wiring-cases` | 03, 09, 24 | 가상 사례 9개의 연결 그림과 처음 실패한 단계 |
| `signal-levels` | 08 | 3.3V·5V·RS-232 신호 범위와 Raspberry Pi GPIO 3.3V |

## 5. 연습 문제

```bash
python3 check_message_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `hex_text` | 10 | 두 자리 대문자, 공백으로 구분. bytes가 아니면 거절 |
| `split_lines` | 10 | 완성된 메시지와 아직 줄바꿈이 오지 않은 나머지를 함께 돌려준다 |
| `checksum8` | 10 | 합의 아래 8비트. 두 비트가 바뀌어도 같은 값이 나오는 사례가 있다 |

## 안전 메모 (다음 실물 실습)

- Raspberry Pi의 GPIO는 3.3V 논리다. 5V 신호나 RS-232 신호를 RX에 직접 연결하지 않는다(본문 08절).
- 따로 전원을 받는 보드끼리 VCC를 무조건 연결하지 않는다. 공통 GND만 확인한다(본문 03절).
- USB-시리얼 변환기는 출력 전압(3.3V/5V)을 먼저 확인한다.

## 생각해 볼 것

- 체크섬이 맞았다는 것과 센서 값이 맞다는 것은 어떻게 다른가(본문 24, 29절)?
- UART에는 필수 ACK가 없다(본문 09절). 상대가 받았는지 확인하려면 메시지 규칙에 무엇을 넣어야 하는가?
