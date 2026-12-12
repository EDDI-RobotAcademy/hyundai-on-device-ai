# Lab 2 — "1초마다 읽기"의 성능은 무엇으로 재는가

**본문 03, 05, 08, 13절 · C · 1시수**

본문 03절 표에서 "센서 값을 1초마다 읽기"의 지표는 실행 시간이 아니라 **주기 안정성, 누락 여부, CPU 사용률**이었다. 센서를 읽는 일 자체는 짧다. 중요한 것은 **정해진 시각에 제때 깨어나는가, 몇 번 놓치는가**다.

`periodic_jitter`는 센서를 주기적으로 읽는 프로그램처럼 `period_us`마다 깨어나 `work_us`만큼 CPU를 쓴다.

- 깨어날 시각(deadline)은 `시작 + k × 주기`로 미리 정하고 `clock_nanosleep(TIMER_ABSTIME)`으로 기다린다. 한 번 늦어도 오차가 다음 주기로 쌓이지 않는다.
- **lateness** = 실제로 깨어난 시각 − deadline. 작을수록 좋다.
- **건너뛴 주기(누락)** = 일을 마쳤을 때 이미 다음 deadline이 지나 있어 건너뛴 주기. 센서 샘플을 놓친 것에 해당한다.
- 결과는 평균 없이 p50, p95, p99, max와 구간별 횟수로 출력한다. 주기 작업에서는 **최악의 경우(max)** 가 요구사항을 결정하는 경우가 많다.

```
사용법: periodic_jitter [period_us 1000~1000000] [duration_seconds 5~300] [work_us 0~period/2]
기본값: 10000 30 0  (100 Hz, 30초, 일 없음)
```

## 빌드

```bash
make            # 또는 make CC=clang
```

## 1단계: 예측

| 질문 | 내 예측 |
| --- | --- |
| 100 Hz, 일 없음: lateness p50은 몇 us일까? max는? | |
| 다른 코어 전부에 부하가 걸리면 p50과 max 중 무엇이 더 늘어날까? | |
| Pi 4와 Orin Nano 중 lateness max가 더 작은 쪽은? 그 근거는 사양표의 무엇인가, 아니면 근거가 없는가? | |

## 2단계: 조용할 때

```bash
./periodic_jitter 10000 30
```

## 3단계: 배경 부하가 있을 때

터미널 2에서 4차시 `sustained_load`로 **모든 코어**에 부하를 건다(4차시 Lab 4-B 안전 수칙을 따른다: 기판을 만지지 않고, 전력 모드·클록은 바꾸지 않는다).

```bash
# 터미널 2: Pi 4는 4, Orin Nano는 6 (nproc 결과)
../../04-same-arm-different-performance/lab4-bottleneck-and-sustained/sustained_load 45 $(nproc)

# 터미널 1: 부하가 시작된 뒤
./periodic_jitter 10000 30
```

## 4단계: 일이 주기의 절반일 때

```bash
./periodic_jitter 10000 30 5000          # 조용할 때
./periodic_jitter 10000 30 5000          # 3단계처럼 배경 부하를 건 채로
```

## 기록 표

| 조건 | 장비 | p50 us | p95 us | max us | 누락 | 시작 온도·클록 |
| --- | --- | --- | --- | --- | --- | --- |
| 조용, 일 0 | | | | | | |
| 부하, 일 0 | | | | | | |
| 조용, 일 5000 us | | | | | | |
| 부하, 일 5000 us | | | | | | |

온도·클록은 실행 직전에 `vcgencmd measure_temp`·`vcgencmd measure_clock arm`(Pi), `tegrastats` 한 줄(Jetson)로 읽어 적는다.

## 해석 질문

1. 조용할 때와 부하일 때 p50은 비슷한데 max만 크게 늘었다면, 평균으로 보고했을 때 무엇이 숨겨지는가? (본문 08절)
2. 센서를 100 Hz로 읽어야 하고 "한 번이라도 5 ms 넘게 늦으면 안 된다"는 요구사항이 있다면, 내 측정으로 Pi 4가 충분하다고 말할 수 있는가? 30초 측정으로 "한 번도 없다"를 보장할 수 있는가?
3. 이 지표에서 Orin Nano의 GPU와 TOPS는 어떤 역할을 하는가? (본문 17절: "센서 수집은 Raspberry Pi로도 충분히…")
4. 일반 Linux에서 lateness를 더 줄이려면 무엇을 바꿔야 할까? (실시간 스케줄링 우선순위, CPU 격리, PREEMPT_RT 커널, 또는 MCU로 옮기기. 2장에서 다룬다. 이번 실습에서는 설정을 바꾸지 않는다.)

## Windows PC에서

MSYS2 UCRT64로 빌드한다(`make` 또는 `gcc -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion -pthread periodic_jitter.c -o periodic_jitter.exe`). `clock_nanosleep`은 MSYS2의 winpthreads가 제공하므로 `-pthread`가 필요하다.

이 PC(Windows 11)에서 실제로 측정한 결과, 100 Hz·일 없음·5초에서 lateness p50이 약 10.6 ms, max가 약 19 ms였고 501주기 중 173주기를 건너뛰었다. 5초 동안 328번 깨어났으므로 평균 약 15 ms마다 한 번 깨어난 셈이다. **CPU가 느려서가 아니다.** Windows의 기본 대기 해상도가 10 ms 주기보다 거칠기 때문이다. 같은 프로그램, 같은 CPU라도 **OS가 바뀌면 이 지표가 완전히 달라진다**: 사양표에는 없는 조건이다. 10 Hz(`100000 5 20000`)에서는 누락이 없었지만 lateness p50은 여전히 약 11 ms였다.

## 검증

- `make`로 경고 없이 빌드된다.
- 잘못된 인자(`999`, `10000 4`, `10000 5 5001`, `abc`, 인자 4개)는 사용법을 출력하고 종료 코드 1로 끝난다.
- 출력의 `깨어난 주기 + 건너뛴 주기`는 대략 `duration × 1e6 / period_us`와 같다(마지막 주기는 경계에 따라 하나 차이가 날 수 있다).
