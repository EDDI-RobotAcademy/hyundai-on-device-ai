# Worksheet · 데이터 구조가 사고 구조를 결정한다

이 파일을 복사해 `worksheet-<이름>.md`로 작성한다.
**예측 칸은 실행 전에 채운다.** 예측이 틀린 것은 감점 대상이 아니라 학습 기록이다. 틀린 칸은 지우지 말고 옆에 이유를 적는다.

## 0. 실행 조건

| 항목 | 값 |
| --- | --- |
| 장비 (Raspberry Pi / Jetson / PC) | |
| OS | |
| Python 버전 (`python3 --version`) | |
| 편집기 | |

---

## 1. Lab 1 · 네 가지 컬렉션

`python3 collection_lab.py predict`의 번호로 적는다. 오류가 날 것 같으면 오류 이름을 적는다.

| 번호 | 묻는 것 | 예측 | 실제 | 틀렸다면 이유 (위치 / 변경 / 키 / 중복 / 같은 객체) |
| --- | --- | --- | --- | --- |
| 1-3 | `items[1:3]` | | | |
| 1-5 | `items[4]` | | | |
| 2-2 | `removed, numbers` | | | |
| 2-5 | `append([3, 4])` 뒤 | | | |
| 3-2 | `resolution[0] = 1280` | | | |
| 3-4 | `(5)` | | | |
| 3-6 | 튜플 안 리스트에 append | | | |
| 4-4 | `get("unit")` | | | |
| 4-6 | `"car" in detection` | | | |
| 5-4 | `type({})` | | | |
| 6-1 | `b = a` 뒤 `a` | | | |
| 6-4 | 얕은 복사 뒤 `a` | | | |

나머지 번호에서 틀린 것:

>

`sizes`: 정수 4개를 담은 list ___ / tuple ___ / set ___ / dict ___ 바이트

---

## 2. Lab 2 · 이름과 객체

| 예제 | 출력 예측 | 실제 출력 | 이름별 객체 번호 |
| --- | --- | --- | --- |
| 01 `b = a` | | | a: ___ b: ___ |
| 02 `b = a.copy()` | | | a: ___ b: ___ |
| 03 얕은 복사 | | | frames: ___ backup: ___ |
| 04 함수 안 append | | | numbers: ___ scores: ___ |
| 05 함수 안 재대입 | | | numbers: ___ scores: ___ |

07(반복하면서 지우기)에서 건너뛴 항목과 그 이유:

>

`check_collections.py` 결과: 처음 ___ / 16 통과 → 마지막 ___ / 16 통과

`[인자 다름]`이나 `[오류]`가 나왔다면 원인:

>

---

## 3. Lab 3 · 함수와 스코프

| 예제 | 예측 | 관찰 (단계 표의 근거) |
| --- | --- | --- |
| 02 `show_total`의 반환값 | | |
| 04 두 번째 `add_item("person")`의 결과 | | `items`의 번호: |
| 05 마지막 `print(name)` | | |
| 06 `inner()`가 출력하는 값 | | |

| 오류 예제 | 오류 이름과 줄 | 원인 | 고친 방법 (전역을 바꾸지 않고) |
| --- | --- | --- | --- |
| `name_error.py` | | | |
| `unbound_local.py` | | | |

`check_functions.py` 결과: 처음 ___ / 14 통과 → 마지막 ___ / 14 통과

---

## 4. Lab 4 · 자료구조 선택의 비용

| 측정 | 예측 | 결과 |
| --- | --- | --- |
| `membership` 개수 100배일 때 list의 in은 몇 배? set의 in은? | | |
| `membership` set이 이득이 되는 질문 수 | | |
| `lookup` 맨 뒤 훑기 / 맨 앞 훑기 / 딕셔너리 | | |
| `copy` `b = a` / `copy()` / `deepcopy` | | |
| `memory` 항목당 바이트 list / set / dict | | |

"모든 리스트를 set으로 바꾸면 빨라진다"는 주장에 위 측정값으로 답한다:

>

---

## 5. 정리

### Q1. 개념 확인 (본문 23절)

다음 코드를 실행했을 때 출력되는 결과로 가장 알맞은 것은?

```python
def add_item(items):
    items.append("car")
    return len(items)

data = ["person"]
result = add_item(data)
print(result, data)
```

① `1 ['person']` ② `2 ['person', 'car']` ③ `2 ['person']` ④ `None ['person', 'car']`

내 답: ___ / 근거가 된 관찰:

<details>
<summary>정답과 해설</summary>

**② `2 ['person', 'car']`.** Lab 2 예제 06을 따라가면 다음이 보인다.

1. `data=#1 ['person']`
2. `→ add_item 호출, items=#1 ['person']`: 매개변수 `items`가 **같은 번호 #1**을 받는다.
3. `items=#1 ['person', 'car']`
4. `← 돌아옴, data=#1 ['person', 'car'], result=2`

- ① 오답: 추가하기 전의 길이다. `return len(items)`는 `append` **다음** 줄이다.
- ③ 오답: 반환값은 맞지만, `items`와 `data`가 같은 객체(#1)라는 것을 놓쳤다.
- ④ 오답: `return`이 있으므로 `None`이 아니다. Lab 3 예제 02의 `show_total`(return 없음)과 비교한다.

</details>

### Q2. 같은 데이터, 다른 표현 (본문 11, 24절)

한 프레임의 탐지 결과를 다음 두 가지로 표현했다.

```python
# 표현 A
frame_a = [["car", 0.92, 120], ["person", 0.88, 300]]

# 표현 B
frame_b = [{"label": "car", "confidence": 0.92, "x": 120},
           {"label": "person", "confidence": 0.88, "x": 300}]
```

1. 두 번째 탐지 결과의 신뢰도를 꺼내는 코드를 A와 B로 각각 쓴다.
2. 나중에 탐지 결과에 `"camera"` 정보를 **두 번째 자리에** 넣기로 했다. A와 B 중 고쳐야 할 코드가 많은 쪽은? 이유는?
3. 해상도 `(1920, 1080)`을 리스트 `[1920, 1080]`으로 바꾸지 않고 튜플로 두는 이유를 한 문장으로 적는다.

>

<details>
<summary>생각할 점</summary>

- A는 `frame_a[1][1]`, B는 `frame_b[1]["confidence"]`. B는 코드만 읽어도 무엇을 꺼내는지 안다.
- A에 자리를 하나 끼우면 `[1]`, `[2]`로 위치를 쓰던 코드가 **조용히 다른 값**을 꺼낸다. 오류도 나지 않는다. B는 키로 찾으므로 기존 코드가 그대로 동작한다.
- 해상도는 두 값이 함께 하나의 의미를 이루고, 중간에 하나만 바뀌면 안 되는 묶음이다. 튜플은 그 약속을 코드로 드러낸다 (Lab 1 3-2의 `TypeError`).

</details>

### Q3. 다음 차시 준비

이번 연습 문제를 점검한 `check_collections.py`는 "입력 → 기대 결과"의 목록이었다. 내가 만든 함수 하나를 골라, 점검기에 없는 사례 두 개(입력과 기대 결과)를 직접 적는다. 다음 차시에는 이런 사례를 `unittest` 테스트로 쓴다.

>
