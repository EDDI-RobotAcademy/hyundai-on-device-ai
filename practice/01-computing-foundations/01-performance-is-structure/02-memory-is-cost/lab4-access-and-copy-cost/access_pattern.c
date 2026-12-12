/*
 * Lab 4-A: 같은 데이터, 같은 읽기 횟수, 다른 순서.
 *
 * 배열의 모든 원소를 정확히 한 번씩 읽어 더한다. 읽는 순서만 다르다.
 *   - sequential: 0, 1, 2, 3, ... (인접한 주소를 차례로)
 *   - shuffled  : 무작위로 섞은 순서 (주소가 멀리 흩어짐)
 * 두 방식 모두 order[] 배열을 통해 접근하므로 실행하는 명령은 같다. 다른 것은 접근하는 주소뿐이다.
 * 배열 크기를 바꿔 가며 언제부터 차이가 커지는지 본다 (다음 차시 "캐시"의 예고).
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), GCC/Clang, C11 + POSIX clock_gettime.
 * 사용법: access_pattern [array_size_kib ...]   (인자가 없으면 16, 256, 4096, 65536 KiB)
 */
#define _POSIX_C_SOURCE 199309L

#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

enum { REPETITION_COUNT = 5, MAX_SIZE_COUNT = 16 };

static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const uint64_t BYTES_PER_KIB = 1024u;
static const uint64_t MAX_ARRAY_SIZE_KIB = 256u * 1024u; /* 256 MiB: data와 order를 합쳐 512 MiB */
static const uint64_t MIN_ACCESSES_PER_MEASUREMENT = 64u * 1024u * 1024u;
static const uint64_t SHUFFLE_SEED = 0x9E3779B97F4A7C15u;
static const uint64_t DEFAULT_SIZES_KIB[] = {16u, 256u, 4096u, 65536u};

typedef struct {
    uint64_t median_elapsed_ns;
    uint64_t checksum;
} pattern_measurement;

/* xorshift64: 재현 가능한 의사 난수. 같은 seed면 항상 같은 순서로 섞인다. */
static uint64_t next_pseudo_random(uint64_t *generator_state)
{
    uint64_t state = *generator_state;
    state ^= state << 13;
    state ^= state >> 7;
    state ^= state << 17;
    *generator_state = state;
    return state;
}

/* Fisher-Yates 섞기. 나머지 연산으로 인한 아주 작은 치우침은 이 실험에 영향이 없다. */
static void shuffle_order(uint32_t *access_order, size_t element_count)
{
    uint64_t generator_state = SHUFFLE_SEED;
    for (size_t i = element_count - 1u; i > 0u; --i) {
        const size_t swap_position = (size_t)(next_pseudo_random(&generator_state) % (i + 1u));
        const uint32_t moved_index = access_order[i];
        access_order[i] = access_order[swap_position];
        access_order[swap_position] = moved_index;
    }
}

static uint64_t sum_in_order(const uint32_t *element_values, const uint32_t *access_order,
                             size_t element_count, uint64_t pass_count)
{
    uint64_t running_total = 0u;
    for (uint64_t pass = 0u; pass < pass_count; ++pass) {
        for (size_t i = 0u; i < element_count; ++i) {
            running_total += element_values[access_order[i]];
        }
    }
    return running_total;
}

/* 성공 시 0, 실패 시 -1. 실패 시 *timestamp_ns는 바꾸지 않는다. */
static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

static int compare_elapsed_ns(const void *left_pointer, const void *right_pointer)
{
    const uint64_t left_elapsed_ns = *(const uint64_t *)left_pointer;
    const uint64_t right_elapsed_ns = *(const uint64_t *)right_pointer;
    return (left_elapsed_ns > right_elapsed_ns) - (left_elapsed_ns < right_elapsed_ns);
}

/* warm-up 1회 후 REPETITION_COUNT회 측정. 성공 시 0, 시계 오류 시 -1 (*measurement는 바꾸지 않음). */
static int measure_pattern(const uint32_t *element_values, const uint32_t *access_order,
                           size_t element_count, uint64_t pass_count,
                           pattern_measurement *measurement)
{
    uint64_t elapsed_samples_ns[REPETITION_COUNT];
    uint64_t checksum = sum_in_order(element_values, access_order, element_count, 1u);

    for (size_t repetition = 0u; repetition < REPETITION_COUNT; ++repetition) {
        uint64_t start_ns = 0u;
        uint64_t finish_ns = 0u;
        if (read_monotonic_timestamp_ns(&start_ns) != 0) {
            return -1;
        }
        const uint64_t pass_total = sum_in_order(element_values, access_order, element_count, pass_count);
        if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
            return -1;
        }
        if (pass_total != checksum * pass_count) {
            fprintf(stderr, "합계 불일치: 측정 코드 오류\n");
            return -1;
        }
        elapsed_samples_ns[repetition] = finish_ns - start_ns;
    }
    qsort(elapsed_samples_ns, REPETITION_COUNT, sizeof elapsed_samples_ns[0], compare_elapsed_ns);
    measurement->median_elapsed_ns = elapsed_samples_ns[REPETITION_COUNT / 2];
    measurement->checksum = checksum;
    return 0;
}

