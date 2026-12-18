# Lab 2 · 기다리지 말고 시각을 확인한다: delay()와 millis(), 놓친 주기, 여러 주기

**본문 07, 08, 11, 19, 20절 · 1시수**

`delay(1000)`은 1초 동안 그 흐름을 멈춘다. 그동안 10ms마다 읽어야 할 센서도, 눌린 버튼도 기다린다.
본문 11절은 기다리는 대신 `(uint32_t)(now - previous_ms) >= PERIOD`로 "시간이 되었는가"를 확인한다.
이 한 줄에는 세 가지 질문이 숨어 있다.
- `millis()`가 0으로 돌아가면?
- 반복문이 잠깐 멈췄다 풀리면 놓친 주기는?
- 10·20·50ms 작업을 한 반복문에 넣으면?

이 Lab에서는 위 질문을 가상 보드 두 대와 가상 반복문으로 시뮬레이션한다.

**시뮬레이션 전용**이다. 본문 11절의 Arduino 코드는 저장소에 넣지 않았고 실행하지 않았다. 같은 논리를 가상 시각으로 계산한다.

## 숫자의 출처

- 다음은 본문 07·11·19·20절의 값이다.
  - `delay(1000)`, 센서 10ms
  - LED 500ms(`PERIOD`), 32비트 `millis()`
  - 작업 10·20·50ms, 실행 시간 12ms
- 아래 값은 모두 **설명용 가정**이다.
  - 반복문 한 바퀴의 다른 일 350µs, 센서 읽기 200µs, 주기 작업 1ms
  - 200ms에 35ms 멈춤
  - 버튼 300ms에 누름
  - 세 작업의 실행 시간 2·3·4ms (본문 19절은 주기만 정한다)
- 32비트 순환(49.71일)은 화면에서 보기 어렵다. 같은 현상을 **16비트 카운터**로 보인다.
- 반복문은 작업을 중간에 끊지 않는다(협력형). RTOS의 선점형 스케줄링은 다루지 않는다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `periodic_loop_lab.py` | `blocking`, `wrap`, `policy`, `schedule` 계산. `explore`: 놓친 주기 처리 슬라이더 창. `animate`: 가상 보드 두 대. `draw`: 그림 5개 |
| `loop_exercises.py` | **연습 문제** (학습자가 작성): 32비트 경과 시간, `previous = now`, `previous += PERIOD` |
| `check_loop_exercises.py` | 연습 문제 점검기 |
| `test_periodic_loop_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 periodic_loop_lab.py blocking
python3 periodic_loop_lab.py blocking --press-ms 1500
python3 periodic_loop_lab.py wrap
python3 periodic_loop_lab.py policy
python3 periodic_loop_lab.py policy --stall-ms 0
python3 periodic_loop_lab.py schedule
python3 periodic_loop_lab.py schedule --sensor-work-ms 12
```

