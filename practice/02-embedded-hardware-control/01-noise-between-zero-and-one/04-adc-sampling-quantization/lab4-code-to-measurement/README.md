# Lab 4 · 코드에서 측정값으로: 온도, 기준 전압, 데이터량, 샘플링 선택

**본문 05, 16, 20, 21, 25, 26절 · 1시수**

ADC 코드는 판단의 시작이다. 온도가 되려면 "코드 → 전압"(기준 전압·감쇠·보정)과 "전압 → 온도"(센서 환산식) 두 단계를 더 거친다. 각 단계의 가정이 틀리면 숫자는 그럴듯하게 틀린다. 또 얼마나 자주 읽느냐는 데이터량과, 놓치면 안 되는 사건을 잡느냐를 함께 정한다.

## 숫자의 출처

온도 센서(0°C에서 0.50V, 1°C마다 0.01V)는 본문 21절의 **교육용 가상 센서**다. 실제 센서는 제품마다 특성이 다르다. 배터리 전압(3.7V, 30ms 동안 3.2V로 강하)은 **합성 데이터**다. ADC는 Lab 2의 이상적 모델이다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `measurement_lab.py` | `temperature`: 코드 → 전압 → 온도. `budget`: 데이터량. `draw`: 그림 4개 |
| `measurement_exercises.py` | **연습 문제** (학습자가 작성): 전압 → 온도, 초당 원시 비트, 저장 바이트 |
| `check_measurement_exercises.py` | 연습 문제 점검기 |
| `test_measurement_lab.py` | 도구 테스트 |

## 1. 계산 (`temperature`, `budget`)

```bash
python3 measurement_lab.py temperature --code 930
python3 measurement_lab.py temperature --code 930 --reference-volts 3.0
python3 measurement_lab.py budget --channels 1 --sample-hertz 1000 --bits 12 --timestamp-bytes 8 --seconds 3600
```

출력 예:

```text
① 코드 930 (12비트, 범위 0~3.3 V라고 가정)
② 전압 ≈ (930 + 0.5) × 0.8057 mV = 0.7497 V
③ 온도 = (0.7497 - 0.5) / 0.01 = 24.97 °C
1 LSB = 0.806 mV = 0.081 °C
...
원시: 1채널 × 1000 샘플/s × 12비트 = 12000 bit/s = 1500 B/s
저장: 1000 × (1 × 2 B + 타임스탬프 8 B) = 10000 B/s (원시의 6.67배)
3600초 동안 36000000 B, 하루 864.0 MB
```

같은 코드 930을 `--reference-volts 3.0`으로 다시 계산하면 온도가 어떻게 바뀌는지 본다. 코드는 같고 해석만 다르다.

## 2. 그림 (`draw`)

```bash
python3 measurement_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `temperature-chain` | 21 | 1 LSB가 8·10·12비트에서 1.289·0.322·0.081°C. 0~100°C는 ADC 범위 중 0.5~1.5V만 쓴다 |
| `reference-mismatch` | 16, 26 | 실제 범위 0~3.0V인데 3.3V로 계산하면 0°C → +5°C, 25°C → +7.5°C, 100°C → +15°C 틀린다 |
| `data-budget` | 25 | 1채널 1kHz 12비트 원시 1,500 B/s → 16비트 저장 2,000 → 타임스탬프 붙이면 10,000 B/s (하루 864MB). 온도 1Hz는 하루 0.864MB |
| `battery-dip` | 05 | 30ms 강하를 1·10Hz는 놓치고 100Hz는 3개 샘플로 잡는다. 무작위 시점이라면 잡을 확률 3·30·100% |

## 3. 연습 문제

```bash
python3 check_measurement_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `volts_to_celsius` | 9 | (전압 - 0°C 전압) / 기울기 |
| `raw_bits_per_second` | 10 | 채널 × 속도 × 비트. 바이트가 아니라 비트 |
| `stored_bytes` | 10 | 속도 × 시간 × (채널 × 샘플 바이트 + 타임스탬프). 타임스탬프는 시각마다 하나 |

## 생각해 볼 것

- 실내 온도를 1kHz로 기록하면 무엇이 좋아지고 무엇이 나빠지는가? `data-budget`의 숫자로 답한다.
- 모터 진동을 분석하려는데 진동의 최고 주파수를 모른다면, 샘플링 속도를 정하기 전에 무엇을 먼저 알아내야 할까? (본문 05, 07절)
