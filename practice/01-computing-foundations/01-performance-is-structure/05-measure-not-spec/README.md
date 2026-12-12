# 사양표를 믿지 말고 측정하라 — 실습

**1장 Computing Foundations · 모듈 1 성능은 클록보다 구조에서 갈린다 · 4시수**

> 본문에서 "사양표는 무엇을 할 수 있는지 알려 주지만, 얼마나 잘하는지는 보여 주지 않는다"를 배웠다.
> 실습에서는 **무엇을, 어떤 조건에서, 어디부터 어디까지** 쟀는지 기록하는 측정 도구를 직접 써 보고, 두 장비의 결과를 **같은 질문에 답하는 숫자끼리만** 비교한다.

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 한 번 잰 숫자와 반복 측정의 분포를 구분하고, 평균·p50·p95·max가 각각 무엇을 숨기거나 드러내는지 설명할 수 있다. warm-up이 왜 필요한지 측정값으로 보일 수 있다. (Lab 1)
2. 주기 작업(센서 읽기)의 성능은 "얼마나 빠른가"가 아니라 "얼마나 제때 깨어나는가, 몇 번 놓치는가"로 측정함을 보일 수 있다. (Lab 2)
3. 추론만 잰 시간과 입력→결과 전체(E2E) 시간, Latency와 FPS, 버린 프레임을 구분해 측정할 수 있다. (Lab 3)
4. 두 장비의 기록을 비교하기 전에 작업·정밀도·실행 장치·측정 범위·전력 측정 범위가 같은지 확인하고, 비교의 종류(하드웨어 비교 / 제품 솔루션 비교 / 비교 불가)를 판정할 수 있다. (Lab 4)
5. 측정하지 않은 칸을 사양표 숫자로 채우지 않고, 요구사항에서 출발해 장치를 고르는 근거를 측정 계획으로 말할 수 있다. (worksheet 5·6번)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Experiment (성능 측정: 가설·환경·입력·측정·결과를 기록). Lab 4의 비교 도구 자체는 Foundation Lab 수준 |
| Runtime Profile | Linux/SBC (Raspberry Pi 4, Jetson Orin Nano). Windows x86-64 호스트는 연습·비교용 |
| 물리 장비 구동 | 없음. Lab 2의 배경 부하는 4차시 Lab 4-B 안전 수칙을 따른다. 전력 모드·클록 설정은 바꾸지 않고 읽기만 한다 |
| 개인정보 | 측정 기록 JSON에는 호스트 이름, 사용자 이름, 시리얼 번호를 넣지 않는다. `--device-label`은 `pi4-team3`처럼 팀·장비 종류만 쓴다 |
| 외부 입력 | 다른 팀이 준 기록 JSON은 크기(5 MB)·형식·값 범위를 검증한 뒤 읽는다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~05, 08절 복습 → **Lab 1** 반복 측정과 분포, warm-up, 측정 기록 파일 | worksheet 1번 |
| 2 | 본문 03, 05, 08, 13절 복습 → **Lab 2** 주기 작업의 지터와 누락, 배경 부하 | worksheet 2번 |
| 3 | 본문 06, 07, 16절 복습 → **Lab 3** 구간별 지연과 E2E, FPS, 버린 프레임 | worksheet 3번 |
| 4 | 본문 09~15, 17절 복습 → **Lab 4** 기록 비교와 비교표 → 장치 선택·개념 확인 | worksheet 4·5·6번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어 |
| --- | --- | --- | --- |
| 1 | [`lab1-measure-distribution`](lab1-measure-distribution/) | 한 번 잰 숫자를 믿어도 되는가? 평균은 무엇을 숨기는가? | Python |
| 2 | [`lab2-periodic-jitter`](lab2-periodic-jitter/) | "1초마다 읽기"의 성능은 무엇으로 재는가? | C |
| 3 | [`lab3-end-to-end-latency`](lab3-end-to-end-latency/) | 추론이 20 ms면 결과도 20 ms 뒤에 나오는가? | Python |
| 4 | [`lab4-fair-comparison`](lab4-fair-comparison/) | 두 숫자는 같은 질문에 대한 답인가? | Python |

