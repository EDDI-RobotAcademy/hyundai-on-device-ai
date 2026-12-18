# Lab 3 · 실제 ADC의 오차: 12비트라도 정확도는 12비트가 아니다

**본문 15, 17~19절 · 1시수**

Lab 2의 ADC는 완벽한 계단이었다. 실제 ADC에는 범위 밖 입력(포화), 매번 다른 값(잡음), 전체가 치우치거나(오프셋) 기울거나(이득) 휘는(비선형) 오차가 있다. 이 Lab은 각 오차를 따로 그려 보고, 보정과 평균이 어떤 오차를 줄이고 어떤 오차를 남기는지 확인한다.

## 숫자의 출처

`error_model.py`의 오프셋 30mV, 이득 0.97, 휨 20mV, 잡음 2mV는 그림을 읽기 쉽게 고른 **설명용 가정**이다. ESP32나 다른 칩의 사양·측정값이 아니다. 반복 측정 값은 고정된 seed(기본 7)로 만든 **합성 데이터**라 실행할 때마다 같다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `error_model.py` | `CodeRange` 세 가지, 합성 오차 모델 `AdcErrors`, 예시 값 `EXAMPLE_ERRORS` |
| `adc_error_lab.py` | `calibrate`: 2점 보정. `repeat`: 반복 측정 통계. `draw`: 그림 5개 |
| `adc_error_exercises.py` | **연습 문제** (학습자가 작성): 반복 측정 통계, 포화 판정, 2점 보정 |
| `check_adc_error_exercises.py` | 연습 문제 점검기 |
| `test_adc_error_lab.py` | 도구 테스트 |

## 1. 계산 (`repeat`, `calibrate`)

```bash
python3 adc_error_lab.py repeat --volts 1.65
python3 adc_error_lab.py repeat --volts 1.65 --noise-millivolts 0.2
python3 adc_error_lab.py calibrate --low-code 406 --low-volts 0.3 --high-code 3657 --high-volts 3.0 --code 160 2048 3892 4095
```

출력 예:

```text
합성 데이터: 1.65 V + 잡음 σ 2 mV, 200번 읽음 (seed 7)
처음 8개: 2048, 2048, 2047, 2045, 2046, 2045, 2048, 2051
평균 2047.13, 표준편차 2.19 코드 (1.76 mV), 범위 2041 ~ 2053
...
보정 직선: 전압 = 0.83051 mV × 코드 -37.19 mV
코드 160: 보정 전 0.1293 V → 보정 후 0.0957 V
```

`calibrate`의 코드 406·3657은 예시 ADC(`EXAMPLE_ERRORS`, 잡음 제외)에 0.3V·3.0V를 넣었을 때의 코드다. 코드 160은 0.1V를 넣었을 때의 코드라서, 보정 뒤 값이 0.1V에 가까워진다.

## 2. 그림 (`draw`)

```bash
python3 adc_error_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `saturation` | 15 | 4.0V까지 오르는 입력이 시간의 28% 동안 4095에 붙는다. 그동안 실제 높이는 알 수 없다 |
| `repeated-readings` | 17 | 고정된 1.65V를 500번: 2039~2054로 흩어진다. 1.65V가 2047/2048 경계라 평균은 2047.5 근처 |
| `error-types` | 18 | 같은 12비트인데 오프셋은 어디서나 +30mV, 이득은 3.0V에서 -90mV, 휨은 가운데에서 +20mV |
| `two-point-calibration` | 19 | 0.3V·3.0V로 보정하면 최대 오차 64mV → 14mV. 남은 것은 휨. 1.65V에서는 보정 전에도 거의 맞는다 |
| `averaging-limits` | 17, 18 | N개 평균: 흔들림은 약 1/√N(3.7 → 0.25mV), 오프셋 10mV는 그대로 |

## 3. 연습 문제

```bash
python3 check_adc_error_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `reading_statistics` | 8 | 평균과 모집단 표준편차(N으로 나눔). 받은 리스트를 바꾸지 않는다 |
| `classify_code` | 10 | 0이면 AT_ZERO, 최대 코드면 AT_FULL_SCALE |
| `two_point_calibration` | 9 | 두 점을 지나는 직선의 기울기·오프셋. 순서가 틀리면 거절 |

## 생각해 볼 것

- `repeated-readings`의 흔들림을 보고 "센서가 고장"이라고 단정하기 전에 무엇을 먼저 분리해서 확인해야 할까? (본문 17절의 다섯 원인)
- 보정을 상온에서 했다. 겨울 야외에서 같은 보정을 믿어도 될까? (본문 19절의 질문 4)
