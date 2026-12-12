# Lab 2 · 직렬과 병렬: 전압은 나뉘고, 전류는 나뉜다

**본문 04, 09, 10절 · 1시수 (Lab 3과 나눠 쓴다)**

직렬에서는 같은 전류가 흐르고 전압이 저항마다 나뉜다. 병렬에서는 같은 전압이 걸리고 전류가 가지마다 나뉜다. 이 두 문장을 그림 네 장과 계산으로 확인한다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `network_lab.py` | `calc series` 또는 `calc parallel`: 회로 계산. `draw`: 그림 4개 |
| `network_exercises.py` | **연습 문제** (학습자가 작성): 직렬·병렬 합성 저항, 직렬 전압 분배, 병렬 가지 전류 |
| `check_network_exercises.py` | 연습 문제 점검기 (Lab 1 `circuit_check.py` 사용) |
| `test_network_lab.py` | 도구 테스트 |

## 1. 계산 (`calc`)

worksheet 2번에 먼저 예측을 적는다.

```bash
python3 network_lab.py calc series 220 330 --volts 3.3      # 본문 09절
python3 network_lab.py calc parallel 1000 1000 --volts 3.3  # 본문 10절
python3 network_lab.py calc series 100 1000 10000 --volts 3.3
```

출력 예 (본문 09절):

```text
합성 저항 = 220 + 330 = 550 Ω
회로 전류 = 3.3 ÷ 550 = 0.006 A = 6 mA (모든 저항에 같은 전류)
R1 220 Ω의 전압 = 0.006 × 220 = 1.32 V (40.0%)
R2 330 Ω의 전압 = 0.006 × 330 = 1.98 V (60.0%)
전압의 합 = 1.32 + 1.98 = 3.3 V (전원 3.3 V와 같다)
```

저항은 1~50개, 모두 0보다 커야 한다. 0Ω 가지는 단락이라 이 식으로 다루지 않는다.

## 2. 그림 (`draw`)

```bash
python3 network_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `series-ladder` | 04, 09 | 왼쪽: 전원 +에서 GND까지 걸어가며 본 전압(GND 기준). **저항 구간에서만** 떨어진다 (1.32V, 1.98V). 오른쪽: A·B·C 어디서 재도 6mA |
| `drop-share` | 09 | 3.3V를 저항값 비율대로 나눠 가진다. 100Ω + 1kΩ + 10kΩ에서 100Ω은 0.03V뿐 |
| `parallel-branches` | 10 | 1kΩ ‖ 1kΩ: 3.3 + 3.3 = 6.6mA. 330Ω ‖ 1kΩ: 10.0 + 3.3 = 13.3mA. 전원 막대는 가지 막대를 쌓은 것 |
| `add-resistors` | 09, 10 | 1kΩ을 하나씩 더하면 직렬은 전류가 줄고(6개 0.55mA), 병렬은 늘어난다(6개 19.8mA) |

`series-ladder`의 가운데 점 전압(1.98V)이 다음 차시에서 다룰 분압이다.

## 3. 연습 문제

```bash
python3 check_network_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `series_resistance_ohms` | 7 | 빈 목록, 0 이하, nan을 거절 |
| `parallel_resistance_ohms` | 7 | 결과는 가장 작은 저항보다 작다 |
| `series_voltage_drops_volts` | 8 | 같은 전류를 먼저 구하고 저항마다 V = IR. 합이 전원 전압과 같다 |
| `parallel_branch_currents_amperes` | 6 | 가지마다 같은 전압으로 I = V/R |

받은 리스트를 바꾸면(정렬, append 등) 반환값이 맞아도 "인자 다름"이다. 호출한 쪽의 저항 목록이 몰래 바뀌면 안 된다.

## 생각해 볼 것

- 병렬로 LED 여러 개를 달면 전원 부담은 어떻게 되는가? (`add-resistors` 오른쪽)
- `series-ladder`에서 도선 구간은 왜 평평한가? 실제 도선에는 저항이 전혀 없는가?
