# Lab 3 · 메모리 오류를 일으키고, 도구로 잡기

**핵심 질문: 메모리 오류가 있는 프로그램은 항상 멈출까?**

> ⚠️ [`memory_faults.c`](memory_faults.c)는 **의도적으로 잘못 작성한 교육용 코드**다. 이 파일의 코드를 다른 과제나 프로젝트에 복사하지 않는다.
> 실행해도 장비나 다른 프로그램에는 영향이 없다. 잘못된 동작은 이 프로세스 안에서만 일어나고, 프로세스가 종료되면 운영체제가 메모리를 모두 회수한다.

본문 09절의 네 가지 문제(Stack Overflow, Memory Leak, Use After Free, 잘못된 주소 접근)를 직접 일으킨다.
같은 소스를 두 가지로 빌드해 비교한다.

| 실행 파일 | 빌드 | 역할 |
| --- | --- | --- |
| `memory_faults_plain` | 일반 빌드 | 학생이 평소에 만드는 프로그램과 같다 |
| `memory_faults_asan` | AddressSanitizer + UndefinedBehaviorSanitizer | 메모리 접근을 감시하다가 오류를 발견하면 **위치와 원인을 보고**하고 멈춘다 |

## 1단계 · 빌드

```bash
make
```

GCC는 이 단계에서 이미 `-Wuse-after-free` 경고를 낼 수 있다. **경고를 무시하지 말고 읽는다.** 경고는 컴파일러가 찾아낸 첫 번째 증거다. (Clang은 같은 코드에 경고하지 않을 수 있다. 도구마다 찾는 범위가 다르다.)

`memory_faults_asan` 빌드가 `cannot find -lasan` 같은 오류로 실패하면 sanitizer 런타임이 설치되지 않은 것이다. 직접 설치하지 말고 강사에게 알린다. 그동안 `make memory_faults_plain`으로 일반 빌드만 만들어 진행하고 worksheet의 ASan 칸에 **NOT RUN(사유)** 을 적는다.

## 2단계 · 예측 → 실행 → 비교 (worksheet 3번)

각 시나리오에 대해 **실행 전에** 예측한다: 일반 빌드에서 (a) 정상 종료처럼 보인다 (b) 멈춘다.

```bash
./memory_faults_plain correct
./memory_faults_asan  correct
```

나머지 시나리오도 같은 방식으로 두 실행 파일을 모두 실행한다. 종료 상태는 `echo $?`로 확인한다.

| 시나리오 | 본문 | 무엇이 잘못되었는가 |
| --- | --- | --- |
| `correct` | 07 | 잘못된 것 없음. **비교 기준** |
| `leak` | 09-② | `malloc`한 블록 10개를 `free`하지 않는다 |
| `use-after-free` | 09-③ | `free`한 블록을 다시 읽는다 |
| `heap-overflow` | 08 | 원소 3개짜리 블록의 4번째 칸에 쓴다 (`i <= count`) |
| `double-free` | 13 | 같은 블록을 두 번 `free`한다 |
| `invalid-address` | 09-④ | 주소 0(NULL)에 쓴다 |
| `deep-recursion <깊이>` | 09-① | 호출마다 약 1 KiB를 쓰는 재귀 함수를 깊이만큼 호출한다 |

### ASan 보고서 읽는 법

```text
==12345==ERROR: AddressSanitizer: heap-use-after-free on address 0x... at pc 0x... 
READ of size 4 at 0x... thread T0
    #0 0x... in run_use_after_free memory_faults.c:94     <- 잘못된 접근이 일어난 줄
...
freed by thread T0 here:
    #1 0x... in run_use_after_free memory_faults.c:93     <- 이 블록을 해제한 줄
previously allocated by thread T0 here:
    #1 0x... in run_use_after_free memory_faults.c:87     <- 이 블록을 할당한 줄
```

(위는 형식 예시다. 실제 주소와 줄 번호는 자신의 출력에서 확인한다.)

첫 줄의 **오류 종류**, `#0` 줄의 **소스 위치**, 그리고 할당·해제 위치를 worksheet에 옮겨 적는다.
`leak`은 프로그램이 끝날 때 LeakSanitizer가 `Direct leak of ... byte(s) in ... object(s)` 형식으로 보고한다.

## 3단계 · Stack Overflow는 어디서 시작되는가

```bash
ulimit -s                                 # 이 셸의 Stack 한도 (KiB). Linux 기본값은 보통 8192
./memory_faults_plain deep-recursion 100
./memory_faults_plain deep-recursion 1000
```

1. `ulimit -s` 값과 "호출당 최소 1 KiB"를 이용해 **넘치기 시작할 깊이를 계산**한다.
2. 계산한 깊이의 절반과 두 배로 각각 실행해 예측이 맞는지 확인한다.
3. 한도를 줄인 **하위 셸**에서 다시 실행한다. 괄호 안에서만 적용되므로 현재 셸의 설정은 바뀌지 않는다.

   ```bash
   ( ulimit -s 1024; ./memory_faults_plain deep-recursion 2000 )
   ```

4. 실제로 넘친 깊이가 계산값보다 작다면, 호출 한 번이 1 KiB보다 **더 많이** 쓴다는 뜻이다. 그 차이에는 무엇이 들어 있을까? (본문 05절 Stack Frame 목록)

## 4단계 · 정리

| 질문 | 근거로 쓸 관찰 |
| --- | --- |
| 일반 빌드에서 "정상 종료처럼 보인" 결함은 무엇인가? | 종료 상태와 출력 |
| 그 결함들이 위험한 이유는? | 본문 09-③ "정의되지 않은 동작" |
| ASan은 어떤 결함을 잡았고, 대가로 무엇을 지불하는가? | 실행 속도, 메모리 사용량 (`/usr/bin/time -v`로 비교해 볼 수 있다) |
| `free()`만 호출하면 메모리 문제가 끝나는가? | `use-after-free`, `double-free` 결과 (본문 13절) |

> **핵심:** 메모리 오류는 항상 즉시 터지지 않는다. "실행해 보니 잘 되더라"는 메모리 안전성의 증거가 아니다. 그래서 개발 단계에서 sanitizer 같은 도구로 검사한다.

## 생각해 볼 것

1. `use-after-free`가 일반 빌드에서 원래 값(10)을 그대로 출력했다면, 그것은 "안전하다"는 뜻인가? `free` 직후 다른 `malloc`이 같은 주소를 재사용한다면 무슨 일이 생길까?
2. 장시간 실행되는 Edge 장비 프로그램(예: 24시간 카메라 추론)에서 `leak`처럼 프레임마다 조금씩 새는 코드가 있다면 어떻게 될까? 30 fps, 프레임당 1 KiB 누수로 하루 동안 얼마나 쌓이는지 계산한다.
