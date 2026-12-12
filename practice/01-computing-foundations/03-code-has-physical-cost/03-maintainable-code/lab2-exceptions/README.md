# Lab 2 — 예외: 실패를 숨기지 않고 다루기

**본문 08~14, 20절 · Python · 1시수**

## 1단계: 예외 흐름 예측하기 (본문 09~13절)

```bash
python3 exception_lab.py predict
python3 exception_lab.py reveal
```

짧은 코드 16개를 보고, `events`에 **무엇이 어떤 순서로** 쌓이는지와 **코드 밖으로 나가는 예외**가 있는지 먼저 적는다. `events.append(...)`는 "이 줄까지 실행됐다"는 표시다.

| 구역 | 내용 |
| --- | --- |
| 1 | 예외가 난 줄 다음은 실행되지 않는다, `try`/`except`로 이어 가기 |
| 2 | `except ValueError`는 `KeyError`를 잡지 않는다, 튜플로 여러 예외, 먼저 맞는 `except` |
| 3 | `else`와 `finally`가 실행되는 때, 잡지 않은 예외에서도 `finally`는 실행된다 |
| 4 | 함수 안의 `raise`를 부른 쪽이 잡는다, `raise ... from`, 잡지 않으면 부른 쪽도 멈춘다 |
| 5 | `with`가 없으면 예외 때 `close()`까지 가지 못한다 |
| 6 | `except Exception: pass`가 숨긴 것, 잘못된 입력을 0.0으로 바꾸면 |

6구역 1번에서 `events = [0]`이 나온다. 무엇이 사라졌는지 코드를 다시 읽는다. 오류 메시지가 없다고 문제가 없는 것이 아니다.

## 2단계: Traceback 읽기 (본문 09, 12절)

`examples/traceback_chain.py`는 **일부러 끝까지 잡지 않는 예제**다.

```bash
python3 examples/traceback_chain.py
```

맨 아래 줄부터 위로 읽어 worksheet 2번 표를 채운다: 예외 이름, 메시지, 문제가 드러난 함수와 줄, 그 줄을 부른 곳. `The above exception was the direct cause...` 위의 부분이 `from`으로 연결한 **원래 원인**이다.

## 3단계: 파일과 with (본문 14절)

```bash
python3 examples/read_status.py status.txt
python3 examples/read_status.py missing.txt
```

`with` 블록을 나온 뒤 파일이 닫혔는지, 없는 파일이면 어떤 예외를 어디서 잡았는지 본다.

## 4단계: 거절하는 규칙 작성하기

Lab 1의 `temperature_project/rules.py`에 이어서 작성한다.

| 함수 | 할 일 | 점검기가 확인하는 것 |
| --- | --- | --- |
| `parse_temperature(raw)` | 숫자로 바꾸고, 받아들일 수 없으면 `ValueError` | 숫자 아님(`from`으로 원인 연결), `None`, `nan`/`inf`, 범위 밖, 범위 양 끝(-40, 150)은 받아들임, **메시지** |
| `read_readings(path)` | `with`로 열어 줄마다 읽기 | 공백·빈 줄, 빈 파일, UTF-8, 없는 파일은 `FileNotFoundError` 그대로 |

그다음 `main.py`의 `summarize`가 완성되고, `python3 main.py`가 본문 20절과 같은 다섯 줄을 출력한다.

```bash
python3 ../lab1-modules/check_project.py
cd ../lab1-modules/temperature_project && python3 main.py && cd -
```

`nan` 사례에 주의한다. `float("nan")`은 **성공**한다. `isfinite` 검사를 빼도 범위 검사가 `nan`을 거절하지만, 그때 이유는 "허용 범위를 벗어났습니다"로 **틀리게** 나온다. 점검기는 예외 종류뿐 아니라 메시지도 본다.

## 해석 질문

1. `read_readings`는 없는 파일을 왜 잡지 않는가? 잡아서 빈 리스트를 돌려주면 `main.py`는 무엇을 출력하고, 사용자는 무엇을 오해하는가?
2. `summarize`는 잘못된 입력을 건너뛰고 계속한다. 실제 안전 장비였다면 건너뛰어도 되는지 누가 정해야 하는가? (본문 20절 끝)
3. `except Exception: pass`를 써야만 할 것 같은 상황이 오면, 대신 무엇을 하겠는가? (본문 11절)

## Windows PC에서

`python3` 대신 `python`, `cd -` 대신 `cd ../..`로 돌아온다. 이 PC(Python 3.12)에서 `reveal`의 결과와 예제 2개의 출력을 확인했다. `traceback_chain.py`의 마지막 줄은 `ValueError: 온도 값은 숫자여야 합니다: '오류'`, 원인 줄은 `could not convert string to float: '오류'`였다. Python 3.11 이상은 Traceback에 `^^^^` 표시가 붙는다. 버전에 따라 모양이 다를 수 있다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 코드 16개 모두의 `events`와 밖으로 나간 예외가 본문과 같음 (모든 코드가 기대 표에 들어 있는지도 확인)
- 화면에 보이는 코드가 실제로 실행하는 함수 본문과 같음, `predict`는 결과를 보여 주지 않음
- `traceback_chain.py`: 첫 줄만 출력하고 멈춤, `from` 연결 문구, 원래 원인 메시지, 13번 줄
- `read_status.py`: `with` 뒤에 닫힘, 없는 파일은 잡아서 알림
- `parse_temperature`, `read_readings`의 흔한 실수는 Lab 1의 점검기 테스트가 확인한다
