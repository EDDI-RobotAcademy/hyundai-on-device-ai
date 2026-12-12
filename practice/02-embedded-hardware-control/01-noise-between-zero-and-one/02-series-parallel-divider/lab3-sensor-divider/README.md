# Lab 3 · 센서 분압: 온도가 프로그램의 숫자가 되기까지

**본문 19절 · 1시수**

```text
온도·빛의 변화 → 센서 저항 변화 → 분압 Vout 변화 → ADC가 숫자로 → 프로그램이 해석
```

이 사슬을 한 단계씩 계산하고 그린다. 마지막에는 프로그램 입장에서 거꾸로(숫자 → 전압 → 저항 → 온도) 되돌려, ADC 칸 크기 때문에 얼마나 틀리는지 본다.

## 숫자의 출처 (먼저 읽는다)

- 서미스터: 25°C에서 10kΩ, B = 3950K인 B 상수 모델. 광센서: 10 lux에서 10kΩ인 단순 거듭제곱 모델. **둘 다 설명용 가정값**이다 (`sensor_model.py`).
- ADC: 특정 칩이 아닌 이상적인 N비트 변환기. 기준 전압 = Vin(3.3V).
- 실제 보드:
  - **Raspberry Pi 4**에는 GPIO에서 아날로그 전압을 읽는 내장 범용 ADC가 없다. 외부 ADC나 ADC가 있는 MCU가 필요하다.
  - **ESP32 계열**은 모델에 따라 ADC 입력이 있지만, 입력 범위·감쇠·정확도는 칩·보드 사양서로 확인한다.
  - **Jetson 계열**은 모듈·캐리어 보드의 인터페이스 사양을 확인한다.
- 이 Lab의 도구는 어떤 ADC나 GPIO에도 접근하지 않는다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `sensor_model.py` | `SensorPosition`(TOP, BOTTOM), 서미스터·광센서 가정 모델, 센서 위치별 분압 출력 |
| `sensor_lab.py` | `chain`: 한 온도의 사슬 계산. `draw`: 그림 4개 |
| `sensor_exercises.py` | **연습 문제** (학습자가 작성): ADC 숫자, 숫자 → 전압, Vout → 센서 저항 |
| `check_sensor_exercises.py` | 연습 문제 점검기 |
| `test_sensor_lab.py` | 도구 테스트 |

## 1. 사슬 계산 (`chain`)

```bash
python3 sensor_lab.py chain --celsius 25
python3 sensor_lab.py chain --celsius 90 --bits 8
python3 sensor_lab.py chain --celsius 30 --position top
```

출력 예 (90°C, 8비트):

```text
1. 온도 90°C → 서미스터 933.6 Ω (가정 모델: 25°C 10kΩ, B 3950K)
2. 분압 Vout = 0.2818 V (센서 bottom, 고정 10000 Ω, Vin 3.3 V)
3. 8비트 ADC 숫자 = floor(0.2818 ÷ 3.3 × 256) = 21 (한 칸 12.89 mV)
4. 프로그램의 해석: 숫자 21 → 0.2707 V → 센서 893.6 Ω → 온도 91.47°C
5. 실제와의 차이 +1.47°C (ADC 칸 크기 때문. 센서·저항 오차는 아직 없다)
```

`--bits 12`로 바꾸면 차이가 얼마나 줄어드는지 본다. `--bits 1`이면 숫자가 0이 되어 해석할 수 없다.

## 2. 그림 (`draw`)

```bash
python3 sensor_lab.py draw all
```

| 그림 | 볼 것 |
| --- | --- |
| `signal-chain` | ① 온도 → 저항(로그), ② 저항 → Vout, ③ Vout → 숫자, ④ 숫자 한 칸이 몇 °C인가. 곡선이 휘어 있어 100°C 근처에서는 한 칸이 0.56°C, 가운데서는 0.09°C |
| `sensor-position` | 센서가 아래면 더울수록 Vout↓, 위면 Vout↑. 25°C에서 1.65V로 만난다 |
| `fixed-resistor-choice` | 광센서와 짝지을 고정 저항 1k/10k/100kΩ. 1~1000 lux 사이 Vout 폭이 2.30 / 2.62 / 1.09V |
| `adc-staircase` | 3·6·10비트의 계단과, 비트마다 한 칸 크기 (10비트 3.223mV) |

## 3. 연습 문제

```bash
python3 check_sensor_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `adc_code` | 15 | 내림(floor), 범위 밖은 0 또는 2^bits - 1로 자른다. 2^bits - 1로 나누거나 반올림하면 틀린다 |
| `code_to_volts` | 10 | 숫자 × 기준 ÷ 2^bits. 범위 밖 숫자, 실수·bool 숫자는 거절 |
| `sensor_resistance_ohms` | 11 | 센서 위치에 따라 식이 다르다. Vout이 0V나 Vin이면 끊김인지 붙음인지 모르므로 거절 |

## 생각해 볼 것

- 프로그램에 "숫자가 크면 덥다"라고 적었는데 다른 사람이 센서를 위쪽으로 옮겼다. 어떤 일이 생기는가? (`sensor-position`)
- 이번 계산에는 ADC 오차만 있다. 고정 저항의 ±5% 오차가 더해지면 온도는 얼마나 틀릴까? (Lab 4 `tolerance-spread`와 연결)
