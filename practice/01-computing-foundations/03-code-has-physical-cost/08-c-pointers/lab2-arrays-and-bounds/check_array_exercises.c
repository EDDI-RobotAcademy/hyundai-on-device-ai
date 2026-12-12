/*
 * Lab 2 연습 점검기. 학습자의 array_exercises.c와 함께 빌드해 실행한다 (make check).
 * 종료 코드: 0 모두 통과, 1 통과하지 못한 사례가 있음, 그 밖의 값은 학습자 코드가 프로그램을 멈춘 것.
 *
 * 경계 표시값: 점검기는 함수에 넘기는 배열 앞뒤에 GUARD_VALUE를 채운 칸을 둔다 (같은 배열 객체 안이다).
 *   - 범위 밖에 쓰면 표시값이 바뀌어 "경계 밖에 썼다"로 보고된다.
 *   - 범위 밖을 읽으면 표시값(23130)이 계산에 섞여 합이나 찾은 위치가 틀린다.
 * 이 방법은 점검기가 만든 배열에서만 통한다. 일반 프로그램의 경계 검사는 AddressSanitizer 같은 도구가 한다 (Lab 3).
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#include "array_exercises.h"
#include "exercise_check.h"

enum {
    GUARD_COUNT = 4,
    MAX_ELEMENTS = 16,
    STORAGE_COUNT = GUARD_COUNT + MAX_ELEMENTS + GUARD_COUNT
};

static const int16_t GUARD_VALUE = 23130;      /* 0x5A5A */
static const int16_t UNUSED_VALUE = 7777;      /* 용량 안이지만 쓰지 않아야 할 칸 */
static const int64_t UNTOUCHED_SUM = -1;
static const size_t UNTOUCHED_INDEX = 999u;

typedef struct {
    int16_t storage[STORAGE_COUNT];
    size_t capacity;
} GuardedSamples;

/* values의 count개를 담고, 용량 capacity까지는 UNUSED_VALUE, 그 앞뒤는 GUARD_VALUE로 채운다. */
static int16_t *guarded_samples(GuardedSamples *guarded, const int16_t *values, size_t count, size_t capacity)
{
    for (size_t i = 0u; i < STORAGE_COUNT; ++i) {
        guarded->storage[i] = GUARD_VALUE;
    }
    for (size_t i = 0u; i < capacity; ++i) {
        guarded->storage[GUARD_COUNT + i] = (i < count) ? values[i] : UNUSED_VALUE;
    }
    guarded->capacity = capacity;
    return guarded->storage + GUARD_COUNT;
}

static bool guards_intact(const GuardedSamples *guarded)
{
    for (size_t i = 0u; i < GUARD_COUNT; ++i) {
        if (guarded->storage[i] != GUARD_VALUE) {
            return false;
        }
    }
    for (size_t i = GUARD_COUNT + guarded->capacity; i < STORAGE_COUNT; ++i) {
        if (guarded->storage[i] != GUARD_VALUE) {
            return false;
        }
    }
    return true;
}

static bool samples_equal(const GuardedSamples *guarded, const int16_t *expected, size_t count)
{
    return memcmp(guarded->storage + GUARD_COUNT, expected, count * sizeof expected[0]) == 0;
}

static const char *result_name(ArrayResult result)
{
    switch (result) {
    case ARRAY_RESULT_OK:
        return "ARRAY_RESULT_OK";
    case ARRAY_RESULT_NULL_ARGUMENT:
        return "ARRAY_RESULT_NULL_ARGUMENT";
    case ARRAY_RESULT_TOO_SMALL:
        return "ARRAY_RESULT_TOO_SMALL";
    case ARRAY_RESULT_NOT_FOUND:
        return "ARRAY_RESULT_NOT_FOUND";
    }
    return "(알 수 없는 값)";
}

static void check_result(ArrayResult expected, ArrayResult actual, const char *description)
{
    check_text(result_name(expected), result_name(actual), description);
}

