# Lab 3 — 스레드는 무엇을 함께 쓰고, 그래서 무엇이 깨지는가

**본문 05~08, 10~12, 17, 18절 · C (pthread, C11 atomic) · 1시수**

## A. `thread_anatomy`: 같은 집, 다른 책상

메인 스레드와 작업 스레드 N개가 각자 다음을 기록하고 메인이 표로 출력한다.

| 항목 | 기대 | 본문 |
| --- | --- | --- |
| PID | 모두 같다 | 07절: 스레드는 프로세스 안의 실행 흐름 |
| TID (`gettid`) | 모두 다르다. `pthread_t` 값과는 다른 숫자다 | 10·12절 |
| 전역 변수 주소 | 모두 같다 (데이터 영역 공유) | 05·08절 |
| 힙 블록 주소 | 모두 같다 (메인이 할당한 블록을 함께 본다) | 08절 |
| 지역 변수 주소 | 모두 다르다 (스레드마다 자기 스택) | 05·08절 |

```bash
make
./thread_anatomy 3
./thread_anatomy 4 30 &                       # 30초 동안 스레드를 살려 둔다
ps -L -p <PID> -o pid,tid,stat,comm           # 본문 19절
ls /proc/<PID>/task
python3 ../lab1-program-and-process/process_inspector.py inspect <PID>
```

`ps -L`에서 PID 열은 모두 같고 TID 열은 다르다. 메인 스레드의 TID는 PID와 같다(Linux에서 메인 스레드는 스레드 그룹의 리더다). 지역 변수 주소들 사이 간격을 보고 스레드 스택이 어디쯤 있는지 적는다.

## B. `race_counter`: 같은 변수를 함께 고치면

스레드 4개가 각자 100만 번 카운터를 1씩 올린다. 기대값은 400만.

| 방식 | 구현 | 기대 |
| --- | --- | --- |
| `unsafe` | `counter = counter + 1` (동기화 없음) — **일부러 틀린 교육용 구현** | 400만보다 작고, 실행마다 다르다 |
| `mutex` | 증가마다 `pthread_mutex_lock`/`unlock` | 정확, 느림 |
| `atomic` | `atomic_fetch_add` | 정확, 보통 mutex보다 빠름 |

```bash
./race_counter                     # all 4 1000000
./race_counter unsafe 2 100000     # 여러 번 실행해 결과가 바뀌는지 본다
./race_counter mutex 8 1000000
```

`unsafe`는 C11에서 **데이터 경쟁 = 정의되지 않은 동작**이다. "잃어버린 증가 수"는 재현되는 값이 아니며, 컴파일러·최적화 수준·CPU에 따라 0으로 보일 수도 있다. **0이 나왔다고 안전한 것이 아니다.** `volatile`은 반복문이 한 번의 덧셈으로 접히지 않게 해 경쟁을 눈에 보이게 할 뿐 동기화가 아니다.

### ThreadSanitizer (지원되는 환경에서만)

```bash
make tsan && ./race_counter_tsan unsafe 2 10000
```

`WARNING: ThreadSanitizer: data race`와 경쟁하는 두 줄의 위치가 나오는지 본다. `mutex`, `atomic`에서는 경고가 없어야 한다. Raspberry Pi OS(64비트)·Jetson의 GCC에서 동작할 것으로 예상하지만, 런타임이 없으면 설치하지 말고 NOT RUN으로 기록한다.

## 1단계: 예측

| 질문 | 예측 |
| --- | --- |
| `thread_anatomy 3`에서 TID 종류 수, 지역 변수 주소 종류 수 | |
| `race_counter unsafe 4 1000000`의 결과 | |
| `mutex`와 `atomic` 중 빠른 쪽, 몇 배 | |
| 스레드를 2개 → 8개로 늘리면 `mutex`의 시간은? | |

## 해석 질문

1. `counter = counter + 1`이 한 줄인데도 깨지는 이유를 "읽기 → 더하기 → 쓰기" 세 단계로 설명한다(본문 17절).
2. `mutex`가 스레드를 늘려도 빨라지지 않는(오히려 느려지는) 이유는? 본문 18절 "스레드가 많다고 빠르지 않다"와 연결한다.
3. Edge AI 파이프라인(본문 16절)에서 카메라 스레드와 추론 스레드가 최신 프레임 버퍼를 함께 쓴다면, 무엇을 보호해야 하는가?

## Windows PC에서

같은 소스가 MSYS2 UCRT64(winpthreads)로 빌드된다. TID는 `GetCurrentThreadId`로 읽는다.

```powershell
$env:PATH = "C:\msys64\ucrt64\bin;C:\msys64\usr\bin;" + $env:PATH
make
.\thread_anatomy.exe 3
.\race_counter.exe
```

이 PC(Ryzen 7 9800X3D, Windows 11, GCC)에서 본 값:

- `thread_anatomy 3`: PID 1종, TID 4종, 전역·힙 주소 같음, 스택 주소 4종 (작업 스레드끼리 약 2 MiB 간격).
- `race_counter` (4 × 100만): `unsafe` 702,444 (82.4% 잃음, 5.3 ms), `mutex` 4,000,000 (88.7 ms), `atomic` 4,000,000 (22.3 ms).
- `unsafe 2 100000`: 135,498 (32.3% 잃음).

`ps -L` 대신 작업 관리자 → 세부 정보 → 열 선택 → "스레드", 또는 PowerShell `(Get-Process -Id <PID>).Threads | Select-Object Id, ThreadState`.
**`make tsan`은 이 PC에서 실패했다**(MSYS2 UCRT64에 ThreadSanitizer 런타임 없음). NOT RUN으로 기록한다.

## 검증

| 검증 | 명령 | 통과 기준 |
| --- | --- | --- |
| 경고 없는 빌드 | `make clean all`, `make clean all CC=clang` | 경고·오류 0 |
| 공유·분리 | `./thread_anatomy 3` | 마지막 줄 세 항목 모두 "예" |
| 정확한 동기화 | `./race_counter mutex`, `./race_counter atomic` | "일치" |
| 잘못된 인자 | `./thread_anatomy 9`, `./race_counter all 1`, `./race_counter all 4 999` | 사용법 출력, 종료 코드 1 |
| 데이터 경쟁 탐지 | `make tsan` (지원 환경) | `unsafe`에서만 경고 |
