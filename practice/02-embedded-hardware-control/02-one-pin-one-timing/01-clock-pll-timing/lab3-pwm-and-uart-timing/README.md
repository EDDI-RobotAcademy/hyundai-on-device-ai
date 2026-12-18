# Lab 3 · 주변장치도 클록으로 시간을 만든다: PWM과 UART, 그리고 Raspberry Pi UART

**본문 07, 11, 12, 16, 18, 22절 · 1시수**

PWM의 주기와 UART의 비트 시간은 모두 주변장치 클록을 세어 만든다. 그래서 다음이 생긴다.
- PWM 주파수를 올리면 듀티를 나눌 단계가 줄어든다.
- 송신 쪽 클록이 몇 % 틀리면 수신기가 엉뚱한 비트를 읽어 문자가 깨진다.

Raspberry Pi에는 UART가 두 종류 있다. PL011은 자기 UART 클록을 분수로 나눠 보율을 만든다. mini UART는 보율이 코어 클록에 묶여 있어서, 코어 클록이 바뀌면 보율도 바뀐다. 이 Lab에서 두 경우를 계산으로 본다.

## 숫자의 출처와 모델

- **PWM**: "입력 클록을 세는 카운터 하나" 모델이다. 카운터 클록 80MHz는 설명용 가정이다. ESP32 LEDC나 Raspberry Pi PWM의 실제 분주 규칙은 각 문서를 따른다.
- **UART 수신**: 시작 비트의 하강 에지에서 맞춘 뒤, 자기 비트 시간의 중앙에서 **한 번** 읽는 이상적 모델이다. 실제 수신기는 과샘플링을 쓰고, 허용 오차도 이 모델보다 좁을 수 있다.
- **PL011 식**: BAUDDIV = UARTCLK / (16 × 보율) = IBRD + FBRD/64 (ARM PL011 문서).
- **mini UART 식**: 보율 = 코어 클록 / (8 × (레지스터 + 1)) (BCM2835 계열 주변장치 문서). 모델마다 다를 수 있다. Raspberry Pi 5의 시리얼 경로는 이전 모델과 다르므로 그 보드의 문서를 확인한다.
- **UART 클록 48MHz, 코어 클록 250·400MHz**는 설명용 가정이다. 내 보드의 값은 Lab 1의 `pi_clock_probe.py --vcgencmd`로 읽는다.
- 이 Lab은 시리얼 포트를 열지 않는다. Raspberry Pi의 UART 설정(`config.txt`의 `enable_uart` 등)을 바꾸지 않는다. 설정 변경은 강사 안내가 있을 때만 한다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `peripheral_timing_lab.py` | `pwm`, `uart`, `receive`, `pl011`, `mini-uart` 계산. `explore`: PWM·UART 슬라이더 창. `animate`: UART 한 프레임 느린 애니메이션. `draw`: 그림 5개 |
| `peripheral_exercises.py` | **연습 문제** (학습자가 작성): PWM 분해능, UART 프레임 시간, 마지막 샘플의 밀림 |
| `check_peripheral_exercises.py` | 연습 문제 점검기 |
| `test_peripheral_timing_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 peripheral_timing_lab.py pwm --pwm-hertz 1000
python3 peripheral_timing_lab.py pwm --pwm-hertz 20000 --duty-percent 33.3
python3 peripheral_timing_lab.py uart --baud 115200 --bytes 1 100
python3 peripheral_timing_lab.py receive --byte 0x41 --error-percent 0 3 5 6 -6
python3 peripheral_timing_lab.py pl011 --baud 9600 115200 921600
python3 peripheral_timing_lab.py mini-uart
```

출력 (일부):

```text
카운터 입력 80 MHz: 한 주기에 80000카운트 → 최대 16비트 (65536단계, 한 단계 0.001526%)
듀티 25%: HIGH 250 µs, LOW 750 µs
115200 baud: 한 비트 8.681 µs
한 프레임 = 시작 1 + 데이터 8 + 패리티 0 + 정지 1 = 10비트 → 86.81 µs
송신 클록 +6%: 마지막 샘플이 +0.570비트 밀림 → 받은 값 0xC1, 깨진 문자 (오류 표시 없이)
송신 클록 -6%: 마지막 샘플이 -0.570비트 밀림 → 받은 값 0xC1, 프레이밍 오류 (정지 비트 자리에서 0)
115200 baud: IBRD 26, FBRD 3 → 실제 115177.0 baud (-0.020%)
mini UART: 코어 클록 250 MHz에서 115200 baud → 레지스터 270, 실제 115314 baud (+0.099%)
레지스터는 그대로 두고 코어 클록이 400 MHz로 바뀌면 → 184502 baud (+60.2%)
```

