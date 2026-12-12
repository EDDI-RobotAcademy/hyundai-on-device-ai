# Lab 3 · 잡음을 줄인 대가: 지연, 리플, 부하

**본문 11, 13, 16, 18, 20, 22절 · 1시수**

필터를 평가할 때는 두 질문을 함께 본다 (본문 11절). 잡음을 얼마나 줄였는가? 실제 신호를 얼마나 늦추거나 약하게 만들었는가? 이 Lab은 같은 질문을 센서 잡음, PWM, 부하, 이동평균에 차례로 적용한다.

## 숫자의 출처

센서 신호(1.5V + 0.5V × 0.5Hz 정현파)와 50Hz 잡음 0.24V는 본문 20절 코드와 같은 **합성 데이터**다. 시뮬레이션은 5000Hz 간격으로 본문 20절의 반복식을 계산한다. PWM은 이상적인 0V·3.3V 펄스다. 실제 핀으로 PWM을 내보내지 않는다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `smoothing_lab.py` | `pwm`: PWM 평균과 리플. `load`: 부하가 있을 때 최종 전압과 τ. `draw`: 그림 5개 |
| `smoothing_exercises.py` | **연습 문제** (학습자가 작성): 샘플 RC 필터, 이동평균, PWM 평균, 부하가 걸린 최종 전압 |
| `check_smoothing_exercises.py` | 연습 문제 점검기 |
| `test_smoothing_lab.py` | 도구 테스트 |

## 1. 계산 (`pwm`, `load`)

```bash
python3 smoothing_lab.py pwm --high-volts 3.3 --duty-percent 30 --pwm-hertz 100 --ohms 3300 --microfarads 10
python3 smoothing_lab.py load --supply-volts 3.3 --ohms 3300 --microfarads 10 --load-ohms 10000
```

출력 예 (본문 13, 16절):

```text
평균 전압 = 3.3 V × 30% = 0.99 V
정상 상태 리플(최고 - 최저) ≈ 209.7 mV (21.2% of 평균)
...
부하 10000 Ω: 최종 = 3.3 × 10000 / (3300 + 10000) = 2.481 V
            τ = (R ∥ RL) × C = 2481.2 Ω × 10 µF = 24.81 ms
```

부하는 최종 전압만이 아니라 속도(τ)도 바꾼다. 본문 16절의 "응답도 달라질 수 있다"를 숫자로 본 것이다.

## 2. 그림 (`draw`)

```bash
python3 smoothing_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `sensor-noise` | 11, 20 | 50Hz 잡음 0.24V → 약 0.023V. 아래 확대: 주황 봉우리가 원하는 신호보다 약 30ms 늦다 |
| `tradeoff` | 08, 22 | τ를 키우면 파란 선(남은 잡음)은 내려가고 빨간 선(95% 응답 시간)은 올라간다. 20ms 마감선 아래에서는 잡음이 43% 이상 남는다 |
| `pwm-smoothing` | 13 | 30% PWM, τ 33ms. PWM 10 / 100 / 1000Hz에서 리플 1822 / 210 / 21mV. 평균 0.99V에 다가가는 데는 셋 다 몇 τ가 걸린다 |
| `loaded-output` | 16 | 무부하 3.3V·33ms vs 10kΩ 부하 2.48V·24.8ms |
| `rc-vs-moving-average` | 18 | 같은 잡음 계단에 RC(ADC 앞)와 이동평균(ADC 뒤). 20ms 창은 50Hz를 정확히 지우지만, 잡음 주파수가 바뀌면 그렇지 않다 |

## 3. 연습 문제

```bash
python3 check_smoothing_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `rc_filter_samples` | 9 | 본문 20절 반복식. α = e^(-Δt/τ). 받은 리스트를 바꾸지 않는다 |
| `moving_average_samples` | 9 | 앞부분은 있는 만큼만 평균. window는 int |
| `pwm_average_volts` | 8 | HIGH × 듀티비 (0~1) |
| `loaded_final_volts` | 7 | 정상 상태에서는 커패시터 전류가 0 → R과 부하의 분압 (2차시 Lab 2) |

다 작성했으면 `rc_filter_samples`에 계단 리스트를 넣고 Lab 1 `capacitor_volts`와 비교해 본다. Δt가 τ보다 충분히 작으면 같은 곡선이 나온다.

## 생각해 볼 것

- 온도 감시에서 `sensor-noise`의 30ms 지연은 문제인가? 보호 장치라면?
- PWM 출력을 RC로 평활해 모터를 돌리면 왜 안 되는가? `loaded-output`을 근거로 답한다.
