# 하드웨어가 OS를 깨우는 순간 — 실습

**1장 Computing Foundations · 모듈 2 프로세스는 뛰고, OS는 판을 짠다 · 4시수**

> 본문에서 "인터럽트는 장치가 CPU와 커널에게 사건을 알리는 방법이고, 시스템 콜은 프로그램이 커널에게 일을 요청하는 공식 창구다"를 배웠다.
> 실습에서는 **계속 확인하기와 알림 기다리기를 비교하고(Lab 1), 시스템 콜 한 번의 값을 재고(Lab 2), 인터럽트를 세며 read()가 언제 저장장치까지 가는지 확인하고(Lab 3), 신호와 Python 콜백이 인터럽트와 어떻게 다른지 본다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 폴링과 이벤트(인터럽트) 방식의 지연·CPU 사용량을 측정해 비교하고, 사건이 매우 잦을 때 폴링이 유리할 수 있는 이유를 설명할 수 있다. (Lab 1)
2. 사용자 공간 → 커널 공간 전환(모드 전환)의 비용을 함수 호출과 비교해 재고, 모드 전환과 문맥 교환이 다르다는 것을 숫자로 말할 수 있다. (Lab 2)
3. 라이브러리 함수가 실제로 시스템 콜을 부르는지 `strace`로 확인하고, 그 결과로 "함수 이름만으로 시스템 콜인지 알 수 없다"를 보일 수 있다. (Lab 2)
4. `/proc/interrupts`를 두 번 읽어 어떤 인터럽트가 늘었는지 해석하고, 그 수만으로 원인 프로그램을 단정할 수 없는 이유를 설명할 수 있다. (Lab 3)
5. 같은 `read()`가 페이지 캐시에서 끝나는 경우와 저장장치 I/O까지 가는 경우를 측정으로 구분할 수 있다. (Lab 3)
6. SIGINT가 IRQ가 아니라는 것, Python 콜백이 인터럽트 문맥이 아니라 인터프리터가 확인할 때 실행된다는 것을 측정으로 보일 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Lab 1~4 모두 예측 → 측정 → 해석의 작은 Experiment. Lab 3의 파서는 합성 입력으로 검증하는 Foundation Lab 코드 |
| Runtime Profile | Linux/SBC (Raspberry Pi 4, Jetson Orin Nano). Windows x86-64 호스트는 연습·비교용 |
| 물리 장비 구동 | 없음. GPIO 버튼(본문 14절)은 배선 없이 Lab 1의 모형과 Lab 4의 콜백 실행 시점으로 다룬다. 실제 배선 실습은 강사 승인 후 별도로 한다 |
| 권한·시스템 설정 | 일반 사용자 권한만 쓴다. `sudo`, 시스템 전체 캐시 비우기(`drop_caches`), IRQ 친화도 변경은 하지 않는다. Lab 3은 자신이 만든 임시 파일의 캐시만 버린다 |
| 저장장치 | Lab 3이 임시 파일(기본 64 MiB)을 만들고 끝나면 지운다. SD 카드 수명을 위해 반복 실행을 몇 번으로 제한한다 |
| 개인정보 | `/proc/interrupts`, `/proc/self/io`만 읽는다. `strace` 로그에는 경로가 담기므로 제출 전에 홈 폴더 경로와 사용자 이름을 지운다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~07, 14절 복습 → **Lab 1** 폴링 vs 이벤트, 부하 | worksheet 1번 |
| 2 | 본문 08~12, 16절 복습 → **Lab 2** 시스템 콜 비용, `strace` | worksheet 2번 |
| 3 | 본문 13, 15, 17절 복습 → **Lab 3** `/proc/interrupts`, 캐시 vs 저장장치 | worksheet 3번 |
| 4 | 본문 18~20절 복습 → **Lab 4** 신호와 콜백 → 오해·개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어·도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-polling-vs-event`](lab1-polling-vs-event/) | 계속 물어볼까, 알려 줄 때까지 잠들까? | Python |
| 2 | [`lab2-system-call-cost`](lab2-system-call-cost/) | 커널에 한 번 다녀오는 데 얼마나 드는가? | C, `strace` |
| 3 | [`lab3-interrupts-and-file-reads`](lab3-interrupts-and-file-reads/) | 누가 CPU를 두드리고, read()는 언제 장치까지 가는가? | Python, `/proc` |
| 4 | [`lab4-signals-and-callbacks`](lab4-signals-and-callbacks/) | 신호를 보냈는데 콜백은 언제 실행되는가? | Python |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1, 3, 4 |
| GCC 또는 Clang, make | `gcc --version`, `make --version` | 2 |
| `strace` | `strace -V` | 2 |
| `nproc`, `uname`, `df` | `nproc` | 1, 3 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다. Windows PC에서의 차이는 각 Lab README의 "Windows PC에서"와 [1장 README](../../README.md#windows에서-실행하기)를 본다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-polling-vs-event -v` | 모든 테스트 OK |
| Lab 2 빌드·실행 | `make -C lab2-system-call-cost`, `lab2-system-call-cost/syscall_cost` | 경고 0, 다섯 줄 출력, 종료 코드 0 |
| Lab 2 커널 진입 | `strace -c lab2-system-call-cost/syscall_cost 100000` | `write`·`read`·`getpid` 각 약 50만 번, `clock_gettime` 거의 없음 |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-interrupts-and-file-reads -v` | 모든 테스트 OK (Linux에서는 건너뜀 없음) |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-signals-and-callbacks -v` | 모든 테스트 OK |

