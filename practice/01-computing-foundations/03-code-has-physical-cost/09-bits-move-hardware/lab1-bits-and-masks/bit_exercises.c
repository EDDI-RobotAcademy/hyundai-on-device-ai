/*
 * Lab 1 연습 문제 — 이 파일을 작성해 제출한다. 계약은 bit_exercises.h에 있다.
 *
 * 각 함수의 EXERCISE_NOT_WRITTEN(); 줄과 (void) 줄을 지우고 작성한다.
 * 점검: make check
 *
 * 힌트: position번 비트의 마스크는 (uint8_t)(1u << position)이다.
 *       결과를 uint8_t에 다시 넣을 때는 (uint8_t)로 좁힌다 (본문 06절 정수 승격).
 */
#include "bit_exercises.h"

#include <stddef.h>

#include "exercise_todo.h"

BitResult test_bit(uint8_t value, unsigned position, bool *is_set)
{
    (void)value;
    (void)position;
    (void)is_set;
    EXERCISE_NOT_WRITTEN();
    return BIT_RESULT_NULL_ARGUMENT;
}

BitResult set_bit(uint8_t *value, unsigned position)
{
    (void)value;
    (void)position;
    EXERCISE_NOT_WRITTEN();
    return BIT_RESULT_NULL_ARGUMENT;
}

BitResult clear_bit(uint8_t *value, unsigned position)
{
    (void)value;
    (void)position;
    EXERCISE_NOT_WRITTEN();
    return BIT_RESULT_NULL_ARGUMENT;
}

BitResult toggle_bit(uint8_t *value, unsigned position)
{
    (void)value;
    (void)position;
    EXERCISE_NOT_WRITTEN();
    return BIT_RESULT_NULL_ARGUMENT;
}

unsigned count_set_bits(uint8_t value)
{
    (void)value;
    EXERCISE_NOT_WRITTEN();
    return 0u;
}
