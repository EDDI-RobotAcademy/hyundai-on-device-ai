# Lab 2 · 파형 읽기: 숫자는 측정에서 나온다

**본문 11, 12, 18, 21, 25, 28절 · 1시수**

오실로스코프는 전압을 시간에 따라 보여 준다. 로직 분석기는 문턱을 기준으로 HIGH·LOW를 판정해 에지 사이 시간을 잰다. 멀티미터는 숫자 하나를 보여 준다. 이 Lab은 합성 캡처에서 주파수와 듀티비를 직접 읽어 내고, 잡음·느린 에지·지터가 그 읽기를 어떻게 망치는지 본다.

## 숫자의 출처

`capture_model.py`의 캡처는 계산으로 만든 **합성 데이터**다(고정 seed). 상승 시간·잡음·지터의 크기, 두 문턱(1.2V·2.1V), 소프트웨어 PWM의 지터 σ 20µs는 모두 **설명용 가정**이다. 오실로스코프·로직 분석기·Raspberry Pi의 측정값이 아니고, 실제 장비의 판정 알고리즘과 같다고 주장하지 않는다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `capture_model.py` | 합성 캡처 만들기, 문턱 판정(하나·두 개), 상승 에지 찾기, 주파수·듀티비 측정 |
| `signal_lab.py` | `read`: 주기·HIGH 시간 → 숫자. `measure`: 합성 캡처를 다시 잰다. `explore`: 슬라이더 창. `draw`: 그림 5개 |
| `signal_exercises.py` | **연습 문제** (학습자가 작성): 문턱 판정, 상승 에지, 주파수·듀티비 측정 |
| `check_signal_exercises.py` | 연습 문제 점검기 |
| `test_signal_lab.py` | 도구 테스트 |

## 1. 계산 (`read`, `measure`)

```bash
python3 signal_lab.py read --period-ms 2 --high-ms 1.2
python3 signal_lab.py measure --hertz 500 --duty 60
python3 signal_lab.py measure --hertz 1000 --duty 30 --rise-microseconds 100 --noise-millivolts 150
python3 signal_lab.py measure --hertz 1000 --duty 100
```

출력:

```text
주파수 = 1 / 2 ms = 500 Hz
듀티비 = 1.2 / 2 × 100 = 60%
LOW 시간 = 2 - 1.2 = 0.8 ms
이상적 평균 = 면적 3.3 V × 1.2 ms ÷ 2 ms + 0 V = 1.98 V
→ 평균은 파형의 높이가 아니라 면적을 시간으로 나눈 값이다 (본문 12절)
...
측정: 500 Hz, 듀티비 60.0% (상승 에지 9개)
...
측정: 4262.48 Hz, 듀티비 30.0% (상승 에지 82개)
주기 하나하나: 최소 2.0 µs, 최대 999.0 µs
→ 상승 에지가 예상(약 19개)보다 많다. 문턱 근처 잡음이 가짜 에지를 만든다 (본문 18, 25절)
...
측정 불가: 상승 에지가 0개뿐이라 주기를 잴 수 없다 (0%·100%이거나 캡처가 짧다)
```

세 번째 명령은 설정이 1kHz인데 4262Hz로 잰다. 코드가 틀린 것이 아니라, 느린 에지가 문턱 근처에 머무는 동안 잡음이 문턱을 여러 번 넘나든 결과다. 네 번째 명령은 "0Hz"라고 답하지 않고 "측정 불가"라고 답한다. 에지가 없다는 것과 주파수가 0이라는 것은 다른 결과다.

본문 28절의 문제는 `read --period-ms 4 --high-ms 1`로 확인할 수 있다. **worksheet 5번 Q1을 먼저 풀고** 실행한다.

## 2. 슬라이더 창 (`explore`)

```bash
python3 signal_lab.py explore
python3 signal_lab.py explore --noise-millivolts 200 --rise-microseconds 150 --snapshot figures/explore-noisy.png
```

1kHz 30% 합성 신호를 5ms 동안 찍은 캡처다. 슬라이더 네 개로 캡처를 망가뜨리거나 판정을 바꾼다.

| 슬라이더 | 해 볼 것 |
| --- | --- |
| Noise σ | 0 → 200mV. 상승 시간이 0이면 에지 수가 거의 그대로다. 왜일까? |
| Edge jitter σ | 0 → 50µs. 평균 주파수는 거의 그대로인데 `Periods` 범위가 넓어진다 |
| Rise time | 150µs로 두고 잡음을 올린다. 가짜 에지(`Extra edges`)가 생긴다 |
| Logic threshold | 상승 시간 300µs에서 문턱을 3.1V로 올리면? 0.3V로 내리면 듀티비는? |

오른쪽 `Edges: n (true: 4)`의 n이 4와 다르면 측정이 틀린 것이다.

## 3. 그림 (`draw`)

```bash
python3 signal_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `scope-1khz-30` | 11 | 오실로스코프 화면에서 읽는 다섯 가지: HIGH, LOW, 주기, HIGH 시간, 듀티비 |
| `read-500hz-60` | 12 | 주기 2ms, HIGH 1.2ms → 500Hz, 60%. 평균 1.98V는 면적 ÷ 시간 |
| `three-instruments` | 18 | 1kHz 50%와 100Hz 50%: 오실로스코프·로직 분석기는 다르게, 평균값은 둘 다 1.65V |
| `noise-and-threshold` | 18, 25 | 4ms에 진짜 상승 에지 3개. 문턱 하나는 28개, 문턱 두 개(히스테리시스)는 3개 |
| `software-vs-hardware-timing` | 21 | 1kHz 200ms: 하드웨어 타이머는 주기가 모두 1000µs, 소프트웨어 PWM(가정)은 934~1069µs |

## 4. 연습 문제

```bash
python3 check_signal_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `logic_levels` | 8 | 문턱 이상이면 True. nan 샘플은 판정하지 않고 거절. 받은 리스트를 바꾸지 않는다 |
| `rising_edges` | 8 | False 다음 True인 위치. 0번 샘플은 에지가 아니다. bool이 아니면 거절 |
| `measure_pwm` | 8 | 첫~마지막 상승 에지 사이의 완전한 주기만 쓴다. 에지가 2개 미만이면 거절 |

다 작성했으면 `capture_model.synthetic_capture`로 만든 전압 배열을 `.tolist()`로 바꿔 내 함수에 넣고, `measure` 명령의 결과와 같은지 비교해 본다.

## 생각해 볼 것

- 본문 21절의 `PWMLED`가 소프트웨어로 PWM을 만든다면, LED 밝기에는 지터가 보일까? 서보 신호라면? (Lab 4 `servo-pulses`)
- `three-instruments`에서 평균값만 보고 "1kHz PWM이 잘 나온다"고 판단할 수 있을까?
