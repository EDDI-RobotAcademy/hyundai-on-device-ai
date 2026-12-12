# 병목을 찾지 못하면 최적화도 없다 — 실습

**1장 Computing Foundations · 모듈 1 성능은 클록보다 구조에서 갈린다 · 4시수**

> 본문에서 "느리다는 것은 증상이다. 병목은 원인이다"를 배웠다.
> 실습에서는 **기다림과 계산을 구분하고(Lab 1), 프로파일러로 원인을 좁히고(Lab 2), 장치 전체를 관찰하고(Lab 3), 개선을 같은 조건의 반복 측정으로 증명한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. Wall Time과 CPU Time의 차이로 "계산 중인가, 기다리는가, 여러 코어를 쓰는가"를 구분할 수 있다. (Lab 1)
2. 벤치마크로 구간별 비중을 구하고, 계측 기반(cProfile)과 샘플링 기반 프로파일러의 결과·부담·한계를 비교할 수 있다. Flame Graph의 폭과 높이를 바르게 읽는다. (Lab 2)
3. `top`, `vmstat`, `perf`, `vcgencmd`, `tegrastats`가 각각 무엇을 보여 주고 무엇을 보여 주지 않는지 알고, 관찰 범위에 맞는 도구를 고를 수 있다. (Lab 3)
4. 암달의 법칙으로 개선 효과를 예측하고, 결과가 같고 조건이 같은 반복 측정으로 개선을 판정할 수 있다. (Lab 4)
5. 최적화가 정확도·지연·전력을 희생하지 않았는지 확인할 항목을 말할 수 있다. (worksheet 5·6번)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Experiment (기준선 → 프로파일링 → 가설 → 한 가지 변경 → 재측정). Lab 3 `throttled_flags.py`는 Foundation Lab 수준 |
| Runtime Profile | Linux/SBC (Raspberry Pi 4, Jetson Orin Nano). Windows x86-64 호스트는 연습·비교용 |
| 물리 장비 구동 | 없음. 부하 프로그램 실행 중에는 4차시 Lab 4-B 안전 수칙을 따른다. 전력 모드·클록·커널 설정은 읽기만 한다 |
| 권한 | `perf`가 없거나 권한이 부족하면 설치·`sudo`·`perf_event_paranoid` 변경 없이 NOT RUN으로 기록한다 |
| 개인정보 | 측정 기록 JSON은 5차시 형식(호스트 이름·시리얼 없음). `--device-label`에는 팀·장비 종류만 쓴다 |
| 의존 | Lab 2, 4는 5차시 `lab1-measure-distribution/measurement.py`를 읽는다. Lab 1, 3은 3·4차시 C 프로그램을 재사용한다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~06절 복습 → **Lab 1** Wall Time vs CPU Time, `/usr/bin/time`, `vmstat` | worksheet 1번 |
| 2 | 본문 03, 07~09, 18절 복습 → **Lab 2** 벤치마크 → cProfile → 샘플링 → 가설 → 변경 | worksheet 2번 |
| 3 | 본문 04, 10~14절 복습 → **Lab 3** `top`, `perf`, `vcgencmd`, `tegrastats` | worksheet 3번 |
| 4 | 본문 13, 15~17, 19절 복습 → **Lab 4** 예측과 판정 → 트레이드오프·개념 확인 | worksheet 4·5·6번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어·도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-wall-and-cpu-time`](lab1-wall-and-cpu-time/) | 계산하느라 느린가, 기다리느라 느린가? | Python, `/usr/bin/time`, `vmstat` |
| 2 | [`lab2-profile-the-pipeline`](lab2-profile-the-pipeline/) | "AI 모델이 느리다"는 가정은 맞는가? | Python (cProfile, 샘플러) |
| 3 | [`lab3-system-view`](lab3-system-view/) | 장치 전체에서 무엇이 제한하고 있는가? | `top`, `perf`, `vcgencmd`, `tegrastats`, Python |
| 4 | [`lab4-verify-optimization`](lab4-verify-optimization/) | 정말 빨라졌다고 말할 수 있는가? | Python |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 5차시 worksheet(측정 조건 기록)를 옆에 두고 같은 방식으로 조건을 적는다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1, 2, 3, 4 |
| GCC, make (3·4차시 프로그램 빌드) | `gcc --version`, `make --version` | 1, 3 |
| `/usr/bin/time`, `vmstat`, `top` | `ls /usr/bin/time`, `vmstat 1 2` | 1, 3 |
| `perf` (있으면) | `perf --version` | 3 |
| `vcgencmd` (Raspberry Pi), `tegrastats` (Jetson) | 장비에 포함 | 3 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다. Windows PC에서의 차이는 각 Lab README의 "Windows PC에서"와 [1장 README](../../README.md#windows에서-실행하기)를 본다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-wall-and-cpu-time -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-profile-the-pipeline -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-system-view -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-verify-optimization -v` | 모든 테스트 OK |
| 본문 수치 재현 | `python3 lab4-verify-optimization/optimization_check.py lecture` | 760 / 791 ms, 2.50배, 500 → 300 ms |
| 최적화 전후 결과 | Lab 2 `run` (`baseline`, `single-pass`) | 결과 해시가 같다 |

