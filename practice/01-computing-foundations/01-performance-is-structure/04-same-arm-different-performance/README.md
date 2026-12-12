# 같은 ARM, 다른 성능 — 실습

**1장 Computing Foundations · 모듈 1 성능은 클록보다 구조에서 갈린다 · 4시수**

> 본문에서 "같은 명령어를 이해하는 능력과, 같은 문제를 같은 비용으로 해결하는 능력은 다르다"를 배웠다.
> 실습에서는 **ISA → CPU 코어 → SoC → 보드**를 내 장비에서 직접 구분하고, 그 차이가 **실행 가능 여부, 속도, 확장성, 유지 성능**으로 어떻게 드러나는지 측정한다.

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 내 장비의 ISA, CPU 코어, SoC, 보드를 각각 무엇으로 확인하는지 알고, 같은 ARMv8 안의 기능 차이를 목록으로 보여 줄 수 있다. (Lab 1)
2. 같은 소스가 ISA 확장에 따라 다른 기계어가 되고, 그 결과 다른 ARM 장비에서 느리거나 실행되지 않을 수 있음을 보일 수 있다. (Lab 2)
3. 코어 수에 따른 속도 향상을 측정하고, 암달의 법칙과 메모리 대역폭으로 한계를 설명할 수 있다. (Lab 3)
4. 파이프라인의 병목, Latency와 Throughput의 차이, 시간이 지나도 유지되는 성능을 구분해 설명할 수 있다. (Lab 4)
5. 요구사항에서 출발해 장치를 고르고, 그 선택을 무엇으로 검증할지 말할 수 있다. (worksheet 5번)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Lab 1, Lab 4-A: Foundation Lab / Lab 2, 3, 4-B: Experiment (성능 측정, V04 기록 항목 적용) |
| Runtime Profile | Linux/SBC (Raspberry Pi 4, Jetson Orin Nano). Windows x86-64 호스트는 비교용 |
| 물리 장비 구동 | 없음. Lab 4-B는 CPU 부하로 발열이 생기므로 안전 수칙을 따른다. 전력 모드·클록 설정은 바꾸지 않는다 |
| 동시성 | Lab 3, 4-B. 스레드별 결과·카운터 소유, 전체 join 후 읽기 |
| 개인정보 | cpuinfo를 공유할 때 `Serial` 줄을 제외한다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~07, 12절 복습 → **Lab 1** 네 단계 신원 카드, 두 장비의 기능 비교 | worksheet 1번 |
| 2 | 본문 02, 07, 14절 복습 → **Lab 2** 코어별 기계어, 두 수준 빌드 실행 | worksheet 2번 |
| 3 | 본문 03, 09절 복습 → **Lab 3** 코어 수와 속도 향상, compute vs memory | worksheet 3번 |
| 4 | 본문 08, 10, 11, 13절 복습 → **Lab 4** 병목 모델, 유지 성능 → 장치 선택·개념 확인 | worksheet 4·5·6번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어 |
| --- | --- | --- | --- |
| 1 | [`lab1-arm-identity`](lab1-arm-identity/) | "ARM이다"는 네 단계 중 어디까지를 알려 주는가? | Python |
| 2 | [`lab2-same-source-different-code`](lab2-same-source-different-code/) | 같은 ARMv8인데 왜 실행조차 안 될 수 있는가? | C |
| 3 | [`lab3-core-scaling`](lab3-core-scaling/) | 코어가 1.5배 많으면 1.5배 빠른가? | C |
| 4 | [`lab4-bottleneck-and-sustained`](lab4-bottleneck-and-sustained/) | 추론 2배 = 시스템 2배인가? 처음 성능이 유지되는가? | Python, C |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 3차시 worksheet의 캐시·지연 측정값을 옆에 두고 비교한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1, 4-A |
| GCC 또는 Clang, make | `gcc --version`, `make --version` | 2, 3, 4-B |
| Clang (다른 ISA용 어셈블리, 선택) | `clang --version` | 2 (1단계) |
| `vcgencmd` (Raspberry Pi), `nvpmodel`·`tegrastats` (Jetson) | 장비에 포함 | 4-B |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다. Windows PC에서의 차이는 각 Lab README의 "Windows PC에서"와 [1장 README](../../README.md#windows에서-실행하기)를 본다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-arm-identity -v` | 모든 테스트 OK |
| Lab 4-A 단위 테스트 | `python3 -m unittest discover -s lab4-bottleneck-and-sustained -v` | 모든 테스트 OK |
| C 빌드 | `make -C lab2-same-source-different-code && make -C lab3-core-scaling && make -C lab4-bottleneck-and-sustained` | 경고 0개 |
| Lab 2 결과 검증 | `isa_features_baseline` | 두 단계 모두 `결과 일치` |
| Lab 3 결과 검증 | `lab3-core-scaling/core_scaling compute 4 20` | 모든 줄 checksum `일치` |

Lab 2 `extended`가 `Illegal instruction`으로 멈추는 것은 **실패가 아니라 관찰 결과**다. 측정 시간과 비율에는 정답 값이 없다. 측정 조건과 함께 기록하는 것이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 ISA → 코어 → SoC → 보드 | Lab 1 |
| 02 ISA, 64비트의 의미 | Lab 1 (2단계 `LONG_BIT`, `dpkg`), Lab 2 |
| 03 마이크로아키텍처, 코어 수 | Lab 2 (같은 ISA 다른 속도), Lab 3 |
| 04 CPU와 SoC, RAM의 위치 | Lab 1 (device-tree, `free -h`), Lab 3 (`memory` 병목) |
| 05~07 Raspberry Pi 4 vs Jetson Orin Nano | Lab 1 `compare`, 반 전체 비교 표 |
| 08 CPU와 GPU의 역할 | Lab 4-A (단계별 자원), worksheet 5번 |
| 09 성능을 결정하는 변수 | Lab 2 (ISA 확장), Lab 3 (대역폭), Lab 4-B (전력·발열) |
| 10 병목, Latency vs Throughput | Lab 4-A |
| 11 유지 성능, 공정한 비교 조건 | Lab 4-B |
| 12 Cortex-A, Cortex-M, ESP32 | worksheet 6번 Q2 |
| 13 장치 선택 | worksheet 5번 |
| 14 오해 정리 | Lab 2·3·4 결과로 반박 (worksheet 6번 Q3) |
| 15 개념 확인 | worksheet 6번 Q1 |

GPU 가속(CUDA, TensorRT) 실습은 3장 On-Device AI Engineering에서 다룬다. 이번 차시는 CPU·메모리·ISA 수준에서 "같은 ARM, 다른 성능"을 확인한다.

## 이전·다음 차시와의 연결

- **이전 차시 "캐시는 왜 존재하는가"** 의 캐시 구조·지연·대역폭 측정값은 SoC 설계 차이의 일부다(본문 09절 ②). Lab 3의 `memory` 결과를 3차시 Lab 2의 `read_GB/s`와 비교한다.
- **다음 차시 "사양표를 믿지 말고 측정하라"** 에서는 Lab 4-B에서 확인한 조건(전력 모드, 온도, 반복 횟수, 측정 시간)을 맞춰 Raspberry Pi와 Jetson을 공정하게 비교한다.
