# Lab 3 — 함수와 스코프: 처리에 이름을 붙이고, 이름이 유효한 범위를 본다

**본문 13~20, 22절 · Python · 1시수**

Lab 2의 `trace_objects.py`를 그대로 쓴다. 이 폴더에서 실행할 때는 경로를 줄여 둔다.

```bash
TRACE=../lab2-names-and-objects/trace_objects.py
```

단계 표의 `[함수 이름]`은 그 줄이 어느 함수 안에서 실행됐는지를 보여 준다. 표시가 없으면 파일의 맨 바깥(전역)이다.

## 1단계: def는 만들 뿐, 호출해야 실행된다 (본문 13~15절)

```bash
python3 $TRACE examples/01_def_then_call.py
python3 $TRACE examples/02_print_vs_return.py
```

`01`에서 `def` 줄(2)은 한 번 실행되지만 그 안의 `print`(3)는 `say_hello()`(7)를 호출할 때 실행된다. `02`에서 두 함수의 `← 돌아옴` 줄을 비교한다. `show_total`은 화면에 8을 보여 줬지만 `value=None`, `calculate_total`은 화면에 아무것도 보여 주지 않았지만 `value=8`이다.

## 2단계: 매개변수와 기본값 (본문 16절)

```bash
python3 $TRACE examples/03_default_arguments.py
python3 $TRACE examples/04_shared_default_list.py
```

`→ 호출` 줄에서 매개변수가 받은 값을 본다. `greeting("민수")`에서는 `times=1`(기본값)이다. `04`에서는 두 번의 호출에서 `items`의 번호가 **둘 다 #1**이다. 기본값 리스트는 `def` 줄이 실행될 때 한 번 만들어져 계속 재사용된다. `03`의 `items=None` 방식에서는 호출마다 새 번호가 생기는 것과 비교한다.

## 3단계: 스코프 — 같은 이름, 다른 범위 (본문 17, 18절)

```bash
python3 $TRACE examples/05_local_and_global.py
python3 $TRACE examples/06_legb.py
```

- `05`: `[show_name]` 안에서 `name='지역'`으로 바뀌었는데, 바깥의 `print(name)`은 `전역`을 출력한다. 함수 안의 대입은 **지역 이름**을 새로 만든다.
- `06`: `[inner]`에는 `message`가 없는데 `중간`이 출력된다. L → E → G → B 순서로 찾는다. `len`은 어디에도 만들지 않았지만 Built-in에 있다.

## 4단계: 스코프 오류 읽기 (본문 22절)

`errors/` 예제는 **일부러 틀린 코드**다.

```bash
python3 $TRACE examples/errors/name_error.py
python3 $TRACE examples/errors/unbound_local.py
```

| 예제 | 오류 이름과 줄 | 앞의 줄은 실행됐나 | 고치는 방법 (전역을 바꾸지 않고) |
| --- | --- | --- | --- |
| `name_error.py` | | | |
| `unbound_local.py` | | | |

두 경우 모두 `global`을 쓰기보다 **값을 return으로 돌려받아 바깥에서 대입**하는 것이 이해하기 쉽다 (본문 18절).

## 5단계: 함수 직접 쓰기

`function_exercises.py`를 작성하고 점검한다.

```bash
python3 check_functions.py
```

| 함수 | 하는 일 | 확인하는 것 |
| --- | --- | --- |
| `count_label(detections, target)` | 종류가 target인 개수 | print가 아니라 return |
| `make_detection(label, confidence=1.0)` | 탐지 결과 딕셔너리 만들기 | 기본값 |
| `add_item(item, items=None)` | 리스트에 추가해 돌려주기 | 호출마다 새 리스트, 준 리스트는 바꾼다 |
| `half_resolution(resolution)` | 해상도를 절반으로 | 튜플, `//`의 자료형 |
| `reading_range(readings)` | (최소, 최대), 빈 리스트면 `None` | 받은 리스트를 정렬하지 않는다 |

점검기는 사례를 위에서부터 **같은 파일에서 차례로** 실행한다. 그래서 `add_item`의 기본값 리스트를 여러 호출이 함께 쓰면 두 번째 사례에서 드러난다. 값을 `print`만 하고 `return`하지 않으면 "print는 화면에 보여 줄 뿐"이라고 알려 준다.

## 해석 질문

1. 본문 20절의 `count_label` 안의 `count`는 호출할 때마다 0에서 시작한다. 이것이 전역 이름 `count`를 쓰는 것보다 나은 이유는?
2. `reading_range`에서 `readings.sort()`와 `sorted(readings)`의 차이를 Lab 2의 객체 번호로 설명한다.
3. `unbound_local.py`에서 오류가 난 줄은 7번인데, 문제를 만든 것은 어느 줄의 무엇인가?

## Windows PC에서

`python3` 대신 `python`. PowerShell에서는 `$TRACE = "../lab2-names-and-objects/trace_objects.py"`로 만들고 `python $TRACE examples/...`로 실행한다. 이 PC(Python 3.12)에서 예제 7개와 오류 예제 2개를 따라가 본문의 출력과 오류 이름·줄 번호를 확인했다. `UnboundLocalError`의 메시지 문구는 Python 버전마다 다르다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 예제 7개의 출력이 본문과 같음, 오류 예제는 NameError(11번 줄), UnboundLocalError(7번 줄)
- 호출 순서: `→ 호출`(매개변수 a=3, b=5) → 함수 본문 → `← 돌아옴`(value=None), `def` 본문은 호출 때만 실행
- 기본값 리스트는 두 호출에서 같은 번호, 함수 안의 지역 이름은 전역을 바꾸지 않음
- **점검기:** 맞는 구현은 모두 통과, 시작 파일은 모두 "아직". 흔한 실수를 잡는지:
  - `return` 대신 `print` → 실패 + 설명
  - 기본값 `items=[]` → 두 번째 사례 실패, 준 리스트를 무시 → 실패
  - `/`로 나눔(float), 리스트로 돌려줌, 홀수를 올림 → 실패
  - `readings.sort()` → 인자 다름 (`sorted()`는 통과), 빈 리스트 처리 없음 → 오류
