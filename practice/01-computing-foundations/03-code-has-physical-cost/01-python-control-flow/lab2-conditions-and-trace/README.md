# Lab 2 — 흐름을 눈으로 따라가고, 조건문을 직접 쓴다

**본문 02, 03, 10~12, 20절 · Python · 1시수**

## 1단계: 한 줄씩 따라가기 (본문 03, 10, 11절)

`trace_flow.py`는 프로그램을 실행하면서 **몇 번째 줄이 실행됐는지, 어떤 이름이 무엇으로 바뀌었는지, 무엇이 출력됐는지**를 차례로 보여 준다.

```bash
python3 trace_flow.py examples/01_sequence.py
python3 trace_flow.py examples/02_temperature_alert.py
python3 trace_flow.py examples/03_pass_or_retry.py
python3 trace_flow.py examples/04_grade.py
python3 trace_flow.py examples/05_indentation.py
python3 trace_flow.py examples/06_and_or.py
python3 trace_flow.py examples/07_input_age.py --input 20
```

실행하기 **전에** 각 예제를 열어 "실행될 줄 번호"를 적는다. 그다음 결과의 "단계" 열과 비교한다. 끝에 나오는 "한 번도 실행되지 않은 줄"이 조건문에서 고르지 않은 길이다.

| 예제 | 내가 예측한 줄 순서 | 실제 줄 순서 | 실행되지 않은 줄 |
| --- | --- | --- | --- |
| 03 (score = 75) | | | |
| 04 (score = 85) | | | |
| 05 (temperature = 25) | | | |

예제 파일의 값을 바꿔서 다시 따라가 본다(03의 `score = 55`, 05의 `temperature = 32`, 06의 `sensor_ok = False`). 예제는 마음대로 고쳐도 된다.

`else:`와 빈 줄, 주석은 실행할 코드가 없어서 단계에 나타나지 않는다. `elif`는 그 조건을 검사하는 줄이라 나타난다.

## 2단계: 오류도 단서다 (본문 20절)

```bash
python3 trace_flow.py examples/errors/missing_colon.txt
python3 trace_flow.py examples/errors/missing_indentation.txt
python3 trace_flow.py examples/errors/string_plus_number.py
python3 trace_flow.py examples/07_input_age.py --input 스무살
```

`errors/`의 파일은 **일부러 틀리게 쓴 교육용 예제**다. 문법이 틀린 두 개는 다른 도구가 Python 코드로 착각하지 않도록 확장자를 `.txt`로 두었다.

| 오류 | 언제 멈췄나 (실행 전 / 몇 번째 줄 실행 중) | 그 앞의 줄은 실행됐나 | 고치는 방법 |
| --- | --- | --- | --- |
| SyntaxError | | | |
| IndentationError | | | |
| TypeError | | | |
| ValueError | | | |

문법 오류는 **한 줄도 실행되기 전에** 멈춘다. Python은 파일 전체를 먼저 읽고 문법을 확인한 뒤 실행한다. 실행 중 오류는 그 줄까지는 실행된다(앞의 `print`가 출력된다).

## 3단계: 조건문 직접 쓰기

`condition_exercises.py`를 열고 네 함수의 `raise NotImplementedError` 줄을 지운 뒤 작성한다. 함수 하나를 쓸 때마다 점검한다.

```bash
python3 check_conditions.py
```

| 함수 | 하는 일 |
| --- | --- |
| `pass_or_retry(score)` | 60 이상 "통과", 아니면 "재도전" |
| `grade(score)` | 90 이상 "A", 80 이상 "B", 그 밖에 "C" |
| `temperature_status(temperature, sensor_ok)` | 센서 고장이면 "센서 점검", 30 이상이면 "고온 경고", 그 밖에 "정상" |
| `next_year_age(age_text)` | 글자로 받은 나이를 정수로 바꿔 1 더하기 |

점검기는 일부러 **경계값**(60, 80, 90, 30, 29.9)과 **순서가 중요한 사례**(센서 고장 + 35도)를 넣는다. 통과하지 못한 사례는 입력, 기대값, 실제 값, 힌트를 보여 준다. 기대값과 **자료형까지** 같아야 통과다(`21`과 `"21"`은 다르다).

막히면 함수 아래의 `# print(...)` 줄의 `#`을 지우고 `python3 trace_flow.py condition_exercises.py`로 내 코드의 흐름을 따라간다. 단계 표의 `[temperature_status]`는 함수 안에서 실행된 줄이다.

## 해석 질문

1. `grade`에서 `if score >= 80:`을 `if score >= 90:`보다 먼저 쓰면 95점은 몇 등급이 되는가? 왜 순서가 중요한가?
2. `temperature_status`에서 센서 검사를 나중에 하면 어떤 사례가 틀리는가? 실제 장비에서 어떤 위험이 되는가?
3. 점검기가 59, 60을 함께 넣는 이유는? 직접 테스트한다면 어떤 값을 넣겠는가?

## Windows PC에서

`python3` 대신 `python`. 모든 명령이 같게 동작한다. 메모장으로 고쳐 저장해도 된다. 메모장이 파일 맨 앞에 붙이는 표시(BOM)도 읽는다. 이 PC에서 예제 전체와 연습 문제 점검을 실행해 위 설명과 같은 결과를 확인했다(문법 오류 메시지는 Python 3.12 기준: `expected ':'`, `expected an indented block after 'if' statement on line 4`).

## 검증

```bash
python3 -m unittest discover -s . -v
```

- **따라가기:** 순차 실행 줄 순서, `else` 건너뜀, `elif` 첫 참에서 멈춤, 들여쓰기 블록, `input()` 값이 `'20'`(str) → `20`(int)
- 입력 부족(`EOFError`)·변환 실패(`ValueError`), 문법 오류는 실행 전에 줄 번호와 함께, 실행 중 오류는 그 줄과 앞의 출력까지
- 끝나지 않는 `while`은 단계 한도에서 멈춤, 함수 안의 줄도 따라감, 파일 크기·단계 수 제한
- **점검기:** 맞는 구현은 모두 통과, 시작 파일은 모두 "아직", `>=` 대신 `>`는 60에서만 실패, 센서 검사 순서를 바꾸면 실패, `"21"`을 돌려주면 실패, 문자열 + 숫자는 "오류"
- 끝나지 않는 함수는 "무한 반복 의심", 학습자 함수가 목록을 바꿔도 사례에 영향 없음, 자료형까지 비교(`True`와 `1`은 다르다), 함수가 없거나 문법 오류인 파일
- 맞는 구현과 틀린 구현은 테스트 안에서 임시 파일로만 만든다(저장소에 정답 파일이 없다)
- **모듈 3 · 2차시에서 더한 기능:** 함수를 부르는 줄의 `→ 호출`(매개변수 값)과 `← 돌아옴`, `--objects`의 객체 번호, 점검기의 안쪽 자료형 비교·호출 뒤 인자 확인·"print만 하고 return하지 않음" 안내. **모듈 3 · 3차시:** "이 입력은 이 예외(이유·원인 연결 포함)로 거절해야 한다"는 사례(`ExpectedError`). **모듈 3 · 4차시:** NumPy 배열·pandas 표의 비교(모양·dtype·인덱스, `nan`끼리는 같음). 이 점검기는 NumPy·pandas 없이도 동작한다. 이 차시의 사용법과 결과는 바뀌지 않는다
