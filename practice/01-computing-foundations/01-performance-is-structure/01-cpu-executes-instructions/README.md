# CPU는 생각하지 않는다, 명령을 처리한다 — 실습

**1장 Computing Foundations · 모듈 1 성능은 클록보다 구조에서 갈린다 · 4시수**

> 본문에서 "CPU는 기계어 명령을 가져오고(Fetch), 해석하고(Decode), 실행한다(Execute)"를 배웠다.
> 실습에서는 그 문장을 **눈으로 보고, 손으로 추적하고, 숫자로 측정**한다.

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. C 소스 한 줄이 몇 개의 기계어 명령이 되는지는 컴파일러와 최적화 수준이 결정한다. (Lab 1)
2. Fetch → Decode → Execute 각 단계에서 PC, 레지스터, 메모리가 어떻게 바뀌는가. (Lab 2)
3. 파이프라인이 처리량을 높이는 이유와 분기가 그 이점을 깎는 이유. (Lab 2)
4. 내 장비의 ISA와 마이크로아키텍처를 구분해서 말할 수 있다. (Lab 3)
5. 같은 클록, 같은 연산 개수라도 명령 간 의존성 때문에 실행 시간(CPI)이 달라진다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Lab 1~3: Foundation Lab / Lab 4: Experiment (성능 측정, V04 기록 항목 적용) |
| Runtime Profile | Linux/SBC (Raspberry Pi, Jetson). x86-64 호스트는 비교용 |
| 물리 장비 구동 | 없음 (GPIO·모터 등 제어하지 않음) |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~04 복습 → **Lab 1** 소스에서 기계어까지 | worksheet 1번 |
| 2 | 본문 05 복습 → **Lab 2-A** 장난감 CPU로 Fetch/Decode/Execute 추적 | worksheet 2번 |
| 3 | 본문 06~08 복습 → **Lab 2-B** 파이프라인 사이클 계산, **Lab 3** ISA·마이크로아키텍처 확인 | worksheet 3·4번 |
| 4 | 본문 09 복습 → **Lab 4** 같은 클록, 다른 CPI 측정 → 개념 확인·정리 | worksheet 5·6번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어 |
| --- | --- | --- | --- |
| 1 | [`lab1-source-to-machine-code`](lab1-source-to-machine-code/) | 코드 한 줄은 기계어 몇 개인가? | C |
| 2 | [`lab2-toy-cpu`](lab2-toy-cpu/) | CPU는 한 명령을 어떤 단계로 처리하는가? | Python |
| 3 | [`lab3-isa-check`](lab3-isa-check/) | 내 장비의 ISA와 CPU 코어는 무엇인가? | Shell |
| 4 | [`lab4-cpi-clock`](lab4-cpi-clock/) | GHz가 같으면 속도도 같은가? | C |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 2 |
| GCC 또는 Clang | `gcc --version` | 1, 4 |
| make | `make --version` | 4 |
| objdump (binutils) | `objdump --version` | 1 |
| perf (선택) | `perf --version` | 4 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| 장난감 CPU 단위 테스트 | `python3 -m unittest discover -s lab2-toy-cpu -v` | 모든 테스트 OK |
| Lab 1 컴파일 | `gcc -std=c11 -Wall -Wextra -Wpedantic -c lab1-source-to-machine-code/add_numbers.c -o /tmp/add_numbers.o` | 경고 0개 |
| Lab 4 빌드 | `make -C lab4-cpi-clock` | 경고 0개 |
| Lab 4 측정 | `lab4-cpi-clock/dependency_chain` | 두 워크로드의 ns/op와 비율 출력 |

Lab 4의 비율에는 **정답 값이 없다.** 장비·컴파일러·클록 상태에 따라 달라지므로 측정 조건과 함께 기록하는 것이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 03 코드는 어떻게 CPU에 전달될까 / 04 기계어와 어셈블리어 | Lab 1 |
| 02 CPU 안에는 무엇이 들어 있을까 / 05 Fetch·Decode·Execute | Lab 2-A |
| 06 파이프라인 | Lab 2-B |
| 07 ISA / 08 마이크로아키텍처 | Lab 3 |
| 09 GHz와 CPI | Lab 4 |

## 다음 차시로

Lab 2의 장난감 CPU는 `LOAD`/`STORE`가 **항상 1사이클에 끝난다고 가정**한다. 실제로는 그렇지 않다.
다음 차시 **메모리는 공간이 아니라 비용이다**에서 이 가정이 얼마나 비현실적인지 측정한다.
