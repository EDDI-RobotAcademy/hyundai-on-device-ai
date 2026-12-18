# Lab 4 · 타이밍은 설정값이 아니라 측정으로 확인한다: 시각 오차, 로직 애널라이저, 센서 → 판단 → PWM

**본문 08~10, 20, 23, 25, 26, 29, 30절 · 1시수**

코드에 1000Hz라고 적었다고 핀이 1000Hz를 내는 것은 아니다. 본문 23절에서는 실제 주기가 1.02ms, 즉 약 980.4Hz였다.

이 Lab에서 하는 것:
- 측정한 시각 목록으로 최대·평균 오차를 구한다(본문 25절).
- 같은 오차를 **오프셋·드리프트·지터**로 나눈다.
- 가상 로직 애널라이저로 파형을 잰다. 샘플링이 느리면 무엇을 못 보는지 확인한다.
- 마지막으로 센서 → 판단 → PWM 출력까지의 지연을 계산한다.
- 센서 값이 끊겼을 때의 처리를 시뮬레이션한다(본문 26절).

**시뮬레이션 전용**이다. GPIO·로직 애널라이저·오실로스코프·센서에 접근하지 않는다. 애니메이션의 "GPIO18"은 화면 속 이름이다.

## 숫자의 출처

- 다음은 **본문의 가상 사례** 그대로다.
  - 본문 09절 표: 목표 10·20·30·40ms, 실제 10.1·20.4·30.1·40.7ms
  - 본문 10절: 10ms 목표에 실제 10.4ms
  - 본문 23절: 1000Hz 설정, 측정 1.02ms
  - 본문 25절: 목표·측정 시각 8개
- 아래 값은 모두 **설명용 가정**이다.
  - 가상 로직 애널라이저의 샘플링 속도 1MHz·20kHz
  - 센서가 새 값을 내는 간격 12ms·5ms
  - 지연 계산: 센서 갱신 10ms, 읽기 10ms, 통신 0.5ms, 판단 1ms. 새 듀티는 다음 PWM 주기 경계부터 반영된다.
  - 온도 35°C에서 20°C/s 상승
  - 듀티 규칙 30°C → 0%, 50°C → 100%
  - 장애 처리: 30ms 동안 새 값이 없으면 냉각팬 100%
- **안전 출력은 정책이다.** 냉각팬은 "모르면 최대로 식힌다"가 그럴듯하다. 하지만 모터·히터·조향 같은 출력은 정지·감속·유지 중 무엇이 안전한지 그 시스템의 위험 분석으로 정한다. 이 Lab의 값을 그대로 옮기지 않는다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `timing_measurement_lab.py` | `errors`, `analyzer`, `staleness`, `pipeline`, `fault` 계산. `explore`: 오프셋·드리프트·지터 슬라이더 창. `animate`: 가상 로직 애널라이저. `draw`: 그림 6개 |
| `measurement_exercises.py` | **연습 문제** (학습자가 작성): 오차 요약, 간격, 에지로 주파수 구하기 |
| `check_measurement_exercises.py` | 연습 문제 점검기 |
| `test_timing_measurement_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 timing_measurement_lab.py errors
python3 timing_measurement_lab.py analyzer
python3 timing_measurement_lab.py analyzer --actual-period-us 1000 --sample-hertz 1000000 5000
python3 timing_measurement_lab.py staleness
python3 timing_measurement_lab.py pipeline
python3 timing_measurement_lab.py fault
python3 timing_measurement_lab.py fault --timeout-ms 100
```

