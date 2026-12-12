# 프로그램은 언제 프로세스가 되는가 — 실습

**1장 Computing Foundations · 모듈 2 프로세스는 뛰고, OS는 판을 짠다 · 4시수**

> 본문에서 "프로그램은 설계도, 프로세스는 실행 중인 작업 공간, 스레드는 그 안의 실행 흐름"을 배웠다.
> 실습에서는 **같은 파일이 여러 프로세스가 되는 것을 보고(Lab 1), `fork`와 `execve`가 PID에 하는 일을 확인하고(Lab 2), 스레드가 공유하는 것과 그 때문에 깨지는 것을 보고(Lab 3), Python에서 스레드와 프로세스를 언제 쓰는지 측정한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 프로그램 파일과 프로세스의 차이, PID·PPID의 의미를 설명하고 `ps`, `/proc`으로 확인할 수 있다. (Lab 1)
2. PCB와 TCB에 어떤 정보가 들어 있는지, Linux에서 이것이 `task_struct`·TGID·TID로 어떻게 나타나는지 말할 수 있다. (Lab 1, 3)
3. `fork`는 새 PID의 자식을 만들고 `execve`는 PID를 유지한 채 프로그램 이미지를 바꾼다는 것을 실행 결과로 보일 수 있다. 좀비 상태를 관찰한다. (Lab 2)
4. 스레드가 공유하는 자원(코드, 전역, 힙)과 따로 가지는 자원(스택, 레지스터, TID)을 주소로 확인하고, 공유 변수의 경쟁 조건을 mutex·atomic으로 고칠 수 있다. (Lab 3)
5. 동시성과 병렬성을 구분하고, GIL이 있는 Python에서 기다림과 계산에 각각 스레드·프로세스 중 무엇이 맞는지 측정으로 판단할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (개념 관찰). Lab 3-B, Lab 4는 예측 → 측정 → 해석의 작은 실험 |
| Runtime Profile | Linux/SBC (Raspberry Pi 4, Jetson Orin Nano). Windows x86-64 호스트는 연습·비교용 |
| 물리 장비 구동 | 없음. 커널 설정·우선순위·`pid_max`는 바꾸지 않는다 |
| 권한 | 일반 사용자 권한만 쓴다. 다른 사용자의 프로세스 정보가 일부 안 보이면 그대로 기록한다 (`sudo` 쓰지 않음) |
| 개인정보 | `/proc`에서 사용자 ID·명령줄·작업 폴더는 읽지 않는다. worksheet에 호스트 이름을 적지 않는다 |
| 의도적 결함 | Lab 3 `race_counter unsafe`는 **교육용으로 일부러 틀린 구현**이다. 실제 코드에 옮기지 않는다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~05, 09, 11, 14, 19절 복습 → **Lab 1** 같은 프로그램, 여러 프로세스. `ps`, `/proc` | worksheet 1번 |
| 2 | 본문 03, 14, 15절 복습 → **Lab 2** `fork`, `execve`, 좀비 | worksheet 2번 |
| 3 | 본문 06~08, 10, 12, 17절 복습 → **Lab 3** 스레드가 공유하는 것, 경쟁 조건 | worksheet 3번 |
| 4 | 본문 13, 16, 18절 복습 → **Lab 4** 동시성 vs 병렬성, GIL → 오해·개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어·도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-program-and-process`](lab1-program-and-process/) | 같은 파일을 세 번 실행하면 무엇이 몇 개 생기는가? | Python, `ps`, `/proc` |
| 2 | [`lab2-fork-and-exec`](lab2-fork-and-exec/) | `fork`와 `execve`는 PID와 메모리에 각각 무엇을 하는가? | C, `ps` |
| 3 | [`lab3-threads-share-and-race`](lab3-threads-share-and-race/) | 스레드는 무엇을 공유하고, 그래서 무엇이 깨지는가? | C (pthread, C11 atomic), `ps -L` |
| 4 | [`lab4-python-threads-and-processes`](lab4-python-threads-and-processes/) | Python에서 작업자를 늘리면 언제 빨라지는가? | Python (`threading`, `concurrent.futures`) |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1, 4 |
| GCC 또는 Clang, make | `gcc --version`, `make --version` | 2, 3 |
| `ps` (procps) | `ps --version` | 1, 2, 3 |
| ThreadSanitizer (있으면) | `make tsan` 성공 여부 | 3 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다. Windows PC에서의 차이는 각 Lab README의 "Windows PC에서"와 [1장 README](../../README.md#windows에서-실행하기)를 본다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-program-and-process -v` | 모든 테스트 OK |
| Lab 2 빌드·실행 | `make -C lab2-fork-and-exec && lab2-fork-and-exec/process_lifecycle` | 경고 0, 종료 코드 0 |
| Lab 3 빌드·실행 | `make -C lab3-threads-share-and-race`, `thread_anatomy 3`, `race_counter mutex`, `race_counter atomic` | 경고 0, "예"·"일치" |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-python-threads-and-processes -v` | 모든 테스트 OK |

`race_counter unsafe`의 결과와 Lab 4의 배수에는 정답 값이 없다. 실행 조건(장비, 스레드 수, 컴파일러, Python 버전)을 함께 기록하는 것이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 프로그램 vs 프로세스 | Lab 1 2단계 |
| 02 실행 파일 하나 → 프로세스 여러 개 | Lab 1 `instances` |
| 03 OS가 준비하는 것 | Lab 2 (`execve`가 새 이미지를 올림), worksheet 0번 |
| 04 PID / PPID | Lab 1, Lab 2 |
| 05 주소 공간 (Text / Data / Heap / Stack) | Lab 2 (같은 가상 주소, 다른 값), Lab 3-A |
| 06~08 스레드, 공유 vs 개별 자원 | Lab 3-A |
| 09 PCB | Lab 1 `self`, `inspect` |
| 10 TCB | Lab 1 스레드 표, Lab 3-A |
| 11 `task_struct`, TGID | Lab 1 `inspect`, Lab 3-A `ps -L` |
| 12 PID vs TID, `pthread_t` ≠ TID | Lab 3-A, Lab 4 `identity` |
| 13 동시성 vs 병렬성 | Lab 4 |
| 14 프로세스 상태, `ps` R/S/D/T/Z | Lab 1 상태 설명, Lab 2 좀비 |
| 15 `fork` / `execve`, COW | Lab 2 |
| 16 Edge AI 3-스레드 예시 | Lab 3 해석 질문 3, Lab 4 해석 질문 1 |
| 17 경쟁 조건 | Lab 3-B |
| 18 스레드가 많다고 빠르지 않다, GIL | Lab 3-B (`mutex` 스레드 수), Lab 4 `compare` |
| 19 Python PID/TID 예제, `ps` | Lab 4 `identity`, Lab 1·3 `ps` |
| 20 오해 | worksheet 5번 Q2 |
| 21 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **이전 모듈 "성능은 클록보다 구조에서 갈린다"** 의 6차시에서 `user`/`sys` 시간과 "CPU Time > Wall Time(여러 코어)"을 봤다. 이번 차시는 그 시간을 쓰는 주체(프로세스, 스레드)가 무엇인지 다룬다.
- **다음 차시 "CPU 시간은 누가 가져가는가 — 스케줄링, 문맥 교환"** 에서는 Lab 1의 `voluntary_ctxt_switches`, Lab 3의 `mutex` 실험에서 본 대기·교환이 어떤 규칙으로 일어나는지 다룬다.
