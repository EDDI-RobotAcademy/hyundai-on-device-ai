# 느린 건 코드인가, 시스템인가 — 실습

**1장 Computing Foundations · 모듈 2 프로세스는 뛰고, OS는 판을 짠다 · 4시수**

> 본문에서 "코드를 고치기 전에 시스템을 읽어라. 그리고 고친 뒤에는 다시 측정하라"를 배웠다.
> 실습에서는 **프로세스의 상태와 %CPU가 무엇을 세는지 확인하고(Lab 1), Load Average·vmstat 열이 어떤 작업에 반응하는지 일부러 만들어 보고(Lab 2), FPS와 프레임 지연이 갈리는 구조를 계산과 실측으로 비교하고(Lab 3), 원인이 숨겨진 네 사례를 관찰만으로 진단한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. R, S, D, T, Z 상태를 구분하고, 프로세스가 많거나 S 상태가 많은 것이 문제가 아님을 설명할 수 있다. (Lab 1)
2. `ps`의 %CPU(시작 이후 평균)와 `top`의 %CPU(최근 구간)가 같은 프로세스에서 다르게 나오는 이유와, 100%를 넘는 경우를 보일 수 있다. (Lab 1)
3. Load Average가 사용률이 아닌 이유를 계산·대기·I/O 작업을 일부러 만든 관찰로 설명하고, `vmstat`의 r, b, us, sy, id, wa, si, so가 어디서 오는지 말할 수 있다. (Lab 2)
4. free와 available의 차이, 스왑 사용량과 스왑 이동의 차이를 구분할 수 있다. (Lab 2, 이전 차시 Lab 4)
5. Latency와 Throughput이 다른 이유를 파이프라인과 버퍼로 설명하고, 평균·p50·p95·max가 각각 무엇을 숨기거나 드러내는지 보일 수 있다. (Lab 3)
6. 증상 → 가설 → 그 가설이면 보일 신호 → 관찰 → 원인 후보의 순서로 진단을 기록할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Experiment (관찰·비교 실험). Lab 3 `simulate`의 계산 모형은 Foundation Lab 수준 |
| Runtime Profile | Linux/SBC (Raspberry Pi 4, Jetson Orin Nano). Windows x86-64 호스트는 연습·비교용 |
| 물리 장비 구동 | 없음. 카메라·GPIO를 쓰지 않는다 |
| 부하와 자원 제한 | 배경 작업과 사례는 모두 시간이 지나면 스스로 끝난다(최대 120초 / 600초). 쓰기는 임시 폴더의 16 MiB 파일 하나에 제한, 메모리 사례는 min(512 MiB, 사용 가능 메모리의 25%) |
| 권한 | 일반 사용자. `sysstat` 설치(`sudo apt install`)·전력 모드 변경을 하지 않는다. 없는 도구는 NOT RUN |
| 개인정보 | `ss` 출력의 주소, 장비 호스트 이름은 worksheet에 적지 않는다. 상태별 개수와 장비 종류만 적는다 |
| 의존 | Lab 2·4는 Lab 1의 `process_states.py`를, Lab 4는 Lab 3의 `percentile`을, Lab 2 3단계는 이전 차시 Lab 4의 `memory_report.py`를 쓴다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~05, 07절 복습 → **Lab 1** 상태 문자, ps와 top의 %CPU | worksheet 1번 |
| 2 | 본문 08~13절 복습 → **Lab 2** Load Average, vmstat, free, iostat·ss | worksheet 2번 |
| 3 | 본문 15, 16, 21절 복습 → **Lab 3** Latency와 Throughput, 스파이크, 같은 조건 비교 | worksheet 3번 |
| 4 | 본문 14, 17~20절 복습 → **Lab 4** 조별 진단 스터디 → 오해·개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어·도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-process-states`](lab1-process-states/) | 이 프로세스는 지금 계산하는가, 기다리는가? | Python, `ps`, `top` |
| 2 | [`lab2-load-and-waiting`](lab2-load-and-waiting/) | Load와 사용률은 무엇을 세는가? | Python, `uptime`, `vmstat`, `free`, `ss` |
| 3 | [`lab3-latency-and-throughput`](lab3-latency-and-throughput/) | FPS가 충분한데 왜 늦은가? | Python |
| 4 | [`lab4-diagnosis-study`](lab4-diagnosis-study/) | 같은 "느리다", 원인은 무엇인가? | Python, `top`, `vmstat`, `pidstat`, `tegrastats` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1~4 |
| procps (`ps`, `top`, `uptime`, `free`, `vmstat`) | `vmstat 1 2` | 1, 2, 4 |
| `/usr/bin/time` | `ls /usr/bin/time` | 1 |
| iproute2 (`ss`) | `ss -V` | 2 |
| `sysstat` (`iostat`, `pidstat`) (있으면) | `iostat -V` | 2, 4 |
| `tegrastats` (Jetson) | 장비에 포함 | 4 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다. Windows PC에서의 차이는 각 Lab README의 "Windows PC에서"와 [1장 README](../../README.md#windows에서-실행하기)를 본다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-process-states -v` | 모든 테스트 OK (Linux에서는 R·S·T·Z 확인 포함) |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-load-and-waiting -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-latency-and-throughput -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-diagnosis-study -v` | 모든 테스트 OK (약 20초, 네 사례를 실제로 실행) |
| 본문 수치 재현 | `python3 lab3-latency-and-throughput/pipeline_latency.py lecture` | 100 → 74 ms, 26%, 19.2 FPS |

측정값에는 정답이 없다. **장비·조건과 함께 기록하고, 결론에 근거와 배제하지 못한 것을 함께 적는 것**이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 증상·지표·가설·원인 | Lab 4 진단 규칙과 진단표 |
| 02 도구가 답하는 질문 | Lab 2 4단계, Lab 4 1단계 |
| 03 R, S, D, T, Z | Lab 1 1단계 |
| 04 `ps` | Lab 1 2·3단계 |
| 05 `top`, %CPU 100% 초과 | Lab 1 3단계 |
| 06 CPU-bound, I/O-bound | Lab 2 2단계, Lab 4 사례 |
| 07 `time`: real, user, sys | Lab 1 4단계 (자세히는 모듈 1 · 6차시 Lab 1) |
| 08 Load Average | Lab 2 2단계 |
| 09 `free`, available, VIRT·RSS | Lab 2 3단계 (이전 차시 Lab 4) |
| 10 메모리 압박, 스왑 | Lab 2 3단계, Lab 4 메모리 증가 사례 |
| 11 `vmstat` | Lab 2 1·2단계 |
| 12 `iostat` | Lab 2 4단계 |
| 13 `ss` | Lab 2 4단계 |
| 14 `pidstat` | Lab 4 1단계 (`observe`와 비교) |
| 15 Latency, Throughput, p50·p95 | Lab 3 1·2단계 |
| 16 파이프라인 구간 | Lab 3 1단계 `lecture` |
| 17 Raspberry Pi와 Jetson | Lab 4 3단계 |
| 18 지속 성능, 발열 | Lab 4 3단계 (모듈 1 · 6차시 Lab 3) |
| 19 세 가지 가상 사례 | Lab 4 사례 |
| 20 착각 | worksheet 5번 Q2 |
| 21 같은 조건 비교 | Lab 3 4단계 |
| 22 개념 확인 | worksheet 5번 Q1 |

GPU 추론 자체의 프로파일링은 3장에서 다룬다. 이번 차시는 운영체제가 보여 주는 숫자로 "어느 자원이 기다리는가"를 가리는 데 집중한다.

## 이전·다음 차시와의 연결

- **모듈 1 · 6차시 "병목을 찾지 못하면 최적화도 없다"** 는 프로그램 **안**(구간, 프로파일러, 암달의 법칙)에서 병목을 찾았다. 이번 차시는 프로그램 **바깥**(운영체제의 프로세스·자원 지표)에서 본다. 두 관점이 같은 결론을 가리킬 때 원인 후보가 강해진다.
- **이전 차시 "리눅스는 모든 것을 어떻게 다루는가"** 의 `/proc` 가상 파일과 파이프가 이번 Lab의 재료다. `ps`, `top`, `vmstat`이 읽는 것도 결국 `/proc`이다.
- **모듈 2 · 2차시**의 스케줄링·문맥 교환이 Lab 1의 R 상태와 Lab 4의 "자발적 전환"으로 다시 나온다.
- **다음 모듈 "코드는 추상적이지만, 비용은 물리적이다"** 에서 Python 코드를 쓸 때, 이번 Lab의 `observe`로 내 코드가 계산하는지 기다리는지 확인할 수 있다.