지연, 시스템 콜 비용, 인터럽트 수에는 정답 값이 없다. **장비·커널 버전·코어 수·부하 조건을 함께 기록하는 것**이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01~03 IRQ, 폴링 vs 인터럽트 | Lab 1 |
| 04~06 CPU 진입·복귀, 인터럽트 컨트롤러, ISR, 즉시·후속 처리 | Lab 3-A 설명 칸, Windows DPC 카운터 |
| 07 타이머 인터럽트, 틱 없는 동작 | Lab 3-A 가만히 있을 때 `arch_timer` |
| 08 인터럽트 vs 예외 | worksheet 2번 |
| 09 사용자 공간 vs 커널 공간 | Lab 2-A 모드 전환 비용 |
| 10~11 시스템 콜, SVC / `syscall`, 모드 전환 ≠ 문맥 교환 | Lab 2-A, B |
| 12 IRQ vs 시스템 콜 | worksheet 5번 Q1 |
| 13 Python 파일 읽기, 페이지 캐시 vs 저장장치 | Lab 3-B, Lab 2-C |
| 14 GPIO 버튼, 폴링 vs 이벤트, 바운스 | Lab 1, Lab 4 해석 질문 1 |
| 15 카메라 프레임, DMA | Lab 3 해석 질문 2·3 |
| 16 `strace` | Lab 2-B, C |
| 17 `/proc/interrupts` | Lab 3-A |
| 18 IRQ vs Signal vs System Call vs Context Switch | Lab 4 |
| 19 지연 사슬 | Lab 1 4단계, Lab 4 해석 질문 2 |
| 20 오해 | worksheet 5번 Q2 |
| 21 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **이전 차시 "CPU 시간은 누가 가져가는가"** 의 Lab 2 `sleep_loop`를 깨운 것은 타이머 인터럽트였고, Lab 3-B의 넘겨주기는 잠든 스레드를 깨우는 시스템 콜을 거쳤다. 이번 Lab 2의 시스템 콜 비용(모드 전환만)과 그때의 넘겨주기 비용(모드 전환 + 문맥 교환)을 비교한다.
- **다음 차시 "메모리가 부족하지 않아도 문제가 생긴다 — 가상 메모리, 페이지 관리"** 에서는 Lab 3의 페이지 캐시가 메모리의 어디에 있는지, `mmap`(본문 10절)으로 파일을 읽으면 `read()` 없이 어떻게 데이터가 들어오는지(페이지 폴트라는 예외), 본문 08절의 동기 예외가 메모리 관리와 어떻게 이어지는지 다룬다.