| 명령 | 핵심 결과 |
| --- | --- |
| `errors` | 본문 25절과 같은 `최대 절대 시각 오차: 0.90 ms`, `평균 절대 시각 오차: 0.375 ms`. 직선으로 나누면 오프셋 +0.150ms, 사건마다 +64µs 드리프트, 남는 지터 표준편차 0.220ms. 간격은 9.50~10.65ms. 본문 09절은 최대 0.7ms·평균 0.325ms, 본문 10절은 10회 뒤 4ms·100회 뒤 40ms |
| `analyzer` | 실제 980.4Hz. 1MHz 샘플링: 주기 1.02ms, 듀티 25.0%. 20kHz 샘플링: 평균 979.9Hz인데 주기 하나하나가 1ms~1.05ms로 보이고 듀티 25.5%. 샘플 간격(50µs)보다 작은 차이는 볼 수 없다 |
| `analyzer --actual-period-us 1000 --sample-hertz 1000000 5000` | 주파수는 맞게 나와도 5kHz 샘플링에서 듀티가 20.0%로 보인다 |
| `staleness` | 10ms마다 읽는데 센서가 12ms마다 새 값이면 100번 중 16번은 같은 값을 다시 읽는다. 5ms마다 새 값이면 절반(100개)을 한 번도 읽지 못한다 |
| `pipeline` | 온도 변화 → PWM 출력 변화: 최소 2.175ms, 평균 11.88ms, 최대 22ms(2000번). 대부분이 센서 갱신 대기·읽기 대기다. 통신+판단은 1.5ms뿐이다 |
| `fault` | 0.3초부터 값이 끊기면 마지막 값 유지 방식은 0.6초에도 듀티 54%(온도대로라면 85% 필요). 30ms 시간 제한을 두면 0.33초부터 안전 출력 100% |
| `fault --timeout-ms 100` | 0.4초부터. 시간 제한이 길수록 늦게 알아챈다. 너무 짧으면 정상적인 지연에도 안전 출력으로 간다 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 timing_measurement_lab.py explore
python3 timing_measurement_lab.py explore --snapshot figures/timing-explore.png
```

10ms 목표의 사건 50개를 합성한다. 오프셋, 사건마다 더해지는 시간(드리프트), 무작위 지터를 섞는다.
- 위: 사건별 오차와 맞춘 직선
- 아래: 이웃 사건의 간격
- 오른쪽 칸: 본문 25절 방식의 최대·평균 오차와, 나눈 성분

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (오프셋 0.2, 지터 0.2) | 평균 0.224ms, 최대 0.624ms |
| Random jitter 0 | 평균·최대 모두 0.200ms, 간격 흔들림 0. 오프셋만 있으면 주기는 완벽하다 |
| Offset 0, jitter 0, extra 50us | 평균 1.225ms, 최대 2.450ms. 간격 흔들림은 0인데 1000번 뒤에는 50ms 밀린다 |
| Offset 0, jitter 0.3 | 평균 0.196ms로 오히려 작지만 간격 흔들림 1.841ms. 평균 오차 하나로는 이 셋을 구분할 수 없다 |

## 3. 느린 애니메이션 (`animate`): 가상 로직 애널라이저

```bash
python3 timing_measurement_lab.py animate
python3 timing_measurement_lab.py animate --sample-kilohertz 20 --save figures/analyzer-20k.gif
python3 timing_measurement_lab.py animate --actual-period-us 1000
```

- 위: 코드가 요청한 파형(1000Hz, 25%)
- 아래: 가상 애널라이저가 GPIO18 파형을 샘플링한 점들
- 상태 줄: 상승 에지가 둘 이상 잡히면 지금까지의 주기·주파수·듀티가 나온다. 끝에서 `1020.0 us → 980.4 Hz, duty 25.0 %`

GPIO와 계측기는 쓰지 않는다.

## 4. 그림 (`draw`)

```bash
python3 timing_measurement_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `jitter-and-drift-examples` | 09, 10 | 본문 09절 표의 지연 막대(매번 다름 = 지터), 본문 10절 10.4ms 반복의 누적(드리프트) |
| `offset-drift-jitter` | 25 | 본문 25절 데이터와 맞춘 직선, 평균 오차가 비슷한 세 경우(오프셋·드리프트·지터만) |
| `logic-analyzer` | 23 | 설정 1000Hz vs 핀 1.02ms, 1MHz·20kHz 샘플링으로 잰 결과 |
| `sensor-staleness` | 08 | 센서가 값을 만드는 시각과 코드가 읽는 시각, 같은 값을 다시 읽는 순간 |
| `sensor-to-pwm-latency` | 20, 26 | 한 사례의 단계별 시각과 2000번의 지연 분포 |
| `sensor-fault-timeout` | 26 | 실제 온도와 코드가 믿는 온도, 마지막 값 유지 vs 시간 제한 → 안전 출력 |

## 5. 연습 문제

```bash
python3 check_measurement_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `error_summary` | 10 | 본문 25절 코드를 함수로. 절댓값의 최대와 평균. 길이가 다르면 거절 |
| `intervals` | 10 | 이웃한 시각의 차. 지터는 오차보다 간격으로 본다 |
| `frequency_from_edges` | 10 | 평균 주기 = (마지막 − 처음) ÷ (에지 수 − 1). 시각이 증가하지 않으면 거절 |

## 생각해 볼 것

- 본문 29절 개념 확인의 ③(`delay(1000)`이 1kHz PWM을 1Hz로 만든다)이 틀렸음을, 가상 애널라이저로 측정한다면 어떻게 보일지 적는다.
- 실물 실습에서 로직 애널라이저를 쓸 때 기록할 항목을 정한다. 설정값, 측정값, 샘플링 속도, 측정 시간, 측정 지점(핀·GND)을 포함한다.