- +6%에서는 **오류 표시 없이** 다른 문자가 들어온다. 수신기는 정지 비트 다음의 쉬는 상태(1)를 정지 비트로 읽었다.
- 코드만 보면 원인을 찾을 수 없다. 클록과 보율부터 확인한다(본문 12, 22절).

## 2. 슬라이더 창 (`explore`)

```bash
python3 peripheral_timing_lab.py explore
python3 peripheral_timing_lab.py explore --error-percent 6 --snapshot figures/uart-6.png
```

- 위 그림: PWM 두 주기. 듀티는 분해능 단계에 맞춰 반올림된 값이다.
- 아래 그림: UART 한 프레임. 점은 수신기가 읽은 값이다. 초록은 맞게 읽은 비트, 빨강은 틀리게 읽은 비트다.

| 해 볼 것 | 볼 것 |
| --- | --- |
| PWM 1 → 500kHz | 16비트(65536단계) → 7비트(128단계) |
| 송신 오차 +3% | 마지막 샘플이 0.285비트 밀려도 아직 정상 |
| 송신 오차 +6% | 0x41 → 0xC1, 오류 표시 없이 틀린다 |
| 송신 오차 -6% | 프레이밍 오류 |
| 바이트 값 바꾸기 | 같은 오차라도 값에 따라 깨지는 모습이 다르다. 비트가 바뀌는 자리가 다르기 때문이다 |

## 3. 느린 애니메이션 (`animate`): UART 한 프레임

```bash
python3 peripheral_timing_lab.py animate
python3 peripheral_timing_lab.py animate --error-percent 6
python3 peripheral_timing_lab.py animate --error-percent -6 --save figures/uart-slow.gif
```

- 파란 세로선은 **송신기**의 비트 경계, 초록 점선은 **수신기**의 비트 경계다.
- 오차가 있으면 두 경계가 프레임 끝으로 갈수록 벌어진다.
- 아래에 보낸 비트와 지금까지 읽은 비트가 한 글자씩 채워진다. 마지막 줄에 결과가 나온다(OK / WRONG BYTE / FRAMING ERROR).

## 4. 그림 (`draw`)

```bash
python3 peripheral_timing_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `pwm-period-and-duty` | 11 | 1kHz, 듀티 25%·75% → HIGH 0.25ms·0.75ms |
| `pwm-frequency-vs-resolution` | 11 | 1kHz 16비트, 20kHz 11비트, 1MHz 6비트 (카운터 80MHz 가정) |
| `uart-8n1-frame` | 12 | 0x41 'A': 시작, D0~D7(LSB 먼저), 정지. 8.68µs × 10 = 86.8µs |
| `uart-clock-error` | 12, 22 | 0%, +3%, +6%, -6%. 이 모델의 한계는 ±5.26% |
| `pi-uart-clocks` | 07, 12, 16, 18 | PL011의 보율 오차(분수 분주 덕분에 0.2% 이하), 코어 클록에 따라 기울어지는 mini UART 보율 |

## 5. 연습 문제

```bash
python3 check_peripheral_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `pwm_resolution_bits` | 12 | floor(log2(입력 / PWM)). 2의 거듭제곱에서 한 비트 모자라지 않게 한다 |
| `uart_frame_seconds` | 12 | (1 + 데이터 + 패리티 + 정지) / baud. 시작 비트를 빠뜨리지 않는다 |
| `last_sample_offset_bits` | 11 | (프레임 비트 - 0.5) × 오차. 반 비트를 넘으면 틀린다 |

## 안전

이 Lab은 계산만 한다. 실물 UART 배선은 강사가 진행할 때만 한다. 그때는 다음을 지킨다.
- Raspberry Pi GPIO는 3.3V 로직이다. 5V USB-시리얼 변환기의 TX를 그대로 연결하지 않는다.
- TX↔RX를 교차하고, GND를 공통으로 잇는다.
- 전원을 끈 상태에서 배선을 확인한다.

## 생각해 볼 것

- "빠른 CPU면 UART도 더 정확해진다"(본문 25절의 오해)를 `pi-uart-clocks`의 두 그래프로 반박해 본다.
- 9600 baud와 921600 baud 중 어느 쪽이 같은 UART 클록에서 오차가 더 클까? 이유는 분주비의 크기다.