| 명령 | 핵심 결과 |
| --- | --- |
| `blocking` | 2.5초 동안 센서 읽기: `delay(1000)` 방식 1번, 비차단 방식 249번(기대 250번). 300ms에 누른 버튼은 1700.2ms 뒤 vs 0.1ms 뒤에 확인된다 |
| `blocking --press-ms 1500` | `delay()` 방식에서는 500.2ms 뒤. 누른 시각에 따라 반응이 달라진다 |
| `wrap` | 32비트 `millis()`는 49.71일마다 0으로 돌아간다. 16비트로 보이면 뺄셈 방식 `(now - previous) >= PERIOD`는 LED 전환 7번(500ms 간격 그대로), 덧셈 방식 `now >= previous + PERIOD`는 42번(1ms 간격으로 연달아 36번) |
| `policy` | 35ms 멈춤 뒤: `previous = now`는 46번 실행에 격자에서 +37.9ms 밀림. `previous += PERIOD`는 49번 실행에 연달아 5번. 건너뛰기는 46번 실행에 3주기를 버린다 |
| `policy --stall-ms 0` | 멈춤이 없어도 `previous = now`는 매번 조금씩 늦어 +5.0ms 밀린다(드리프트). 나머지 둘은 +0.1ms |
| `schedule` | CPU 사용률 43%. 마감 초과 0번. 통신 작업은 앞 작업 때문에 최대 5ms 늦게 시작한다 |
| `schedule --sensor-work-ms 12` | 사용률 143%. 센서 마감 초과 20번, 제어·통신은 한 번도 실행되지 못한다 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 periodic_loop_lab.py explore
python3 periodic_loop_lab.py explore --snapshot figures/loop-explore.png
```

- 위: 방식별 실행 시각. 빨간 띠는 반복문이 멈춘 구간이다.
- 아래: 실행 시각 − 격자 시각(드리프트)
- 오른쪽 칸: 방식별 실행 수, 버린 주기, 마지막 밀림, 연달아 실행한 최대 횟수

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (35ms 멈춤) | now 46번·+37.9ms, += PERIOD 49번·burst 5, skip 46번·skipped 3 |
| One stall 0 | now만 +5.0ms 밀린다. 멈춤이 없어도 생기는 드리프트다 |
| Other work per loop 500 (stall 0) | 500µs가 10ms를 나눠 떨어지게 하면 세 방식 모두 +0.0ms. 드리프트는 "확인 간격이 주기를 나누지 못할 때" 쌓인다 |
| Task work 12 | 실행 37번. now·+= PERIOD는 +119.8ms까지 밀리고, skip은 11주기를 버리고 +9.8ms에 머문다 |

## 3. 느린 애니메이션 (`animate`): 가상 보드 두 대

```bash
python3 periodic_loop_lab.py animate
python3 periodic_loop_lab.py animate --press-ms 1500 --save figures/two-boards.gif
```

같은 일을 하는 두 보드가 나란히 돈다. 왼쪽 원은 LED다.
- 위: `delay(1000)` 보드
- 아래: 시각을 확인하는 보드
- 상태 줄: 센서 읽기 수, 버튼을 누른 뒤 확인하기까지 걸린 시간

GPIO는 건드리지 않는다.

## 4. 그림 (`draw`)

```bash
python3 periodic_loop_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `blocking-vs-nonblocking` | 07, 08 | 2.5초 동안의 LED·센서 읽기·버튼 확인 시각 |
| `millis-wraparound` | 11 | 16비트 카운터가 0으로 돌아가는 순간, 뺄셈 방식과 덧셈 방식의 LED 전환 |
| `missed-period-policies` | 11 | 35ms 멈춤 전후의 세 방식 실행 시각과 격자 밀림 |
| `multi-rate-schedule` | 19 | 10·20·50ms 작업이 한 반복문에서 번갈아 실행되는 간트 차트 |
| `period-vs-execution` | 20 | 센서 작업이 12ms면 시작 지연이 계속 커지고 다른 작업이 실행되지 못한다 |

## 5. 연습 문제

```bash
python3 check_loop_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `elapsed_ms` | 10 | Python 정수로 `uint32_t` 뺄셈을 흉내 낸다. 결과는 언제나 0 ~ 2³²−1이고, 순환을 건너도 맞아야 한다 |
| `run_times_reset_to_now` | 10 | 실행하면 `previous = now`. 늦은 만큼 다음 실행도 밀린다 |
| `run_times_add_period` | 10 | 실행하면 `previous += period`. 놓친 주기는 연달아 실행된다 |

## 생각해 볼 것

- LED 깜빡임, 센서 평균, 모터 제어 명령 각각에 세 방식 중 어느 것이 맞는지 이유와 함께 적는다.
- Raspberry Pi의 Python에서는 `time.monotonic()`이 넘치지 않는다. 그래도 `policy`의 세 방식 차이는 그대로 남는 이유를 설명한다.
