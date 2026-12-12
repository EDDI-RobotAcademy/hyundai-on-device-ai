# Lab 2 — 시스템 콜은 함수 호출과 무엇이 다른가

**본문 08~12, 16, 18절 · C + `strace` · 1시수**

## A. 비용 비교: `syscall_cost`

같은 동작을 100만 번 반복하고 1번 평균 시간(ns)을 잰다. 5회 측정한 값의 중앙값이다.

| 동작 | 하는 일 | Linux에서 커널 진입 |
| --- | --- | --- |
| `function_call` | 일반 함수 호출 | 아니오 |
| `clock_read` | `clock_gettime(CLOCK_MONOTONIC)` | **대개 아니오**: vDSO(커널이 사용자 공간에 올려 둔 코드)로 처리된다 |
| `process_id` | `syscall(SYS_getpid)` | 예: 가장 가벼운 시스템 콜 |
| `write_null` | `/dev/null`에 1바이트 쓰기 | 예 |
| `read_zero` | `/dev/zero`에서 1바이트 읽기 | 예 |

```bash
make
./syscall_cost
```

"함수 대비" 열을 본다. 사용자 공간 → 커널 공간 전환(모드 전환, 본문 11절)과 인자 검증만으로 함수 호출의 수십~수백 배가 든다. 이것은 **다른 스레드로의 문맥 교환이 아니다**: 같은 스레드가 커널 코드를 실행하고 돌아온다. 이전 차시 Lab 3-B의 넘겨주기 비용(문맥 교환 포함)과 비교한다.

## B. 정말 커널에 들어갔는지 확인: `strace`

```bash
strace -c ./syscall_cost 100000                   # 시스템 콜 종류별 횟수
strace -c ./syscall_cost 100000 clock_read        # clock_gettime이 목록에 있는가?
```

`write`, `read`, `getpid`는 약 50만 번씩(10만 × 5회) 보이지만 `clock_gettime`은 거의 보이지 않아야 한다. **라이브러리 함수 이름만으로는 시스템 콜인지 알 수 없다**(본문 10절). `strace`는 시스템 콜 경계만 보여 주며, 하드웨어 IRQ는 기록하지 않는다(본문 16절).

`strace`를 붙이면 시스템 콜마다 멈췄다 가기 때문에 측정 시간이 크게 늘어난다. 시간은 A단계 값으로 판단한다.

## C. 본문 13·16절: 파일 하나 읽기

```bash
echo "hello edge" > message.txt
strace -e trace=openat,read,write -o trace.log cat message.txt
cat trace.log
strace -f -e trace=openat,read -o python-trace.log python3 -c "print(open('message.txt', encoding='utf-8').read())"
grep message.txt python-trace.log
```

`cat`은 `openat` → `read` → `write` 순서가 그대로 보인다. Python은 인터프리터 시작에 필요한 파일도 많이 열기 때문에 `grep`으로 `message.txt`만 찾는다. 한 줄 `file.read()`가 몇 번의 `read()` 시스템 콜이 되었는지 센다.

## 1단계: 예측

| 동작 | 예측 ns | 예측: 커널 진입? |
| --- | --- | --- |
| `function_call` | | |
| `clock_read` | | |
| `process_id` | | |
| `write_null` | | |

## 해석 질문

1. 1초에 30프레임을 처리하며 프레임마다 시스템 콜을 100번 부른다면, 시스템 콜 비용은 CPU 시간의 몇 %인가? 4K 픽셀마다 한 번씩 부른다면?
2. 작은 `write()`를 여러 번 하는 대신 버퍼에 모아 한 번에 쓰는 이유를 이 Lab의 숫자로 설명한다.
3. `clock_gettime`이 커널에 들어가지 않고도 정확한 시각을 줄 수 있는 이유는? (vDSO가 무엇을 공유하는지 찾아본다)

## Windows PC에서

같은 소스가 MSYS2 UCRT64로 빌드된다. Windows에는 `/dev/null`, `getpid` 시스템 콜이 없어 다음으로 바꿔 잰다.

| 동작 | Windows에서 | 커널 진입 |
| --- | --- | --- |
| `clock_read` | MinGW `clock_gettime` → QueryPerformanceCounter | 대개 아니오 |
| `process_id` | `GetCurrentProcessId` | **아니오**: 스레드 정보 블록(TEB)에서 읽는다 |
| `write_null` | `WriteFile(NUL)` | 예 |
| `read_zero` | `ReadFile(NUL)` (0바이트, EOF) | 예 |

이 PC(Ryzen 7 9800X3D, Windows 11, Clang)에서 본 값 (100만 번):

| 동작 | ns / 1번 | 함수 대비 |
| --- | --- | --- |
| `function_call` | 0.8 | 1배 |
| `clock_read` | 23.2 | 30배 |
| `process_id` | 1.3 | 2배 |
| `write_null` | 155.0 | 202배 |
| `read_zero` | 158.0 | 206배 |

같은 "프로세스 ID 읽기"라도 Linux의 `syscall(SYS_getpid)`는 커널에 들어가고 Windows `GetCurrentProcessId`는 들어가지 않는다. `strace`는 Windows에 없다 → B·C단계는 **NOT RUN (Windows 호스트)**. Process Monitor 같은 도구는 이 과정에서 설치하지 않는다.

## 검증

| 검증 | 명령 | 통과 기준 |
| --- | --- | --- |
| 경고 없는 빌드 | `make clean all`, `make clean all CC=clang` | 경고·오류 0 |
| 정상 실행 | `./syscall_cost` | 종료 코드 0, 다섯 줄 출력 |
| 하나만 실행 | `./syscall_cost 100000 write_null` | 기준(`function_call`)과 `write_null` 두 줄 |
| 잘못된 인자 | `./syscall_cost 999`, `./syscall_cost 10000001`, `./syscall_cost 1000 fork` | 사용법 출력, 종료 코드 1 |
| 커널 진입 확인 | `strace -c ./syscall_cost 100000` | `write`·`read`·`getpid` 각 약 50만 번, `clock_gettime` 거의 없음 |