/* 배열 크기 하나에 대해 두 순서를 측정해 한 줄로 출력한다. 성공 시 0, 실패 시 -1. 할당한 메모리는 모든 경로에서 해제한다. */
static int compare_patterns_for_size(uint64_t array_size_kib)
{
    const size_t element_count = (size_t)(array_size_kib * BYTES_PER_KIB / sizeof(uint32_t));
    uint32_t *element_values = malloc(element_count * sizeof *element_values);
    uint32_t *access_order = malloc(element_count * sizeof *access_order);
    int status = -1;

    if (element_values == NULL || access_order == NULL) {
        fprintf(stderr, "%" PRIu64 " KiB 배열 2개를 할당하지 못했다\n", array_size_kib);
        goto release_buffers;
    }
    for (size_t i = 0u; i < element_count; ++i) {
        element_values[i] = (uint32_t)i;
        access_order[i] = (uint32_t)i;
    }

    const uint64_t pass_count = (MIN_ACCESSES_PER_MEASUREMENT + element_count - 1u) / element_count;
    const double access_total = (double)element_count * (double)pass_count;
    pattern_measurement sequential_measurement = {0u, 0u};
    pattern_measurement shuffled_measurement = {0u, 0u};

    if (measure_pattern(element_values, access_order, element_count, pass_count,
                        &sequential_measurement) != 0) {
        goto release_buffers;
    }
    shuffle_order(access_order, element_count);
    if (measure_pattern(element_values, access_order, element_count, pass_count,
                        &shuffled_measurement) != 0) {
        goto release_buffers;
    }

    const double sequential_ns_per_access = (double)sequential_measurement.median_elapsed_ns / access_total;
    const double shuffled_ns_per_access = (double)shuffled_measurement.median_elapsed_ns / access_total;
    printf("%10" PRIu64 " %12zu %16.3f %16.3f %8.2f   %s\n",
           array_size_kib, element_count, sequential_ns_per_access, shuffled_ns_per_access,
           shuffled_ns_per_access / sequential_ns_per_access,
           sequential_measurement.checksum == shuffled_measurement.checksum ? "일치" : "불일치");
    status = (sequential_measurement.checksum == shuffled_measurement.checksum) ? 0 : -1;

release_buffers:
    free(element_values);
    free(access_order);
    return status;
}

/* 성공 시 0. 숫자가 아니거나 1~MAX_ARRAY_SIZE_KIB 범위 밖이면 -1 (*array_size_kib는 바꾸지 않음). */
static int parse_size_kib(const char *size_text, uint64_t *array_size_kib)
{
    if (size_text[0] == '\0' || size_text[0] == '-' || size_text[0] == '+') {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const unsigned long long candidate = strtoull(size_text, &parse_end, 10);
    if (errno != 0 || parse_end == size_text || *parse_end != '\0' ||
        candidate == 0u || candidate > MAX_ARRAY_SIZE_KIB) {
        return -1;
    }
    *array_size_kib = (uint64_t)candidate;
    return 0;
}

int main(int argc, char *argv[])
{
    uint64_t sizes_kib[MAX_SIZE_COUNT];
    size_t size_count = 0u;

    if (argc == 1) {
        for (size_t i = 0u; i < sizeof DEFAULT_SIZES_KIB / sizeof DEFAULT_SIZES_KIB[0]; ++i) {
            sizes_kib[size_count++] = DEFAULT_SIZES_KIB[i];
        }
    } else if ((size_t)(argc - 1) > MAX_SIZE_COUNT) {
        fprintf(stderr, "배열 크기는 최대 %d개까지 줄 수 있다\n", MAX_SIZE_COUNT);
        return EXIT_FAILURE;
    } else {
        for (int i = 1; i < argc; ++i) {
            if (parse_size_kib(argv[i], &sizes_kib[size_count]) != 0) {
                fprintf(stderr, "배열 크기는 1~%" PRIu64 " KiB 정수여야 한다: %s\n",
                        MAX_ARRAY_SIZE_KIB, argv[i]);
                return EXIT_FAILURE;
            }
            size_count += 1u;
        }
    }

    printf("모든 크기에서 측정 1회당 최소 %" PRIu64 "회 읽기, warm-up 1회 + %d회 반복의 median\n",
           MIN_ACCESSES_PER_MEASUREMENT, REPETITION_COUNT);
    printf("%10s %12s %16s %16s %8s   %s\n", "size_KiB", "elements", "sequential_ns", "shuffled_ns",
           "ratio", "checksum");
    for (size_t i = 0u; i < size_count; ++i) {
        if (compare_patterns_for_size(sizes_kib[i]) != 0) {
            return EXIT_FAILURE;
        }
        fflush(stdout);
    }
    return EXIT_SUCCESS;
}
