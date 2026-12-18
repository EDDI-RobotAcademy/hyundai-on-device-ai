# Lab 3 · PWM도 결국 타이머가 만든다: 비교값, 주파수와 단계 수, 소프트웨어·하드웨어 PWM, LED·서보

**본문 12~18, 22절 · 1시수**

하드웨어 PWM은 카운터와 비교값 하나로 만든다. 카운터가 비교값보다 작은 동안 핀은 HIGH다.

이 Lab에서 확인하는 것:
- 8틱 주기와 비교값 3으로 37.5%를 만든다(본문 13절).
- 카운터 클록이 1MHz로 정해져 있으면 주파수를 올릴수록 듀티를 거칠게 나눈다(본문 14절).
- 반복문으로 만든 PWM은 CPU가 바쁠 때 흔들린다(본문 15절).
- 3.3V PWM 50%는 1.65V가 아니다(본문 12절).
- LED 밝기와 서보 위치는 듀티를 서로 다르게 읽는다(본문 16·17절).

**시뮬레이션 전용**이다. PWM 주변장치·GPIO에 접근하지 않는다. 본문 22절 ESP32 LEDC 코드는 저장소에 넣지 않았고 실행하지 않았다. 그 코드의 숫자(1000Hz, 8비트, 0·64·128·192)만 계산한다.

## 숫자의 출처

- 다음은 본문 13·14·17·22절의 값이다.
  - 8틱 주기, 비교값 3
  - 1MHz 카운터 ÷ 100·256·1000
  - 서보 20ms 주기의 1.0·1.5·2.0ms
  - LEDC 1000Hz·8비트·듀티 64·128·192
- 아래 값은 모두 **설명용 가정 모델**이다.
  - 소프트웨어 PWM의 지연: 에지마다 평균 15µs, 3% 확률로 200~400µs 끼어듦
  - RC 시간 상수 200µs·10ms
  - LED 밝기 인식: CIE 1976 L* 식. 빛의 양이 듀티에 비례한다고 가정했다.
  - 서보: 1.0~2.0ms ↔ 0~180°. 서보 모델마다 범위가 다르다.
- 비교 규칙(`<` 또는 `<=`)과 "완전 ON" 값은 칩·라이브러리·버전마다 다르다. 실제 규칙은 칩 사양과 해당 버전 문서로 확인한다(본문 22절의 버전 주의).
- Raspberry Pi 4의 하드웨어 PWM 핀(GPIO12·13·18·19, 두 채널)은 보드 문서로 확인할 값이다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `pwm_output_lab.py` | `compare`, `steps`, `levels`, `jitter`, `average`, `servo` 계산. `explore`: 듀티·주파수·카운터 클록·RC 슬라이더 창. `animate`: 8틱 카운터와 핀. `draw`: 그림 6개 |
| `pwm_exercises.py` | **연습 문제** (학습자가 작성): 한 주기의 핀 값, PWM 주파수, 서보 듀티 |
| `check_pwm_exercises.py` | 연습 문제 점검기 |
| `test_pwm_output_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 pwm_output_lab.py compare
python3 pwm_output_lab.py compare --compare 8
python3 pwm_output_lab.py steps
python3 pwm_output_lab.py steps --counter-hertz 80000000 --counts 256 4096
python3 pwm_output_lab.py levels
python3 pwm_output_lab.py jitter
python3 pwm_output_lab.py average
python3 pwm_output_lab.py servo
```

