# Lab 3 — 반복은 몇 번, 언제 멈추는가

**본문 13~19, 21절 · Python · 1시수**

Lab 2의 `trace_flow.py`를 그대로 쓴다. 이 폴더에서 실행할 때는 경로를 줄여 둔다.

```bash
TRACE=../lab2-conditions-and-trace/trace_flow.py
```

## 1단계: 몇 번 반복하는가 (본문 13, 15절)

예측부터 한다. 각 예제에서 반복 안쪽 줄이 몇 번 실행되고, 반복 머리줄(`for ...:`, `while ...:`)은 몇 번 실행될까?

```bash
python3 $TRACE examples/01_for_range.py
python3 $TRACE examples/02_range_variants.py
python3 $TRACE examples/03_while_count.py
```

| 예제 | 출력 예측 | 안쪽 줄 횟수 예측 | 머리줄 횟수 예측 | 관찰 (끝의 "여러 번 실행된 줄") |
| --- | --- | --- | --- | --- |
| `range(1, 4)` | | | | |
| `range(3)`, `range(2, 8, 2)` | | | | |
| `while count < 3` | | | | |

머리줄이 안쪽 줄보다 **한 번 더** 실행된다. 마지막 한 번은 "더 꺼낼 것이 없다" 또는 "조건이 거짓이다"를 확인하고 빠져나가는 검사다.

## 2단계: 멈추지 않는 반복 (본문 15절)

```bash
python3 $TRACE examples/04_infinite_while.txt --max-steps 30
```

이 예제는 **python3로 직접 실행하지 않는다.** 종료 조건이 바뀌지 않아 끝나지 않는다. 실수로 실행했다면 `Ctrl+C`로 멈춘다. 따라가기 도구는 30단계에서 멈춰 준다. 단계 표의 `count` 칸이 한 번도 바뀌지 않는 것을 확인하고, 어떤 줄을 어디에 넣으면 멈추는지 적는다.

## 3단계: break와 continue (본문 16절)

```bash
python3 $TRACE examples/05_break_continue.py
```

`break` 다음에 실행된 줄과, `continue` 다음에 실행된 줄을 단계 표에서 찾는다. 하나는 반복 바깥으로, 하나는 반복 머리줄로 간다.

## 4단계: 데이터를 하나씩 처리하기 (본문 18, 19, 21절)

```bash
python3 $TRACE examples/08_concept_check.py     # 실행 전에 출력을 예측한다 (본문 21절)
python3 $TRACE examples/06_count_cars.py
python3 $TRACE examples/07_temperature_readings.py
```

`06`, `07`의 데이터는 미리 적어 둔 예시 목록이다. 카메라, AI 모델, 실제 센서를 쓰지 않는다. 나중에 실제 값이 들어와도 같은 구조(변수 → 반복 → 조건 → 출력)로 처리한다.

## 5단계: 반복문 직접 쓰기

`loop_exercises.py`를 작성하고 점검한다.

```bash
python3 check_loops.py
```

| 함수 | 하는 일 | 쓸 문법 |
| --- | --- | --- |
| `count_label(labels, target)` | target과 같은 항목 수 | `for`, `if` |
| `count_at_or_above(readings, threshold)` | threshold 이상인 값의 수 | `for`, `if` |
| `first_at_or_above(readings, threshold)` | 처음으로 threshold 이상인 위치, 없으면 `None` | `for`, `break` (또는 `return`) |
| `sum_valid_readings(readings)` | `None`(측정 실패)을 건너뛴 합 | `for`, `continue` |
| `checks_until_ready(states)` | "ready"를 처음 만날 때까지 확인한 횟수, 없으면 `None` | `while` |

점검기는 빈 목록, 경계값, 첫·마지막 위치, 끝내 없는 경우를 넣는다. `while`이 끝나지 않으면 "무한 반복 의심"으로 알려 준다. 위치는 0부터 센다. "없음"을 0으로 돌려주면 "첫 위치"와 구별할 수 없다. 그래서 `None`을 쓴다.

## 해석 질문

1. `range(1, 4)`로 1~10을 출력하려면 무엇을 바꾸는가? `range(10)`은 왜 안 되는가?
2. `checks_until_ready`를 `for`로도 쓸 수 있다. 이 문제에서 `while`과 `for` 중 어느 쪽이 읽기 쉬운지, 본문 17절의 기준으로 답한다.
3. `first_at_or_above`에서 `break`를 빼면 결과가 어떻게 달라지는가? 결과가 같게 고쳐도 남는 차이는 무엇인가? (Lab 4 `early-stop`과 연결)

## Windows PC에서

`python3` 대신 `python`. PowerShell에서는 변수를 `$TRACE = "../lab2-conditions-and-trace/trace_flow.py"`로 만들고 `python $TRACE examples/...`로 실행한다. 이 PC에서 예제 8개를 모두 따라가 본문의 출력과 같음을 확인했다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 예제 7개의 출력이 본문과 같음, `while` 머리줄은 4번·안쪽 줄은 3번, 끝나지 않는 예제는 단계 한도에서 멈춤
- **점검기:** 맞는 구현은 모두 통과, 시작 파일은 모두 "아직". 흔한 실수를 잡는지:
  - `>=` 대신 `>` → 실패
  - `break`를 빼면 마지막 위치를 돌려줌 → 실패
  - 없을 때 `0` → 실패
  - 빈 목록 합이 `0`(int) → 실패
  - `continue`를 빼면 `None`을 더함 → 오류
  - `index += 1`을 빼면 → 무한 반복 의심
  - `<=`로 한 칸 더 → 오류
