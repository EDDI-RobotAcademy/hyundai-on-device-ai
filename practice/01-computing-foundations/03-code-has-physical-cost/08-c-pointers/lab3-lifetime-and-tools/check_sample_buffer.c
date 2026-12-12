/*
 * Lab 3 연습 점검기. 학습자의 sample_buffer.c, allocation_tracker.c와 함께 --wrap 링커 옵션으로 빌드한다 (make check).
 * 종료 코드: 0 모두 통과, 1 통과하지 못한 사례가 있음, 그 밖의 값은 학습자 코드가 프로그램을 멈춘 것.
 *
 * 할당 추적기로 확인하는 것
 *   - 해제하지 않은 블록 (누수), 같은 블록을 두 번 해제
 *   - n번째 할당을 일부러 실패시켰을 때 이미 할당한 것을 해제하는가 (실패 경로)
 * 확인하지 못하는 것: 해제한 뒤 읽기, 범위 밖 읽기. 이것은 Linux에서 make check-asan으로 본다.
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "allocation_tracker.h"
#include "exercise_check.h"
#include "sample_buffer.h"

static const int16_t UNTOUCHED_SAMPLE = -12345;
static const size_t UNTOUCHED_COUNT = 999u;
static char untouched_marker;      /* "바뀌지 않았다"를 확인하기 위한 가짜 주소. 역참조하지 않는다 */

static SampleBuffer *untouched_buffer(void)
{
    return (SampleBuffer *)(void *)&untouched_marker;
}

static const char *result_name(SampleBufferResult result)
{
    switch (result) {
    case SAMPLE_BUFFER_OK:
        return "SAMPLE_BUFFER_OK";
    case SAMPLE_BUFFER_NULL_ARGUMENT:
        return "SAMPLE_BUFFER_NULL_ARGUMENT";
    case SAMPLE_BUFFER_INVALID_CAPACITY:
        return "SAMPLE_BUFFER_INVALID_CAPACITY";
    case SAMPLE_BUFFER_OUT_OF_MEMORY:
        return "SAMPLE_BUFFER_OUT_OF_MEMORY";
    case SAMPLE_BUFFER_FULL:
        return "SAMPLE_BUFFER_FULL";
    case SAMPLE_BUFFER_OUT_OF_RANGE:
        return "SAMPLE_BUFFER_OUT_OF_RANGE";
    }
    return "(알 수 없는 값)";
}

static void check_result(SampleBufferResult expected, SampleBufferResult actual, const char *description)
{
    check_text(result_name(expected), result_name(actual), description);
}

static void check_refused_capacity(size_t capacity, const char *description)
{
    SampleBuffer *created = untouched_buffer();
    allocation_tracking_start(0u);
    check_result(SAMPLE_BUFFER_INVALID_CAPACITY, sample_buffer_create(capacity, &created), description);
    allocation_tracking_stop();
    check_that(created == untouched_buffer(), "거절하면 *created를 바꾸지 않는다");
    check_integer(0, (long long)allocation_attempt_count(), "용량을 거절할 때는 할당을 시도하지 않는다");
}

static void check_create(void)
{
    check_function("sample_buffer_create");

    SampleBuffer *created = NULL;
    allocation_tracking_start(0u);
    check_result(SAMPLE_BUFFER_OK, sample_buffer_create(4u, &created), "용량 4");
    const size_t attempts_for_success = allocation_attempt_count();
    check_that(created != NULL, "용량 4: *created에 버퍼 주소를 쓴다");
    check_that(allocation_live_count() >= 1u, "용량 4: 공간을 할당했다");
    sample_buffer_destroy(&created);
    allocation_tracking_stop();

    check_refused_capacity(0u, "용량 0은 거절");
    check_refused_capacity(SAMPLE_BUFFER_MAX_CAPACITY + 1u, "상한 + 1은 거절");
    check_refused_capacity(SIZE_MAX, "SIZE_MAX는 거절 (곱하면 넘치는 크기)");

    created = NULL;
    allocation_tracking_start(0u);
    check_result(SAMPLE_BUFFER_OK, sample_buffer_create(SAMPLE_BUFFER_MAX_CAPACITY, &created), "용량 상한 그대로");
    sample_buffer_destroy(&created);
    allocation_tracking_stop();

    check_result(SAMPLE_BUFFER_NULL_ARGUMENT, sample_buffer_create(4u, NULL), "created가 NULL");

    /* 성공할 때 한 할당 시도마다, 그 시도를 실패시켜 본다 */
    for (size_t attempt = 1u; attempt <= attempts_for_success; ++attempt) {
        SampleBuffer *failed = untouched_buffer();
        allocation_tracking_start(attempt);
        const SampleBufferResult result = sample_buffer_create(4u, &failed);
        allocation_tracking_stop();
        check_result(SAMPLE_BUFFER_OUT_OF_MEMORY, result, "할당 하나가 NULL을 돌려줄 때");
        check_integer(0, (long long)allocation_live_count(),
                      "할당이 실패하면 이미 할당한 블록을 해제한다 (남은 블록 수)");
        check_that(failed == untouched_buffer(), "할당이 실패하면 *created를 바꾸지 않는다");
    }
}

