# Lab 1 · 타이머는 세고, 인터럽트는 알린다: 분주·카운터·알람·ISR

**본문 01~06, 24절 · 1시수**

타이머가 하는 일은 세 가지다.
- 80MHz 클록을 분주기로 나눠 1MHz로 만든다.
- 그 틱을 세다가 비교값(알람)에 닿으면 알린다.
- 자동 재시작(auto-reload)으로 0부터 다시 센다.

알람 시각이 정확해도 **ISR이 시작하는 시각**은 그때 CPU가 무엇을 하고 있는지에 달려 있다.

이 Lab에서는 다음을 한다.
- 본문 24절 계산을 재현한다.
- 16비트 카운터에 100ms가 들어가는지 본다.
- 알람 → ISR 시작까지의 지연, ISR이 길어질 때 사라지는 알람, CPU 시간 배분을 시뮬레이션한다.

**시뮬레이션 전용**이다. 타이머·GPIO에 접근하지 않는다. 본문 05·06절의 ESP32 타이머는 가상 타이머로 바꿔 계산한다.

## 숫자의 출처

- 80MHz ÷ 80 = 1MHz, 1틱 1µs, 10ms = 10,000틱, 비교값 1000(1ms)은 본문 04·05·24절의 값이다.
- 아래 값은 모두 **설명용 가정**이다.
  - 카운터 폭 16비트
  - ISR 20µs, 인터럽트 진입 2µs
  - 더 높은 우선순위 작업 400µs / 3.7ms마다
  - 긴 ISR 1.2ms
- 대기 중 알람 플래그는 하나만 있다고 가정했다. 플래그가 이미 서 있는데 다음 알람이 오면 그 알람은 사라진다.
- 실제 칩의 카운터 폭, 인터럽트 우선순위, 진입 시간은 데이터시트로 확인한다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `timer_interrupt_lab.py` | `timer`, `isr` 계산. `explore`: 분주·비교값·ISR 길이 슬라이더 창. `animate`: 카운터·CPU·알람 플래그·LED. `draw`: 그림 4개 |
| `timer_exercises.py` | **연습 문제** (학습자가 작성): 필요한 틱 수, 자동 재시작 카운터, ISR 시작 시각 |
| `check_timer_exercises.py` | 연습 문제 점검기 |
| `test_timer_interrupt_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 timer_interrupt_lab.py timer
python3 timer_interrupt_lab.py timer --period-ms 100
python3 timer_interrupt_lab.py isr
python3 timer_interrupt_lab.py isr --isr-us 1200
python3 timer_interrupt_lab.py isr --isr-us 500 --other-busy-us 0
```

| 명령 | 핵심 결과 |
| --- | --- |
| `timer` | 본문 24절과 같은 `timer clock: 1,000,000 Hz`, `tick period: 1.0 us`, `10ms count: 10,000 ticks`. 16비트 카운터에 100µs·1ms·10ms는 들어가지만 100ms(100,000틱)는 들어가지 않는다. 분주를 125로 키우면 64,000틱으로 들어가지만 1틱이 1.562µs로 거칠어진다 |
| `isr` | 알람 → ISR 본문 시작 지연: 최소 2µs, 평균 32µs, 최대 402µs. 놓친 알람 0번. CPU 시간: ISR 2.0%, 다른 작업 10.8%, 일반 코드 87.2% |
| `isr --isr-us 1200` | ISR이 알람 간격(1ms)보다 길다. 지연 최대 1.22ms, 놓친 알람 12번(50번 중). 일반 코드 0.2%: `loop()`가 멈춘 것처럼 보인다 |
| `isr --isr-us 500 --other-busy-us 0` | 알람은 하나도 놓치지 않지만 CPU의 50%를 ISR이 쓴다 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 timer_interrupt_lab.py explore
python3 timer_interrupt_lab.py explore --snapshot figures/timer-explore.png    # 창 없이 PNG로
```

- 위: 카운터 톱니파와 알람 시각(타이머 클록 = 80MHz ÷ 분주)
- 아래: 알람마다 ISR 시작 지연. 놓친 알람은 따로 표시된다.
- 오른쪽 칸: 타이머 클록, 1틱 길이, 알람 간격, 지연 최소·최대, 놓친 알람 수, CPU 시간 배분

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 | 1MHz, 1틱 1µs, 알람 1ms마다. 지연 최대 402µs(다른 작업이 진행 중일 때 온 알람). 놓친 알람 0 |
| Prescaler 160 | 타이머 클록 500kHz, 1틱 2µs. 같은 비교값 1000이 2ms가 된다 |
| ISR length 1200 | 놓친 알람 12 / 50, 일반 코드 0.2% |
| ISR length 500, Higher-priority work 0 | 지연은 2µs로 일정하지만 일반 코드는 50% |
| Higher-priority work 900, every 1.5 | 놓친 알람은 0인데 지연 최대 702µs. 다른 작업이 60.4%를 쓴다 |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 timer_interrupt_lab.py animate
python3 timer_interrupt_lab.py animate --isr-us 1200 --save figures/long-isr.gif
```

- 카운터가 0 → 1000을 세고 0으로 돌아가는 모습
- CPU 시간줄: 일반 코드 / 다른 작업 / ISR
- 알람 플래그 램프: 알람이 왔지만 ISR이 아직 시작하지 못한 동안 켜진다.
- ISR이 토글하는 화면 속 LED

`--isr-us 1200`으로 두면 플래그가 켜진 채 다음 알람이 와서 알람이 사라지는 순간이 보인다. GPIO는 건드리지 않는다.

## 4. 그림 (`draw`)

```bash
python3 timer_interrupt_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `timer-pipeline` | 03, 04, 05, 24 | 80MHz → ÷80 → 1MHz → 카운터 0~999 → 알람 → 자동 재시작 |
| `ticks-for-periods` | 04 | 주기별 필요한 틱 수와 16비트 한계, 100ms를 넣으려면 분주를 얼마로? |
| `interrupt-latency` | 05, 06 | 알람 시각과 ISR이 실제로 시작한 시각, 다른 작업과 겹칠 때의 지연 |
| `long-isr` | 06, 27 | ISR 길이를 늘려 가며 놓친 알람 비율과 일반 코드에 남는 시간 (다른 작업 없이 ISR만: 1.2ms에서 50번 중 8번을 놓친다) |

## 5. 연습 문제

```bash
python3 check_timer_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `ticks_for_period` | 11 | 입력 클록 ÷ 분주 × 주기. 정수 틱이 아니면 반올림하지 말고 거절한다 |
| `counter_after` | 10 | 자동 재시작 카운터는 나머지 연산이다: (2500, 1000) → 500 |
| `isr_start_times` | 10 | ISR은 한 번에 하나: max(알람 시각, 앞 ISR 끝) |

## 생각해 볼 것

- ISR 안에서 센서 통신을 하면 안 되는 이유를 `long-isr` 그림의 숫자로 설명한다.
- 이전 차시 Lab 2(분주·타이머)와 이 Lab의 차이: 이전 차시는 "얼마나 정확히 세는가", 이번에는 "센 다음 CPU가 언제 반응하는가"다.
