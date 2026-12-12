# CPU 시간은 누가 가져가는가 — 실습

**1장 Computing Foundations · 모듈 2 프로세스는 뛰고, OS는 판을 짠다 · 4시수**

> 본문에서 "실행하고 싶은 스레드는 많고 CPU 시간은 한정되어 있다. 운영체제는 누가, 언제, 얼마나 오래 CPU를 쓸지 계속 결정한다"를 배웠다.
> 실습에서는 **스케줄링 정책을 손으로 계산하고(Lab 1), 문맥 교환을 세고(Lab 2), 시간 조각의 길이와 전환 비용을 재고(Lab 3), 우선순위가 CPU 몫을 어떻게 바꾸는지 본다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. FCFS와 Round Robin의 실행 순서를 계산하고, 응답 시간·대기 시간·완료 시간·처리량이 서로 부딪히는 이유와 할당량·전환 비용의 균형을 설명할 수 있다. (Lab 1)
2. Ready와 Waiting의 차이를 자발적·비자발적 문맥 교환 카운터로 구분하고, CPU-bound와 기다림 위주 작업을 관찰로 판별할 수 있다. (Lab 2)
3. 코어보다 실행할 스레드가 많을 때 시간 조각과 공백이 어떻게 생기는지 측정하고, 동시성과 병렬성을 측정값으로 구분할 수 있다. (Lab 3)
4. 문맥 교환 한 번의 직접 비용을 재고, "전환 횟수가 많으면 무조건 나쁘다"가 왜 틀린지 숫자로 말할 수 있다. (Lab 3)
5. Linux nice가 절대 순서가 아니라 상대적 몫이라는 것, 우선순위가 기아를 만들 수 있다는 것을 측정으로 보일 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Lab 1은 Foundation Lab(계산 모형). Lab 2~4는 예측 → 측정 → 해석의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi 4, Jetson Orin Nano). Windows x86-64 호스트는 연습·비교용 |
| 물리 장비 구동 | 없음. 계산 부하를 짧게(최대 30초) 건다. 발열이 걱정되면 모듈 1 · 4차시 Lab 4-B 안전 수칙을 따른다 |
| 권한·시스템 설정 | 일반 사용자 권한만 쓴다. 우선순위는 **낮추기만** 하고(nice 0~19), 실시간 정책·음수 nice·`sudo`·커널 스케줄러 설정 변경은 하지 않는다. CPU 고정은 실습 프로그램 자신에게만 적용된다 |
| 개인정보 | `/proc`에서 문맥 교환 카운터만 읽는다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~06, 13절 복습 → **Lab 1** FCFS, RR, 할당량, 호위 효과 | worksheet 1번 |
| 2 | 본문 03, 07, 11, 12, 16절 복습 → **Lab 2** voluntary / nonvoluntary, CPU 몫 | worksheet 2번 |
| 3 | 본문 05~10, 12절 복습 → **Lab 3** 시간 조각, 넘겨주기 비용 | worksheet 3번 |
| 4 | 본문 13~15, 17절 복습 → **Lab 4** nice, 기아 → 오해·개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어·도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-scheduling-simulator`](lab1-scheduling-simulator/) | 먼저 온 순서와 번갈아 쓰기 중 누가 이득을 보는가? | Python |
| 2 | [`lab2-observe-context-switches`](lab2-observe-context-switches/) | 문맥 교환은 언제, 왜 일어나는가? | Python, `/proc`, `ps` |
| 3 | [`lab3-time-slices-and-switch-cost`](lab3-time-slices-and-switch-cost/) | 한 번에 얼마나 달리고, 바꾸는 데 얼마나 드는가? | C (pthread) |
| 4 | [`lab4-priority-and-nice`](lab4-priority-and-nice/) | 우선순위를 낮추면 CPU 몫은 어떻게 바뀌는가? | Python, `ps` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1, 2, 4 |
| GCC 또는 Clang, make | `gcc --version`, `make --version` | 3 |
| `ps` (procps), `nproc`, `uname` | `ps --version` | 2, 3, 4 |
| `pidstat` (sysstat, 있으면) | `pidstat -V` | 2 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다. Windows PC에서의 차이는 각 Lab README의 "Windows PC에서"와 [1장 README](../../README.md#windows에서-실행하기)를 본다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-scheduling-simulator -v` | 모든 테스트 OK |
| 본문 수치 재현 | `python3 lab1-scheduling-simulator/scheduling_simulator.py lecture` | FCFS C 8 ms, RR C 4 ms, 본문 05절 표와 같은 구간 |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-observe-context-switches -v` | 모든 테스트 OK |
| Lab 3 빌드·실행 | `make -C lab3-time-slices-and-switch-cost`, `time_slice_observer 3 2000`, `thread_handoff 100000 pin` | 경고 0, 몫 약 1/3씩 |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-priority-and-nice -v` | 모든 테스트 OK |

시간 조각 길이, 전환 비용, CPU 몫에는 정답 값이 없다. **장비·커널 버전·코어 수·부하 조건을 함께 기록하는 것**이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 여러 일을 동시에 하는 것처럼 | Lab 3-A `pin` vs `free` |
| 02 Ready Queue, Ready vs Running | Lab 1 (Ready로 기다린 시간), Lab 3-A 공백 |
| 03 Ready / Running / Waiting | Lab 2 voluntary(Waiting) vs nonvoluntary(선점 → Ready) |
| 04 FCFS, 호위 효과 | Lab 1 `lecture`, 2단계 |
| 05 Round Robin, Time Quantum | Lab 1 `lecture` |
| 06 할당량의 길이 | Lab 1 `sweep`, Lab 3-A 실제 시간 조각 |
| 07 선점 | Lab 2 nonvoluntary, Lab 3-A 빼앗김 횟수 |
| 08 문맥 | Lab 3-B 설명, worksheet 3번 |
| 09 문맥 교환 단계 | Lab 3-B |
| 10 문맥 교환 비용 | Lab 3-B 넘겨주기 ns, Lab 1 `--switch-cost` |
| 11 CPU-bound vs I/O-bound | Lab 2 `workload` |
| 12 코어가 여러 개라면 | Lab 2 `share`, Lab 3-A `free` |
| 13 응답·대기·완료 시간, 처리량, 공정성 | Lab 1 출력 표, Lab 4 몫 |
| 14 우선순위, 기아, 우선순위 역전, nice | Lab 4 |
| 15 Linux 정책, CFS / EEVDF | Lab 3-A `uname -r`, Lab 4 가중치 표 |
| 16 `ps`, `ctxt_switches`, `pidstat` | Lab 2 3단계, Lab 4 2단계 |
| 17 Raspberry Pi와 Jetson | Lab 4 3단계, 해석 질문 |
| 18 오해 | worksheet 5번 Q2 |
| 20 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **이전 차시 "프로그램은 언제 프로세스가 되는가"** 에서 본 스레드의 상태 문자(`R`, `S`), TCB, `/proc/<PID>/task`의 `voluntary_ctxt_switches`가 이번 차시의 관찰 대상이다. TCB에 저장된 문맥이 Lab 3-B에서 저장·복원되는 것이다.
- **다음 차시 "하드웨어가 OS를 깨우는 순간 — 인터럽트, 시스템 콜"** 에서는 Lab 2의 `sleep_loop`가 어떻게 깨어나는지(타이머 인터럽트), Lab 3-B의 넘겨주기가 왜 시스템 콜을 거치는지, Lab 3-A 단독 실행에서 생긴 짧은 공백이 무엇인지 다룬다.
