"""Lab 1 · 값과 주소, 포인터, 함수 인자 — 예측하고 확인하기 (본문 02~09절).

    python3 pointer_lab.py predict 1     # 1구역 조각을 보고 출력을 예측한다
    python3 pointer_lab.py reveal 1      # 실제로 컴파일하고 실행한다

조각마다 C 파일을 만들어 -std=c11 -Wall -Wextra -Wpedantic -O0으로 빌드한다.
"""
from __future__ import annotations

import sys
from typing import Sequence

from c_snippets import Snippet, main as run_snippet_lab

VALUE_AND_ADDRESS = [
    Snippet("값을 출력한다 (본문 02절)", r"""
int temperature = 25;
printf("%d\n", temperature);
"""),
    Snippet("포인터를 따라가 읽는다 (본문 04절)", r"""
int temperature = 25;
int *temperature_pointer = &temperature;
printf("%d\n", *temperature_pointer);
"""),
    Snippet("포인터에 든 것은 주소다", r"""
int temperature = 25;
int *temperature_pointer = &temperature;
printf("%d\n", temperature_pointer == &temperature);
"""),
    Snippet("값을 복사한 변수는 원본과 따로 산다 (본문 05절)", r"""
int temperature = 25;
int *temperature_pointer = &temperature;
int copy = *temperature_pointer;
copy = 99;
printf("%d %d\n", temperature, copy);
"""),
    Snippet("포인터로 원본을 바꾼다 (본문 06절)", r"""
int temperature = 25;
int *temperature_pointer = &temperature;
*temperature_pointer = 30;
printf("%d %d\n", temperature, *temperature_pointer);
"""),
    Snippet("포인터는 다른 변수를 가리키도록 바뀔 수 있다", r"""
int first = 1;
int second = 2;
int *pointer = &first;
pointer = &second;
*pointer = 20;
printf("%d %d\n", first, second);
"""),
    Snippet("같은 *, 다른 뜻: 역참조와 곱셈 (본문 05절)", r"""
int temperature = 25;
int *temperature_pointer = &temperature;
int doubled = *temperature_pointer * 2;
printf("%d\n", doubled);
"""),
]

TYPES_AND_SIZES = [
    Snippet("int의 크기 (본문 07절)", r"""
printf("%zu\n", sizeof(int));
"""),
    Snippet("int를 가리키는 포인터의 크기", r"""
printf("%zu\n", sizeof(int *));
"""),
    Snippet("가리키는 자료형이 달라도 포인터 크기는?", r"""
printf("%zu %zu\n", sizeof(char *), sizeof(double *));
"""),
    Snippet("long의 크기 — 장비마다 다르다", r"""
printf("%zu\n", sizeof(long));
"""),
    Snippet("float의 주소를 int 포인터에 넣으면", r"""
float voltage = 3.3f;
int *wrong_pointer = &voltage;
printf("%d\n", wrong_pointer != NULL);
"""),
]

FUNCTION_ARGUMENTS = [
    Snippet("값을 받은 함수는 복사본을 바꾼다 (본문 08절)", r"""
int number = 10;
change_copy(number);
printf("%d\n", number);
""", declarations=r"""
static void change_copy(int copy)
{
    copy = 99;
    (void)copy;
}
"""),
    Snippet("주소를 받은 함수는 원본을 바꾼다 (본문 09절)", r"""
int number = 10;
change_original(&number);
printf("%d\n", number);
""", declarations=r"""
static void change_original(int *number_pointer)
{
    if (number_pointer != NULL) {
        *number_pointer = 99;
    }
}
"""),
    Snippet("값으로 받은 두 수를 바꾸면", r"""
int first = 1;
int second = 2;
swap_copies(first, second);
printf("%d %d\n", first, second);
""", declarations=r"""
static void swap_copies(int first, int second)
{
    int saved = first;
    first = second;
    second = saved;
    (void)first;
    (void)second;
}
"""),
    Snippet("주소도 값으로 복사된다: 매개변수 포인터를 다른 곳으로 돌리면", r"""
int number = 10;
int *pointer = &number;
point_elsewhere(pointer);
printf("%d\n", *pointer);
""", declarations=r"""
static int other_number = 7;

static void point_elsewhere(int *pointer)
{
    pointer = &other_number;
    (void)pointer;
}
"""),
    Snippet("포인터 변수 자체를 바꾸려면 그 포인터의 주소를 넘긴다", r"""
int number = 10;
int *pointer = &number;
point_to_other(&pointer);
printf("%d\n", *pointer);
""", declarations=r"""
static int other_number = 7;

static void point_to_other(int **pointer_address)
{
    if (pointer_address != NULL) {
        *pointer_address = &other_number;
    }
}
"""),
]

SECTIONS = [
    ("값과 주소, 포인터", VALUE_AND_ADDRESS),
    ("자료형과 크기", TYPES_AND_SIZES),
    ("함수 인자는 값으로 전달된다", FUNCTION_ARGUMENTS),
]


def main(arguments: Sequence[str] | None = None) -> int:
    return run_snippet_lab(arguments, SECTIONS, "Lab 1 · 값과 주소, 포인터, 함수 인자")


if __name__ == "__main__":
    sys.exit(main())
