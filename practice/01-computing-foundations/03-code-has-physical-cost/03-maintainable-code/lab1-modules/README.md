# Lab 1 — 한 파일을 역할별 모듈로 나누기

**본문 01~07, 20절 · Python · 1시수**

`monolith.py`는 "동작은 하는" 온도 프로그램이다. 이것을 `temperature_project/`에 **규칙(`rules.py`)과 실행 흐름(`main.py`)** 으로 나눠 다시 만든다. Lab 2, 3도 같은 폴더에서 이어서 작업한다.

## 1단계: 동작하는 코드의 문제 찾기 (본문 01, 02, 05절)

```bash
python3 monolith.py
```

실행 전에 예측한다: 52도에서 화면 A와 B는 같은 판단을 하는가? `"오류"` 다음의 `"155"`는 처리되는가?

실행 뒤 `monolith.py`의 줄들을 본문 02절 표의 "바뀌는 이유"로 나눠 worksheet 1번에 적는다.

| 바뀌는 이유 | 해당하는 줄 번호 |
| --- | --- |
| 입력 방식이 바뀐다 (파일, 센서) | |
| 숫자 형식·허용 범위가 바뀐다 | |
| 경고 기준이 바뀐다 | |
| 화면 모양이 바뀐다 | |

경고 기준이 바뀌면 고쳐야 할 줄이 몇 군데인가? 한 곳만 고친 결과가 화면 B다.

## 2단계: 직접 실행과 import는 다르다 (본문 04, 07절)

```bash
cd examples/name_demo
python3 greeting.py        # 직접 실행
python3 use_greeting.py    # greeting을 import
cd ../..
```

두 경우의 `__name__` 값과, `main()`이 실행됐는지를 비교한다. import할 때도 `greeting.py`의 **맨 위 줄은 실행된다**. `if __name__ == "__main__":` 아래만 실행되지 않는다.

## 3단계: import가 실패하는 두 가지 경우 (본문 04절 주의)

`examples/shadowing/`과 `examples/missing_module/`은 **일부러 틀린 예제**다.

```bash
python3 examples/shadowing/pick_reading.py
python3 examples/missing_module/use_rules.py
```

| 예제 | 오류 이름 | 원인 |
| --- | --- | --- |
| `shadowing` | | |
| `missing_module` | | |

`shadowing`에서 "가져온 파일:"에 나온 경로를 본다. Python은 실행한 파일의 폴더를 표준 라이브러리보다 **먼저** 찾는다.

## 4단계: 규칙과 실행 흐름 나누기

`temperature_project/`의 두 파일을 작성한다.

| 파일 | 할 일 (Lab 1) | 하지 않는 일 |
| --- | --- | --- |
| `rules.py` | `classify_temperature`: 기준 상수로 분류 | `print`, 입력 읽기 |
| `main.py` | `summarize`: rules를 import해 결과 줄 만들기. 맨 아래에 `__name__` 보호 두 줄 | 기준(50, 70)을 다시 쓰기 |

`summarize`는 `parse_temperature`도 쓴다. 그 함수는 Lab 2에서 작성하므로, Lab 1에서는 `summarize`와 직접 실행 결과가 "아직"으로 남아도 된다.

```bash
python3 check_project.py
```

점검기는 함수 사례 외에 **구조**도 확인한다.

- `import rules`, `import main`만으로는 아무것도 출력되지 않는가
- `python3 main.py`로 직접 실행하면 본문 20절의 다섯 줄이 나오는가
- 기준 상수를 55/75로 바꾸면 `classify_temperature`와 `summarize`가 **함께** 바뀌는가: 함수 안에 70을 직접 쓰거나 `main.py`에서 따로 판단하면 여기서 드러난다

## 해석 질문

1. `from rules import classify_temperature`와 `import rules`는 각각 어떤 경우에 읽기 좋은가? (본문 04절)
2. `rules.py`에 `print("규칙 불러옴")`을 넣으면 무엇이 나빠지는가? 점검기의 어느 항목이 실패하는가?
3. 이 정도 프로그램을 파일 10개로 나눈다면 무엇이 나빠지는가? 나눈 기준(바뀌는 이유)으로 설명한다. (본문 05절)

## Windows PC에서

`python3` 대신 `python`, `cd examples/name_demo`는 그대로 쓴다. 이 PC(Python 3.12)에서 다음을 확인했다.

- `monolith.py`: 52도에서 화면 A "주의", 화면 B "정상"이 나온 뒤 `"오류"`에서 `ValueError`로 멈췄다
- `greeting.py`의 `__name__`: 직접 실행하면 `'__main__'`, import하면 `'greeting'`
- `shadowing`: `AttributeError`, `missing_module`: `ModuleNotFoundError`

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 예제 4개가 위와 같이 동작함
- **점검기:** 맞는 구현은 모두 통과, 시작 파일은 함수 사례가 모두 "아직". 흔한 실수를 잡는지:
  - `>` 경계 → 다름
  - 함수 안에 70을 직접 씀, `main.py`가 따로 판단 → 사례는 통과하지만 "기준 상수" 구조 검사 실패
  - import 때 `print` → 실패
  - `__name__` 보호 없음 → 직접 실행 출력 없음, 보호 없이 `main()` 호출 → import 때 실행됨
  - `parse_temperature`: 숫자 아닌 입력을 0.0으로, `from` 없음, `TypeError` 못 잡음, `isfinite` 없음(이유가 다름), 범위 끝 거절
  - `read_readings`: 빈 줄 남김, 없는 파일을 빈 리스트로 숨김
  - `summarize`: 잘못된 입력에서 멈춤(`break`)
  - 문법 오류 파일 → 종료 코드 2
