# Lab 2 — 이름과 객체: 같은 것을 가리키는가, 새로 만들었는가

**본문 12, 19, 20, 23절 · Python · 1시수**

`trace_objects.py`는 이전 차시의 `trace_flow.py`에 **객체 번호**를 더해 보여 준다. 리스트·딕셔너리·집합 앞에 `#1`, `#2`처럼 번호가 붙는다. **같은 번호면 같은 객체**다. 이름이 두 개라도 번호가 같으면 한쪽을 바꿀 때 다른 쪽에서도 바뀐 모습이 보인다.

함수를 부르는 줄은 두 번 보인다: `→ 함수 호출`(매개변수가 받은 값)과, 함수가 끝난 뒤의 `← 돌아옴`(그 줄의 결과).

## 1단계: b = a는 복사가 아니다 (본문 12절)

각 예제를 실행하기 전에 `print`의 결과를 먼저 적는다.

```bash
python3 trace_objects.py examples/01_alias.py
python3 trace_objects.py examples/02_copy.py
python3 trace_objects.py examples/03_shallow_copy.py
```

| 예제 | 출력 예측 | `a`(또는 `frames`)의 번호 | `b`(또는 `backup`)의 번호 |
| --- | --- | --- | --- |
| 01 `b = a` | | | |
| 02 `b = a.copy()` | | | |
| 03 얕은 복사 | | | |

`01`에서 `b.append(3)` 한 줄이 실행됐는데 `a`와 `b` **둘 다** 바뀐 이름 칸에 나온다. `03`에서 `backup[0].append(9)`는 `frames`도 바꾸지만 `backup.append([7])`은 `frames`를 바꾸지 않는다. 바깥 리스트는 새것(#2), 안쪽 리스트는 같은 것이기 때문이다.

## 2단계: 함수를 거치면 리스트가 바뀌는 이유 (본문 19, 23절)

```bash
python3 trace_objects.py examples/04_function_append.py
python3 trace_objects.py examples/05_function_rebind.py
python3 trace_objects.py examples/06_concept_check.py      # 실행 전에 출력을 예측한다 (본문 23절)
```

`→ 호출` 줄에서 매개변수(`scores`, `items`)의 번호가 바깥 이름(`numbers`, `data`)의 번호와 같은지 본다. `04`에서는 끝까지 같은 번호(#1)이고, `05`에서는 `scores = [90]` 줄에서 `scores`만 새 번호(#2)를 받는다.

## 3단계: 반복하면서 지우면 (흔한 실수)

```bash
python3 trace_objects.py examples/07_remove_while_looping.py
```

목표는 `"car"`를 모두 지우는 것인데 하나가 남는다. 단계 표에서 `for` 줄이 `label='car'` 다음에 바로 `label='person'`으로 넘어가는 곳을 찾는다. 앞 항목을 지우면 뒤 항목들이 한 칸씩 당겨지고, 반복은 다음 **위치**로 넘어가기 때문이다. 바꾸지 말고 새 리스트를 만드는 것이 안전하다.

## 4단계: 컬렉션 문제 직접 풀기

`collection_exercises.py`를 작성하고 점검한다.

```bash
python3 check_collections.py
```

| 함수 | 하는 일 | 받은 리스트 | 쓸 자료구조 |
| --- | --- | --- | --- |
| `count_labels(detections)` | 종류별 개수 | 바꾸지 않는다 | dict |
| `unique_labels(detections)` | 중복 없는 종류, 정렬된 리스트 | 바꾸지 않는다 | set → `sorted` |
| `sensor_unit(sensor)` | 단위, 없으면 "단위 미설정" | 바꾸지 않는다 | dict `get` |
| `add_detection(detections, label, confidence)` | 끝에 추가하고 개수 돌려주기 | **바꾼다** | list `append` |
| `without_label(detections, label)` | label이 아닌 것만 새 리스트로 | 바꾸지 않는다 | 새 list |

점검기는 반환값뿐 아니라 **호출이 끝난 뒤 넘긴 리스트의 모습**도 확인한다. 반환값은 맞는데 리스트를 바꾸면 안 되는 곳에서 바꿨거나, 바꿔야 하는 곳에서 복사본만 바꿨으면 `[인자 다름]`으로 알려 준다.

## 해석 질문

1. `b = a` 다음 `b = [9]`를 하면 `a`는 바뀌는가? `b.append(9)`와 무엇이 다른가? (Lab 1 6-5와 비교)
2. `add_detection`처럼 받은 리스트를 바꾸는 함수와 `without_label`처럼 새 리스트를 돌려주는 함수는 각각 언제 쓰는가? 함수 이름과 설명에 그 차이를 어떻게 드러냈는가?
3. 탐지 결과 하나를 `["car", 0.92]`(list)가 아니라 `{"label": "car", "confidence": 0.92}`(dict)로 표현한 이유를 본문 03, 08절로 설명한다.

## Windows PC에서

`python3` 대신 `python`. 이 PC(Python 3.12)에서 예제 7개를 따라가 본문의 출력과 같음과, `01`에서 `a`와 `b`가 같은 번호 #1, `05`에서 `scores`가 새 번호 #2임을 확인했다.

Python 3.12 이상에서는 리스트 컴프리헨션의 반복 이름이 바깥 줄에 보이고, 3.11 이하에서는 `[<listcomp>]` 단계로 따로 보인다. 결과는 같다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 예제 7개의 출력이 본문과 같음, 같은 객체는 같은 번호(01, 04), 새 객체는 새 번호(02, 05), `--objects` 없이는 번호가 없음
- **점검기:** 맞는 구현은 모두 통과, 시작 파일은 모두 "아직". 흔한 실수를 잡는지:
  - 처음 나온 종류를 `counts[label] += 1` → 오류 (KeyError)
  - 정렬하지 않고 set을 돌려줌 → 실패 (자료형)
  - 없는 키를 `sensor["unit"]` → 오류, 기본값 없는 `get` → 실패 (`None`)
  - 복사본에 추가 → 인자 다름, 추가하기 전의 개수 → 실패
  - 받은 리스트에서 반복 중 `remove` → 인자 다름 + 연속된 항목을 건너뛰어 실패
