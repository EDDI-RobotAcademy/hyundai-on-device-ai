# Lab 1 · 입력 핀은 전압을 읽는다: 논리 레벨과 플로팅

**본문 01~04, 25절 · 1시수**

입력 핀은 스위치가 아니다. 전압을 보고 0과 1을 판단하는 회로다. 이 Lab에서는 먼저 몇 V부터 HIGH이고 몇 V까지 LOW인지, 그 사이 구간에서는 무엇이 보장되지 않는지를 본다. 이어서 **아무것도 연결하지 않은 핀(플로팅)** 이 근처 전원선의 잡음 때문에 0과 1을 번갈아 읽는 모습을 시뮬레이션한다. 같은 잡음이 풀 저항으로 묶은 핀에서는 왜 거의 보이지 않는지도 숫자로 본다.

Raspberry Pi GPIO(3.3V 논리)를 가정한 **시뮬레이션**이다. GPIO에 접근하지 않는다. 실물 보드에서 읽는 실습은 다음 차시에서 한다.

## 숫자의 출처

- 3.3V는 Raspberry Pi GPIO의 논리 전압이다. 5V를 견디지 못한다(본문 15, 19절).
- 아래 값은 모두 **설명용 가정값**이다. 실제 값은 칩 데이터시트로 확인한다.
  - VIL 0.8V, VIH 2.0V
  - 내부 풀 저항 50kΩ
  - 핀 정전용량 10pF
  - 220V·60Hz 배선과 핀 사이 결합 0.1pF
  - 떠 있는 핀의 중심 전압 1.4V
  - 사이 구간에서 0·1이 무작위로 읽힌다는 모델
- "1.65V보다 높으면 HIGH"처럼 외우지 않는다(본문 03절).

## 파일

| 파일 | 역할 |
| --- | --- |
| `gpio_model.py` | 이 차시 네 Lab이 함께 쓰는 계산: 논리 레벨 판정, 결합 잡음, 풀 저항이 있을 때의 핀 전압, 상승 시간, 단위 표기 |
| `input_lab.py` | `level`, `coupling` 계산. `explore`: 입력 핀 슬라이더 창. `animate`: 떠 있는 핀과 풀업 핀을 나란히 읽기. `draw`: 그림 4개 |
| `level_exercises.py` | **연습 문제** (학습자가 작성): 논리 레벨, 결합 잡음 크기, 잡음 여유 |
| `check_level_exercises.py` | 연습 문제 점검기 |
| `test_input_lab.py` | 도구 테스트 |

## 1. 계산 (`level`, `coupling`)

```bash
python3 input_lab.py level --volts 0.3 1.4 2.9
python3 input_lab.py coupling
```

```text
VIL 800 mV, VIH 2 V (설명용 가정값, 실제는 칩 데이터시트)
 300 mV: LOW (0)
  1.4 V: 보장되지 않음
  2.9 V: HIGH (1)
```

`coupling`은 떠 있는 핀과 풀업으로 묶은 핀의 60Hz 잡음 크기를 비교한다.
- 떠 있는 핀: 3.08V(가정한 결합값). 레일에서 레일까지 흔들린다.
- 10kΩ 풀업: 117µV. 거의 움직이지 않는다.
- 1GΩ처럼 터무니없이 큰 저항: 다시 2.98V까지 흔들린다. "연결했다"와 "제대로 묶었다"는 다르다.

## 2. 슬라이더 창 (`explore`)

```bash
python3 input_lab.py explore
python3 input_lab.py explore --snapshot figures/input.png
```

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (Pull = 0, 없음) | 잡음 3.08V, 읽은 값이 5번 바뀌고 '가짜 누름'이 3번 생긴다 |
| Pull 1 (풀업) | 잡음이 µV 수준이 되고 읽은 값이 1로 고정된다 |
| Pull 2 (풀다운) | 0으로 고정된다 |
| 풀업 상태에서 Resistance exponent 9 (1GΩ) | 저항이 너무 크면 다시 흔들린다 |
| VIL·VIH를 움직이기 | 사이 구간(회색)이 넓을수록 '보장되지 않음'이 늘어난다 |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 input_lab.py animate
python3 input_lab.py animate --save figures/floating.gif
```

왼쪽은 떠 있는 핀, 오른쪽은 내부 풀업 핀이다. 1ms마다 읽은 값을 쌓아 간다. 마지막 프레임에서 떠 있는 핀은 버튼을 누르지 않았는데도 '눌림'이 3번 생긴다. 풀업 핀은 0번이다.

## 4. 그림 (`draw`)

```bash
python3 input_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `input-vs-output` | 01, 02 | 입력은 전압을 '보는' 버퍼, 출력은 위·아래 구동 소자가 전압을 '만든다' |
| `logic-levels` | 03 | LOW 구간, 보장되지 않는 구간, HIGH 구간 |
| `floating-vs-pulled` | 04~06 | 떠 있는 핀은 0이 25번, 1이 25번 읽힌다. 풀업·풀다운은 한 값으로 고정 |
| `ripple-vs-resistance` | 04, 08 | 풀 저항이 커질수록 잡음이 커진다. 약 127MΩ에서 HIGH 여유를 넘는다(가정값 기준) |

## 5. 연습 문제

```bash
python3 check_level_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `logic_level` | 11 | VIL 이하 0, VIH 이상 1, 사이는 `None`(0이 아니다) |
| `coupled_amplitude_volts` | 10 | 떠 있는 핀의 결합 잡음 = 원천 × Cc / (Cc + C) |
| `noise_margins_volts` | 9 | (VOH − VIH, VIL − VOL) |

## 생각해 볼 것

- `logic_level`이 사이 구간에서 0을 돌려주면 어떤 버그가 숨겨지는가? (본문 25절 "플로팅은 0이다")
- 손을 핀 근처에 가져가면 값이 바뀐다는 이야기를 이 Lab의 모델로 설명해 본다.
