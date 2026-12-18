# Lab 3 · 해상도와 평활: 무엇을 얼마나 세밀하게, 얼마나 빨리

**본문 14~17, 22, 24절 · 1시수**

PWM은 타이머가 센 숫자로 만든다. 그래서 듀티비도 단계가 정해져 있고, 같은 타이머에서 주파수를 올리면 단계가 줄어든다. 또 PWM은 DAC가 아니다. 평균에 가까운 전압이 필요하면 RC로 평활한다. 이때 τ를 키우면 리플은 줄지만 응답이 느려진다.

## 숫자의 출처

RC는 3차시 `rc_model.py`의 이상적 1차 모델(출력에 부하 없음)이고, 커패시터는 0V에서 시작한다. 리플은 같은 파일의 정상 상태 식(`pwm_ripple_volts`)이고, 시뮬레이션 결과와 일치하는지 테스트로 확인한다. 타이머 클록 80MHz는 **설명용 가정**이다. 실제 ESP32 LEDC의 클록 원천·분주·최대 비트는 칩과 공식 문서를 따른다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `filter_lab.py` | `resolution`, `count`, `smooth` 계산. `explore`: 슬라이더 창. `draw`: 그림 6개 |
| `filter_exercises.py` | **연습 문제** (학습자가 작성): 카운터 값 → 듀티비, 최대 비트, 응답 시간 |
| `check_filter_exercises.py` | 연습 문제 점검기 |
| `test_filter_lab.py` | 도구 테스트 |

## 1. 계산 (`resolution`, `count`, `smooth`)

```bash
python3 filter_lab.py resolution --hertz 1000 5000 20000 1000000
python3 filter_lab.py count --count 64 --bits 8
python3 filter_lab.py smooth --hertz 1000 --duty 35 --tau-ms 5
```

출력:

```text
타이머 클록 80 MHz (설명용 가정)
1000 Hz: 한 주기에 80000번 셈 → 최대 16비트 (65536단계, 한 단계 0.001526%)
5000 Hz: 한 주기에 16000번 셈 → 최대 13비트 (8192단계, 한 단계 0.01221%)
20000 Hz: 한 주기에 4000번 셈 → 최대 11비트 (2048단계, 한 단계 0.04883%)
1000000 Hz: 한 주기에 80번 셈 → 최대 6비트 (64단계, 한 단계 1.562%)
...
8비트: 값 0~255 (256개). 64 / 256 = 25%
...
평균(목표) = 0.35 × 3.3 V = 1.155 V
정상 상태 리플(최고 - 최저) = 150 mV
RC 차단 주파수 fc = 1 / (2πτ) = 31.8 Hz, PWM 1000 Hz는 fc의 31.4배
듀티비를 바꾼 뒤 남은 차이가 1%가 되기까지 = 4.6τ = 23 ms
```

`count`는 본문 22절의 `ledcWrite(LED_PIN, 64)`가 8비트에서 약 25%라는 계산이다. 100%에 해당하는 값이 255인지 256인지는 API·버전마다 다르므로 공식 문서로 확인한다.

## 2. 슬라이더 창 (`explore`)

```bash
python3 filter_lab.py explore
python3 filter_lab.py explore --tau-milliseconds 20 --snapshot figures/explore-tau20.png
```

- 위 그림: 0V에서 시작한 RC 출력이 60ms 동안 평균(빨간 점선)으로 다가간다. 회색 점선은 남은 차이가 1%가 되는 4.6τ다.
- 아래 그림: 마지막 세 PWM 주기를 확대한 리플.
- 오른쪽 숫자: fc, PWM/fc 비율, 목표 전압, 리플(mV p-p), 1% 도달 시간, 60ms 안에 도달했는지.

| 해 볼 것 | 볼 것 |
| --- | --- |
| τ 1 → 20ms | 리플은 줄고 1% 도달 시간은 늘어난다. 20ms면 60ms 안에 도착하지 못한다 |
| τ 5ms에서 주파수 100 → 5000Hz | 응답 시간은 그대로인데 리플이 줄어든다. 왜 "주파수를 높이면 되지"가 공짜가 아닌가? (`resolution`) |
| 듀티비 50%와 10% | 같은 τ·주파수에서 리플이 가장 큰 듀티비는? |

## 3. 그림 (`draw`)

```bash
python3 filter_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `three-bit-steps` | 14 | 3비트 카운터는 12.5% 단위. 30%를 원해도 25% 또는 37.5% |
| `frequency-vs-resolution` | 14 | 80MHz(가정)에서 1kHz 16비트, 5kHz 13비트, 20kHz 11비트, 100kHz 9비트, 1MHz 6비트 |
| `adc-pwm-dac` | 15 | ADC: 전압 → 숫자, PWM: 설정 → 펄스, DAC: 숫자 → 전압 |
| `rc-35-percent` | 16 | 1kHz 35%, τ 5ms: 평균 1.155V, 리플 150mV, 1%까지 23ms |
| `tau-tradeoff` | 17 | 듀티 20% → 70%. τ 1·5·20ms의 리플 681·139·35mV, 1%까지 4.6·23·92ms |
| `pin-vs-after-filter` | 24 | 같은 1kHz 60%: 핀은 0V↔3.3V, RC 뒤는 1.89~2.05V |

## 4. 연습 문제

```bash
python3 check_filter_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `duty_from_count` | 14 | count / 2^bits × 100. 이 실습의 약속은 2^bits = 100% |
| `largest_resolution_bits` | 11 | 2^B ≤ timer / pwm 인 가장 큰 B. 딱 맞는 경우(1024)를 놓치지 않는다 |
| `settling_seconds` | 10 | τ × ln(100 / 남은 %). 1%면 약 4.6τ |

## 생각해 볼 것

- RC 출력에 LED나 다른 회로를 연결하면 `smooth`의 숫자가 그대로일까? (본문 15절의 "부하 영향", 2차시의 부하 효과)
- 센서 값을 보고 듀티비를 바꾸는 제어(Lab 4 `fan`)에 τ 20ms 필터를 넣으면, 제어가 반응하기까지 얼마나 걸릴까?
