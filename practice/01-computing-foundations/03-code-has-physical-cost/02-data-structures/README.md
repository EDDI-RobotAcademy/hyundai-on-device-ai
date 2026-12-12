# 데이터 구조가 사고 구조를 결정한다 — 실습

**1장 Computing Foundations · 모듈 3 코드는 추상적이지만, 비용은 물리적이다 · 4시수**

> 본문에서 "데이터를 어떻게 묶을지 결정하면 코드의 모양이 바뀐다"를 배웠다.
> 실습에서는 **네 가지 컬렉션의 결과를 예측하고 확인하고(Lab 1), 두 이름이 같은 객체를 가리키는지 객체 번호로 보며 컬렉션 문제를 풀고(Lab 2), 함수 호출과 스코프를 따라가며 함수를 직접 쓰고(Lab 3), 자료구조 선택이 시간과 메모리에 주는 차이를 측정한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. list, tuple, dict, set의 차이(순서, 변경 가능, 키로 찾기, 중복 없음)를 말하고, 주어진 데이터에 어울리는 것을 이유와 함께 고를 수 있다. (Lab 1, 2)
2. 인덱스·슬라이싱·`get`·`in`의 결과와 `IndexError`, `KeyError`, `TypeError`가 나는 조건을 예측할 수 있다. (Lab 1)
3. `b = a`, `a.copy()`, 함수에 리스트 넘기기에서 **같은 객체를 함께 가리키는 것과 새 객체를 만드는 것**을 구별하고, 함수가 받은 리스트를 바꿔야 하는지 아닌지 정해 작성할 수 있다. (Lab 2, 3)
4. 함수의 매개변수·인자·기본값·`return`을 쓰고, `print`와 `return`의 차이, 기본값 리스트가 공유되는 이유를 실행 순서로 보일 수 있다. (Lab 3)
5. 지역·전역 이름(LEGB)을 구별하고 `NameError`, `UnboundLocalError`의 원인을 설명할 수 있다. (Lab 3)
6. 같은 질문(있나? 찾기, 복사)도 자료구조에 따라 시간과 메모리가 달라지며, 빠른 쪽도 만드는 비용과 메모리를 낸다는 것을 측정으로 보일 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (Python 컬렉션, 함수, 스코프). Lab 4는 측정 비교의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+. Windows·macOS PC에서도 같게 동작한다 |
| 물리 장비 구동 | 없음. 탐지 결과와 센서 값은 본문과 같은 **설명용 가상 데이터**다 |
| 학습자 코드 실행 | 따라가기 도구와 점검기는 학습자가 고른 **자기 파일**을 실제로 실행한다(`python3 파일.py`와 같다). 다른 사람이 보낸 파일을 넣지 않는다 |
| 교육용 오류 예제 | `lab2-names-and-objects/examples/07_remove_while_looping.py`, `lab3-functions-and-scope/examples/04_shared_default_list.py`, `lab3-functions-and-scope/examples/errors/`는 일부러 틀린 코드다. 실행해도 끝나며 위험하지 않다. 파일 머리에 "일부러 틀린 예제"라고 적었다 |
| 정답 | 저장소에는 연습 문제의 정답 파일이 없다. 점검기는 사례와 힌트만 준다 |
| 이전 차시 도구 재사용 | `trace_objects.py`와 점검기는 모듈 3 · 1차시 Lab 2의 `trace_flow.py`, `exercise_checker.py`를 불러 쓴다. 두 폴더를 함께 내려받는다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~12절 복습 → **Lab 1** 컬렉션 예측표 | worksheet 1번 |
| 2 | 본문 12, 19, 20절 복습 → **Lab 2** 객체 번호 따라가기, 컬렉션 문제 | worksheet 2번, `collection_exercises.py` |
| 3 | 본문 13~18, 22절 복습 → **Lab 3** 함수 호출과 스코프, 함수 작성 | worksheet 3번, `function_exercises.py` |
| 4 | **Lab 4** 자료구조 선택의 비용 측정 → 본문 23절 개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-collections`](lab1-collections/) | 이 코드의 마지막 값은? 오류라면 왜? | `collection_lab.py` |
| 2 | [`lab2-names-and-objects`](lab2-names-and-objects/) | 두 이름이 같은 객체를 가리키는가? | `trace_objects.py`, `check_collections.py` |
| 3 | [`lab3-functions-and-scope`](lab3-functions-and-scope/) | 함수는 언제 실행되고, 이름은 어디서 찾는가? | `trace_objects.py`, `check_functions.py` |
| 4 | [`lab4-structure-has-cost`](lab4-structure-has-cost/) | 빠른 자료구조는 무엇을 대가로 내는가? | `collection_cost.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 문제 파일(`collection_exercises.py`, `function_exercises.py`)은 그대로 고쳐서 제출한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1~4 |
| 코드 편집기 (VS Code, Thonny, nano 등) | — | 2, 3 |
| 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../01-python-control-flow/) | 같은 상위 폴더에 있는지 확인 | 2, 3 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-collections -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-names-and-objects -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-functions-and-scope -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-structure-has-cost -v` | 모든 테스트 OK (측정 포함, 약 10초) |
| 컬렉션 연습 | `python3 lab2-names-and-objects/check_collections.py` | 모든 사례 통과, 종료 코드 0 |
| 함수 연습 | `python3 lab3-functions-and-scope/check_functions.py` | 모든 사례 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 문제가 비어 있어도 통과한다. 학습자의 성취는 연습 문제 점검기와 worksheet로 본다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 값 하나에서 컬렉션으로 | Lab 1 1단계 |
| 02 네 가지 컬렉션 | Lab 1 구역 1~5, Lab 4 4단계 |
| 03 list | Lab 1 구역 1 |
| 04 인덱스, 슬라이싱, `IndexError` | Lab 1 구역 1 |
| 05 list 변경 | Lab 1 구역 2, `add_detection` |
| 06 list와 `for`, `enumerate` | Lab 1 2-7, Lab 2 `count_labels` |
| 07 tuple | Lab 1 구역 3, `half_resolution`, `reading_range` |
| 08 dict | Lab 1 구역 4, `count_labels`, Lab 4 2단계 |
| 09 없는 키, `get` | Lab 1 4-2~4-4, `sensor_unit` |
| 10 set | Lab 1 구역 5, `unique_labels`, Lab 4 1단계 |
| 11 선택 이유 | Lab 2 해석 질문 3, Lab 4 해석 질문 |
| 12 대입은 복사가 아니다 | Lab 1 구역 6, Lab 2 1단계, Lab 4 3단계 |
| 13·14 함수, `def`, 호출 | Lab 3 1단계 예제 01 |
| 15 `print`와 `return` | Lab 3 예제 02, `count_label` |
| 16 매개변수, 인자, 기본값 | Lab 3 2단계, `make_detection`, `add_item` |
| 17 지역과 전역 | Lab 3 예제 05, `errors/` |
| 18 LEGB | Lab 3 예제 06 |
| 19 함수를 거치면 바뀌는 리스트 | Lab 2 2단계, `reading_range` |
| 20 탐지 결과 집계 | Lab 3 예제 07, Lab 2 연습 문제 전체 |
| 21 속도보다 의미 먼저 | Lab 4 |
| 22 자주 만나는 오류 | Lab 1 오류 6개, Lab 3 4단계 |
| 23 개념 확인 | Lab 2 예제 06, worksheet 5번 Q1 |
| 24 정리 | worksheet 5번 Q2 |

## 이전·다음 차시와의 연결

- **모듈 3 · 1차시 "문법을 외우기 전에 흐름을 장악하라"** 의 따라가기 도구와 점검기를 그대로 쓴다. 이번 차시를 위해 두 기능을 더했다: 객체 번호(`--objects`)와 함수 `호출`/`돌아옴` 표시, 그리고 점검기의 "호출 뒤 인자 확인"과 "print만 하고 return하지 않음" 안내. 이전 차시의 사용법은 그대로다.
- **모듈 1 · 2차시 "메모리는 공간이 아니라 비용이다"** 에서 C 배열은 `원소 크기 × 개수`였다. Lab 1 `sizes`와 Lab 4 `memory`에서 Python 컬렉션의 크기와 비교한다.
- **다음 차시 "동작하는 코드와 유지되는 코드는 다르다"** 에서는 이번 연습 문제처럼 함수를 파일(모듈)로 나누고, 점검기가 했던 일을 직접 테스트(`unittest`)로 쓰며, `KeyError`처럼 예상한 오류를 예외 처리로 다룬다.