static void check_sum(const int16_t *values, size_t count, int64_t expected, const char *description)
{
    GuardedSamples guarded;
    const int16_t *samples = guarded_samples(&guarded, values, count, count);
    int64_t sum = UNTOUCHED_SUM;
    const ArrayResult result = sum_samples(samples, count, &sum);
    check_that(result == ARRAY_RESULT_OK && sum == expected, description);
}

static void check_sum_samples(void)
{
    check_function("sum_samples");
    const int16_t four[] = {1, 2, 3, 4};
    const int16_t lowest[] = {INT16_MIN, INT16_MIN};
    const int16_t highest[] = {INT16_MAX, INT16_MAX, INT16_MAX};
    const int16_t mixed[] = {-5, 12, -7};
    check_sum(four, 4u, 10, "{1, 2, 3, 4} → 10 (count보다 하나 더 읽으면 표시값이 더해진다)");
    check_sum(four, 1u, 1, "{1}만 (count 1) → 1");
    check_sum(four, 0u, 0, "count 0 → 0, OK");
    check_sum(lowest, 2u, -65536, "{-32768, -32768} → -65536 (int16_t 범위를 넘는 합)");
    check_sum(highest, 3u, 98301, "{32767 × 3} → 98301 (int16_t 범위를 넘는 합)");
    check_sum(mixed, 3u, 0, "{-5, 12, -7} → 0");

    int64_t sum = UNTOUCHED_SUM;
    check_result(ARRAY_RESULT_NULL_ARGUMENT, sum_samples(NULL, 3u, &sum), "samples가 NULL");
    check_integer(UNTOUCHED_SUM, sum, "samples가 NULL이면 *sum은 그대로");
    check_result(ARRAY_RESULT_NULL_ARGUMENT, sum_samples(NULL, 0u, &sum), "samples가 NULL이고 count 0");
    check_result(ARRAY_RESULT_NULL_ARGUMENT, sum_samples(four, 4u, NULL), "sum이 NULL");
}

static void check_copy_samples(void)
{
    check_function("copy_samples");
    const int16_t source_values[] = {11, -22, 33};
    GuardedSamples source_guarded;
    const int16_t *source = guarded_samples(&source_guarded, source_values, 3u, 3u);

    GuardedSamples roomy;
    int16_t *destination = guarded_samples(&roomy, NULL, 0u, 5u);
    check_result(ARRAY_RESULT_OK, copy_samples(destination, 5u, source, 3u), "3개를 용량 5에 복사");
    check_that(samples_equal(&roomy, source_values, 3u), "용량 5: 앞 3칸이 원본과 같다");
    check_that(destination[3] == UNUSED_VALUE && destination[4] == UNUSED_VALUE,
               "용량 5: 4·5번째 칸은 건드리지 않는다");
    check_that(guards_intact(&roomy), "용량 5: 배열 경계 밖에 쓰지 않았다");

    GuardedSamples exact;
    destination = guarded_samples(&exact, NULL, 0u, 3u);
    check_result(ARRAY_RESULT_OK, copy_samples(destination, 3u, source, 3u), "3개를 용량 3에 복사");
    check_that(samples_equal(&exact, source_values, 3u), "용량 3: 3칸이 원본과 같다");
    check_that(guards_intact(&exact), "용량 3: 배열 경계 밖에 쓰지 않았다 (<= 로 한 칸 더 쓰면 실패)");

    GuardedSamples small;
    destination = guarded_samples(&small, NULL, 0u, 2u);
    check_result(ARRAY_RESULT_TOO_SMALL, copy_samples(destination, 2u, source, 3u), "3개를 용량 2에 복사");
    check_that(destination[0] == UNUSED_VALUE && destination[1] == UNUSED_VALUE && guards_intact(&small),
               "용량이 부족하면 아무것도 쓰지 않는다 (앞 2개만 복사하지 않는다)");

    GuardedSamples empty;
    destination = guarded_samples(&empty, NULL, 0u, 0u);
    check_result(ARRAY_RESULT_OK, copy_samples(destination, 0u, source, 0u), "0개를 용량 0에 복사");
    check_that(guards_intact(&empty), "0개 복사: 아무 칸도 쓰지 않는다");

    check_result(ARRAY_RESULT_NULL_ARGUMENT, copy_samples(NULL, 5u, source, 3u), "destination이 NULL");
    GuardedSamples untouched;
    destination = guarded_samples(&untouched, NULL, 0u, 5u);
    check_result(ARRAY_RESULT_NULL_ARGUMENT, copy_samples(destination, 5u, NULL, 3u), "source가 NULL");
    check_that(destination[0] == UNUSED_VALUE, "source가 NULL이면 destination은 그대로");
    check_that(guards_intact(&source_guarded), "source 배열을 바꾸지 않았다");
}

