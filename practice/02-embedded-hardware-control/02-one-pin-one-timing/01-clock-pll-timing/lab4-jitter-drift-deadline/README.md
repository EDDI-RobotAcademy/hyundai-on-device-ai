# Lab 4 · 시간의 품질: 지터, 드리프트, 마감 — 그리고 Raspberry Pi에서 직접 재기

**본문 10, 13~17, 19, 21, 23, 24절 · 1시수**

정확한 클록이 있어도 시간 문제는 남는다.
- 이벤트가 매번 조금씩 흔들린다(지터).
- 기준이 조금씩 벌어진다(드리프트).
- 일이 다음 주기 전에 끝나지 않는다(마감 초과).

이 Lab은 세 단계로 진행한다.
1. 세 문제를 시뮬레이션 슬라이더 창으로 나눠 본다.
2. 같은 질문을 **Raspberry Pi에서 실제 루프로 잰다**(`periodic_loop_probe.py`). Linux는 실시간 운영체제가 아니다. "10ms마다"라고 쓴 코드가 실제로 몇 ms마다 도는지, 방식에 따라 늦음이 쌓이는지를 숫자로 확인한다.
3. 본문 21절 ESP-IDF 예제(`vTaskDelay` + `esp_timer_get_time`)와 같은 질문을 Raspberry Pi의 `time.sleep`으로 잰다.

## 숫자의 출처

- 20ppm·하루 1.728초(본문 14절), 처리 2+1+1+1ms와 기한 10ms(본문 15절), 10·50·100·1000Hz(본문 13절)는 본문의 숫자다.
- 다음은 모두 **설명용 가정**이다.
  - 시작 지연 분포(기본 20µs + |정규분포|)
  - 7ms 통신 대기
  - 빈 반복 한 번에 4사이클
  - 읽기 루프 간격 평균 10.4ms
  - 자이로 90°/s
  - 보이게 키운 2% 드리프트
- FreeRTOS tick 그림은 `pdMS_TO_TICKS`의 정의(정수 나눗셈)와 "tick 경계에서 깨어난다"는 **모델**로 계산했다. ESP32에서 실행한 결과가 아니다. tick 주기(100Hz, 1000Hz)는 프로젝트 설정의 예다.
- `periodic_loop_probe.py`의 숫자는 **그 장비에서 잰 값**이다. 이 저장소에서는 Windows PC에서만 실행해 보았다. Raspberry Pi 결과는 아직 없다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `timing_quality_lab.py` | `drift`, `deadline`, `sampling`, `tick`, `power` 계산. `explore`: 10ms 주기 작업 시뮬레이션. `draw`: 그림 6개 |
| `periodic_loop_probe.py` | **실제 측정**: relative / absolute / busy 세 방식의 주기 루프. `sleep` 요청과 실제 경과 (GPIO 없음) |
| `timing_exercises.py` | **연습 문제** (학습자가 작성): 드리프트, 마감까지 남는 시간, 측정 시각의 간격 통계 |
| `check_timing_exercises.py` | 연습 문제 점검기 |
| `test_timing_quality_lab.py` | 도구 테스트 (측정기는 가짜 시계로 시험한다) |

## 1. 계산

```bash
python3 timing_quality_lab.py drift --ppm 20
python3 timing_quality_lab.py deadline --budget-ms 10 --steps-ms 2 1 1 1
python3 timing_quality_lab.py deadline --budget-ms 10 --steps-ms 2 1 1 1 7
python3 timing_quality_lab.py sampling --hertz 10 50 100 1000
python3 timing_quality_lab.py tick --tick-hertz 100 --milliseconds 5 15 100
python3 timing_quality_lab.py power --from-megahertz 240 --to-megahertz 80
```

출력 (일부):

```text
+20 ppm, 86400초: +1.728초 (10ms 주기 하나에서는 +0.2µs)
처리 2 + 1 + 1 + 1 = 5 ms, 기한 10 ms: 남는 시간 5 ms
처리 2 + 1 + 1 + 1 + 7 = 12 ms, 기한 10 ms: 마감 2 ms 초과 → 다음 주기의 작업과 겹친다
5 ms → 0 tick: 지연이 생기지 않는다 (다른 작업에 양보만 한다)
15 ms → 1 tick: 실제 대기 약 거의 0 ~ 10 ms (+ 스케줄링 지연)
전압이 같으면 동적 전력 비율 = f 비율 = 80 / 240 = 0.333
```

## 2. 슬라이더 창 (`explore`): 10ms 주기 작업

```bash
python3 timing_quality_lab.py explore
python3 timing_quality_lab.py explore --processing-milliseconds 6 --extra-milliseconds 6 --jitter-microseconds 1000
```

