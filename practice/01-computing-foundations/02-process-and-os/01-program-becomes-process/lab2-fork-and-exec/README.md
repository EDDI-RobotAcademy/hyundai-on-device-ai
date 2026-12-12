# Lab 2 — `fork`는 그릇을 복제하고, `execve`는 내용을 바꾼다

**본문 03, 04, 14, 15절 · C · 1시수**

Linux에서 새 프로그램이 실행되는 대표 흐름은 둘로 나뉜다.

| 호출 | 하는 일 | PID |
| --- | --- | --- |
| `fork()` | 호출한 프로세스와 거의 같은 자식 프로세스를 만든다. 메모리는 Copy-on-Write로 처음엔 공유하다가 쓰는 순간 나뉜다 | 자식은 **새 PID** |
| `execve()` | 지금 프로세스의 프로그램 이미지를 새 프로그램으로 **교체**한다. 새 프로세스를 만들지 않는다 | **그대로** |

`process_lifecycle.c`는 전역 변수 `lifecycle_value`(처음 100)로 이 차이를 보여 준다.

1. 부모가 값과 주소를 출력한다.
2. `fork()` → 자식이 값을 200으로 바꾼다.
3. 자식이 `execve("/proc/self/exe", ...)`로 **같은 프로그램을 새로** 실행한다 → 값이 다시 100, PID는 그대로.
4. 부모가 `waitpid`로 자식을 회수하고 자기 값(100 그대로)을 출력한다.

`hold_seconds`를 주면 부모가 그 시간 동안 회수를 미룬다. 자식은 이미 끝났지만 회수되지 않은 **좀비(`Z`)** 로 남는다(본문 14절). 부모는 반드시 회수하므로 좀비가 남지 않는다. `fork`는 한 번만 한다.

## 1단계: 예측

| 질문 | 예측 |
| --- | --- |
| `fork` 직후 자식이 본 `lifecycle_value`의 주소는 부모와 같은가? | |
| 자식이 200으로 바꾼 뒤 부모의 값은? | |
| `execve` 후 PID는 바뀌는가? 값은? | |
| `hold_seconds 10` 동안 자식의 `ps` 상태 문자는? | |

## 2단계: 빌드와 실행

```bash
make            # 또는 make CC=clang
./process_lifecycle
```

주소가 **같아 보이는데 값이 다른** 이유를 적는다: 출력되는 것은 가상 주소이고, 두 프로세스는 각자의 주소 공간에서 같은 가상 주소를 쓴다(본문 05·15절).

## 3단계: 좀비 보기

```bash
# 터미널 1
./process_lifecycle 15
# 터미널 2 (터미널 1이 알려 준 자식 PID로)
ps -o pid,ppid,stat,comm -p <자식 PID>
```

`STAT`이 `Z`, `COMMAND`가 `<defunct>`로 보이면 좀비다. 15초 뒤 부모가 회수하면 같은 명령에 아무것도 나오지 않는다. 좀비는 CPU·메모리를 거의 쓰지 않지만 PID 자리는 차지한다. 부모가 회수하지 않는 버그가 쌓이면 PID가 바닥날 수 있다.

## 해석 질문

1. 셸에서 `ls`를 입력하면 `fork`와 `execve`가 각각 어떤 순서로 일어나는가? `ls`의 PPID는 누구인가?
2. `fork` 전에 `fflush(stdout)`를 하지 않으면 어떤 출력이 두 번 나올 수 있는가? 이유는?
3. Copy-on-Write가 없다면 `fork` 직후 바로 `execve`하는 흐름은 어떤 낭비가 생기는가?

## Windows PC에서

Windows에는 `fork`가 없다. 같은 소스가 `#if defined(_WIN32)` 경로로 빌드되며, **`CreateProcess`가 "새 프로세스 생성 + 실행할 프로그램 지정"을 한 번에 한다.**

```powershell
$env:PATH = "C:\msys64\ucrt64\bin;C:\msys64\usr\bin;" + $env:PATH
make
.\process_lifecycle.exe
```

이 PC에서는 부모가 값을 150으로 바꾼 뒤 자기 자신을 새 프로세스로 실행했고, 자식은 **100에서 시작**했다(부모 메모리를 복사하지 않음). 자식 PID는 부모와 달랐고 종료 코드는 0이었다. Windows에는 좀비 상태가 없어 `hold_seconds`는 안내만 출력한다.

**Linux 경로(`fork`/`execve`/좀비)는 이 PC에서 빌드·실행하지 못했다**(Linux 툴체인 없음). Raspberry Pi·Jetson에서 확인한다.

## 검증

| 검증 | 명령 | 통과 기준 |
| --- | --- | --- |
| 경고 없는 빌드 | `make clean all`, `make clean all CC=clang` | 경고·오류 0 |
| 정상 실행 | `./process_lifecycle; echo $?` | 종료 코드 0. 자식이 exec 후 PID가 같고 값이 100일 때만 0이다 |
| 잘못된 인자 | `./process_lifecycle 31`, `-1`, `x` | 사용법 출력, 종료 코드 1 |
| 좀비 관찰 | 3단계 | `Z` 확인 후 사라짐 |
