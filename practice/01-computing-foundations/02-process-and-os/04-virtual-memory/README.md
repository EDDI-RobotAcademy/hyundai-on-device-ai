# 메모리가 부족하지 않아도 문제가 생긴다 — 실습

**1장 Computing Foundations · 모듈 2 프로세스는 뛰고, OS는 판을 짠다 · 4시수**

> 본문에서 "메모리는 단순한 빈 공간이 아니다. 운영체제가 주소와 권한, 실제 저장 위치를 계속 관리하는 시스템이다"를 배웠다.
> 실습에서는 **주소 변환을 손으로 따라가고(Lab 1), 예약한 메모리가 언제 RAM이 되는지 재고(Lab 2), Copy-on-Write와 보호 위반을 실제 커널에서 일으켜 보고(Lab 3), 메모리 숫자를 올바르게 읽어 영상 파이프라인의 메모리를 예측한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 가상 주소를 페이지 번호와 오프셋으로 나눠 물리 주소를 계산하고, 같은 가상 주소가 프로세스마다 다른 물리 주소가 되는 이유를 설명할 수 있다. (Lab 1)
2. TLB Miss, 정상적인 페이지 폴트(요구 페이징, CoW), 잘못된 접근(Segmentation fault)을 구분할 수 있다. (Lab 1, 3)
3. 메모리 예약과 실제 상주의 차이를 VSZ·RSS·페이지 폴트로 측정하고, 첫 접근 비용을 숫자로 말할 수 있다. (Lab 2)
4. `fork` 뒤 메모리가 언제 복사되는지 측정으로 보이고, "CoW는 복사를 없애는 것이 아니라 미룬다"를 설명할 수 있다. (Lab 3)
5. RAM이 충분한데도 접근이 거부되는 경우(권한, 매핑 없음)와 OOM이 나는 경우(메모리 한도)를 구분할 수 있다. (Lab 3, 4)
6. `free`와 `available`, VSZ·RSS·PSS를 올바르게 해석하고, 영상 파이프라인의 프레임 큐·복사본이 메모리를 얼마나 차지하는지 계산·측정할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Lab 1은 Foundation Lab(계산 모형). Lab 2~4는 예측 → 측정 → 해석의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi 4 4GB, Jetson Orin Nano 8GB). Windows x86-64 호스트는 연습·비교용 |
| 물리 장비 구동 | 없음 |
| 권한·시스템 설정 | 일반 사용자 권한만 쓴다. 스왑, overcommit, cgroup, `drop_caches` 설정을 바꾸지 않는다. `sudo`를 쓰지 않는다 |
| 메모리 사용 한도 | Lab 2는 사용 가능한 메모리의 절반, Lab 4는 그 절반과 1 GiB 중 작은 값, Lab 3은 최대 256 MiB(CoW로 2배)까지만 잡는다. **OOM과 스래싱은 일부러 일으키지 않는다**: 장비 전체가 멈출 수 있다 |
| 잘못된 접근 | Lab 3의 보호 위반은 자식 프로세스에서, 프로그램이 직접 만든 페이지에만 한다 |
| 개인정보 | `/proc`의 메모리 수치만 읽는다. `dmesg`는 다른 사용자의 프로세스 이름을 담을 수 있으므로 제출할 때 관련 줄만 남긴다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 02~07, 16절 복습 → **Lab 1** 주소 분해, 페이지 테이블, TLB | worksheet 1번 |
| 2 | 본문 08~10, 13, 19절 복습 → **Lab 2** 요구 페이징, VSZ vs RSS | worksheet 2번 |
| 3 | 본문 01, 09, 11절 복습 → **Lab 3** Copy-on-Write, 보호 위반 | worksheet 3번 |
| 4 | 본문 12~15, 17, 18절 복습 → **Lab 4** 메모리 지표, 파이프라인 → 오해·개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어·도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-address-translation`](lab1-address-translation/) | 가상 주소는 어떻게 물리 주소가 되는가? | Python (계산 모형) |
| 2 | [`lab2-demand-paging`](lab2-demand-paging/) | 예약한 메모리는 언제 RAM이 되는가? | Python, `/proc`, `ps` |
| 3 | [`lab3-copy-on-write-and-protection`](lab3-copy-on-write-and-protection/) | fork는 언제 복사하고, RAM이 남아도 왜 죽는가? | C (`fork`, `mmap`, `mprotect`) |
| 4 | [`lab4-memory-reports-and-pipeline`](lab4-memory-reports-and-pipeline/) | 어떤 숫자를 믿고, 파이프라인은 얼마나 먹는가? | Python, `free`, `vmstat` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1, 2, 4 |
| GCC 또는 Clang, make | `gcc --version`, `make --version` | 3 |
| `getconf`, `free`, `ps`, `vmstat` (procps) | `free --version` | 2, 4 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다. Windows PC에서의 차이는 각 Lab README의 "Windows PC에서"와 [1장 README](../../README.md#windows에서-실행하기)를 본다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-address-translation -v` | 모든 테스트 OK |
| 본문 숫자 재현 | `python3 lab1-address-translation/address_translation.py lecture` | B `0x1234 → 0x9234`, A `0x1234 → 0x3234` |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-demand-paging -v` | 모든 테스트 OK |
| Lab 3 빌드·실행 | `make -C lab3-copy-on-write-and-protection`, `memory_protection cow 16`, `memory_protection protect` | 경고 0, 두 명령 모두 종료 코드 0 |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-memory-reports-and-pipeline -v` | 모든 테스트 OK |

