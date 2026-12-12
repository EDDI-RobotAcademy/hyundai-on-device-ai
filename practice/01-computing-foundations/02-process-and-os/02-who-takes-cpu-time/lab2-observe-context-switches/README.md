# Lab 2 — 문맥 교환은 언제, 얼마나 일어나는가

**본문 03, 07, 11, 12, 16절 · Python + 명령줄 · 1시수**

Linux는 스레드마다 문맥 교환 횟수를 센다(`/proc/<PID>/status`, `/proc/<PID>/task/<TID>/status`).

| 카운터 | 언제 늘어나는가 |
| --- | --- |
| `voluntary_ctxt_switches` | 잠들기, I/O·이벤트 기다리기처럼 **스스로** CPU를 내려놓을 때 |
| `nonvoluntary_ctxt_switches` | 할당 시간이 끝났거나 다른 작업에 밀려 **스케줄러가** CPU를 넘길 때 (선점) |

`context_switch_observer.py`는 두 가지 실험을 한다.

| 명령 | 하는 일 |
| --- | --- |
| `workload --kind compute\|sleep_loop\|mixed` | 이 스레드에서 작업을 돌리고 카운터 증가량, CPU 몫(CPU 시간/경과 시간)을 출력 |
| `share --processes N [--single-core]` | 계산만 하는 자식 프로세스 N개를 동시에 돌려 각자의 CPU 몫과 카운터를 출력 |

`sleep_loop`는 1 ms 잠자기를 반복하는 **기다림 모형**이며 실제 I/O가 아니다. `--single-core`는 자식들을 CPU 하나에 고정한다(`cpu_placement.py`, 자기 프로세스의 CPU 친화도만 바꾼다).

## 1단계: 예측

| 실험 | CPU 몫 | voluntary | nonvoluntary |
| --- | --- | --- | --- |
| `workload --kind compute --seconds 2` | | | |
| `workload --kind sleep_loop --seconds 2` | | | |
| `share --processes 2` (코어 충분) | | | |
| `share --processes 3 --single-core` | | | |

## 2단계: CPU-bound vs 기다림

```bash
python3 context_switch_observer.py workload --kind compute --seconds 2
python3 context_switch_observer.py workload --kind sleep_loop --seconds 2
python3 context_switch_observer.py workload --kind mixed --seconds 2
grep -E 'ctxt_switches' /proc/$$/status     # 본문 16절: 지금 셸
```

`sleep_loop`의 voluntary가 반복 횟수와 비슷한지 본다. `compute`는 voluntary가 거의 없다. 다른 일이 없는 장비라면 nonvoluntary도 적다.

## 3단계: 코어보다 일이 많을 때 (본문 12절)

```bash
nproc
python3 context_switch_observer.py share --processes 4 --seconds 3              # 코어 수 이하
python3 context_switch_observer.py share --processes 8 --seconds 3              # Pi 4: 코어 수의 2배
python3 context_switch_observer.py share --processes 3 --seconds 3 --single-core
```

한 프로세스의 CPU 몫이 `코어 수 / 프로세스 수` 근처로 떨어지는지, 그때 nonvoluntary가 늘어나는지 본다. 실행 중에 다른 터미널에서 본문 16절 명령으로 관찰한다.

```bash
ps -eLo pid,tid,psr,stat,pcpu,comm --sort=-pcpu | head    # PSR: 최근에 실행된 CPU 번호
pidstat -w 1                                               # 설치되어 있을 때만 (sysstat)
```

`--single-core`에서는 모든 자식의 PSR이 같은 번호다.

## 해석 질문

1. 문맥 교환 횟수가 많은 쪽이 항상 "느린" 프로그램인가? `sleep_loop`와 `share --processes 8`을 예로 설명한다 (본문 10절).
2. `share --processes 8`에서 CPU 몫 합계는 얼마였나? 그 값이 코어 수와 어떤 관계인가?
3. 카메라 입력 스레드(기다림 위주)와 추론 스레드(계산 위주)가 한 코어를 나눠 쓴다면, 각 카운터는 어느 쪽이 클까? (본문 17절)

## Windows PC에서

- `python3` 대신 `python`. Windows에는 `/proc`이 없어 카운터는 **보고되지 않음**으로 나온다. CPU 몫 비교는 그대로 된다.
- 이 PC(Ryzen 7 9800X3D, 논리 CPU 16개)에서 본 값:
  - `workload`: `compute` CPU 몫 100%, `sleep_loop` 0% (1초에 676번: `sleep(0.001)`이 실제로는 약 1.5 ms), `mixed` 31%
  - `share --processes 4`: 각 99~100%, 합계 3.98 (코어가 충분하다)
  - `share --processes 3 --single-core`: 각 33~34%, 합계 1.01 (코어 하나를 셋이 나눴다)
- `ps -eLo ...psr` 대신 작업 관리자 → 세부 정보 → 열 선택 → "CPU 시간". 문맥 교환 카운터는 성능 모니터(`perfmon`)의 `Thread\Context Switches/sec`으로 볼 수 있지만 이 과정에서 필수는 아니다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 합성 `/proc` 텍스트에서 두 카운터 파싱, 형식 오류·없는 파일·너무 큰 파일은 None
- 실제 `compute`는 CPU 몫 50% 초과, `sleep_loop`는 50% 미만 (Linux에서는 voluntary 증가도 확인)
- 자식 프로세스 2개의 결과 수집, CPU 하나에 고정하면 몫 합계가 약 1
- 잘못된 인자(작업 종류, 시간, 프로세스 수, CPU 번호) 거부
