/*
 * Lab 2 연습 문제 — 이 파일을 작성해 제출한다. 계약은 array_exercises.h에 있다.
 *
 * 각 함수의 EXERCISE_NOT_WRITTEN(); 줄과 (void) 줄을 지우고 작성한다.
 * 점검: make check
 */
#include "array_exercises.h"

#include "exercise_todo.h"

ArrayResult sum_samples(const int16_t *samples, size_t count, int64_t *sum)
{
    (void)samples;
    (void)count;
    (void)sum;
    EXERCISE_NOT_WRITTEN();
    return ARRAY_RESULT_NULL_ARGUMENT;
}

ArrayResult copy_samples(int16_t *destination, size_t destination_capacity,
                         const int16_t *source, size_t source_count)
{
    (void)destination;
    (void)destination_capacity;
    (void)source;
    (void)source_count;
    EXERCISE_NOT_WRITTEN();
    return ARRAY_RESULT_NULL_ARGUMENT;
}

ArrayResult find_first_at_least(const int16_t *samples, size_t count, int16_t threshold, size_t *index)
{
    (void)samples;
    (void)count;
    (void)threshold;
    (void)index;
    EXERCISE_NOT_WRITTEN();
    return ARRAY_RESULT_NULL_ARGUMENT;
}

ArrayResult reverse_samples(int16_t *samples, size_t count)
{
    (void)samples;
    (void)count;
    EXERCISE_NOT_WRITTEN();
    return ARRAY_RESULT_NULL_ARGUMENT;
}
