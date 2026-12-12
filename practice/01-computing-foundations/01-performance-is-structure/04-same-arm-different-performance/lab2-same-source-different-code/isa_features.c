/*
 * Lab 2: 같은 소스를 두 가지 ISA 수준으로 빌드해 실행한다.
 *   isa_features_baseline : 컴파일러 기본 대상 (AArch64는 보통 ARMv8.0, x86-64는 SSE2)
 *   isa_features_extended : AArch64는 ARMv8.2 + dot product, x86-64는 이 PC의 모든 확장(-march=native)
 *
 * 출력: 빌드 대상 설명, 내적·원자 증가 결과의 검증, 각각의 시간.
 * ARMv8.2 기능이 없는 코어(예: ARMv8.0 코어)에서 extended를 실행하면 운영체제가 "Illegal instruction"으로
 * 프로그램을 멈출 수 있다. 그 결과 자체가 이 실습의 관찰 대상이다. 그래서 단계마다 출력을 먼저 내보낸다.
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), Windows(MSYS2) 호스트. C11 + POSIX clock_gettime.
 * 사용법: isa_features
 */
#define _POSIX_C_SOURCE 199309L

#include <inttypes.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#include "isa_kernels.h"

enum { DOT_ELEMENT_COUNT = 4096, REPETITION_COUNT = 5 };

static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const uint64_t DOT_PASS_COUNT = 20000u;           /* 4096 x 20000 ≈ 8200만 곱셈 */
static const uint64_t ATOMIC_INCREMENT_COUNT = 20000000u;

static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

static int compare_u64(const void *left_pointer, const void *right_pointer)
{
    const uint64_t left_value = *(const uint64_t *)left_pointer;
    const uint64_t right_value = *(const uint64_t *)right_pointer;
    return (left_value > right_value) - (left_value < right_value);
}

/* 내적을 DOT_PASS_COUNT번 반복하는 시간의 median(ns). 결과 합계는 total_out에 쓴다. 실패 시 -1. */
static int measure_dot_product(const int8_t *left, const int8_t *right, uint64_t *median_ns, int64_t *total_out)
{
    uint64_t samples_ns[REPETITION_COUNT];
    int64_t pass_total = 0;
    for (size_t repetition = 0u; repetition < REPETITION_COUNT; ++repetition) {
        uint64_t start_ns = 0u;
        uint64_t finish_ns = 0u;
        pass_total = 0;
        if (read_monotonic_timestamp_ns(&start_ns) != 0) {
            return -1;
        }
        for (uint64_t pass = 0u; pass < DOT_PASS_COUNT; ++pass) {
            pass_total += dot_product_int8(left, right, DOT_ELEMENT_COUNT);
        }
        if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
            return -1;
        }
        samples_ns[repetition] = finish_ns - start_ns;
    }
    qsort(samples_ns, REPETITION_COUNT, sizeof samples_ns[0], compare_u64);
    *median_ns = samples_ns[REPETITION_COUNT / 2];
    *total_out = pass_total;
    return 0;
}

static int measure_atomic_increment(uint64_t *median_ns, uint64_t *final_value)
{
    uint64_t samples_ns[REPETITION_COUNT];
    for (size_t repetition = 0u; repetition < REPETITION_COUNT; ++repetition) {
        _Atomic uint64_t counter;
        atomic_init(&counter, 0u);
        uint64_t start_ns = 0u;
        uint64_t finish_ns = 0u;
        if (read_monotonic_timestamp_ns(&start_ns) != 0) {
            return -1;
        }
        *final_value = increment_counter_repeatedly(&counter, ATOMIC_INCREMENT_COUNT);
        if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
            return -1;
        }
        samples_ns[repetition] = finish_ns - start_ns;
    }
    qsort(samples_ns, REPETITION_COUNT, sizeof samples_ns[0], compare_u64);
    *median_ns = samples_ns[REPETITION_COUNT / 2];
    return 0;
}

int main(void)
{
    static int8_t left[DOT_ELEMENT_COUNT];
    static int8_t right[DOT_ELEMENT_COUNT];
    int64_t expected_pass_total = 0;
    for (size_t i = 0u; i < DOT_ELEMENT_COUNT; ++i) {
        left[i] = (int8_t)((int)(i * 7u % 255u) - 127);
        right[i] = (int8_t)((int)(i * 13u % 251u) - 125);
        expected_pass_total += (int64_t)left[i] * (int64_t)right[i]; /* 기준값: 64비트로 따로 계산 */
    }

    printf("빌드 대상: %s\n", describe_build_target());
    printf("[1/2] int8 내적 %d개 x %" PRIu64 "회 실행 중...\n", DOT_ELEMENT_COUNT, DOT_PASS_COUNT);
    fflush(stdout); /* 아래에서 Illegal instruction으로 멈추더라도 여기까지는 보이도록 */

    uint64_t dot_median_ns = 0u;
    int64_t dot_total = 0;
    if (measure_dot_product(left, right, &dot_median_ns, &dot_total) != 0) {
        fprintf(stderr, "시간 측정 실패\n");
        return EXIT_FAILURE;
    }
    const int is_dot_correct = dot_total == expected_pass_total * (int64_t)DOT_PASS_COUNT;
    printf("      결과 %s, 곱셈 1회당 %.3f ns\n", is_dot_correct ? "일치" : "불일치",
           (double)dot_median_ns / ((double)DOT_ELEMENT_COUNT * (double)DOT_PASS_COUNT));

    printf("[2/2] 원자적 증가 %" PRIu64 "회 실행 중...\n", ATOMIC_INCREMENT_COUNT);
    fflush(stdout);
    uint64_t atomic_median_ns = 0u;
    uint64_t final_value = 0u;
    if (measure_atomic_increment(&atomic_median_ns, &final_value) != 0) {
        fprintf(stderr, "시간 측정 실패\n");
        return EXIT_FAILURE;
    }
    const int is_counter_correct = final_value == ATOMIC_INCREMENT_COUNT;
    printf("      결과 %s, 증가 1회당 %.3f ns\n", is_counter_correct ? "일치" : "불일치",
           (double)atomic_median_ns / (double)ATOMIC_INCREMENT_COUNT);

    return (is_dot_correct && is_counter_correct) ? EXIT_SUCCESS : EXIT_FAILURE;
}
