# Lab 3 · 수명과 소유권, 그리고 검사 도구

**핵심 질문: 컴파일이 되고 실행도 "잘 되는" 포인터 코드는 안전한가? 어떤 도구가 무엇을 잡는가?**

> ⚠️ [`pointer_faults.c`](pointer_faults.c)는 **의도적으로 잘못 작성한 교육용 코드**다. 다른 과제나 프로젝트에 복사하지 않는다.
> 잘못된 동작은 이 프로세스 안에서만 일어나고, 프로세스가 끝나면 운영체제가 메모리를 회수한다. 장비를 제어하지 않는다.

본문 13~17절을 다룬다. 모듈 1 · 2차시 Lab 3(`memory_faults.c`)이 누수·해제 후 사용·이중 해제를 보여 주었다면, 이번에는 **포인터가 두 개 이상일 때**와 **수명이 끝난 지역 변수**, 그리고 **경고·sanitizer가 잡지 못하는 것**에 집중한다.

| 파일 | 역할 |
| --- | --- |
| `pointer_faults.c` | 정상 1개 + 의도적 결함 6개 시나리오 |
| `warning_survey.py` | `pointer_faults.c`를 컴파일만 해서 시나리오별 경고를 표로 만든다 |
| `sample_buffer.h` | 연습 문제의 계약 (불투명 타입, 소유권) |
| `sample_buffer.c` | **작성할 파일** |
| `check_sample_buffer.c`, `allocation_tracker.*` | 점검기와 할당 추적기 (`make check`) |

## 1단계 · 경고는 무엇을 잡는가 (worksheet 3번)

먼저 예측한다: 시나리오 6개 중 컴파일러가 경고할 것은?

```bash
python3 warning_survey.py                       # gcc, clang 중 있는 것 × O0, O2
python3 warning_survey.py --compilers gcc --levels O0 O1 O2
```

이 PC(Windows, GCC 16.2, Clang 23)의 결과:

| 시나리오 | gcc -O0 | gcc -O2 | clang -O0 | clang -O2 |
| --- | --- | --- | --- | --- |
| correct | - | - | - | - |
| null-dereference | - | - | - | - |
| stack-out-of-bounds | - | -Waggressive-loop-optimizations | - | - |
| dangling-local | -Wreturn-local-addr | -Wreturn-local-addr | -Wreturn-stack-address | -Wreturn-stack-address |
| uninitialized-heap | - | - | - | - |
| use-after-free-alias | -Wuse-after-free | -Wuse-after-free | - | - |
| double-free-copy | - | - | - | - |

**"-"는 경고가 없었다는 뜻이지 결함이 없다는 뜻이 아니다.** 같은 결함도 컴파일러와 최적화 수준에 따라 경고가 달라진다. 자기 장비의 결과를 worksheet에 적는다.

## 2단계 · 실행하면 어떻게 되는가

```bash
make                                   # pointer_faults_plain, pointer_faults_asan
./pointer_faults_plain correct
./pointer_faults_asan  correct
```

각 시나리오에 대해 **실행 전에** 예측한다: 일반 빌드에서 (a) 정상 종료처럼 보인다 (b) 멈춘다. 그다음 두 실행 파일을 모두 실행하고 `echo $?`로 종료 상태를 본다.

| 시나리오 | 본문 | 무엇이 잘못되었는가 |
| --- | --- | --- |
| `correct` | 14 | 잘못된 것 없음. **비교 기준** (`합계 94, 센서 3의 온도 26`) |
| `null-dereference` | 16 | 찾지 못해 NULL을 받고, 확인 없이 `found->temperature_celsius`를 읽는다 |
| `stack-out-of-bounds` | 10, 12 | 원소 4개짜리 지역 배열을 `i <= 4`로 읽는다 |
| `dangling-local` | 13 | 함수가 끝난 뒤 그 함수의 지역 변수 주소로 읽는다 |
| `uninitialized-heap` | 14 | `malloc`한 4칸 중 1칸만 쓰고 4칸을 더한다 |
| `use-after-free-alias` | 14, 15 | `values`로 해제하고 `values = NULL`. 같은 주소를 든 `saved`는 NULL이 아니라서 검사를 통과한다 |
| `double-free-copy` | 16, 21 | 구조체를 복사하면 포인터 필드는 **주소만** 복사된다. 두 구조체가 같은 버퍼를 각각 해제한다 |

### 이 PC(Windows, GCC 16.2, `-O0`)의 일반 빌드 결과

