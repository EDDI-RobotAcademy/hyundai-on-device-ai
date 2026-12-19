# Lab 1 · UART 한 문자는 선 위에서 어떻게 보이는가: 8N1 프레임, Baud Rate, 수신기의 샘플링

**본문 02, 04~06, 09, 25, 27절 · 1시수**

`uart.write(b"A")`를 부르면 선에는 글자 `A`가 아니라 시간에 따른 HIGH·LOW 10개가 지나간다.
수신기는 클록선 없이 **자기 시계로** 그 HIGH·LOW를 읽는다. 그래서 양쪽 속도가 맞아야 한다.

이 Lab에서 하는 것:
- 문자 → 바이트 값 → 선 위의 비트 순서(시작 비트, LSB부터 데이터, 정지 비트)를 만든다(본문 05절).
- 9600·115200 baud의 비트 시간과 이상적 최대 바이트/초를 계산한다(본문 06절).
- 수신기 모델로 Baud가 어긋났을 때 무엇을 읽는지 본다(본문 09절 "글자가 깨짐").

**시뮬레이션 전용**이다. 시리얼 포트·GPIO에 접근하지 않는다.

## 숫자의 출처

- 다음은 **본문 값** 그대로다.
  - 문자 `A` = 0x41 = `01000001`, LSB부터 `1 0 0 0 0 0 1 0` (본문 05절)
  - 9600 baud: 1비트 약 104.17µs, 약 960 Byte/s. 115200 baud: 약 8.68µs, 약 11,520 Byte/s (본문 06절)
  - 메시지 `TEMP:24.5\n` (본문 21절 예시 ③의 가상 메시지. 코드는 저장하지 않았다)
- 다음은 **이 Lab의 수신기 모델**(설명용 단순화)이다.
  - 수신기는 자기 Baud의 1/16비트 간격으로 HIGH→LOW를 찾는다.
  - 찾으면 각 비트의 가운데를 한 번씩 읽는다.
  - 실제 UART의 샘플링 방식(여러 번 읽어 다수결 등)과 허용 오차는 칩 문서로 확인한다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `uart_frame_lab.py` | `frame`, `baud`, `mismatch`, `tolerance` 계산. `explore`: 문자·Baud 오차·정지 비트·패리티 슬라이더 창. `animate`: 문자 하나의 느린 송수신. `draw`: 그림 5개 |
| `uart_exercises.py` | **연습 문제** (학습자가 작성): 8N1 프레임 만들기·읽기, 바이트/초 |
| `check_uart_exercises.py` | 연습 문제 점검기 |
| `test_uart_frame_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 uart_frame_lab.py frame
python3 uart_frame_lab.py frame --text OK --format 7E1
python3 uart_frame_lab.py baud
python3 uart_frame_lab.py mismatch
python3 uart_frame_lab.py tolerance
python3 uart_frame_lab.py tolerance --format 8E2
```

| 명령 | 핵심 결과 |
| --- | --- |
| `frame` | `'A': 0x41 = 01000001 → 선 위: 시작 0 \| 데이터(LSB부터) 1 0 0 0 0 0 1 0 \| 정지 1` |
| `frame --text OK --format 7E1` | 7비트 데이터에 짝수 패리티. `O`(1이 5개)는 패리티 1, `K`(1이 4개)는 패리티 0 |
| `baud` | 9600: 1비트 104.2µs, 한 바이트 1.042ms, 약 960 Byte/s, `TEMP:24.5\n` 10.42ms. 115200: 8.681µs, 86.81µs, 약 11,520 Byte/s, 868.1µs |
| `mismatch` | `Hello`를 9600 baud로 보낸다. 수신이 +3%·+5%면 그대로 받는다. +10%면 5바이트 모두 다른 값이고 정지 비트 오류 5. 4800이면 2바이트, 115200이면 0x00 16개 |
| `tolerance` | 이 모델에서 0x00~0xFF를 모두 바르게 받는 범위: −4.3% ~ +5.5% |
| `tolerance --format 8E2` | −3.6% ~ +5.0%. 프레임이 길수록 마지막 비트까지 오차가 쌓여 범위가 좁다 |

음수 쪽이 더 좁은 이유: 수신기가 시작 에지를 최대 1/16비트 늦게 알아챈다. 수신기가 느리면 그 늦음과 오차가 같은 방향으로 더해진다.

## 2. 슬라이더 창 (`explore`)

```bash
python3 uart_frame_lab.py explore
python3 uart_frame_lab.py explore --snapshot figures/uart-explore.png
```

- 위: 9600 baud로 보낸 파형(파랑)과 수신기가 읽은 위치(빨강 점)
- 아래: 각 비트를 읽은 위치가 그 비트의 가운데에서 몇 비트 벗어났는가. ±0.5 점선을 넘으면 옆 비트를 읽은 것이다
- 오른쪽 칸: 보낸 비트, 읽은 비트, 받은 값, 정지 비트·패리티 확인

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (`A`, 오차 0) | `0100000101`을 그대로 읽고 `0x41 'A'` |
| Receiver baud error +5 / −5 | 아직 `0x41`. 아래 막대가 정지 비트 쪽으로 갈수록 커진다 |
| Character code 85(`U`), error +6 | 데이터는 `0x55`로 맞게 읽었는데 정지 비트가 `ERROR`. 마지막 비트부터 무너진다 |
| Stop bits 2, Parity 1, error +4 | `8E2` 프레임. 아직 맞지만 프레임이 길어 여유가 줄었다 |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 uart_frame_lab.py animate
python3 uart_frame_lab.py animate --mismatch-percent 10 --save figures/uart-10-percent.gif
```

- 선이 한 비트씩 그려지고, 수신기가 각 비트의 가운데를 읽을 때 빨간 점이 찍힌다.
- 상태 줄 마지막: `data bits (LSB first) 10000010 → 0x41 'A', stop OK`
- `--mismatch-percent 10`이면 `0x81`, `stop ERROR`

## 4. 그림 (`draw`)

```bash
python3 uart_frame_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `serial-vs-parallel` | 02 | 같은 `A`를 데이터선 8개(병렬)와 선 1개(직렬)로 |
| `uart-frame-letter-a` | 04, 05 | Idle → Start → D0~D7 → Stop, 각 칸의 값 |
| `baud-rate-comparison` | 06 | 같은 1.3ms 동안 9600은 1바이트, 115200은 14바이트 |
| `receiver-sampling` | 04, 09 | 수신 Baud 0%·+4%·+10%에서 읽는 위치와 결과 |
| `baud-mismatch-sweep` | 09, 27 | Baud 오차별로 256가지 바이트 중 바르게 받은 비율 (8N1, 8E2) |

## 5. 연습 문제

```bash
python3 check_uart_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `frame_bits_8n1` | 10 | 시작·데이터·정지 순서. 데이터는 LSB부터. 0~255가 아니면 거절 |
| `decode_frame_8n1` | 10 | 반대 방향. 시작 비트가 1이거나 정지 비트가 0이면 거절(프레이밍 오류) |
| `bytes_per_second` | 10 | Baud ÷ 프레임 비트 수. 8비트로 나누면 틀린다 |

## 생각해 볼 것

- "UART는 비동기라서 속도가 달라도 된다"는 말이 틀린 이유를 `receiver-sampling` 그림으로 설명한다(본문 27절).
- Lab 3의 I²C는 클록선(SCL)을 함께 보낸다. 그러면 이 Lab의 Baud 불일치 문제는 어떻게 되는지 예측해 둔다.