측정 시간·배수에는 정답 값이 없다. **조건을 기록하고, 결과가 같은 상태에서, 반복 측정으로 판정한 것**이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 "느리다"를 정의하기 | worksheet 0번 (증상 → 지표) |
| 02 병목이란 | Lab 2 구간 비중, Lab 4 `predict` |
| 03 벤치마크 vs 프로파일링 | Lab 2 `run` vs `profile`·`sample` |
| 04 CPU 사용률 100%의 의미 | Lab 3 1단계 (코어별 vs 전체 평균), Lab 1 `vmstat` |
| 05 Wall Time vs CPU Time | Lab 1 |
| 06 병목의 종류 | Lab 1 (CPU, I/O), Lab 3 2단계 (메모리·캐시), 4·5단계 (발열·전력) |
| 07 구간으로 나누기 | Lab 2 `run`, Lab 4 `lecture`·`predict` |
| 08 계측 vs 샘플링, Flame Graph | Lab 2 3·4단계, Lab 3 3단계 |
| 09 cProfile | Lab 2 3단계 |
| 10 Linux 도구 | Lab 1 3·4단계, Lab 3 1~3단계 |
| 11 Raspberry Pi | Lab 3 4단계 (`throttled_flags.py`) |
| 12 Jetson | Lab 3 5단계 (`tegrastats`) |
| 13 p50·p95·p99 | Lab 2 구간별 p95, Lab 4 판정 규칙 |
| 14 전력·발열 | Lab 3 4·5단계, 4차시 Lab 4-B |
| 15 암달의 법칙 | Lab 4 `lecture`, `predict` |
| 16 최적화 증명 다섯 단계 | Lab 2 (1~3단계), Lab 4 (4~5단계) |
| 17 최적화의 대가 | Lab 4 결과 해시 검사, worksheet 5번 |
| 18 경보 시스템 시나리오 | Lab 2 전체 |
| 19 오해 | worksheet 6번 Q3 |
| 20 개념 확인 | worksheet 6번 Q1 |

GPU·TensorRT 추론의 프로파일링(Nsight Systems, `trtexec`)은 3장 On-Device AI Engineering에서 다룬다. 이번 차시는 CPU·메모리·I/O·발열 수준에서 병목을 찾고 개선을 증명하는 절차를 익힌다.

## 이전·다음 차시와의 연결

- **이전 차시 "사양표를 믿지 말고 측정하라"** 의 측정 기록 형식과 분포 요약을 그대로 쓴다. 5차시가 "두 장비를 공정하게 비교"였다면, 이번 차시는 "같은 장비에서 변경 전후를 공정하게 비교"다.
- **다음 차시 "프로그램은 언제 프로세스가 되는가"** 에서는 Lab 1·3에서 본 `user`/`sys` 시간, 코어별 사용률, 스레드가 운영체제에서 어떻게 관리되는지(프로세스, 스레드, TCB) 다룬다.
