/*
 * Lab 3 연습 문제 — 이 파일을 작성해 제출한다. 계약은 sample_buffer.h에 있다.
 *
 * 각 함수의 EXERCISE_NOT_WRITTEN(); 줄과 (void) 줄을 지우고 작성한다.
 * 점검: make check   (점검기가 malloc·free 호출을 세고, 할당 실패를 흉내 낸다)
 */
#include "sample_buffer.h"

#include <stdlib.h>   /* malloc, calloc, free */

#include "exercise_todo.h"

/* 제안하는 구조. 필드를 바꿔도 된다 (다른 파일은 이 구조를 모른다). */
struct SampleBuffer {
    int16_t *samples;    /* capacity개를 담는 동적 배열 */
    size_t capacity;
    size_t count;        /* 지금까지 담은 수. samples[count] ~ samples[capacity - 1]은 아직 쓰지 않은 칸이다 */
};

SampleBufferResult sample_buffer_create(size_t capacity, SampleBuffer **created)
{
    (void)capacity;
    (void)created;
    EXERCISE_NOT_WRITTEN();
    return SAMPLE_BUFFER_NULL_ARGUMENT;
}

SampleBufferResult sample_buffer_append(SampleBuffer *buffer, int16_t sample)
{
    (void)buffer;
    (void)sample;
    EXERCISE_NOT_WRITTEN();
    return SAMPLE_BUFFER_NULL_ARGUMENT;
}

SampleBufferResult sample_buffer_get(const SampleBuffer *buffer, size_t index, int16_t *sample)
{
    (void)buffer;
    (void)index;
    (void)sample;
    EXERCISE_NOT_WRITTEN();
    return SAMPLE_BUFFER_NULL_ARGUMENT;
}

SampleBufferResult sample_buffer_count(const SampleBuffer *buffer, size_t *count)
{
    (void)buffer;
    (void)count;
    EXERCISE_NOT_WRITTEN();
    return SAMPLE_BUFFER_NULL_ARGUMENT;
}

void sample_buffer_destroy(SampleBuffer **buffer)
{
    (void)buffer;
    EXERCISE_NOT_WRITTEN();
}
