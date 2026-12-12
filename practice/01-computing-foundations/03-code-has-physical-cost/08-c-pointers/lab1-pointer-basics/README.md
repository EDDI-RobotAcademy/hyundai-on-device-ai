# Lab 1 · 값과 주소, 포인터, 함수 인자

**핵심 질문: 함수가 바깥의 변수를 바꾸려면 무엇을 넘겨야 하고, 그때 무엇이 복사되는가?**

본문 02~09절을 C 코드 조각으로 확인하고, 포인터로 원본을 바꾸는 함수 세 개를 작성한다.

| 파일 | 역할 |
| --- | --- |
| `pointer_lab.py` | 조각 17개를 보여 주고(predict), 실제로 컴파일·실행한다(reveal) |
| `pointer_exercises.h` | 연습 문제의 계약. 바꾸지 않는다 |
| `pointer_exercises.c` | **작성할 파일** |
| `check_pointer_exercises.c` | 점검기 (`make check`) |
| `c_snippets.py`, `c_build.py`, `exercise_check.*`, `exercise_todo.h` | Lab 1~4가 함께 쓰는 도구. 고치지 않는다 |

## 1단계 · 예측 → 확인 (worksheet 1번)

```bash
python3 pointer_lab.py predict 1     # 조각을 보고 출력을 예측해 worksheet에 적는다
python3 pointer_lab.py reveal 1      # 실제로 컴파일하고 실행한다
```

| 구역 | 내용 | 본문 |
| --- | --- | --- |
| 1 | 값, `&`, `*`, 포인터로 원본 바꾸기, 같은 `*`의 두 뜻 | 02~06 |
| 2 | `sizeof(int)`, 포인터 크기, `long`의 크기, 자료형이 다른 포인터 | 07 |
| 3 | 값 전달, 주소 전달, "주소도 값으로 복사된다", 포인터의 포인터 | 08~09 |

`reveal`은 조각마다 C 파일을 만들어 `-std=c11 -Wall -Wextra -Wpedantic -O0`으로 빌드한다. **컴파일러의 경고와 오류도 결과다.** 예측할 때 "컴파일이 될까?"도 함께 적는다. `--compiler clang`으로 다른 컴파일러의 결과와 비교할 수 있다.

### 이 PC(Windows, GCC 16.2)에서 본 것

- 2-4 `sizeof(long)`은 **4**였다. 64비트 Linux(Raspberry Pi OS, Jetson Linux)에서는 보통 **8**이다. 본문 07절 "C 언어가 모든 환경에서 이 크기를 보장하는 것은 아니다"의 예다. 자기 장비의 값을 worksheet에 적는다.
- 2-5 `float`의 주소를 `int *`에 넣는 코드는 GCC 16과 Clang 23에서 **컴파일 오류**였다. 오래된 컴파일러는 경고만 내고 실행 파일을 만들 수 있다.
- 3-4는 포인터 **매개변수**를 다른 곳으로 돌려도 호출한 쪽의 포인터는 그대로라는 것을 보여 준다. 함수가 받은 것은 주소의 복사본이다 (본문 09절).

## 2단계 · 연습 문제 (`pointer_exercises.c`)

| 함수 | 하는 일 | 생각할 점 |
| --- | --- | --- |
| `swap_values(int *first, int *second)` | 두 정수를 맞바꾼다 | NULL이면 아무것도 바꾸지 않는다. 같은 주소를 두 번 받으면? |
| `divide_with_remainder(dividend, divisor, *quotient, *remainder)` | 몫과 나머지를 두 출력 매개변수로 돌려준다 | 0으로 나누기, `INT_MIN / -1`, 두 출력이 같은 주소인 경우를 **쓰기 전에** 거절한다 |
| `clamp_in_place(int *value, minimum, maximum)` | 값을 범위 안으로 제한한다 | `minimum > maximum`이면 거절하고 값은 그대로 |

계약은 [`pointer_exercises.h`](pointer_exercises.h)에 있다. 공통 규칙은 **실패하면 출력 매개변수를 바꾸지 않는다**이다. 호출한 쪽은 반환값이 `POINTER_RESULT_OK`일 때만 출력을 쓴다.

각 함수의 `EXERCISE_NOT_WRITTEN();` 줄과 `(void)` 줄을 지우고 작성한 뒤 점검한다.

```bash
make check                # 또는 make check CC=clang
```

```text
■ swap_values: 10/10 통과
■ divide_with_remainder: 15/17 통과
    [실패] INT_MIN / -1 은 몫이 넘쳐 거절: 기대 POINTER_RESULT_INVALID_VALUE, 실제 POINTER_RESULT_OK
    ...
```

(위는 형식 예시다.) 종료 코드는 0이면 모두 통과, 1이면 통과하지 못한 사례가 있다는 뜻이다.

**출력이 `■ 함수 이름`에서 끊기면** 그 함수의 사례를 실행하다 프로그램이 멈춘 것이다. 예를 들어 NULL 확인을 빠뜨린 `swap_values`는 NULL을 역참조해 멈춘다. 종료 상태는 Linux에서 Segmentation fault(139), Windows에서 3221225477(0xC0000005)로 보인다. `INT_MIN / -1`을 그대로 계산해도 멈출 수 있다 (Windows에서 0xC0000095).

## 생각해 볼 것

1. `divide_with_remainder`가 몫을 `*quotient`에 먼저 쓰고 나서 `divisor == 0`을 확인한다면, 거절할 때 출력 매개변수는 어떻게 되는가? 계약의 어느 문장을 어기는가?
2. `swap_values(&same, &same)`을 "임시 변수 없이 더하기·빼기로 바꾸는" 방법(`*a = *a + *b; *b = *a - *b; *a = *a - *b;`)으로 구현하면 결과는? 이 방법에는 오버플로 문제도 있다.
3. 3-5에서 `point_to_other(int **pointer_address)`는 포인터 변수 자체를 바꾼다. Lab 3의 `sample_buffer_destroy(SampleBuffer **buffer)`가 왜 `**`를 받는지 이 조각으로 설명한다.
