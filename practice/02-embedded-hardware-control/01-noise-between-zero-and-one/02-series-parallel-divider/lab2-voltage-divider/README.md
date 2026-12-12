# Lab 2 · 분압: 비율로 전압을 만들고, 부하가 그 비율을 바꾼다

**본문 10~13절 · 0.5시수**

분압 출력은 Vin × R₂ / (R₁ + R₂)다. 단, **출력에 아무것도 연결하지 않았을 때**다. 출력에 장치를 연결하면 그 장치가 아래쪽 저항과 병렬이 되어 Vout이 내려간다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `divider_lab.py` | `calc`: 분압과 부하 효과. `design`: 목표 Vout의 R₂와 E12 표준값. `draw`: 그림 4개 |
| `divider_exercises.py` | **연습 문제** (학습자가 작성): 분압 출력, 부하가 걸린 출력, 목표 전압의 R₂ |
| `check_divider_exercises.py` | 연습 문제 점검기 |
| `test_divider_lab.py` | 도구 테스트 |

## 1. 계산 (`calc`, `design`)

```bash
python3 divider_lab.py calc --input-volts 3.3 --top-ohms 10000 --bottom-ohms 10000 --load-ohms 10000 10000000
python3 divider_lab.py design --input-volts 5 --top-ohms 10000 --target-volts 3.3
```

출력 예 (본문 10, 13절):

```text
1. 총 저항 = 10000 + 10000 = 20000 Ω
2. 분압 전류 = 3.3 ÷ 20000 = 0.165 mA (부하가 없어도 늘 흐른다)
3. Vout = 3.3 × 10000 / 20000 = 1.65 V (GND 기준, 비율 50.0%)
   부하 10000 Ω: R₂ ∥ 부하 = 5000 Ω → Vout 1.1 V (처짐 33.33%, 부하 전류 0.11 mA)
   부하 10000000 Ω: R₂ ∥ 부하 = 9990.01 Ω → Vout 1.649 V (처짐 0.05%, 부하 전류 0.0001649 mA)
```

`design`은 계산한 R₂(19411.8Ω)와 그 아래·위의 E12 표준값(18kΩ → 3.214V, 22kΩ → 3.438V)을 보여 준다. 표준값으로는 목표 전압이 정확히 나오지 않는다.

## 2. 그림 (`draw`)

```bash
python3 divider_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `bottom-sweep` | 11 | 본문 표의 다섯 점(0.30, 1.06, 1.65, 2.27, 2.72V)이 한 곡선 위에 있다. R₂ = R₁에서 정확히 절반 |
| `swap-position` | 10, 12 | 10k/4.7k → 1.06V, 위아래를 바꾸면 2.24V. 계단의 높이가 저항마다 걸린 전압이다 |
| `loading-curve` | 13 | 부하 저항이 작을수록(전류를 많이 쓸수록) Vout이 무너진다. 10kΩ → 1.10V, 100Ω → 0.032V |
| `ratio-not-values` | 13 | 1k/1k, 10k/10k, 100k/100k는 부하 없이 모두 1.65V. 10kΩ 부하를 달면 1.571 / 1.100 / 0.275V. 작은 저항은 덜 흔들리지만 늘 더 많은 전류(1.65mA)를 쓴다 |

## 3. 연습 문제

```bash
python3 check_divider_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `divider_output_volts` | 11 | 분자는 **아래쪽**(GND 쪽) 저항 |
| `loaded_output_volts` | 8 | 부하는 아래쪽 저항과 병렬. 위쪽과 병렬로 넣거나 직렬로 더하면 틀린다 |
| `bottom_resistor_for_output_ohms` | 9 | 분압 공식을 R₂로 푼다. 목표가 0V 이하나 Vin 이상이면 두 저항으로 만들 수 없다 |

## 생각해 볼 것

- 분압으로 5V를 3.3V로 낮춰 Raspberry Pi에 '전원'으로 줄 수 있는가? `loading-curve`의 왼쪽 끝을 근거로 답한다.
- 센서 신호를 읽는 입력(전류를 거의 쓰지 않는 입력)이라면 왜 분압이 쓸 만한가? (Lab 3)
