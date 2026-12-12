# 메모리는 공간이 아니라 비용이다 — 실습

**1장 Computing Foundations · 모듈 1 성능은 클록보다 구조에서 갈린다 · 4시수**

> 본문에서 "메모리의 비용 = 차지하는 공간 + 접근 빈도 + 기다리는 시간 + 관리 방식"을 배웠다.
> 실습에서는 주소를 **직접 출력하고**, 메모리 오류를 **직접 일으키고**, 비용을 **숫자로 잰다**.

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 주소·값·자료형의 관계와 엔디언을 실제 바이트로 보여 줄 수 있다. (Lab 1)
2. 내 프로그램의 Code, Data, BSS, Heap, Stack이 가상 주소 공간의 어디에 있는지 지도로 그릴 수 있다. (Lab 2)
3. 두 프로세스가 같은 가상 주소를 써도 서로의 값을 건드리지 않는다는 것을 실험으로 보일 수 있다. (Lab 2)
4. 메모리 누수, 해제 후 사용, 경계 초과, Stack Overflow가 **항상 즉시 터지지는 않는다**는 것과, 이를 도구로 찾는 방법을 안다. (Lab 3)
5. 같은 데이터·같은 명령이라도 접근 순서와 복사 횟수에 따라 시간과 메모리 비용이 달라짐을 측정으로 보일 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Lab 1~3: Foundation Lab / Lab 4: Experiment (성능 측정, V04 기록 항목 적용) |
| Runtime Profile | Linux/SBC (Raspberry Pi, Jetson). x86-64 호스트는 비교용 |
| 물리 장비 구동 | 없음 |
| 의도적 결함 코드 | Lab 3 `memory_faults.c`에만 존재. 다른 코드와 분리되어 있으며 복사 금지 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~03 복습 → **Lab 1** 주소, 값, 자료형, 엔디언 | worksheet 1번 |
| 2 | 본문 04~06 복습 → **Lab 2** 프로세스 메모리 지도, Stack 프레임, 가상 주소 | worksheet 2번 |
| 3 | 본문 07~09 복습 → **Lab 3** 메모리 오류 재현과 sanitizer | worksheet 3번 |
| 4 | 본문 10~12 복습 → **Lab 4** 접근 순서와 복사 비용 측정 → 개념 확인·정리 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어 |
| --- | --- | --- | --- |
| 1 | [`lab1-address-and-value`](lab1-address-and-value/) | 숫자 300은 메모리의 어디에, 어떤 모양으로 놓이는가? | C |
| 2 | [`lab2-process-memory-map`](lab2-process-memory-map/) | 코드, 전역 변수, Heap, Stack은 주소 공간의 어디에 있는가? | C |
| 3 | [`lab3-memory-faults`](lab3-memory-faults/) | 메모리 오류가 있는 프로그램은 항상 멈출까? | C |
| 4 | [`lab4-access-and-copy-cost`](lab4-access-and-copy-cost/) | RAM이 넉넉한데 왜 느리고, 왜 부족해지는가? | C, Python |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| GCC 또는 Clang | `gcc --version` | 1~4 |
| make | `make --version` | 2~4 |
| AddressSanitizer 런타임 | `make -C lab3-memory-faults` 성공 여부 | 3 |
| Python 3.10+ | `python3 --version` | 4 |
| setarch (선택) | `setarch --version` | 2 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 빌드 | `gcc -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion lab1-address-and-value/address_and_value.c -o /tmp/address_and_value` | 경고 0개 |
| Lab 2 빌드 | `make -C lab2-process-memory-map` | 경고 0개 |
| Lab 3 빌드 | `make -C lab3-memory-faults` | 오류 0개. GCC의 `-Wuse-after-free` 경고 2개는 **의도된 결함을 찾아낸 것**이다 |
| Lab 3 기준 시나리오 | `lab3-memory-faults/memory_faults_asan correct` | ASan 보고 없이 종료 상태 0 |
| Lab 4-A 빌드·실행 | `make -C lab4-access-and-copy-cost && lab4-access-and-copy-cost/access_pattern` | 경고 0개, 모든 크기에서 checksum `일치` |
| Lab 4-B 단위 테스트 | `python3 -m unittest discover -s lab4-access-and-copy-cost -v` | 모든 테스트 OK |

Lab 4의 시간과 비율에는 **정답 값이 없다.** 측정 조건과 함께 기록하는 것이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 02 메모리 주소 / 엔디언 / 포인터 | Lab 1 |
| 03 가상 주소와 물리 주소 | Lab 2 (4단계) |
| 04 프로세스 메모리 영역 | Lab 2 (1~3단계) |
| 05~06 Stack과 Stack Frame | Lab 1 (같은 주소의 재등장), Lab 2 (3-B, 3-C) |
| 07~08 Heap과 수명 | Lab 2 (malloc 위치), Lab 3 (`correct`) |
| 09 메모리 오류 | Lab 3 |
| 10 Python과 메모리 | Lab 4-B |
| 11 접근 패턴과 네 가지 비용 | Lab 4-A |
| 12 Raspberry Pi와 Jetson | Lab 4 해석, worksheet 5번 |

## 이전·다음 차시와의 연결

- **이전 차시 Lab 2(장난감 CPU)** 는 `LOAD`/`STORE`가 항상 1사이클이라고 가정했다. 이번 Lab 4-A의 결과로 보면 그 가정은 배열 크기가 얼마일 때까지만 그럴듯한가?
- **다음 차시 "캐시는 왜 존재하는가"** 에서는 Lab 4-A에서 비율이 갑자기 커진 크기 구간을 캐시 계층(L1, L2, L3)과 연결해 더 세밀하게 측정한다.
