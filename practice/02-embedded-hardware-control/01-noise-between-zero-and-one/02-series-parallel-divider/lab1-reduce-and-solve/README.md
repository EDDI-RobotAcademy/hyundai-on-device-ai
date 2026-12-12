# Lab 1 · 묶어서 줄이고, 펼쳐서 검산한다

**본문 01~09, 12, 14, 22, 24절 · 1.5시수**

같은 1kΩ·2kΩ이라도 직렬로 잇느냐 병렬로 잇느냐에 따라 전원 전류가 1.667mA와 7.5mA로 달라진다. 회로를 **연결 구조**로 적고, 본문 22절의 네 단계(연결 → 합성 저항 → 전체 전류 → 펼치기)로 계산한 뒤 KCL·KVL로 검산한다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `network_model.py` | 회로를 연결로 적는 이름: `Resistor`, `Series`, `Parallel`. 본문 회로 4개 (`LECTURE_SERIES` 등) |
| `node_solver.py` | 노드 해석: 노드마다 KCL을 세우고 연립방정식으로 푼다. 연습 문제와 **다른 방법** |
| `circuit_lab.py` | `solve`: 본문 회로 풀이와 KCL·KVL 검산. `draw`: 그림 6개 |
| `reduce_exercises.py` | **연습 문제** (학습자가 작성): 합성 저항, 저항마다 전압·전류 |
| `check_reduce_exercises.py` | 연습 문제 점검기 |
| `test_circuit_lab.py` | 도구 테스트 |

## 1. 회로를 연결로 적기

본문 14절의 혼합 회로 "R₂와 R₃는 병렬, 그 묶음이 R₁과 직렬"은 이렇게 적는다.

```python
Series((Resistor("R1", 1000.0), Parallel((Resistor("R2", 2000.0), Resistor("R3", 2000.0)))))
```

그림에서 부품이 어디 놓였는지는 적지 않는다. 어떤 노드끼리 이었는지만 적는다 (본문 07절).

## 2. 풀이와 검산 (`solve`)

worksheet 1번에 먼저 손으로 계산한다.

```bash
python3 circuit_lab.py solve series     # 본문 03, 04절
python3 circuit_lab.py solve parallel   # 본문 05, 06절
python3 circuit_lab.py solve mixed      # 본문 14절
python3 circuit_lab.py solve divider --volts 5
```

출력 예 (본문 14절):

```text
[mixed] R1 + (R2 ∥ R3) 에 5 V (본문 14절)
전원 전류 2.5 mA → 전원이 보는 합성 저항 2000 Ω
노드 전압 (GND 기준): VIN 5 V, N1 2.5 V, GND 0 V
  R1 1000 Ω (VIN→N1): 전압 2.5 V, 전류 2.5 mA, 전력 6.25 mW
  R2 2000 Ω (N1→GND): 전압 2.5 V, 전류 1.25 mA, 전력 3.125 mW
  R3 2000 Ω (N1→GND): 전압 2.5 V, 전류 1.25 mA, 전력 3.125 mW
KCL (들어옴 = 나감):
  N1: 2.5 mA = 2.5 mA (차이 0.0e+00 mA)
  ...
KVL (전원 상승 - 경로의 강하 = 0):
  +5 - 2.5 (R1) - 2.5 (R2) = 0.0e+00 V
  +5 - 2.5 (R1) - 2.5 (R3) = 0.0e+00 V
```

`N1`은 직렬 사이의 노드에 붙인 이름이다. `solve`는 합성 저항을 쓰지 않고 노드 해석으로 푼다. 연습 문제의 결과와 같아야 한다.

## 3. 그림 (`draw`)

```bash
python3 circuit_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `same-parts-two-ways` | 01, 03~07, 21, 24 | 직렬: 전류 막대가 같고 전압 막대가 다르다 (1.667 / 3.333V). 병렬: 전압 막대가 같고 전류 막대가 다르다 (5 / 2.5mA). 전원 전류 4.5배 차이 |
| `kvl-walk` | 09 | 전원에서 +5, 저항마다 빨간 계단으로 내려가 0으로 돌아온다 |
| `kcl-split` | 08, 14 | 분기점에 들어온 막대와 나간 막대의 높이가 같다 (7.5 = 5 + 2.5, 2.5 = 1.25 + 1.25) |
| `parallel-below-minimum` | 06, 24 | 1kΩ에 무엇을 병렬로 붙여도 결과는 점선(작은 쪽) 아래, 직렬은 위 |
| `reduction-steps` | 14, 22 | 네 단계 상자와 저항마다 결과 |
| `node-potentials` | 02, 12 | 검정 리드를 GND에 대면 N1 +2.5V, N1에 대면 GND -2.5V. 두 점의 차이는 같다 |

## 4. 연습 문제

```bash
python3 check_reduce_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `equivalent_resistance_ohms` | 13 | Resistor면 값, Series면 합, Parallel이면 역수 합의 역수. 묶음 안의 묶음은 같은 함수를 다시 부른다 (재귀) |
| `element_values` | 11 | 전체 전류를 구한 뒤, Series는 같은 전류로, Parallel은 같은 전압으로 부품마다 다시 펼친다 |

결과 딕셔너리의 실수는 상대 1e-9 이내로 비교한다. 1.667처럼 반올림한 값을 돌려주면 틀린다.

다 작성했으면 `solve` 출력과 내 함수의 결과를 비교해 본다. 방법이 다른데 숫자가 같으면 둘 다 맞을 가능성이 높다.

## 생각해 볼 것

- `node_solver.py`는 직렬·병렬로 줄일 수 없는 회로(다리 회로)도 푼다 (`test_bridge_that_cannot_be_reduced`). 묶어서 줄이기는 왜 그 회로를 풀지 못하는가?
- 본문 24절 보기 ④ "합성 저항 3kΩ"은 어느 그림의 어느 선에 해당하는가?
