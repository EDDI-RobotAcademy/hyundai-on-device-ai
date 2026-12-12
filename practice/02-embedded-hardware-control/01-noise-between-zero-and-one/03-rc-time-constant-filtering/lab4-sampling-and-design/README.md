# Lab 4 · 샘플링 전에 걸러야 하는 이유, 그리고 τ를 고르는 법

**본문 14, 15, 18, 21, 22절 · 1시수**

ADC는 정해진 순간에만 전압을 잰다. 너무 빠른 변화를 드문드문 재면 느린 가짜 변화가 되고(에일리어싱), 샘플링 뒤에는 진짜 느린 변화와 구별할 수 없다. 그래서 고주파는 ADC **앞**에서 줄인다. 그 필터의 τ는 "얼마나 조용해야 하는가"와 "얼마나 빨리 반응해야 하는가"라는 두 요구사항으로 고른다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `design_model.py` | `FilterVerdict` 네 가지 |
| `sampling_lab.py` | `alias`: 보이는 주파수. `design`: τ 범위와 판정. `draw`: 그림 4개 |
| `sampling_exercises.py` | **연습 문제** (학습자가 작성): 에일리어싱 주파수, τ 범위, 판정 |
| `check_sampling_exercises.py` | 연습 문제 점검기 |
| `test_sampling_lab.py` | 도구 테스트 |

## 1. 계산 (`alias`, `design`)

```bash
python3 sampling_lab.py alias --signal-hertz 9 --sample-hertz 10
python3 sampling_lab.py design --deadline-ms 1000 --settle-percent 95 --noise-hertz 50 --max-noise-percent 10 --microfarads 10
python3 sampling_lab.py design --deadline-ms 20 --settle-percent 95 --noise-hertz 50 --max-noise-percent 10
```

출력 예:

```text
잡음 조건: 50 Hz를 10% 이하로 → τ ≥ 31.67 ms
마감 조건: 1000 ms 안에 95% → τ ≤ 333.8 ms
가능한 τ 범위: 31.67 ~ 333.8 ms
C = 10 µF이면 R = 3167.14 ~ 33380.8 Ω
본문의 3.3kΩ·10µF (τ 33ms): meets_both
```

20ms 마감에서는 τ ≤ 6.676ms인데 잡음 조건은 τ ≥ 31.67ms라 범위가 없다. 1차 RC 하나로는 풀 수 없는 요구사항이다. 마감, 1초, "50Hz를 10% 이하로"는 이 실습에서 정한 **설명용 요구사항**이다.

## 2. 그림 (`draw`)

```bash
python3 sampling_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `aliasing-9hz` | 15 | 9Hz를 10Hz로 재면 점들이 1Hz처럼, 100Hz로 재면 9Hz 그대로 |
| `alias-map` | 15 | 10Hz 샘플링은 모든 주파수를 0~5Hz로 접는다. 9·11·19·21Hz가 모두 1Hz |
| `anti-aliasing` | 14, 15, 18 | 49Hz 잡음을 50Hz로 샘플링 → ±0.24V의 가짜 1Hz. 샘플 뒤 이동평균은 ±0.225V까지만 줄이고, ADC 앞 RC는 ±0.024V로 줄인다 |
| `design-window` | 08, 22 | 파랑(조용함)과 빨강(빠름)이 겹치는 초록 구간. 온도 감시는 33ms가 그 안, 보호 장치는 겹치는 곳이 없다 |

## 3. 연습 문제

```bash
python3 check_sampling_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `alias_frequency_hertz` | 11 | \|f - fs × round(f/fs)\|. 나머지(%)만 쓰면 9Hz가 9Hz로 나온다 |
| `time_constant_window_seconds` | 9 | 잡음 조건이 최소, 마감 조건이 최대. 범위가 비어도 그대로 돌려준다 |
| `judge_filter_design` | 10 | 범위가 비어 있으면 그 사이의 τ는 NEITHER |

## 생각해 볼 것

- 본문 21절 표의 "ADC 값이 불규칙하게 튄다"를 볼 때, 에일리어싱과 ADC 설정 오류를 어떻게 구별할 수 있을까? (샘플링 주파수를 바꿔 보면 가짜 주파수가 어떻게 되는가?)
- 보호 장치처럼 범위가 없을 때, 요구사항을 바꾸지 않고 시도할 수 있는 방법은 무엇인가? (본문 15절의 "더 높은 차수의 필터")
