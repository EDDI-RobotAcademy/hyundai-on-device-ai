# Lab 1 · 단위를 붙여 읽고, 옴의 법칙으로 계산한다

**본문 03~08, 12, 18, 22절 · 1시수**

전압·전류·저항 세 숫자가 어떻게 이어지는지 계산과 그림으로 확인한다. 단위 변환 하나를 놓치면 결과가 1000배 달라지는 것도 그림으로 본다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `ohm_lab.py` | `calc`: 두 값으로 나머지를 본문 07절처럼 단계별로 계산. `draw`: 그림 5개 |
| `ohm_exercises.py` | **연습 문제** (학습자가 작성): `parse_quantity`, `calculate_current_amperes` 등 5개 함수 |
| `check_ohm_exercises.py` | 연습 문제 점검기 |
| `circuit_check.py` | 이번 차시 점검기의 공통 부분 (Lab 2~4도 쓴다). 1장 모듈 3 · 1차시의 `exercise_checker.py`를 불러 쓴다 |
| `figure_tool.py` | 이번 차시 그림 도구의 공통 부분 (Lab 2~4도 쓴다) |
| `test_ohm_lab.py` | 도구 테스트 |

## 1. 예측하고 계산하기 (`calc`)

worksheet 1번에 **먼저 손으로 계산**해 적은 뒤 실행한다. 단위는 옵션 이름에 들어 있다(`--milliamperes 5`는 5mA). 단위 없는 숫자를 받지 않으려는 것이다.

```bash
python3 ohm_lab.py calc --volts 3.3 --ohms 330            # 사례 A: 전류
python3 ohm_lab.py calc --milliamperes 5 --ohms 680       # 사례 B: 전압
python3 ohm_lab.py calc --volts 5 --milliamperes 10       # 사례 C: 저항
python3 ohm_lab.py calc --volts 6 --ohms 300              # 본문 22절 개념 확인
python3 ohm_lab.py calc --volts 3.3 --kiloohms 0.33       # 사례 A를 kΩ으로
```

출력 예 (사례 A):

```text
알고 있는 값 → 1. 기본 단위로 바꾼다
   전압: 3.3 V
   저항: 330 Ω
구할 값: 전류 — I = V ÷ R
2. 계산한다: 3.3 ÷ 330 = 0.01 A
3. 읽기 쉬운 단위로: 0.01 A × 1000 = 10 mA
전력: P = V × I = 3.3 × 0.01 = 0.033 W = 33 mW (본문 12절)
```

세 값 중 두 값이 아니거나, 0Ω·전류 0 같은 입력은 `입력 오류`로 끝난다(종료 코드 2).

## 2. 그림으로 보기 (`draw`)

```bash
python3 ohm_lab.py list
python3 ohm_lab.py draw all            # figures/ 에 PNG 5개, 화면에는 확인용 숫자
```

| 그림 | 본문 | 질문 | 볼 것 |
| --- | --- | --- | --- |
| `iv-lines` | 08 | 330Ω과 1kΩ의 전압-전류 그래프는 어떤 모양인가? | 원점을 지나는 직선, 1kΩ이 덜 가파르다 (3.03 vs 1.00 mA/V) |
| `same-voltage` | 05 | 같은 3.3V에서 저항이 두 배면? | 330Ω 10mA → 660Ω 5mA. 저항-전류 곡선은 직선이 아니다 (반비례) |
| `unit-slips` | 06 | 단위 하나를 놓치면? | 로그 눈금에서 세 칸(1000배) 이동 |
| `resistor-power` | 12 | 전압이 오르면 발열은? | P = V²/R: 전압 2배면 4배. 330Ω은 9.08V, 100Ω은 5.00V에서 예로 든 0.25W에 닿는다 |
| `quiz` | 22 | 개념 확인 보기들은 정답과 몇 배 차이인가? | 정답 20mA, 보기는 0.025배·0.1배·15배 |

그림은 이상적인 저항의 **이론값**이다. 실제 측정값과의 차이는 Lab 4에서 다룬다.

## 3. 연습 문제

`ohm_exercises.py`의 함수 5개를 작성하고 점검기로 확인한다.

```bash
python3 check_ohm_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `parse_quantity` | 18 | 접두어 `m`과 `M`을 구별한다. 단위가 없거나 다른 단위면 거절한다 |
| `calculate_current_amperes` | 10 | 0Ω은 단락이라 거절한다. nan·inf도 거절한다 |
| `calculate_voltage_volts` | 7 | |
| `calculate_resistance_ohms` | 7 | 전류 0(열린 회로)은 거절한다. 0을 돌려주어 숨기지 않는다 |
| `calculate_power_watts` | 5 | |

- 실수는 계산 순서에 따른 마지막 자리 차이(상대 1e-9)만 허용한다. 단위를 잘못 바꾼 1000배 차이는 "다름"이다.
- 아직 작성하지 않은 함수는 "아직"으로 표시되고, 종료 코드 1로 끝난다. 모두 통과하면 종료 코드 0이다.
- 점검기는 학습자 파일을 실제로 실행한다(`python3 ohm_exercises.py`와 같다). 자기 파일만 넣는다.

## 생각해 볼 것

- `parse_quantity("330", "Ω")`를 거절하는 이유는? 330Ω, 330kΩ, 330mΩ 중 무엇인지 코드가 알 수 있는가?
- `calculate_resistance_ohms(5.0, 0.0)`에 0.0을 돌려주면 어떤 오해가 생기는가? 0Ω은 '단락'이고 전류 0은 '열린 회로'다.
- 본문 22절의 보기 ④ 300mA는 어떤 착각에서 나오는가? (`quiz` 그림의 15배)