Lab 1, 3이 만든 **측정 기록 JSON**을 Lab 4가 읽는다. 기록 형식과 분포 계산은 [`lab1-measure-distribution/measurement.py`](lab1-measure-distribution/measurement.py) 하나에 있다.

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 4차시 worksheet(전력 모드, 온도, 유지 성능)를 옆에 두고 비교한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1, 3, 4 |
| GCC 또는 Clang, make | `gcc --version`, `make --version` | 2 |
| 4차시 `sustained_load` (배경 부하) | `make -C ../04-same-arm-different-performance/lab4-bottleneck-and-sustained` | 2 |
| `vcgencmd` (Raspberry Pi), `nvpmodel -q`·`tegrastats` (Jetson) | 장비에 포함 | 전체 (조건 기록) |
| 전력계 (USB-C 전력 측정기 등, 있으면) | 강사 배부 | 3, 4 (FPS/W) |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다. 전력계가 없으면 FPS/W 칸은 "미측정"으로 둔다: **사양표의 소비 전력이나 TOPS로 채우지 않는다.** Windows PC에서의 차이는 각 Lab README의 "Windows PC에서"와 [1장 README](../../README.md#windows에서-실행하기)를 본다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-measure-distribution -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-end-to-end-latency -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-fair-comparison -v` | 모든 테스트 OK |
| C 빌드 | `make -C lab2-periodic-jitter` | 경고 0개 |
| 본문 예시 재현 | `python3 lab1-measure-distribution/cpu_workloads.py lecture`, `python3 lab4-fair-comparison/fair_comparison.py lecture-efficiency` | 평균 28.8, p50 24 / FPS/W 2.0, 1.5 |
| 결과 해시 | 두 장비의 같은 작업 기록 | `results_digest`가 같다 (다르면 같은 작업을 잰 것이 아니다) |

측정 시간·비율에는 정답 값이 없다. **조건과 함께 기록하고, 비교 가능한 것끼리만 비교한 것**이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 사양과 벤치마크 | 전체. worksheet 0번에서 사양표 값과 측정값 칸을 분리 |
| 02 두 장치의 차이, 사양표 클록의 함정 | Lab 1 기록의 `cpu0_clock_at_start`, `jetson_release`, `power_mode` |
| 03 작업마다 다른 성능 지표 | Lab 1 (CPU 계산), Lab 2 (주기 안정성·누락), Lab 3 (FPS·p95·프레임 손실) |
| 04 실행 시간, 측정 범위 | Lab 1 (`perf_counter_ns`, code_section), Lab 3 (구간 vs E2E) |
| 05 한 번의 측정, 분포 | Lab 1 `lecture`, warm-up, 히스토그램 |
| 06 Latency와 Throughput | Lab 3 (E2E 지연 vs 처리량, "20 ms면 50 FPS?") |
| 07 영상 AI 전체 시간 | Lab 3 구간별 표 |
| 08 p50과 p95 | Lab 1, 2, 3 모두 분포로 출력 |
| 09 메모리 용량 vs 대역폭 | worksheet 6번 Q3 (3·4차시 측정값으로 반박) |
| 10 CPU와 GPU를 같은 숫자로? | Lab 4 비교 종류 판정 (① 하드웨어 / ② 제품 솔루션) |
| 11 TOPS ≠ FPS | Lab 4 비교표는 사양 값을 입력으로 받지 않는다, worksheet 6번 Q3 |
| 12 전력과 에너지 | Lab 4 `lecture-efficiency`, 전력 측정 범위(PowerScope) 검사 |
| 13 장시간 실행 | Lab 3 구간별 처리량, 4차시 Lab 4-B 결과 재사용 |
| 14 공정한 비교 조건 | Lab 4 `compare`의 조건 표와 주의 목록 |
| 15 비교 지표 정리 | Lab 4 `table` (미측정 칸 유지) |
| 16 같은 모델, 다른 실행 경로 | Lab 3 (추론 only vs E2E), worksheet 4번 |
| 17 하드웨어 선택 | worksheet 5번 |
| 18 오해 정리 | worksheet 6번 Q3 |
| 19 개념 확인 | worksheet 6번 Q1 |

실제 카메라 입력, AI 모델(ONNX Runtime, TensorRT), GPU 추론 측정은 3장 On-Device AI Engineering에서 다룬다. Lab 3의 추론 단계는 **실제 모델이 아닌 대체 계산**이며, 이번 차시는 측정 범위와 분포를 구분하는 방법을 익힌다. 그때도 이번 차시의 기록 형식과 비교 규칙을 그대로 적용한다.

## 이전·다음 차시와의 연결

- **이전 차시 "같은 ARM, 다른 성능"** 의 Lab 4-B(유지 성능)에서 확인한 전력 모드·온도·클록을 이번 기록의 `--power-mode`, `--cooling`과 worksheet 0번에 옮겨 적는다.
- **다음 차시 "병목을 찾지 못하면 최적화도 없다"** 에서는 Lab 3처럼 구간별로 잰 시간에서 출발해, 프로파일러로 느린 구간의 원인을 찾는다.