| 시나리오 | 결과 |
| --- | --- |
| null-dereference | 멈춤 (0xC0000005, 접근 위반) |
| stack-out-of-bounds | **정상 종료**, 합계 98 (94여야 한다) |
| dangling-local | 멈춤. 돌려받은 주소가 `0000000000000000`이었다. GCC는 지역 변수의 주소를 돌려주는 코드를 NULL을 돌려주도록 바꾼다. Clang으로 빌드하면 실제 Stack 주소가 나온다 |
| uninitialized-heap | **정상 종료**, 합계 15859988 같은 의미 없는 값 (실행마다 다를 수 있다) |
| use-after-free-alias | **정상 종료**, `saved[0] = 21`. 해제한 공간의 값이 우연히 남아 있었다 |
| double-free-copy | 멈춤 (0xC0000374, Heap 손상) |

"정상 종료"한 세 시나리오가 가장 위험하다. 결과가 틀렸는데 아무도 모른다 (본문 15절 정의되지 않은 동작).

### AddressSanitizer (Linux)

`pointer_faults_asan`은 결함을 발견하면 종류와 줄 번호를 보고하고 멈춘다. 보고서 읽는 법은 [모듈 1 · 2차시 Lab 3](../../../01-performance-is-structure/02-memory-is-cost/lab3-memory-faults/README.md#asan-보고서-읽는-법)과 같다. 미리 예측한다:

- `uninitialized-heap`: ASan은 **초기화하지 않은 읽기를 잡지 않는다** (그것은 MemorySanitizer·Valgrind의 일이다). 정말 그런지 확인한다.
- `dangling-local`: GCC 빌드에서는 NULL 역참조로 보고될 수 있다. Clang 빌드(`make CC=clang`)에서는 `stack-use-after-return`으로 보고되려면 `ASAN_OPTIONS=detect_stack_use_after_return=1`이 필요할 수 있다.

**Windows의 MSYS2 UCRT64에는 sanitizer 런타임이 없어** `pointer_faults_asan` 빌드가 `cannot find -lasan`으로 실패한다. 직접 설치하지 말고 Raspberry Pi·Jetson에서 실행하거나, worksheet에 **NOT RUN (Windows 호스트)** 으로 적는다.

## 3단계 · 연습 문제 (`sample_buffer.c`)

`malloc`으로 만든 표본 버퍼를 **만들고, 담고, 읽고, 해제하는** 다섯 함수를 작성한다. 계약은 [`sample_buffer.h`](sample_buffer.h)에 있다.

| 함수 | 지킬 것 |
| --- | --- |
| `sample_buffer_create(capacity, &buffer)` | 용량 0이나 상한 초과는 **할당 전에** 거절. 두 번째 할당이 실패하면 첫 번째를 해제하고 `OUT_OF_MEMORY` |
| `sample_buffer_append(buffer, sample)` | 가득 차면 `FULL` |
| `sample_buffer_get(buffer, index, &sample)` | **담은 수**와 비교한다. 용량 안이라도 아직 쓰지 않은 칸은 읽지 않는다 (본문 14절: malloc은 초기화하지 않는다) |
| `sample_buffer_count(buffer, &count)` | 담은 수 |
| `sample_buffer_destroy(&buffer)` | 모두 해제하고 **호출한 쪽의 변수를 NULL로** 만든다. 같은 변수로 두 번 불러도 안전하다 |

`SampleBuffer`의 필드는 `sample_buffer.c`만 안다(불투명 타입). 다른 파일은 `count`를 직접 바꿀 수 없다.

```bash
make check
```

점검기는 링커의 `--wrap` 옵션으로 `malloc`·`calloc`·`realloc`·`free` 호출을 가로채 다음을 확인한다.

- `destroy` 뒤에 해제하지 않은 블록이 남았는가 (누수)
- 같은 블록을 두 번 해제했는가
- 성공할 때 쓰는 할당을 **하나씩 일부러 실패시켜**, 그때마다 이미 할당한 것을 해제하고 `OUT_OF_MEMORY`를 돌려주는가 (실패 경로)

`--wrap`은 GNU ld와 lld가 지원한다(Linux, Windows의 MSYS2). macOS에서는 `make check`가 링크 단계에서 실패한다. 해제 후 읽기나 범위 밖 읽기는 이 점검기가 잡지 못한다. Linux에서는 `make check-asan`으로 같은 점검을 AddressSanitizer와 함께 실행한다.

## 생각해 볼 것

1. `use-after-free-alias`에서 `values = NULL`은 무엇을 지켜 주고 무엇을 지켜 주지 못했는가? (본문 14절 마지막 문단)
2. `double-free-copy`의 `FrameBuffer`를 복사해도 안전하게 만들려면 어떤 규칙이 필요한가? "누가 해제하는가"를 정하는 방법 두 가지를 적는다 (예: 복사를 금지하고 포인터로만 넘긴다 / 복사할 때 버퍼도 새로 할당한다).
3. 경고도 sanitizer도 잡지 못한 결함이 있었다. 그 결함은 무엇으로 찾아야 하는가? (테스트, 코드 리뷰, 다른 도구)