static void check_append(void)
{
    check_function("sample_buffer_append");
    SampleBuffer *buffer = NULL;
    allocation_tracking_start(0u);
    if (sample_buffer_create(3u, &buffer) == SAMPLE_BUFFER_OK) {
        check_result(SAMPLE_BUFFER_OK, sample_buffer_append(buffer, 10), "용량 3에 첫째 10");
        check_result(SAMPLE_BUFFER_OK, sample_buffer_append(buffer, 20), "둘째 20");
        check_result(SAMPLE_BUFFER_OK, sample_buffer_append(buffer, 30), "셋째 30 (이제 가득 참)");
        check_result(SAMPLE_BUFFER_FULL, sample_buffer_append(buffer, 40), "넷째 40은 가득 차서 거절");
        int16_t last = UNTOUCHED_SAMPLE;
        sample_buffer_get(buffer, 2u, &last);
        check_integer(30, last, "거절한 뒤 마지막 표본은 여전히 30");
        sample_buffer_destroy(&buffer);
    } else {
        check_that(false, "sample_buffer_create(3)이 실패해 append를 점검하지 못했다");
    }
    allocation_tracking_stop();
    check_result(SAMPLE_BUFFER_NULL_ARGUMENT, sample_buffer_append(NULL, 1), "buffer가 NULL");
}

static void check_get_and_count(void)
{
    SampleBuffer *buffer = NULL;
    allocation_tracking_start(0u);
    const bool created = sample_buffer_create(3u, &buffer) == SAMPLE_BUFFER_OK;

    check_function("sample_buffer_get");
    if (created) {
        int16_t sample = UNTOUCHED_SAMPLE;
        check_result(SAMPLE_BUFFER_OUT_OF_RANGE, sample_buffer_get(buffer, 0u, &sample),
                     "빈 버퍼의 0번 (용량 안이지만 아직 쓰지 않은 칸)");
        check_integer(UNTOUCHED_SAMPLE, sample, "거절하면 *sample을 바꾸지 않는다");
        sample_buffer_append(buffer, -7);
        sample_buffer_append(buffer, 300);
        sample = UNTOUCHED_SAMPLE;
        check_result(SAMPLE_BUFFER_OK, sample_buffer_get(buffer, 0u, &sample), "{-7, 300}의 0번");
        check_integer(-7, sample, "0번 값");
        check_result(SAMPLE_BUFFER_OK, sample_buffer_get(buffer, 1u, &sample), "{-7, 300}의 1번");
        check_integer(300, sample, "1번 값");
        sample = UNTOUCHED_SAMPLE;
        check_result(SAMPLE_BUFFER_OUT_OF_RANGE, sample_buffer_get(buffer, 2u, &sample),
                     "2번: 담은 수(2) 이상이라 거절 (용량 3과 비교하면 틀린다)");
        check_integer(UNTOUCHED_SAMPLE, sample, "2번을 거절하면 *sample은 그대로");
        check_result(SAMPLE_BUFFER_OUT_OF_RANGE, sample_buffer_get(buffer, 3u, &sample), "3번: 용량 밖");
        check_result(SAMPLE_BUFFER_NULL_ARGUMENT, sample_buffer_get(buffer, 0u, NULL), "sample이 NULL");
    } else {
        check_that(false, "sample_buffer_create(3)이 실패해 get을 점검하지 못했다");
    }
    check_result(SAMPLE_BUFFER_NULL_ARGUMENT, sample_buffer_get(NULL, 0u, &(int16_t){0}), "buffer가 NULL");

    check_function("sample_buffer_count");
    size_t count = UNTOUCHED_COUNT;
    if (created) {
        check_result(SAMPLE_BUFFER_OK, sample_buffer_count(buffer, &count), "{-7, 300}의 수");
        check_integer(2, (long long)count, "담은 수는 2");
        check_result(SAMPLE_BUFFER_NULL_ARGUMENT, sample_buffer_count(buffer, NULL), "count가 NULL");
    } else {
        check_that(false, "sample_buffer_create(3)이 실패해 count를 점검하지 못했다");
    }
    count = UNTOUCHED_COUNT;
    check_result(SAMPLE_BUFFER_NULL_ARGUMENT, sample_buffer_count(NULL, &count), "buffer가 NULL");
    check_integer((long long)UNTOUCHED_COUNT, (long long)count, "buffer가 NULL이면 *count는 그대로");

    sample_buffer_destroy(&buffer);
    allocation_tracking_stop();
}

static void check_destroy(void)
{
    check_function("sample_buffer_destroy");
    SampleBuffer *buffer = NULL;
    allocation_tracking_start(0u);
    const bool created = sample_buffer_create(5u, &buffer) == SAMPLE_BUFFER_OK;
    if (created) {
        sample_buffer_append(buffer, 1);
        sample_buffer_destroy(&buffer);
        check_that(buffer == NULL, "destroy 뒤 호출한 쪽의 포인터 변수는 NULL");
        check_integer(0, (long long)allocation_live_count(), "destroy 뒤 남은 블록 수 (누수)");
        sample_buffer_destroy(&buffer);
        check_integer(0, (long long)allocation_invalid_free_count(), "같은 변수로 두 번 destroy해도 두 번 해제하지 않는다");
    } else {
        check_that(false, "sample_buffer_create(5)가 실패해 destroy를 점검하지 못했다");
    }
    allocation_tracking_stop();
    sample_buffer_destroy(NULL);
    check_that(true, "sample_buffer_destroy(NULL)에서 멈추지 않는다");
}

int main(void)
{
    check_create();
    check_append();
    check_get_and_count();
    check_destroy();
    return check_summary();
}
