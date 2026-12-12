# Lab 1 · 시정수: 출력은 얼마나 늦게 따라가는가

**본문 03~08, 12절 · 1시수**

입력이 0V에서 3.3V로 한순간에 바뀌어도 RC 저역통과 출력은 천천히 오른다. 저항이 전하 이동(전류)을 제한하고, 커패시터는 전하가 쌓여야 전압이 오르기 때문이다. 얼마나 늦는지를 τ = RC 하나로 설명한다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `rc_model.py` | 이상적인 1차 RC 식 모음 (Lab 1~4 도구가 함께 쓴다) |
| `rc_step_lab.py` | `calc`: τ와 시간별 출력. `draw`: 그림 5개 |
| `time_constant_exercises.py` | **연습 문제** (학습자가 작성): τ, 시간별 커패시터 전압, 목표 비율 도달 시간 |
| `check_time_constant_exercises.py` | 연습 문제 점검기 |
| `test_rc_step_lab.py` | 도구 테스트 |

## 1. 계산 (`calc`)

worksheet 1번에 먼저 손으로 τ를 구한다. 10µF = 0.000010F다.

```bash
python3 rc_step_lab.py calc --ohms 3300 --microfarads 10
python3 rc_step_lab.py calc --ohms 10000 --microfarads 10
```

출력 예 (본문 06, 07절):

```text
τ = R × C = 3300 Ω × 10 µF = 0.033 s = 33 ms
입력 0 → 3.3 V로 바뀐 뒤 출력 (처음 0V):
  1τ = 33 ms → 2.09 V (63.2%)
  2τ = 66 ms → 2.85 V (86.5%)
  3τ = 99 ms → 3.14 V (95.0%)
  5τ = 165 ms → 3.28 V (99.3%)
95% 도달 = -τ × ln(0.05) = 98.86 ms
99% 도달 = -τ × ln(0.01) = 152 ms
(Lab 2 미리 보기) 차단 주파수 fc = 1 / (2πRC) = 4.823 Hz
```

## 2. 그림 (`draw`)

```bash
python3 rc_step_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `step-response` | 06, 07 | 1·2·3·5τ의 점. 33ms는 '끝나는 시간'이 아니라 63.2% 지점 |
| `why-not-instant` | 05 | 처음 전류 1mA(R에 3.3V가 다 걸림) → 출력이 오를수록 전류가 줄어 충전이 느려진다. 최종 전하 33µC |
| `rc-comparison` | 08 | τ 10·33·100ms. 20ms 시점에 86% / 45% / 18% |
| `charge-discharge` | 05, 07 | 100ms씩 켜졌다 꺼지는 입력. τ 100ms는 0.87~2.41V 사이만 오르내린다 |
| `highpass-step` | 12 | 같은 R·C에서 저항 양단을 읽으면 켜질 때 +3.3V, 꺼질 때 -3.3V로 뛰고 0으로 돌아온다. 고역통과 = 입력 - 저역통과 |

## 3. 연습 문제

```bash
python3 check_time_constant_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `time_constant_seconds` | 8 | R × C. µF를 F로 바꿔 넣는 것은 호출하는 쪽의 일 |
| `capacitor_volts` | 11 | final + (initial - final) × e^(-t/τ). 충전과 방전을 한 식으로 |
| `time_to_reach_fraction_seconds` | 10 | -τ × ln(1 - 비율). 100%는 영원히 도달하지 못한다 |

## 생각해 볼 것

- `charge-discharge`에서 τ 100ms 필터의 출력은 왜 0V와 3.3V에 닿지 못하는가? 평균값은 얼마 근처인가? (Lab 3 PWM과 연결)
- 고역통과 출력은 "버튼이 눌린 순간"을 알리는 데 쓸 수 있을까? 계속 눌려 있으면 어떻게 보이는가?
