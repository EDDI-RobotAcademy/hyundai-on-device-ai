# 문법을 외우기 전에 흐름을 장악하라 — 실습

**1장 Computing Foundations · 모듈 3 코드는 추상적이지만, 비용은 물리적이다 · 4시수**

> 본문에서 "코드는 줄의 개수가 아니라 흐름으로 읽어야 한다"를 배웠다.
> 실습에서는 **값과 자료형을 예측한 뒤 확인하고(Lab 1), 코드가 실행되는 줄의 순서를 눈으로 따라가며 조건문을 직접 쓰고(Lab 2), 반복이 몇 번 돌고 언제 멈추는지 확인하며 반복문을 직접 쓰고(Lab 3), 결과가 같아도 흐름에 따라 시간과 CPU 사용이 달라지는 것을 측정한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. `20`, `20.5`, `"20"`, `True`, `None`의 자료형을 구별하고, `"20" + "3"`과 `20 + 3`이 다른 이유와 `input()` 값을 숫자로 바꿔야 하는 이유를 설명할 수 있다. (Lab 1)
2. `/`, `//`, `%`와 `=`, `==`, `>=`, `>`를 구별하고, 경계값이 포함되는지 판단할 수 있다. (Lab 1, 2)
3. 주어진 코드에서 실행될 줄의 순서를 예측하고, `if`·`elif`·`else`와 들여쓰기가 그 순서를 어떻게 바꾸는지 보일 수 있다. (Lab 2)
4. `SyntaxError`, `IndentationError`, `TypeError`, `ValueError`가 각각 언제(실행 전/중) 어디서 멈추는지 말하고 고칠 수 있다. (Lab 2)
5. `range`의 끝값, `while`의 종료 조건, `break`와 `continue`의 차이를 실행 횟수로 설명하고, 반복문으로 개수 세기·찾기·건너뛰기·기다리기를 작성할 수 있다. (Lab 3)
6. 같은 결과를 내는 코드도 반복 횟수, 반복 방식, 출력, 기다리는 방법에 따라 시간과 CPU 사용이 달라지는 것을 측정으로 보일 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (Python 문법과 제어 흐름). Lab 4는 측정 비교의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+. Windows·macOS PC에서도 같게 동작한다 |
| 물리 장비 구동 | 없음. 카메라·센서·AI 모델을 쓰지 않는다. 온도·분류 결과는 미리 적어 둔 예시 데이터다 |
| 학습자 코드 실행 | `trace_flow.py`와 점검기는 학습자가 고른 **자기 파일**을 실제로 실행한다(`python3 파일.py`와 같다). 다른 사람이 보낸 파일을 넣지 않는다 |
| 교육용 오류 예제 | `lab2-conditions-and-trace/examples/errors/`, `lab3-loops/examples/04_infinite_while.txt`는 일부러 틀린 코드다. 문법 오류와 끝나지 않는 반복은 `.txt`로 두어 실수로 실행되지 않게 했다 |
| 정답 | 저장소에는 연습 문제의 정답 파일이 없다. 점검기는 사례와 힌트만 준다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~09절 복습 → **Lab 1** 자료형, 형 변환, 연산자, 비교 예측표 | worksheet 1번 |
| 2 | 본문 02, 03, 10~12, 20절 복습 → **Lab 2** 흐름 따라가기, 오류 읽기, 조건문 작성 | worksheet 2번, `condition_exercises.py` |
| 3 | 본문 13~19절 복습 → **Lab 3** 반복 횟수, 무한 반복, break·continue, 반복문 작성 | worksheet 3번, `loop_exercises.py` |
| 4 | **Lab 4** 흐름의 비용 측정 → 본문 21절 개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-values-and-types`](lab1-values-and-types/) | 같은 20인데 왜 결과가 다른가? | `value_lab.py` |
| 2 | [`lab2-conditions-and-trace`](lab2-conditions-and-trace/) | 어느 줄이 실행되고 어느 줄이 건너뛰어지는가? | `trace_flow.py`, `check_conditions.py` |
| 3 | [`lab3-loops`](lab3-loops/) | 몇 번 반복하고 언제 멈추는가? | `trace_flow.py`, `check_loops.py` |
| 4 | [`lab4-flow-has-cost`](lab4-flow-has-cost/) | 같은 결과, 같은 비용인가? | `loop_cost.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 문제 파일(`condition_exercises.py`, `loop_exercises.py`)은 그대로 고쳐서 제출한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1~4 |
| 코드 편집기 (VS Code, Thonny, nano 등) | — | 2, 3 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-values-and-types -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-conditions-and-trace -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-loops -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-flow-has-cost -v` | 모든 테스트 OK |
| 조건문 연습 | `python3 lab2-conditions-and-trace/check_conditions.py` | 모든 사례 통과, 종료 코드 0 |
| 반복문 연습 | `python3 lab3-loops/check_loops.py` | 모든 사례 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 문제가 비어 있어도 통과한다. 학습자의 성취는 연습 문제 점검기와 worksheet로 본다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 Python, `print` | Lab 1 1단계 |
| 02 입력 → 처리 → 출력 | Lab 2 1단계 예제 02 |
| 03 위에서 아래로 | Lab 2 1단계 예제 01 |
| 04 변수는 이름표 | Lab 1 1단계 |
| 05 자료형, `type()` | Lab 1 2단계 구역 1 |
| 06 형 변환 | Lab 1 2단계 구역 2 |
| 07 `input()`은 문자열 | Lab 1 3단계, Lab 2 예제 07, `next_year_age` |
| 08 연산자 | Lab 1 2단계 구역 3 |
| 09 `=`와 `==`, 경계값 | Lab 1 구역 4, Lab 2 점검기 경계 사례 |
| 10 `if`, `elif`, `else` | Lab 2 1단계 예제 03·04, `pass_or_retry`, `grade` |
| 11 들여쓰기 | Lab 2 예제 05 |
| 12 `and`, `or`, `not` | Lab 2 예제 06, `temperature_status` |
| 13 `for`, `range` | Lab 3 1단계 |
| 14 `for`로 데이터 처리 | Lab 3 4단계, `count_label` |
| 15 `while`, 무한 반복 | Lab 3 1·2단계, `checks_until_ready`, Lab 4 5단계 |
| 16 `break`, `continue` | Lab 3 3단계, `first_at_or_above`, `sum_valid_readings`, Lab 4 4단계 |
| 17 `for`와 `while` 고르기 | Lab 3 해석 질문 2, Lab 4 2단계 |
| 18 차량 수 세기 | Lab 3 예제 06 |
| 19 온도 데이터 | Lab 3 예제 07, `count_at_or_above`, Lab 4 3단계 |
| 20 자주 만나는 오류 | Lab 2 2단계 |
| 21 개념 확인 | Lab 3 예제 08, worksheet 5번 Q1 |
| 22 정리 | worksheet 5번 Q2 |

## 이전·다음 차시와의 연결

- **모듈 2 · 6차시 "느린 건 코드인가, 시스템인가"** 에서 프로그램 바깥에서 CPU와 대기를 관찰했다. Lab 4 5단계의 "쉬지 않고 확인하는 while"이 바로 `top`에서 100%로 보이는 코드다.
- **모듈 1 · 2차시 "메모리는 공간이 아니라 비용이다"** 의 C 값 크기와 Lab 1 `sizes`의 Python 값 크기를 비교한다.
- **다음 차시 "데이터 구조가 사고 구조를 결정한다"** 에서는 이번에 잠깐 쓴 리스트를 튜플·딕셔너리와 함께 자세히 다루고, 연습 문제처럼 `def`로 함수를 만드는 이유와 스코프를 배운다. Lab 4 2단계의 짧은 표현(`sum(... for ...)`)도 거기서 나온다.
