# Lab 2 · 양자화와 LSB: 전압은 어떤 정수가 되는가

**본문 09~14, 16, 22절 · 1시수**

샘플링이 "언제"라면 양자화는 "얼마나 세밀하게"다. 0~3.3V를 2^비트개의 같은 구간으로 나누고, 입력이 들어간 구간의 번호가 코드다. 구간 하나의 폭이 1 LSB이고, 그 안의 차이는 코드로 남지 않는다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `quantization_lab.py` | `convert`: 전압 → 코드 → 구간 가운데 전압과 차이. `draw`: 그림 5개 |
| `quantization_exercises.py` | **연습 문제** (학습자가 작성): LSB, 코드, 구간 가운데 전압, SAR 탐색 |
| `check_quantization_exercises.py` | 연습 문제 점검기 |
| `test_quantization_lab.py` | 도구 테스트 |

## 1. 계산 (`convert`)

worksheet 2번에 먼저 손으로 LSB와 1.65V의 코드를 구한다.

```bash
python3 quantization_lab.py convert --volts 0 0.825 1.65 2.475 3.3
python3 quantization_lab.py convert --volts 1.65 --bits 3 --sar
python3 quantization_lab.py convert --volts 1.65 --reference-volts 3.0
```

출력 예 (앞 13글자는 본문 22절과 같다):

```text
12비트: 코드 4096개 (0 ~ 4095), 범위 0 ~ 3.3 V
0.000 V →   0   구간 가운데 0.00040 V, 차이 +0.403 mV (+0.50 LSB)
0.825 V →1024   구간 가운데 0.82540 V, 차이 +0.403 mV (+0.50 LSB)
1.650 V →2048   구간 가운데 1.65040 V, 차이 +0.403 mV (+0.50 LSB)
2.475 V →3072   구간 가운데 2.47540 V, 차이 +0.403 mV (+0.50 LSB)
3.300 V →4095   구간 가운데 3.29960 V, 차이 -0.403 mV (-0.50 LSB)  ← 범위 끝에 붙음(포화). 실제 전압은 이 코드로 알 수 없다
1 LSB = 0.806 mV
```

본문의 다섯 전압은 모두 구간의 **아래 끝**에 정확히 걸려 있어 차이가 +0.5 LSB로 같다. 다른 전압(예: 1.0, 1.234)을 넣어 차이가 -0.5 ~ +0.5 LSB 사이에서 달라지는 것을 확인한다.

`raw / 4095 × 3.3` 식을 쓰는 예제도 있다(본문 12절). 이 실습은 4096개 구간과 LSB를 설명하기 위해 `3.3 / 4096` 모델을 일관되게 쓴다. 실제 칩의 변환은 데이터시트와 보정 방식을 따른다.

## 2. 그림 (`draw`)

```bash
python3 quantization_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `staircase-3-vs-8` | 09 | 3비트 계단 8칸(412.5mV) vs 8비트 256칸(12.89mV) |
| `lsb-by-bits` | 10, 11 | 8·10·12·16비트의 1 LSB 12.891·3.223·0.806·0.050mV (본문 11절 표) |
| `quantization-error` | 13 | 구간 가운데로 되돌리면 오차가 -0.5 ~ +0.5 LSB의 톱니 |
| `sar-search` | 14 | 1.0V를 8비트로: 128✗ 64✓ 96✗ 80✗ 72✓ 76✓ 78✗ 77✓ → 코드 77. 비교 8번 |
| `reference-changes-code` | 16 | 같은 1.65V가 범위 0~3.3V면 2048, 0~3.0V면 2252. 같은 코드 2048이 1.650V 또는 1.500V |

## 3. 연습 문제

```bash
python3 check_quantization_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `lsb_volts` | 10 | 기준 ÷ 2^비트. 2^비트 - 1로 나누지 않는다 |
| `adc_code` | 13 | 내림, 그리고 0 ~ 2^비트 - 1로 제한. 3.3V는 4095 |
| `code_midpoint_volts` | 9 | (code + 0.5) × LSB. 없는 코드는 거절 |
| `successive_approximation_codes` | 9 | 큰 비트부터 시험 코드를 만들고, 입력 ≥ 시험 코드 × LSB이면 남긴다 |

다 작성했으면 아무 전압에서나 `successive_approximation_codes`의 마지막으로 남긴 코드가 `adc_code`와 같은지 확인한다.

## 생각해 볼 것

- 16비트 ADC의 1 LSB는 0.050mV다. Lab 3 `repeated-readings`의 잡음 2mV와 비교하면 마지막 몇 비트는 무엇을 담고 있을까?
- ESP32 코드에서 `analogRead()` 값만 출력하면, 보는 사람은 그것이 몇 V인지 알 수 있을까? (본문 16, 24절)
