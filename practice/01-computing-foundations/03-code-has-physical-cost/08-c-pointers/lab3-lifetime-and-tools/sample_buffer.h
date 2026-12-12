/*
 * Lab 3 연습 문제의 계약: 동적으로 할당한 표본 버퍼 (본문 13~16절).
 *
 * 이 파일은 바꾸지 않는다. 구현은 sample_buffer.c에 작성한다.
 *
 * SampleBuffer의 내부(필드)는 sample_buffer.c만 안다 (불투명 타입). 다른 파일은 포인터로만 다룬다.
 * 그래서 count를 늘리거나 samples 배열을 직접 고치는 일은 이 파일의 함수로만 할 수 있다.
 *
 * 소유권과 수명
 *   - sample_buffer_create가 성공하면 호출한 쪽이 버퍼를 소유한다. 다 쓰면 sample_buffer_destroy를 정확히 한 번 부른다.
 *   - sample_buffer_destroy는 버퍼가 할당한 모든 공간을 해제하고, 호출한 쪽의 포인터 변수를 NULL로 만든다.
 *     같은 버퍼를 가리키는 다른 포인터 변수는 NULL이 되지 않는다 (본문 14절). 그런 복사본을 만들지 않는다.
 *   - 실패한 함수는 아무것도 할당한 채로 남기지 않는다 (실패 경로의 해제 책임은 이 모듈에 있다).
 */
#ifndef SAMPLE_BUFFER_H
#define SAMPLE_BUFFER_H

#include <stddef.h>
#include <stdint.h>

/* 실습에서 정한 용량 상한 (학습용 임의 값). 이보다 크면 할당을 시도하지 않고 거절한다. */
#define SAMPLE_BUFFER_MAX_CAPACITY ((size_t)4096u)

typedef struct SampleBuffer SampleBuffer;

typedef enum {
    SAMPLE_BUFFER_OK = 0,
    SAMPLE_BUFFER_NULL_ARGUMENT,      /* 필요한 포인터가 NULL이다 */
    SAMPLE_BUFFER_INVALID_CAPACITY,   /* 용량이 0이거나 상한보다 크다 */
    SAMPLE_BUFFER_OUT_OF_MEMORY,      /* malloc·calloc이 NULL을 돌려주었다 */
    SAMPLE_BUFFER_FULL,               /* 용량만큼 이미 담았다 */
    SAMPLE_BUFFER_OUT_OF_RANGE        /* 아직 담지 않은 위치를 읽으려 했다 */
} SampleBufferResult;

/*
 * capacity개를 담을 수 있는 빈 버퍼를 만들어 *created에 쓴다.
 * created가 NULL이면 SAMPLE_BUFFER_NULL_ARGUMENT.
 * capacity가 0이거나 SAMPLE_BUFFER_MAX_CAPACITY보다 크면 SAMPLE_BUFFER_INVALID_CAPACITY (할당을 시도하지 않는다).
 * 할당이 하나라도 실패하면 이미 할당한 것을 해제하고 SAMPLE_BUFFER_OUT_OF_MEMORY.
 * 실패하면 *created를 바꾸지 않는다.
 */
SampleBufferResult sample_buffer_create(size_t capacity, SampleBuffer **created);

/*
 * sample을 버퍼 끝에 담는다. 가득 차 있으면 SAMPLE_BUFFER_FULL이고 버퍼는 그대로다.
 * buffer가 NULL이면 SAMPLE_BUFFER_NULL_ARGUMENT.
 */
SampleBufferResult sample_buffer_append(SampleBuffer *buffer, int16_t sample);

/*
 * index번째로 담은 표본을 *sample에 쓴다.
 * index가 지금까지 담은 수 이상이면 SAMPLE_BUFFER_OUT_OF_RANGE (용량 안이라도 아직 쓰지 않은 칸은 읽지 않는다).
 * buffer나 sample이 NULL이면 SAMPLE_BUFFER_NULL_ARGUMENT. 실패하면 *sample을 바꾸지 않는다.
 */
SampleBufferResult sample_buffer_get(const SampleBuffer *buffer, size_t index, int16_t *sample);

/* 지금까지 담은 표본 수를 *count에 쓴다. buffer나 count가 NULL이면 SAMPLE_BUFFER_NULL_ARGUMENT. */
SampleBufferResult sample_buffer_count(const SampleBuffer *buffer, size_t *count);

/*
 * *buffer가 가리키는 버퍼의 모든 공간을 해제하고 *buffer를 NULL로 만든다.
 * buffer가 NULL이거나 *buffer가 NULL이면 아무것도 하지 않는다. 그래서 같은 변수로 두 번 불러도 안전하다.
 */
void sample_buffer_destroy(SampleBuffer **buffer);

#endif
