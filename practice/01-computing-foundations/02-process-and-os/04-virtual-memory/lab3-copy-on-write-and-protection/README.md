# Lab 3 — Copy-on-Write와 보호 위반

**본문 01, 07, 09, 11, 15절 · C · 1시수**

```bash
make
./memory_protection cow          # 64 MiB
./memory_protection cow 256
./memory_protection protect
```

## A. `cow`: fork는 메모리를 언제 복사하는가 (본문 11절)

부모가 모든 페이지에 `'A'`를 쓴 뒤 `fork`한다. 자식은 먼저 읽기만 하고, 다음에 `'B'`를 쓰고, 한 번 더 쓴다. 단계마다 그 프로세스의 페이지 폴트 증가(`getrusage`)와 페이지당 시간을 잰다. 마지막으로 부모가 자기 값이 `'A'` 그대로인지 확인한다.

### 1단계: 예측

| 단계 | 페이지 폴트 (페이지 수 대비) | 페이지당 시간 |
| --- | --- | --- |
| 부모: 첫 쓰기 | | |
| 부모: 다시 쓰기 | | |
| 자식: 읽기 | | |
| 자식: 쓰기 | | |
| 자식: 다시 쓰기 | | |

### 관찰 포인트

- **자식 읽기**: 부모와 같은 프레임을 공유한다. 프레임 복사는 없다. Linux는 `fork` 때 자식의 페이지 테이블을 미리 채워 두는 경우가 많아 폴트가 적을 수 있다. 실제 값을 본다.
- **자식 쓰기**: 페이지마다 CoW 폴트가 나고 4 KiB 복사가 더해진다. 부모의 첫 쓰기(0으로 채우기)보다 느릴 수 있다.
- **자식 다시 쓰기**: 이미 자기 페이지다. 폴트가 거의 없다.
- 부모의 값은 그대로다. 같은 가상 주소지만 이제 다른 물리 프레임이다(Lab 1의 `trace` 9번).

`fork` 직후 `free -h`를 보면 `used`가 두 배가 되지 않는 이유, 자식이 많이 쓸수록 늘어나는 이유를 설명한다(본문 11절 "복사를 없애는 것이 아니라 미룬다").

## B. `protect`: RAM이 남아도 접근은 거부될 수 있다 (본문 01, 07, 09절)

각 경우를 **자식 프로세스**에서 시도하고 부모가 결과를 보고한다.

| 경우 | 하는 일 | 예측 |
| --- | --- | --- |
| `read-readonly` | 읽기 전용(`mprotect PROT_READ`) 페이지 읽기 | |
| `write-readonly` | 같은 페이지에 쓰기 | |
| `read-noaccess` | 접근 금지(`PROT_NONE`) 페이지 읽기 | |
| `read-unmapped` | `munmap`한 페이지 읽기 | |

Linux 자식은 `SIGSEGV` 처리기에서 커널이 알려 준 `si_code`를 종료 코드로 돌려준다.

| `si_code` | 뜻 | Lab 1 모형의 결과 |
| --- | --- | --- |
| `SEGV_ACCERR` | 매핑은 있지만 권한이 없다 | `PROTECTION_FAULT` |
| `SEGV_MAPERR` | 그 주소에 매핑이 없다 | `SEGMENTATION_FAULT` |

처리기가 없으면 `SIGSEGV`의 기본 동작은 프로세스 종료다. 셸에 보이는 "Segmentation fault (core dumped)"가 그것이다. **이 모든 경우에 시스템의 RAM은 충분했다.** 문제는 용량이 아니라 주소의 유효성과 권한이다(본문 01절 표 첫 줄).

이 실습은 일부러 잘못된 접근을 하지만 자식 프로세스 안에서만 한다. 각 접근은 프로그램이 직접 만든 한 페이지에만 한다.

## 해석 질문

1. `write-readonly`와 `read-unmapped`는 사용자에게 똑같이 "Segmentation fault"로 보인다. 디버깅할 때 둘을 구분하면 무엇이 달라지는가? (힌트: 해제 후 사용 버그 vs 상수 영역에 쓰기)
2. CoW 쓰기가 첫 쓰기보다 느렸다면 왜인가? (0으로 채우기 vs 4 KiB 복사)
3. Python `multiprocessing`의 `fork` 시작 방식에서 자식이 부모의 큰 배열을 읽기만 하는데도 메모리가 늘 수 있다. 참조 카운트를 바꾸는 것이 "쓰기"라는 점과 연결한다.

## Windows PC에서

같은 소스가 MSYS2 UCRT64로 빌드된다(`-lpsapi`는 Makefile이 붙인다). Windows에는 `fork`가 없어 다음으로 바꾼다.

| 이 Lab | Windows에서 |
| --- | --- |
| `fork` 후 자식이 쓰기 | 같은 메모리 영역(페이지 파일 기반 섹션)을 일반 보기와 **쓰기 시 복사 보기(`FILE_MAP_COPY`)** 로 두 번 연결하고, 복사 보기에 쓴다 |
| `mprotect`, `munmap` | `VirtualProtect`, `VirtualFree` |
| `SIGSEGV`와 `si_code` | 자식이 `EXCEPTION_ACCESS_VIOLATION(0xC0000005)`으로 끝난다. 매핑 없음과 권한 없음을 종료 코드로는 구분하지 않는다 |
| 페이지 폴트 수 | `GetProcessMemoryInfo`의 `PageFaultCount` |

이 PC(Windows 11, Ryzen 7 9800X3D, GCC·Clang 모두 경고 0)에서 `cow` 64 MiB(16,384페이지):

| 단계 | 폴트 | 페이지당 ns |
| --- | --- | --- |
| 원래 보기: 첫 쓰기 | 16,417 | 733 |
| 원래 보기: 다시 쓰기 | 0 | 7 |
| 복사 보기: 읽기 | 16,416 | 518 |
| 복사 보기: 쓰기 (CoW) | **0** | 1,183 |
| 복사 보기: 다시 쓰기 | 0 | 7 |

- 원래 보기는 끝까지 `'A'`, 복사 보기는 `'B'`였다. 복사가 실제로 일어났다.
- CoW 쓰기는 다시 쓰기보다 약 170배 느렸다. 그런데 **`PageFaultCount`가 늘지 않았다.** Windows가 이 경우의 쓰기 폴트를 이 카운터에 세지 않는 것으로 보인다. 시간은 늘었는데 카운터는 0이다. 카운터 하나만 믿으면 안 되는 사례로 기록해 둔다. Linux `getrusage`에서는 어떻게 나오는지 장비에서 확인한다.

`protect`: `read-readonly`는 정상 종료했고, 나머지 셋은 `0xC0000005`로 끝났다. 부모는 계속 실행되었다. 오류 보고 창이 뜨지 않도록 자식은 `SetErrorMode(SEM_NOGPFAULTERRORBOX)`를 쓴다.

## 검증

| 검증 | 명령 | 통과 기준 |
| --- | --- | --- |
| 경고 없는 빌드 | `make clean all`, `make clean all CC=clang` | 경고·오류 0 |
| CoW | `./memory_protection cow 16` | 부모 값 'A' 그대로, 종료 코드 0 |
| 보호 위반 | `./memory_protection protect` | `read-readonly`만 정상, `write-readonly`·`read-noaccess`는 `SEGV_ACCERR`, `read-unmapped`는 `SEGV_MAPERR`, 종료 코드 0 |
| 잘못된 인자 | `./memory_protection cow 0`, `cow 257`, `fork` | 사용법 출력, 종료 코드 1 |