static void check_found(const int16_t *values, size_t count, int16_t threshold, size_t expected,
                        const char *description)
{
    GuardedSamples guarded;
    const int16_t *samples = guarded_samples(&guarded, values, count, count);
    size_t index = UNTOUCHED_INDEX;
    const ArrayResult result = find_first_at_least(samples, count, threshold, &index);
    check_that(result == ARRAY_RESULT_OK && index == expected, description);
}

static void check_not_found(const int16_t *values, size_t count, int16_t threshold, const char *description)
{
    GuardedSamples guarded;
    const int16_t *samples = guarded_samples(&guarded, values, count, count);
    size_t index = UNTOUCHED_INDEX;
    check_result(ARRAY_RESULT_NOT_FOUND, find_first_at_least(samples, count, threshold, &index), description);
    check_integer((long long)UNTOUCHED_INDEX, (long long)index, "찾지 못하면 *index는 그대로");
}

static void check_find_first_at_least(void)
{
    check_function("find_first_at_least");
    const int16_t readings[] = {5, 30, 40, 30};
    check_found(readings, 4u, 30, 1u, "{5, 30, 40, 30}에서 30 이상 → 1 (첫 번째)");
    check_found(readings, 4u, 5, 0u, "5 이상 → 0 (0도 올바른 인덱스다)");
    check_found(readings, 4u, 31, 2u, "31 이상 → 2");
    check_found(readings, 4u, -100, 0u, "-100 이상 → 0");
    check_not_found(readings, 4u, 41, "41 이상인 값은 없다");
    check_not_found(readings, 2u, 40, "앞 2개만 볼 때 40 이상은 없다 (count 밖의 40을 읽으면 실패)");
    check_not_found(readings, 0u, 0, "count 0");

    size_t index = UNTOUCHED_INDEX;
    check_result(ARRAY_RESULT_NULL_ARGUMENT, find_first_at_least(NULL, 4u, 0, &index), "samples가 NULL");
    check_result(ARRAY_RESULT_NULL_ARGUMENT, find_first_at_least(readings, 4u, 0, NULL), "index가 NULL");
}

static void check_reversed(const int16_t *values, const int16_t *expected, size_t count, const char *description)
{
    GuardedSamples guarded;
    int16_t *samples = guarded_samples(&guarded, values, count, count);
    const ArrayResult result = reverse_samples(samples, count);
    check_that(result == ARRAY_RESULT_OK && samples_equal(&guarded, expected, count), description);
    check_that(guards_intact(&guarded), "배열 경계 밖에 쓰지 않았다");
}

static void check_reverse_samples(void)
{
    check_function("reverse_samples");
    const int16_t three[] = {1, 2, 3};
    const int16_t three_reversed[] = {3, 2, 1};
    const int16_t four[] = {1, 2, 3, 4};
    const int16_t four_reversed[] = {4, 3, 2, 1};
    const int16_t one[] = {7};
    check_reversed(three, three_reversed, 3u, "{1, 2, 3} → {3, 2, 1} (홀수 개)");
    check_reversed(four, four_reversed, 4u, "{1, 2, 3, 4} → {4, 3, 2, 1} (짝수 개)");
    check_reversed(one, one, 1u, "{7} → {7}");
    check_reversed(one, one, 0u, "count 0 → 아무것도 바꾸지 않는다");
    check_result(ARRAY_RESULT_NULL_ARGUMENT, reverse_samples(NULL, 3u), "samples가 NULL");
}

int main(void)
{
    check_sum_samples();
    check_copy_samples();
    check_find_first_at_least();
    check_reverse_samples();
    return check_summary();
}
