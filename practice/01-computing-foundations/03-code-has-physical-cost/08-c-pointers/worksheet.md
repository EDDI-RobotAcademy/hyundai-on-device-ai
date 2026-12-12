# Worksheet · 포인터는 왜 위험하면서 강력한가

이 파일을 복사해 `worksheet-<이름>.md`로 작성한다.
**예측 칸은 실행 전에 채운다.** 예측이 틀린 것은 감점 대상이 아니라 학습 기록이다. 틀린 칸은 지우지 말고 옆에 이유를 적는다.

## 0. 실행 조건

| 항목 | 값 |
| --- | --- |
| 장비 (Raspberry Pi / Jetson / PC), CPU | |
| OS | |
| 컴파일러와 버전 (`gcc --version`, `clang --version`) | |
| Python 버전 (`python3 --version`) | |
| AddressSanitizer 사용 가능 (예 / 아니오, 사유) | |

---

## 1. Lab 1 · 값과 주소, 포인터, 함수 인자

`pointer_lab.py`에서 예측이 틀린 번호와 이유:

| 번호 | 예측 | 실제 | 틀린 이유 |
| --- | --- | --- | --- |
| | | | |
| | | | |

| 질문 | 답 |
| --- | --- |
| `sizeof(int)`, `sizeof(int *)`, `sizeof(long)` (2-1, 2-2, 2-4) | |
| `float`의 주소를 `int *`에 넣으면? 경고인가 오류인가 (2-5) | |
| 3-4에서 함수가 포인터 매개변수를 바꿨는데 바깥 포인터가 그대로인 이유 | |

`make check` 결과와, 처음에 틀렸던 사례 하나:

>

---

## 2. Lab 2 · 배열, 포인터 연산, 경계

| 질문 | 예측 | 실제 |
| --- | --- | --- |
| `int values[4]`의 `sizeof` / 함수 매개변수 `int values[4]`의 `sizeof` (1-2, 1-5) | | |
| `&values[3] - &values[0]` / 같은 주소를 `char *`로 뺀 값 (2-3, 2-4) | | |
| 경계 밖 읽기·쓰기 조각이 컴파일되는가? 경고는? (3-1, 3-2) | | |

`make check` 결과와, 경계 표시값 때문에 실패했던 사례가 있다면 그 사례:

>

---

## 3. Lab 3 · 수명과 소유권, 검사 도구

`warning_survey.py` 결과 (경고 플래그 또는 "-"):

| 시나리오 | 예측: 경고가 날까? | gcc -O0 | gcc -O2 | clang -O0 |
| --- | --- | --- | --- | --- |
| null-dereference | | | | |
| stack-out-of-bounds | | | | |
| dangling-local | | | | |
| uninitialized-heap | | | | |
| use-after-free-alias | | | | |
| double-free-copy | | | | |

실행 결과 (일반 빌드는 예측 먼저: 정상 종료처럼 보인다 / 멈춘다):

| 시나리오 | 예측 | 일반 빌드: 출력과 종료 상태 | ASan 빌드: 보고된 오류 종류 (또는 NOT RUN과 사유) |
| --- | --- | --- | --- |
| correct | | | |
| null-dereference | | | |
| stack-out-of-bounds | | | |
| dangling-local | | | |
| uninitialized-heap | | | |
| use-after-free-alias | | | |
| double-free-copy | | | |

경고도 ASan도 잡지 못한 결함이 있었다면 무엇이고, 무엇으로 찾아야 하는가:

>

`make check` (`sample_buffer.c`) 결과와, 할당 실패 사례에서 처음에 틀렸던 것:

>

---

## 4. Lab 4 · 구조체, 패딩, 구조체 포인터

| 질문 | 예측 | 실제 |
| --- | --- | --- |
| `sizeof(Example)` (char, int, char) | | |
| `sizeof(Reordered)` (int, char, char) | | |
| 구조체 안의 배열 / 포인터를 복사한 뒤 복사본을 바꾸면 원본은? (1-4, 1-5) | | |
| `*sensor_pointer.id`는 컴파일되는가? (3-3) | | |

`make layout`의 Example 12바이트 중 패딩 바이트의 위치(0부터 센 번호):

>

`make check` 결과와, NaN 사례를 처음에 통과했는지:

>

---

## 5. 정리

### Q1. 개념 확인 (본문 26절)

```c
typedef struct {
    int id;
    int temperature;
} Sensor;

Sensor s = {1, 25};
Sensor *p = &s;
p->temperature += 5;
printf("%d\n", s.temperature);
```

① `25` ② `30` ③ `5` ④ 항상 컴파일 오류가 발생한다

내 답: ___ / 근거가 된 관찰:

<details>
<summary>정답과 해설</summary>

**② 30.** Lab 4 `struct_lab.py reveal 3`의 3-7이 이 코드를 그대로 실행해 30을 출력했다.

- ① 오답: 포인터가 복사본을 바꾼다고 오해한 경우다. `p`는 `s`의 주소를 담고 있고, `p->temperature`는 `s.temperature` 그 자체다. 복사본이 생기는 것은 3-4의 `heat_copy(Sensor sensor)`처럼 **구조체를 값으로 넘길 때**다.
- ③ 오답: 증가량 5를 결과로 착각한 경우다.
- ④ 오답: `->`는 구조체 포인터의 정상 문법이다. 컴파일 오류가 나는 것은 괄호 없는 `*p.temperature`다 (3-3).

</details>

### Q2. 세 가지 질문으로 분류하기 (본문 25절)

Lab 3의 결함을 본문 25절의 세 질문 중 어디에 해당하는지 분류한다.

| 결함 | ① 주소 (유효한 객체인가) / ② 범위 / ③ 수명 | 근거 |
| --- | --- | --- |
| null-dereference | | |
| stack-out-of-bounds | | |
| dangling-local | | |
| use-after-free-alias | | |
| double-free-copy | | |
| Lab 2 `copy_samples`에서 `<=`로 한 칸 더 쓰기 | | |

<details>
<summary>답</summary>

null-dereference ① 주소 (NULL은 어떤 객체도 가리키지 않는다), stack-out-of-bounds ② 범위, dangling-local ③ 수명 (자동 저장 기간이 끝났다), use-after-free-alias ③ 수명 (할당된 저장 공간의 수명이 `free`로 끝났다. NULL 확인은 ①만 본다), double-free-copy ③ 수명 + 소유권 (누가 해제하는지가 두 곳에 있다), `copy_samples`의 `<=` ② 범위.

"포인터의 힘은 주소에 접근할 수 있다는 데 있다. 포인터의 위험은 그 주소가 언제나 안전하다고 착각하는 데 있다." (본문 27절)

</details>

### Q3. 다음 차시 준비 (비트 하나가 하드웨어를 움직인다)

Lab 4 `make layout`에서 `int` 값 0x01020304가 `04 03 02 01`로 놓였다. 이 값을 4바이트 통신 패킷으로 보내되, 받는 쪽의 바이트 순서와 상관없이 항상 `01 02 03 04` 순서로 보내려면 각 바이트를 어떻게 꺼내야 할까? 예측해 적는다.

>