폴트 수, 첫 접근 비용, RSS에는 정답 값이 없다. **장비·커널 버전·페이지 크기·실행 조건을 함께 기록하는 것**이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 RAM이 남아 있는데 죽는 세 가지 경우 | Lab 3-B(주소·권한), Lab 2(예약 vs 상주), Lab 4-A(cgroup 한도) |
| 02~03 가상 메모리, 프로세스별 주소 공간 | Lab 1 `lecture` |
| 04 MMU, TLB | Lab 1 `tlb` |
| 05 Stack·Heap과 가상 메모리 | Lab 1 `trace`의 영역, Lab 4-B `RssAnon` |
| 06 페이지, VPN과 오프셋, `getconf PAGESIZE` | Lab 1 1단계, Lab 2 |
| 07 페이지 테이블의 권한 | Lab 1 `trace` 5·6번, Lab 3-B |
| 08 요구 페이징 | Lab 2-A 1·2단계 |
| 09 Page Fault vs Segmentation fault vs OOM | Lab 3-B `si_code`, worksheet 5번 |
| 10 Minor vs Major | Lab 2 `major` 열 |
| 11 Copy-on-Write | Lab 1 `trace`, Lab 3-A |
| 12 `free`와 `available` | Lab 4-A |
| 13 VSZ, RSS, PSS | Lab 2, Lab 4-B |
| 14 회수, 스왑, 스래싱 | Lab 4-A `vmstat si/so` (읽기만) |
| 15 OOM Killer, cgroup, overcommit | Lab 4-A cgroup 한도, 해석 질문 2 |
| 16 TLB Miss vs Page Fault | Lab 1 4단계 |
| 17 Raspberry Pi와 Jetson, 파이프라인 메모리 | Lab 4-C |
| 18 Linux 확인 명령 | Lab 2, Lab 4 |
| 19 Page Fault 관찰 예제 | Lab 2-B `bytearray` |
| 20 오해 | worksheet 5번 Q2 |
| 21 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **이전 차시 "하드웨어가 OS를 깨우는 순간"** 에서 본 동기 예외(본문 08절)가 이번의 페이지 폴트다. 시스템 콜처럼 CPU가 커널로 들어가지만, 프로그램이 부른 것이 아니라 메모리 접근이 일으킨다. 그때 Lab 3의 페이지 캐시가 이번 Lab 4의 `buff/cache`이고, Lab 2의 시스템 콜 비용과 이번 Lab 2의 페이지 폴트 비용을 비교할 수 있다.
- **모듈 2 · 1차시 "프로그램은 언제 프로세스가 되는가"** 의 `fork` → 자식 값 변경 → 부모 값 그대로(Lab 2)가 왜 가능했는지가 이번 Lab 3의 CoW다.
- **다음 차시 "리눅스는 모든 것을 어떻게 다루는가 — 파일 시스템, 권한, CLI"** 에서는 이번에 쓴 `/proc/<PID>/status`, `/proc/meminfo`, `/sys/fs/cgroup`이 왜 "파일"인지, 누가 무엇을 읽을 수 있는지(권한) 다룬다.
