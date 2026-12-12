# Lab 4 · 계산은 예상 범위가 되고, 측정은 그 범위와 비교된다

**본문 15~17, 20, 22, 23절 · 1시수**

본문 22절의 마지막 문장처럼, 계산값은 실제 회로를 측정했을 때 비교할 **예상값(baseline)** 이다. 부품에는 허용오차가 있으므로 예상값은 한 숫자가 아니라 범위가 된다. 측정값이 범위를 벗어나면 어느 쪽으로 벗어났는지에 따라 먼저 의심할 원인이 달라진다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `reading_model.py` | `ReadingVerdict` 다섯 가지, 레일 판정 기준(Vin의 2%), 판정별 의심 원인 (본문 20절 표) |
| `reading_lab.py` | `diagnose`: 측정값 판정. `draw`: 그림 4개 |
| `reading_exercises.py` | **연습 문제** (학습자가 작성): 허용오차 범위, 측정값 판정, 정격 전력 초과 저항 |
| `check_reading_exercises.py` | 연습 문제 점검기 |
| `test_reading_lab.py` | 도구 테스트 |

## 1. 판정 (`diagnose`)

측정값은 직접 입력한다. 도구는 측정기에 접근하지 않는다.

```bash
python3 reading_lab.py diagnose --measured-volts 1.10 --input-volts 3.3 --top-ohms 10000 --bottom-ohms 10000
python3 reading_lab.py diagnose --measured-volts 3.29 --input-volts 3.3 --top-ohms 10000 --bottom-ohms 4700
```

출력 예 (본문 13절의 10kΩ 부하):

```text
예상값 (이상적인 계산): 1.65 V
허용오차 ±5% 범위: 1.5675 ~ 1.7325 V
측정값: 1.1 V (예상값과 -0.5500 V)
판정: lower_than_expected
  - 출력에 부하가 연결되어 아래쪽 저항과 병렬이 되었다 (부하 효과)
  - 측정기 입력 저항이 고저항 분압에 부하로 작용했다
  - 위아래 저항이 바뀌었다
  - 저항값을 잘못 읽었다 (Ω·kΩ, 색 띠)
```

판정은 "범위 안 → 0V 근처 → Vin 근처 → 범위보다 낮음 → 높음" 순서다. 2%는 이 실습에서 정한 기준이다.

## 2. 그림 (`draw`)

```bash
python3 reading_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `tolerance-spread` | 16, 23 | 10k/4.7k 분압을 합성 저항 2000쌍으로 만들면 ±5%에서 0.987~1.124V로 퍼진다. 점선(최악 범위) 밖으로 나간 것은 없다 |
| `meter-loading` | 13, 16 | 측정기도 부하다. 입력 저항 10MΩ(가정)이면 10k/10k에서 0.05% 낮게, 1M/1M에서 4.76% 낮게 표시된다 |
| `symptom-ladder` | 15, 20 | 실수마다 Vout이 찍히는 곳: 10kΩ 부하 0.799V, 위아래 바꿈 2.245V, 색 띠 착오 2.721V, GND 미연결 3.3V, 다른 줄 0V |
| `power-check` | 17 | 이번 차시 회로의 저항 소비 전력. 가장 큰 것이 병렬 1kΩ의 25mW로 정격 0.25W의 1/10 |

## 3. 연습 문제

```bash
python3 check_reading_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `divider_output_range_volts` | 10 | 가장 낮은 Vout은 위쪽 최대·아래쪽 최소. 두 저항을 같은 방향으로 흔들면 비율이 그대로라 범위가 좁게 나온다 |
| `classify_divider_reading` | 14 | 순서가 중요하다. 범위 판정이 레일 판정보다 먼저다 (범위 자체가 0V 근처인 분압) |
| `elements_over_rating` | 7 | \|V × I\|와 정격 비교. Lab 1 `element_values`의 결과를 그대로 넣을 수 있다. 인자 딕셔너리를 바꾸지 않는다 |

## 생각해 볼 것

- `symptom-ladder`에서 10MΩ 측정기는 범위 안에 남는다. 같은 측정기로 1MΩ/470kΩ 분압을 재면 어떻게 될까? (`meter-loading`)
- 판정 기준 2%를 1%로 바꾸면 어떤 측정값의 판정이 바뀌는가? 기준값을 이름 있는 상수로 둔 이유는 무엇인가?
