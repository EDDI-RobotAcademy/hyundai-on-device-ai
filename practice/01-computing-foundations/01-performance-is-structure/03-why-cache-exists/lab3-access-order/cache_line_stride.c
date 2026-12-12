/*
 * Lab 3-B: 캐시 라인 크기를 시간으로 드러내기 (본문 05절).
 *
 * 큰 int32 배열에서 stride 칸마다 하나씩만 읽는다 (stride = 1, 2, 4, ..., 64).
 * stride가 2배가 되면 읽는 원소 수는 절반이 된다. 그런데 한 바퀴 시간도 절반이 될까?
 *   - 캐시가 64 B 라인 단위로 데이터를 옮긴다면, stride가 16(= 64 B / 4 B) 이하일 때는
 *     모든 캐시 라인을 결국 다 가져와야 하므로 한 바퀴 시간이 크게 줄지 않는다.
 *   - stride가 라인 크기를 넘어서면 건너뛰는 라인이 생겨 시간이 줄기 시작한다.
 * 배열은 캐시보다 충분히 커야 한다 (기본 64 MiB). 큰 L3가 있는 PC는 README를 참고해 크기를 늘린다.
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), GCC/Clang, C11 + POSIX clock_gettime.
 * 사용법: cache_line_stride [array_size_mib]   (기본 64, 범위 16~1024)
 */
#define _POSIX_C_SOURCE 199309L

#include <errno.h>
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

enum { REPETITION_COUNT = 5, MAX_STRIDE_ELEMENTS = 64 };

static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const uint64_t BYTES_PER_MIB = 1024u * 1024u;
static const uint64_t DEFAULT_ARRAY_SIZE_MIB = 64u;
static const uint64_t MIN_ARRAY_SIZE_MIB = 16u;
static const uint64_t MAX_ARRAY_SIZE_MIB = 1024u;

static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

static uint64_t sum_with_stride(const uint32_t *array_values, size_t element_count, size_t stride_elements)
{
    uint64_t running_total = 0u;
    for (size_t i = 0u; i < element_count; i += stride_elements) {
        running_total += array_values[i];
    }
    return running_total;
}

static int compare_u64(const void *left_pointer, const void *right_pointer)
{
    const uint64_t left_value = *(const uint64_t *)left_pointer;
    const uint64_t right_value = *(const uint64_t *)right_pointer;
    return (left_value > right_value) - (left_value < right_value);
}

/* warm-up 1회 후 REPETITION_COUNT회 한 바퀴 시간의 median(ns). 실패 시 -1. */
static int measure_pass_ns(const uint32_t *array_values, size_t element_count, size_t stride_elements,
                           uint64_t *median_pass_ns, uint64_t *checksum)
{
    uint64_t samples_ns[REPETITION_COUNT];
    const uint64_t expected_total = sum_with_stride(array_values, element_count, stride_elements);
    for (size_t repetition = 0u; repetition < REPETITION_COUNT; ++repetition) {
        uint64_t start_ns = 0u;
        uint64_t finish_ns = 0u;
        if (read_monotonic_timestamp_ns(&start_ns) != 0) {
            return -1;
        }
        const uint64_t pass_total = sum_with_stride(array_values, element_count, stride_elements);
        if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
            return -1;
        }
        if (pass_total != expected_total) {
            fprintf(stderr, "합계 불일치: 측정 코드 오류\n");
            return -1;
        }
        samples_ns[repetition] = finish_ns - start_ns;
    }
    qsort(samples_ns, REPETITION_COUNT, sizeof samples_ns[0], compare_u64);
    *median_pass_ns = samples_ns[REPETITION_COUNT / 2];
    *checksum = expected_total;
    return 0;
}

static int parse_array_size_mib(const char *size_text, uint64_t *array_size_mib)
{
    if (size_text[0] == '\0' || size_text[0] == '-' || size_text[0] == '+') {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const unsigned long long candidate = strtoull(size_text, &parse_end, 10);
    if (errno != 0 || parse_end == size_text || *parse_end != '\0' ||
        candidate < MIN_ARRAY_SIZE_MIB || candidate > MAX_ARRAY_SIZE_MIB) {
        return -1;
    }
    *array_size_mib = (uint64_t)candidate;
    return 0;
}

int main(int argc, char *argv[])
{
    uint64_t array_size_mib = DEFAULT_ARRAY_SIZE_MIB;
    if (argc > 2 || (argc == 2 && parse_array_size_mib(argv[1], &array_size_mib) != 0)) {
        fprintf(stderr, "사용법: %s [array_size_mib]  (%" PRIu64 "~%" PRIu64 ", 기본 %" PRIu64 ")\n", argv[0],
                MIN_ARRAY_SIZE_MIB, MAX_ARRAY_SIZE_MIB, DEFAULT_ARRAY_SIZE_MIB);
        return EXIT_FAILURE;
    }

    const size_t element_count = (size_t)(array_size_mib * BYTES_PER_MIB / sizeof(uint32_t));
    uint32_t *array_values = malloc(element_count * sizeof *array_values);
    if (array_values == NULL) {
        fprintf(stderr, "%" PRIu64 " MiB 배열을 할당하지 못했다\n", array_size_mib);
        return EXIT_FAILURE;
    }
    for (size_t i = 0u; i < element_count; ++i) {
        array_values[i] = (uint32_t)(i & 0xFFFFu);
    }

    printf("배열 %" PRIu64 " MiB (uint32 %zu개), warm-up 1회 + %d회의 median\n", array_size_mib, element_count,
           REPETITION_COUNT);
    printf("%8s %12s %14s %14s %16s\n", "stride", "stride_B", "reads", "pass_ms", "ns_per_read");

    int status = EXIT_SUCCESS;
    for (size_t stride_elements = 1u; stride_elements <= MAX_STRIDE_ELEMENTS; stride_elements *= 2u) {
        uint64_t median_pass_ns = 0u;
        uint64_t checksum = 0u;
        if (measure_pass_ns(array_values, element_count, stride_elements, &median_pass_ns, &checksum) != 0) {
            status = EXIT_FAILURE;
            break;
        }
        const size_t read_count = (element_count + stride_elements - 1u) / stride_elements;
        printf("%8zu %12zu %14zu %14.3f %16.3f\n", stride_elements, stride_elements * sizeof(uint32_t),
               read_count, (double)median_pass_ns / 1e6, (double)median_pass_ns / (double)read_count);
        fflush(stdout);
    }
    free(array_values);
    return status;
}
