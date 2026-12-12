# 동작하는 코드와 유지되는 코드는 다르다 — 실습

**1장 Computing Foundations · 모듈 3 코드는 추상적이지만, 비용은 물리적이다 · 4시수**

> 본문에서 "모듈은 책임을 분리하고, 예외 처리는 실패에 대응하며, 테스트는 약속한 동작을 확인한다"를 배웠다.
> 실습에서는 **한 파일짜리 프로그램을 역할별 모듈로 나누고(Lab 1), 잘못된 입력을 숨기지 않고 거절하는 규칙을 쓰고(Lab 2), 테스트를 쓴 뒤 그 테스트가 일부러 넣은 실수를 잡는지 재고(Lab 3), 예외·import·테스트가 실행 시간에 더하는 비용을 측정한다(Lab 4).** Lab 1~3은 같은 `temperature_project/`를 이어서 만든다.

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 코드를 "바뀌는 이유"로 나눠 `rules.py`(규칙)와 `main.py`(실행 흐름)로 분리하고, 기준값을 한 곳에만 두는 이유를 보일 수 있다. (Lab 1)
2. `import`가 모듈의 맨 위 코드를 실행한다는 것과 `if __name__ == "__main__":`의 역할을 설명하고, `ModuleNotFoundError`와 표준 라이브러리 이름 겹침을 진단할 수 있다. (Lab 1, 4)
3. 문법 오류, 실행 예외, 논리 오류를 구별하고, `try`/`except`/`else`/`finally`와 `with`가 실행되는 순서를 예측할 수 있다. (Lab 2)
4. 잘못된 입력을 `raise`로 **이유와 함께** 거절하고(`from`으로 원인 연결), `except: pass`나 0으로 바꾸기가 무엇을 숨기는지 보일 수 있다. (Lab 2)
5. `unittest`로 경계값과 실패 조건을 포함한 테스트를 쓰고, 그 테스트가 어떤 실수를 잡고 놓치는지 측정해 보완할 수 있다. (Lab 3)
6. 예외가 실제로 날 때의 비용, import의 비용, 테스트 실행의 비용을 측정하고, 테스트가 검증한 범위와 검증하지 않은 범위(실제 장비)를 구분해 말할 수 있다. (Lab 3, 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (모듈, 예외, 테스트). Lab 4는 측정 비교의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+. Windows·macOS PC에서도 같게 동작한다 |
| 물리 장비 구동 | 없음. 온도는 본문과 같은 **설명용 가상 문자열**이고 기준(50/70℃, -40~150℃)은 학습용 가상 규칙이다. 실제 설비의 안전 기준이 아니다 |
| 학습자 코드 실행 | 점검기와 `measure_test_strength.py`는 학습자의 **자기 파일**(프로젝트, 테스트)을 실제로 실행한다(`python3 main.py`, `python3 -m unittest`와 같다). 다른 사람이 보낸 파일을 넣지 않는다 |
| 교육용 오류 예제 | `lab1-modules/monolith.py`, `lab1-modules/examples/shadowing/`, `lab1-modules/examples/missing_module/`, `lab2-exceptions/examples/traceback_chain.py`, `lab3-tests/examples/01_assert.py`는 일부러 틀리거나 멈추는 코드다. 실행해도 바로 끝나며 위험하지 않다. 파일 머리에 표시했다 |
| 정답 | 연습 파일(`rules.py`, `main.py`)의 정답 파일은 없다. 단, `lab3-tests/measure_test_strength.py`에는 본문 20절에 이미 나온 `rules.py` 코드(기준)가 들어 있다. Lab 1, 2를 직접 작성한 뒤 Lab 3에서 쓴다 |
| 이전 차시 도구 재사용 | 점검기는 모듈 3 · 1차시 Lab 2의 `exercise_checker.py`를 불러 쓴다. 이번 차시를 위해 "이 입력은 이 예외로 거절해야 한다(이유 포함)" 사례를 더했다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~07절 복습 → **Lab 1** 모놀리스 분석, `__name__`, import 실패, 규칙 분리 | worksheet 1번, `rules.py`·`main.py` |
| 2 | 본문 08~14절 복습 → **Lab 2** 예외 흐름 예측, Traceback, 거절하는 규칙 | worksheet 2번, `rules.py` 완성 |
| 3 | 본문 15~23절 복습 → **Lab 3** 본문 테스트로 시작, 테스트의 힘 재기, 테스트 보완 | worksheet 3번, `test_rules.py` |
| 4 | **Lab 4** 신뢰성의 비용 측정 → 본문 25절 개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-modules`](lab1-modules/) | 무엇을 기준으로 나누고, 어떻게 이어 붙이는가? | `check_project.py` |
| 2 | [`lab2-exceptions`](lab2-exceptions/) | 실패했을 때 어느 줄이 실행되고, 무엇을 알려야 하는가? | `exception_lab.py`, `check_project.py` |
| 3 | [`lab3-tests`](lab3-tests/) | 내 테스트는 어떤 실수를 잡고, 무엇을 놓치는가? | `measure_test_strength.py` |
| 4 | [`lab4-reliability-has-cost`](lab4-reliability-has-cost/) | 믿을 수 있는 코드는 실행 시간에 무엇을 더하는가? | `maintenance_cost.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. `lab1-modules/temperature_project/`의 `rules.py`, `main.py`, `test_rules.py`를 제출한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용, `unittest` 포함) | `python3 --version` | 1~4 |
| 코드 편집기 (VS Code, Thonny, nano 등) | — | 1~3 |
| 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../01-python-control-flow/) | 같은 상위 폴더에 있는지 확인 | 1, 2 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-modules -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-exceptions -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-tests -v` | 모든 테스트 OK (약 6초) |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-reliability-has-cost -v` | 모든 테스트 OK (측정 포함, 약 6초) |
| 프로젝트 점검 | `python3 lab1-modules/check_project.py` | 구조·함수 모두 통과, 종료 코드 0 |
| 내 테스트 | `cd lab1-modules/temperature_project && python3 -m unittest -v` | 모든 테스트 OK |
| 테스트의 힘 | `python3 lab3-tests/measure_test_strength.py` | 기준에서 통과, 실수 10개 모두 잡음, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 프로젝트가 비어 있어도 통과한다. `temperature_project/` 안에는 처음에 테스트 파일이 없다. 학습자가 Lab 3에서 `test_rules.py`를 만든다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 어제는 되던 코드 | Lab 1 1단계 `monolith.py` |
| 02 책임 나누기, 가상 입력 | Lab 1 1단계 표, `sample_readings.txt` |
| 03·04 모듈, import, `ModuleNotFoundError`, 이름 겹침 | Lab 1 2·3단계 |
| 05 같은 함수를 여러 곳에서 | Lab 1 1단계(화면 A/B), 점검기 "기준 상수" 검사 |
| 06 함수 이름 | Lab 3 4단계 테스트 이름, worksheet Q2 |
| 07 `__name__ == "__main__"` | Lab 1 2단계, `main.py`, Lab 4 2단계 |
| 08 문법 오류, 실행 예외, 논리 오류 | Lab 2, worksheet 2번 |
| 09 예외와 Traceback | Lab 2 1단계 구역 1, 2단계 |
| 10·11 `try`/`except`, 예외 구분 | Lab 2 1단계 구역 1·2·6, Lab 4 1단계 |
| 12 `raise` | Lab 2 구역 4, `parse_temperature` |
| 13 `else`, `finally` | Lab 2 구역 3 |
| 14 `with` | Lab 2 구역 5, 3단계, `read_readings` |
| 15·16 테스트, 경계값 | Lab 3 2·3단계, 점검기 경계 사례 |
| 17 `assert` | Lab 3 1단계 |
| 18·19 `unittest`, `assertRaises` | Lab 3 1·4단계 |
| 20 통합 예제 | `temperature_project/` 전체 |
| 21 `test_rules.py` | Lab 3 2단계 `lecture_tests.py` |
| 22 실패하는 테스트, 회귀 테스트 | Lab 3 3단계 |
| 23 단위·통합·시스템 테스트 | Lab 3 해석 질문 3, worksheet Q2 |
| 24 유지하기 쉬운 코드의 원칙 | worksheet Q2 |
| 25 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **모듈 3 · 1, 2차시**의 점검기가 해 준 일(입력 → 기대 결과 비교, 경계값)을 이번에는 학습자가 `unittest`로 직접 쓴다. Lab 3의 "일부러 넣은 실수"는 이 과정의 강사용 변이 검사와 같은 생각이다.
- **모듈 2 · 5차시 "리눅스는 모든 것을 어떻게 다루는가"** 에서 다룬 파일과 경로가 `read_readings`의 `FileNotFoundError`, `with`와 이어진다.
- **다음 차시 "데이터는 수집보다 해석이 어렵다"** 에서는 온도 다섯 개가 아니라 수천 개의 측정값을 NumPy·Pandas 배열로 다룬다. 이번에 만든 `parse_temperature`처럼 "받아들일 값과 거절할 값"을 정하는 일은 그때 결측값·이상값 처리로 다시 나온다.
