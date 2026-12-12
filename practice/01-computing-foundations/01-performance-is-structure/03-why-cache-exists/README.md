# 캐시는 왜 존재하는가 — 실습

**1장 Computing Foundations · 모듈 1 성능은 클록보다 구조에서 갈린다 · 4시수**

> 본문에서 "CPU가 빠른 만큼, 데이터를 가져오는 비용도 줄여야 한다"를 배웠다.
> 실습에서는 캐시의 규칙을 **시뮬레이터로 예측**하고, 내 장비의 캐시를 **실측으로 드러내고**, 예측과 실측을 **맞춰 본다**.

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 캐시 라인, 세트, LRU 교체로 히트/미스가 결정되는 과정을 손으로 추적하고, 미스를 세 종류로 분류할 수 있다. (Lab 1)
2. 내 장비의 L1/L2/L3 크기를 확인하고, 각 단계와 RAM의 접근 지연을 측정해 계단으로 보여 줄 수 있다. (Lab 2)
3. Latency와 Bandwidth의 차이를 같은 메모리에서 측정한 두 숫자로 설명할 수 있다. (Lab 2)
4. 행/열 순회 순서와 stride가 시간에 미치는 영향을 측정하고, 시뮬레이터 예측(충돌 미스, 패딩)과 비교할 수 있다. (Lab 1 → Lab 3)
5. 여러 코어가 같은 캐시 라인을 쓸 때 생기는 false sharing을 측정으로 보이고 피하는 방법을 안다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Lab 1: Foundation Lab / Lab 2~4: Experiment (성능 측정, V04 기록 항목 적용) |
| Runtime Profile | Linux/SBC (Raspberry Pi, Jetson). x86-64 호스트는 비교용 |
| 물리 장비 구동 | 없음 |
| 동시성 | Lab 4만 해당. C11 atomic, 스레드별 카운터 소유, 전체 join 후 검증 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~07, 10~11 복습 → **Lab 1** 시뮬레이터: 본문 표 재현, 캐시 라인, 충돌 미스, 행/열 예측 | worksheet 1번 |
| 2 | 본문 03, 13 복습 → **Lab 2** 캐시 구조 확인, 지연 계단, latency vs bandwidth | worksheet 2번 |
| 3 | 본문 05, 08~09 복습 → **Lab 3** 행/열 순회 실측(Lab 1 예측 검증), stride로 캐시 라인 크기 찾기 | worksheet 3번 |
| 4 | 본문 12, 14~15 복습 → **Lab 4** false sharing → 개념 확인·정리 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어 |
| --- | --- | --- | --- |
| 1 | [`lab1-cache-simulator`](lab1-cache-simulator/) | 캐시는 어떤 규칙으로 판정하고, 무엇을 내보내는가? | Python |
| 2 | [`lab2-latency-ladder`](lab2-latency-ladder/) | 데이터가 캐시에 없으면 실제로 얼마나 기다리는가? | C |
| 3 | [`lab3-access-order`](lab3-access-order/) | 같은 횟수를 읽는데 왜 순서와 간격이 시간을 바꾸는가? | C |
| 4 | [`lab4-cores-and-cache`](lab4-cores-and-cache/) | 자기 변수만 쓰는데 왜 스레드를 늘리면 느려지는가? | C |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1 |
| GCC 또는 Clang, make | `gcc --version`, `make --version` | 2~4 |
| lscpu (util-linux) | `lscpu -C` (Windows: `python lab2-latency-ladder/windows_cache_info.py`) | 2 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| 시뮬레이터 단위 테스트 | `python3 -m unittest discover -s lab1-cache-simulator -v` | 모든 테스트 OK |
| Windows 캐시 정보 도구 테스트 | `python3 -m unittest discover -s lab2-latency-ladder -v` | 모든 테스트 OK (API 호출 테스트는 Windows에서만 실행) |
| Lab 2~4 빌드 | `make -C lab2-latency-ladder && make -C lab3-access-order && make -C lab4-cores-and-cache` | 경고 0개 |
| Lab 3 측정 | `lab3-access-order/matrix_order` | 모든 크기에서 checksum `일치` |
| Lab 4 측정 | `lab4-cores-and-cache/false_sharing 4` | 세 배치 모두 total `정확` |

Lab 2~4의 시간과 비율에는 **정답 값이 없다.** 측정 조건과 함께 기록하는 것이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01~03 메모리 계층, L1/L2/L3 | Lab 2 (1단계 캐시 구조, 지연 계단) |
| 04 Hit, Miss, 히트율 | Lab 1 |
| 05 캐시 라인 | Lab 1 (2단계), Lab 3-B |
| 06~08 시간·공간 지역성 | Lab 1 (4단계), Lab 3-A |
| 09 행 방향 vs 열 방향 | Lab 1 (4단계 예측) → Lab 3-A (실측) |
| 10 교체, 세 가지 미스 | Lab 1 (1·3단계) |
| 11 히트율과 평균 접근 시간 | Lab 1 (5단계), Lab 2 (실제 미스 비용) |
| 12 쓰기, 캐시 일관성 | Lab 4 |
| 13 Latency vs Bandwidth | Lab 2 (4-B) |
| 14 Stack/Heap과 캐시 | worksheet 5번 Q3 |
| 15 Raspberry Pi와 Jetson | 반 전체 결과 비교 (worksheet 2·3번) |

## 이전·다음 차시와의 연결

- **이전 차시 Lab 4-A**에서 "무작위 순서 읽기가 배열이 커질수록 느려진다"를 봤다. 이번 Lab 2에서 그 이유(캐시 단계별 지연)를 숫자로 확인한다.
- **다음 차시 "같은 ARM, 다른 성능"** 에서는 Raspberry Pi와 Jetson의 이번 측정 결과를 나란히 놓고, 같은 AArch64인데 캐시 구조·지연·대역폭이 왜 다른지 SoC 설계로 설명한다. **이번 차시 worksheet의 측정값을 그대로 가져간다.**