| 명령 | 핵심 결과 |
| --- | --- |
| `compare` | `counter < compare`: 11100000 → 37.5%. `<=`로 바꾸면 11110000 → 50%. `<=` 규칙은 비교값 0이어도 12.5%라 0%를 낼 수 없다 |
| `compare --compare 8` | 100%. 8단계 카운터인데 0%~100%를 내려면 비교값이 0~8의 9가지 필요하다 |
| `steps` | 100틱 → 10,000Hz·1%, 256틱 → 3,906.25Hz·0.391%, 1000틱 → 1,000Hz·0.1% (본문 14절 표) |
| `steps --counter-hertz 80000000 --counts 256 4096` | 카운터가 빠르면 같은 256틱이 312,500Hz, 4096틱(12비트)도 19,531.25Hz |
| `levels` | 듀티 0·64·128·192 → 0·25·50·75%, HIGH 0·250·500·750µs, 이상적 평균 0·0.825·1.650·2.475V. 순간 전압은 언제나 0V 또는 3.3V |
| `jitter` | 하드웨어: 주기 흔들림 폭 0ns, 듀티 25.0% 고정. 소프트웨어: 주기 570.1µs~1.396ms(흔들림 폭 826.1µs), 듀티 0.0~62.6% |
| `average` | 50%, 1kHz를 RC 200µs로 거르면 0.250~3.050V(평균처럼 보이지 않는다). 10ms로 거르면 1.609~1.691V. LED 50%는 약 76%로 보이고, 절반 밝기로 보이려면 듀티 약 18.4%(모델) |
| `servo` | 1.0·1.5·2.0ms → 5·7.5·10%. 8비트 50Hz면 한 단계 78.12µs → 1.0~2.0ms 사이 12.8단계, 약 14.1°씩. 16비트면 0.0549°씩 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 pwm_output_lab.py explore
python3 pwm_output_lab.py explore --snapshot figures/pwm-explore.png
```

- 위: 하드웨어 PWM(파랑)과 소프트웨어 PWM(빨강, 4V 위로 올려 그림)의 핀 전압
- 아래: 하드웨어 PWM을 RC 필터에 통과시킨 전압(0V에서 시작)
- 오른쪽 칸:
  - 한 주기 틱 수·비교값, 실제 주파수·듀티
  - 듀티 조정 단위
  - 평균 전압·흔들림
  - LED 인식 밝기
  - 소프트웨어 PWM 주기 범위

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (1kHz, 25%, 1MHz) | 1000틱, 비교값 250, 듀티 단위 0.1% |
| PWM frequency 15000 | 67틱, 실제 14.93kHz, 실제 듀티 25.37%: 25%를 정확히 낼 수 없다. 듀티 단위 1.49% |
| 위 + Counter clock 80 | 5333틱, 실제 15kHz·25.00%, 듀티 단위 0.0188%. 카운터 클록을 올려야 둘 다 얻는다 |
| RC time constant 0.2 → 20 | 흔들림 2315mV → 31mV. 대신 아래 그림에서 평균에 닿기까지 오래 걸린다 |
| Software PWM delay 100 | 소프트웨어 주기 범위가 넓어진다(571.2µs~1.522ms). 하드웨어는 그대로다 |
| Duty 50 | 평균 1.650V, LED 인식 76% |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 pwm_output_lab.py animate
python3 pwm_output_lab.py animate --compare 0 --save figures/compare-0.gif
```

- 8칸: 카운터 값 0~7. 노란 칸이 지금 값이다.
- 주황 선: 비교값
- 아래: 핀 파형
- 오른쪽: 지금까지의 평균 듀티만큼 밝아지는 화면 속 LED
- 상태 줄: `counter 3 >= compare 3 → pin LOW`처럼 매 틱의 비교 결과. 끝에서 `9/24 ticks = 37.5 %`

PWM 하드웨어는 건드리지 않는다.

## 4. 그림 (`draw`)

```bash
python3 pwm_output_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `compare-8-ticks` | 13 | 8틱 톱니파와 비교값 3, `<` 규칙 37.5%와 `<=` 규칙 50% |
| `frequency-vs-steps` | 14 | 가로축 PWM 주파수, 세로축 듀티 조정 단위. 1MHz 카운터(본문 표의 세 점)와 80MHz 카운터 |
| `software-vs-hardware-pwm` | 15 | 60주기를 겹쳐 그린 파형과 주기 히스토그램. 하드웨어는 한 줄, 소프트웨어는 퍼진다 |
| `instant-vs-average` | 12, 16 | 핀 전압(0V/3.3V)과 RC 200µs·10ms 필터 뒤 전압 |
| `led-perceived-brightness` | 16 | 듀티와 인식 밝기(CIE L* 모델). 50% → 76%, 절반 밝기 → 18.4% |
| `servo-pulses` | 17 | 1.0·1.5·2.0ms 펄스와, 분해능(8~16비트)별 가장 작은 각도 단계 |

## 5. 연습 문제

```bash
python3 check_pwm_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `pwm_levels` | 10 | 카운터 0 ~ 주기−1마다 `counter < compare`면 1. 비교값은 0 ~ 주기 |
| `pwm_frequency_hertz` | 10 | 카운터 클록 ÷ 한 주기 틱 수 (본문 14절 표) |
| `servo_duty_percent` | 10 | HIGH 시간 ÷ 주기 × 100. 펄스가 주기보다 길면 거절 |

## 안전 메모

- LED에는 전류 제한 저항을 둔다(본문 16절).
- DC 모터는 GPIO에 직접 연결하지 않는다. 모터 드라이버, 별도 모터 전원, 공통 GND를 쓴다(본문 18절).
- 서보 전원도 GPIO에서 공급하지 않는다(본문 17절).
- 이 Lab은 화면 속 계산만 한다. 실물 배선은 실물 실습 차시의 안내를 따른다.

## 생각해 볼 것

- 모터 PWM을 20kHz 이상으로 올리고 싶은데 듀티 단위도 0.1%보다 잘게 하고 싶다. 무엇을 바꿔야 하는지 `explore`로 찾는다.
- 본문 22절의 `delay(1000)`이 PWM 파형을 1Hz로 바꾸지 않는 이유를, `jitter`의 하드웨어 결과와 함께 설명한다.
