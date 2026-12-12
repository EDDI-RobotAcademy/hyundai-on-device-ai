/*
 * Lab 1 연습 문제 — 이 파일을 작성해 제출한다. 계약은 pointer_exercises.h에 있다.
 *
 * 각 함수의 EXERCISE_NOT_WRITTEN(); 줄과 (void) 줄을 지우고 작성한다.
 * 점검: make check   (또는 README의 gcc 명령)
 */
#include "pointer_exercises.h"

#include <limits.h>   /* INT_MIN */

#include "exercise_todo.h"

PointerResult swap_values(int *first, int *second)
{
    (void)first;
    (void)second;
    EXERCISE_NOT_WRITTEN();
    return POINTER_RESULT_INVALID_VALUE;
}

PointerResult divide_with_remainder(int dividend, int divisor, int *quotient, int *remainder)
{
    (void)dividend;
    (void)divisor;
    (void)quotient;
    (void)remainder;
    EXERCISE_NOT_WRITTEN();
    return POINTER_RESULT_INVALID_VALUE;
}

PointerResult clamp_in_place(int *value, int minimum, int maximum)
{
    (void)value;
    (void)minimum;
    (void)maximum;
    EXERCISE_NOT_WRITTEN();
    return POINTER_RESULT_INVALID_VALUE;
}
