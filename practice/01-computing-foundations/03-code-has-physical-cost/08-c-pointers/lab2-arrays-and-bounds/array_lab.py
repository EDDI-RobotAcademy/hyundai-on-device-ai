"""Lab 2 · 배열, 포인터 연산, 경계 — 예측하고 확인하기 (본문 10~12절).

    python3 array_lab.py predict 1
    python3 array_lab.py reveal 1

조각 도구는 Lab 1의 c_snippets.py를 쓴다. 경계를 넘는 조각은 컴파일만 하고 실행하지 않는다.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab1-pointer-basics"))

from c_snippets import Snippet, main as run_snippet_lab  # noqa: E402

ARRAYS = [
    Snippet("배열의 첫 요소와 마지막 요소 (본문 10절)", r"""
int values[4] = {10, 20, 30, 40};
printf("%d %d\n", values[0], values[3]);
"""),
    Snippet("배열 전체의 크기 (본문 11절)", r"""
int values[4] = {10, 20, 30, 40};
printf("%zu\n", sizeof(values));
"""),
    Snippet("요소 수 계산", r"""
int values[4] = {10, 20, 30, 40};
printf("%zu\n", sizeof(values) / sizeof(values[0]));
"""),
    Snippet("배열을 가리키는 포인터의 크기", r"""
int values[4] = {10, 20, 30, 40};
int *pointer = values;
printf("%zu\n", sizeof(pointer));
"""),
    Snippet("함수 매개변수의 배열은 포인터다", r"""
int values[4] = {10, 20, 30, 40};
printf("%zu\n", size_inside(values));
""", declarations=r"""
static size_t size_inside(int values[4])
{
    return sizeof(values);
}
"""),
    Snippet("같은 요소에 닿는 세 표현 (본문 11절)", r"""
int values[3] = {10, 20, 30};
int *pointer = values;
printf("%d %d %d\n", values[1], *(pointer + 1), pointer[1]);
"""),
    Snippet("초기값을 일부만 주면", r"""
int values[4] = {10};
printf("%d %d %d %d\n", values[0], values[1], values[2], values[3]);
"""),
]

POINTER_ARITHMETIC = [
    Snippet("int 포인터 + 1은 몇 바이트 이동하는가 (본문 12절)", r"""
int values[3] = {10, 20, 30};
int *pointer = values;
printf("%td\n", (char *)(pointer + 1) - (char *)pointer);
"""),
    Snippet("double 포인터 + 1은", r"""
double readings[3] = {1.5, 2.5, 3.5};
double *pointer = readings;
printf("%td\n", (char *)(pointer + 1) - (char *)pointer);
"""),
    Snippet("포인터의 차는 요소 수다", r"""
int values[4] = {10, 20, 30, 40};
printf("%td\n", &values[3] - &values[0]);
"""),
    Snippet("같은 두 주소의 차를 바이트로 보면", r"""
int values[4] = {10, 20, 30, 40};
printf("%td\n", (char *)&values[3] - (char *)&values[0]);
"""),
    Snippet("포인터를 옮겨 가며 읽기", r"""
int values[4] = {10, 20, 30, 40};
int *cursor = values;
cursor += 2;
printf("%d\n", *cursor);
"""),
    Snippet("끝 바로 뒤를 가리키는 포인터로 반복을 멈춘다", r"""
int values[4] = {10, 20, 30, 40};
int *end = values + 4;
int sum = 0;
for (int *cursor = values; cursor != end; ++cursor) {
    sum += *cursor;
}
printf("%d\n", sum);
"""),
]

BOUNDS = [
    Snippet("<= 로 한 칸 더 읽는다 (경계 밖 읽기)", r"""
int values[4] = {10, 20, 30, 40};
int sum = 0;
for (size_t i = 0; i <= 4; ++i) {
    sum += values[i];
}
printf("%d\n", sum);
""", runs=False),
    Snippet("상수 인덱스로 경계 밖에 쓴다", r"""
int values[4] = {10, 20, 30, 40};
values[4] = 50;
printf("%d\n", values[0]);
""", runs=False),
    Snippet("끝 바로 뒤의 주소는 만들 수 있다 (역참조는 하지 않는다)", r"""
int values[4] = {10, 20, 30, 40};
int *end = values + 4;
printf("%d\n", end == &values[0] + 4);
"""),
    Snippet("크기를 함께 넘기면 함수가 경계를 안다", r"""
int values[4] = {10, 20, 30, 40};
printf("%d\n", sum_values(values, sizeof(values) / sizeof(values[0])));
""", declarations=r"""
static int sum_values(const int *values, size_t count)
{
    int sum = 0;
    for (size_t i = 0; i < count; ++i) {
        sum += values[i];
    }
    return sum;
}
"""),
]

SECTIONS = [
    ("배열은 같은 자료형의 연속된 객체", ARRAYS),
    ("포인터 연산은 요소 단위", POINTER_ARITHMETIC),
    ("경계: 어디까지 접근해도 되는가", BOUNDS),
]


def main(arguments: Sequence[str] | None = None) -> int:
    return run_snippet_lab(arguments, SECTIONS, "Lab 2 · 배열, 포인터 연산, 경계")


if __name__ == "__main__":
    sys.exit(main())