- 위 그림: 작업이 실제로 시작한 간격
- 아래 그림: 타이머 이벤트에서 작업이 끝날 때까지 걸린 시간. **빨간 막대**는 다음 이벤트를 넘긴 주기(마감 초과)다.
- 오른쪽 숫자 칸
  - 타이머 주기(클록 오차 반영)
  - 시작 간격의 평균·표준편차·최대-최소(지터)
  - 최악 응답 시간, 마감 초과 횟수
  - 클록 오차가 하루에 만드는 시간 차이(드리프트)

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (σ 200µs, 처리 5ms) | 마감 초과 0. 간격 표준편차 156µs |
| 처리 6ms, 25번째마다 +6ms, σ 1000µs | 마감 초과 8번 (25번째 주기마다) |
| 처리 9.5ms | 지연이 조금만 커도 넘는다. 평균은 기한 안인데 최악이 넘는다 |
| 클록 -100ppm | 타이머 주기 10.00100ms. 그림에서는 거의 안 보이지만 하루면 -8.64초 |

## 3. 그림 (`draw`)

```bash
python3 timing_quality_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `jitter-vs-drift` | 14 | 지터는 격자 주변에서 흔들리고(10번째 오차 -0.16ms), 드리프트는 점점 벌어진다(2% 가정 → 2.0ms) |
| `drift-per-day` | 14 | 20ppm → 하루 1.728초, 100ppm(가정) → 8.64초, 1%(가정) → 864초 |
| `deadline-budget` | 15, 23 | 5ms와 12ms. 4번째 주기마다 7ms 대기가 끼면 12주기 중 3번 초과 |
| `busy-wait-vs-timer` | 10, 16 | 240MHz에서 1ms로 맞춘 반복 60000번이 80MHz에서는 3.00ms. 타이머는 1ms 그대로 |
| `timestamps-matter` | 13 | "100Hz" 샘플 100개에 실제로 1.045초가 걸렸다. dt를 10ms로 가정하면 각도가 4.1° 틀린다 |
| `tick-delay` | 19, 21 | tick 100Hz에서 5ms는 0 tick(대기 없음), 15ms는 1 tick(거의 0~10ms). 1000Hz면 요청에 가깝다 |

## 4. Raspberry Pi에서 직접 재기 (`periodic_loop_probe.py`)

GPIO·센서·시리얼에 접근하지 않는다. "일"은 정해진 시간 동안 시계를 확인하며 도는 가짜 계산이다. `busy` 방식은 재는 동안 CPU 한 코어를 100% 쓴다. 예상 실행 시간이 120초를 넘는 설정은 거절한다.

```bash
python3 periodic_loop_probe.py loop
python3 periodic_loop_probe.py loop --work-ms 9 --cycles 200 --csv figures/loop.csv --plot figures/loop.png
python3 periodic_loop_probe.py sleep --milliseconds 100 --repeats 20
```

| 방식 | 하는 일 | 예상 |
| --- | --- | --- |
| `relative` | 일하고 나서 `sleep(주기)` | 일한 시간과 깨어나는 지연이 매번 더해진다. 늦음이 **쌓인다**(드리프트) |
| `absolute` | 다음 예정 시각까지만 `sleep` | 흔들리지만(지터) 늦음이 쌓이지 않는다 |
| `busy` | 다음 예정 시각까지 시계를 계속 확인 | 흔들림이 작다. 대신 CPU를 계속 쓴다(본문 10절) |

이 저장소에서 확인한 실행은 **Windows PC(AMD64, Python 3.12.16)** 결과다. 아래 숫자를 Raspberry Pi 결과로 옮겨 적지 않는다. 예시는 주기 10ms, 일 2ms, 200주기다.
- relative: 시작 간격 평균 12.23ms. 늦음이 주기마다 약 +2.2ms씩 쌓였다.
- absolute: 평균 10.0004ms, 표준편차 255.6µs. 늦음이 쌓이지 않았다.
- busy: 평균 10.0000ms, 표준편차 0.8µs
- `sleep(100 ms)` 10번: 평균 100169µs, 최대 100690µs

Raspberry Pi에서 같은 명령을 실행하고 worksheet 4번에 적는다. 다음과 비교해 본다.
- 다른 창에서 부하를 줬을 때 (예: Lab 1의 `pi_clock_probe.py --samples 10`을 함께 실행하거나 강사가 안내한 부하)
- `--work-ms`를 주기에 가깝게 키웠을 때

## 5. 연습 문제

```bash
python3 check_timing_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `drift_seconds` | 10 | 경과 × ppm / 10⁶. 부호를 지킨다 |
| `deadline_slack_seconds` | 10 | 기한 - 합. 초과를 0으로 숨기지 않는다(음수로 돌려준다) |
| `interval_spread_seconds` | 9 | (평균 간격, 최대-최소). 시각이 같거나 줄면 거절한다 |

## 생각해 볼 것

- 측정기에서 `absolute`의 지터와 `busy`의 지터 차이는 무엇의 대가인가? 배터리 기기라면 어느 쪽을 고를까(본문 16, 17, 24절)?
- 본문 23절의 "센서 → 판단 → LED" 시스템에서 네 문제(클록 정확도, 샘플링 시점, 처리 지연, 출력 시점)를 각각 이 Lab의 어떤 숫자로 잴 수 있을까?
