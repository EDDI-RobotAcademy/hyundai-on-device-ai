/*
 * Lab 3: 코어가 많으면 얼마나 빨라지는가 (본문 03절 "코어가 많으면", 09절 ① 메모리 대역폭).
 *
 * 같은 양의 일을 스레드 1, 2, ..., max_threads개로 나눠 처리하고 시간을 잰다.
 *   compute: 원소마다 정수 해시를 계산해 더한다. 메모리를 거의 쓰지 않는 계산 중심 작업.
 *   memory : 256 MiB 배열을 읽어 더한다. 캐시에 들어가지 않으므로 RAM 대역폭 중심 작업.
 * serial_percent: 전체 일 중 이 비율은 main 스레드 혼자 먼저 처리한다(병렬화할 수 없는 부분).
 * 측정한 속도 향상(speedup)을 암달의 법칙 예측 1 / (s + (1 - s) / N)과 나란히 출력한다.
 *
 * 동기화 계약: 각 스레드는 자기 구간만 읽고 결과를 자기 worker_assignment에만 쓴다.
 * main은 모든 스레드를 join한 뒤에만 결과를 읽는다. 공유 배열은 측정 중 읽기 전용이다.
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), Windows(MSYS2) 호스트. C11 + POSIX threads, clock_gettime.
 * 사용법: core_scaling [compute|memory] [max_threads 1~16] [serial_percent 0~90]   (기본 compute 4 0)
 */
#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { MAX_THREAD_COUNT = 16, REPETITION_COUNT = 3 };

static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const size_t COMPUTE_ELEMENT_COUNT = (size_t)1u << 27;        /* 해시 1억 3천만 회 */
static const size_t MEMORY_ELEMENT_COUNT = ((size_t)256u << 20) / sizeof(uint64_t); /* 256 MiB */
static const uint64_t MEMORY_PASS_COUNT = 2u;
static const uint64_t DEFAULT_MAX_THREADS = 4u;
static const uint64_t MAX_SERIAL_PERCENT = 90u;

typedef enum { WORKLOAD_COMPUTE, WORKLOAD_MEMORY } workload_kind;

typedef struct {
    workload_kind workload;
    const uint64_t *array_values; /* memory 작업에서만 사용 */
    size_t begin_position;
    size_t end_position;
    uint64_t partial_sum; /* 스레드가 쓰고, join 뒤 main이 읽는다 */
} worker_assignment;

static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

/* splitmix64의 마무리 단계: 입력 비트를 고르게 섞는 정수 해시. 원소마다 독립이므로 나눠 계산해도 합이 같다. */
static uint64_t mix_bits(uint64_t input_value)
{
    uint64_t mixed = input_value + 0x9E3779B97F4A7C15u;
    mixed = (mixed ^ (mixed >> 30)) * 0xBF58476D1CE4E5B9u;
    mixed = (mixed ^ (mixed >> 27)) * 0x94D049BB133111EBu;
    return mixed ^ (mixed >> 31);
}

static uint64_t sum_range(const worker_assignment *assignment)
{
    uint64_t running_total = 0u;
    if (assignment->workload == WORKLOAD_COMPUTE) {
        for (size_t i = assignment->begin_position; i < assignment->end_position; ++i) {
            running_total += mix_bits((uint64_t)i);
        }
        return running_total;
    }
    for (uint64_t pass = 0u; pass < MEMORY_PASS_COUNT; ++pass) {
        for (size_t i = assignment->begin_position; i < assignment->end_position; ++i) {
            running_total += assignment->array_values[i];
        }
    }
    return running_total;
}

static void *run_assignment(void *assignment_pointer)
{
    worker_assignment *assignment = assignment_pointer;
    assignment->partial_sum = sum_range(assignment);
    return NULL;
}

/*
 * 직렬 구간 [0, serial_end)를 main이 처리한 뒤, 나머지를 thread_count개 스레드가 나눠 처리한다.
 * 성공 시 0과 경과 시간·합계, 실패 시 -1. 스레드 생성에 실패해도 이미 만든 스레드는 모두 join한다.
 */
static int run_once(workload_kind workload, const uint64_t *array_values, size_t element_count,
                    size_t serial_end, size_t thread_count, uint64_t *elapsed_ns, uint64_t *total_sum)
{
    worker_assignment assignments[MAX_THREAD_COUNT];
    pthread_t workers[MAX_THREAD_COUNT];
    uint64_t start_ns = 0u;
    uint64_t finish_ns = 0u;
    if (read_monotonic_timestamp_ns(&start_ns) != 0) {
        return -1;
    }

    const worker_assignment serial_part = {workload, array_values, 0u, serial_end, 0u};
    const uint64_t serial_sum = sum_range(&serial_part);

    const size_t parallel_count = element_count - serial_end;
    size_t created_count = 0u;
    int status = 0;
    for (size_t i = 0u; i < thread_count; ++i) {
        const size_t begin_position = serial_end + parallel_count * i / thread_count;
        const size_t end_position = serial_end + parallel_count * (i + 1u) / thread_count;
        assignments[i] = (worker_assignment){workload, array_values, begin_position, end_position, 0u};
        const int create_error = pthread_create(&workers[i], NULL, run_assignment, &assignments[i]);
        if (create_error != 0) {
            fprintf(stderr, "스레드 생성 실패: %s\n", strerror(create_error));
            status = -1;
            break;
        }
        created_count += 1u;
    }
    uint64_t parallel_sum = 0u;
    for (size_t i = 0u; i < created_count; ++i) {
        const int join_error = pthread_join(workers[i], NULL);
        if (join_error != 0) {
            fprintf(stderr, "스레드 join 실패: %s\n", strerror(join_error));
            status = -1;
            continue;
        }
        parallel_sum += assignments[i].partial_sum;
    }
    if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
        status = -1;
    }
    if (status != 0) {
        return -1;
    }
    *elapsed_ns = finish_ns - start_ns;
    *total_sum = serial_sum + parallel_sum;
    return 0;
}

static int compare_u64(const void *left_pointer, const void *right_pointer)
{
    const uint64_t left_value = *(const uint64_t *)left_pointer;
    const uint64_t right_value = *(const uint64_t *)right_pointer;
    return (left_value > right_value) - (left_value < right_value);
}

static int measure_median(workload_kind workload, const uint64_t *array_values, size_t element_count,
                          size_t serial_end, size_t thread_count, uint64_t *median_ns, uint64_t *total_sum)
{
    uint64_t samples_ns[REPETITION_COUNT];
    for (size_t repetition = 0u; repetition < REPETITION_COUNT; ++repetition) {
        if (run_once(workload, array_values, element_count, serial_end, thread_count, &samples_ns[repetition],
                     total_sum) != 0) {
            return -1;
        }
    }
    qsort(samples_ns, REPETITION_COUNT, sizeof samples_ns[0], compare_u64);
    *median_ns = samples_ns[REPETITION_COUNT / 2];
    return 0;
}

static int parse_bounded_unsigned(const char *number_text, uint64_t minimum, uint64_t maximum,
                                  uint64_t *parsed_number)
{
    if (number_text[0] == '\0' || number_text[0] == '-' || number_text[0] == '+') {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const unsigned long long candidate = strtoull(number_text, &parse_end, 10);
    if (errno != 0 || parse_end == number_text || *parse_end != '\0' || candidate < minimum ||
        candidate > maximum) {
        return -1;
    }
    *parsed_number = (uint64_t)candidate;
    return 0;
}

static int parse_workload(const char *workload_text, workload_kind *workload)
{
    if (strcmp(workload_text, "compute") == 0) {
        *workload = WORKLOAD_COMPUTE;
        return 0;
    }
    if (strcmp(workload_text, "memory") == 0) {
        *workload = WORKLOAD_MEMORY;
        return 0;
    }
    return -1;
}

int main(int argc, char *argv[])
{
    workload_kind workload = WORKLOAD_COMPUTE;
    uint64_t max_threads = DEFAULT_MAX_THREADS;
    uint64_t serial_percent = 0u;
    if (argc > 4 || (argc > 1 && parse_workload(argv[1], &workload) != 0) ||
        (argc > 2 && parse_bounded_unsigned(argv[2], 1u, MAX_THREAD_COUNT, &max_threads) != 0) ||
        (argc > 3 && parse_bounded_unsigned(argv[3], 0u, MAX_SERIAL_PERCENT, &serial_percent) != 0)) {
        fprintf(stderr, "사용법: %s [compute|memory] [max_threads 1~%d] [serial_percent 0~%" PRIu64 "]\n",
                argv[0], MAX_THREAD_COUNT, MAX_SERIAL_PERCENT);
        return EXIT_FAILURE;
    }

    const size_t element_count = (workload == WORKLOAD_COMPUTE) ? COMPUTE_ELEMENT_COUNT : MEMORY_ELEMENT_COUNT;
    uint64_t *array_values = NULL;
    if (workload == WORKLOAD_MEMORY) {
        array_values = malloc(element_count * sizeof *array_values);
        if (array_values == NULL) {
            fprintf(stderr, "256 MiB 배열을 할당하지 못했다\n");
            return EXIT_FAILURE;
        }
        for (size_t i = 0u; i < element_count; ++i) {
            array_values[i] = (uint64_t)i;
        }
    }
    const size_t serial_end = (size_t)((uint64_t)element_count * serial_percent / 100u);
    const double serial_fraction = (double)serial_percent / 100.0;

    printf("작업: %s, 직렬 비율 %" PRIu64 "%%, warm-up 1회 + %d회의 median\n",
           workload == WORKLOAD_COMPUTE ? "compute (정수 해시)" : "memory (256 MiB 읽기)", serial_percent,
           REPETITION_COUNT);
    printf("%8s %12s %10s %10s %12s   %s\n", "threads", "elapsed_ms", "speedup", "amdahl", "efficiency",
           "checksum");

    int status = EXIT_SUCCESS;
    uint64_t single_thread_ns = 0u;
    uint64_t reference_sum = 0u;
    uint64_t warm_up_ns = 0u;
    if (run_once(workload, array_values, element_count, serial_end, 1u, &warm_up_ns, &reference_sum) != 0) {
        status = EXIT_FAILURE;
    }
    for (size_t thread_count = 1u; status == EXIT_SUCCESS && thread_count <= max_threads; ++thread_count) {
        uint64_t median_ns = 0u;
        uint64_t total_sum = 0u;
        if (measure_median(workload, array_values, element_count, serial_end, thread_count, &median_ns,
                           &total_sum) != 0) {
            status = EXIT_FAILURE;
            break;
        }
        if (thread_count == 1u) {
            single_thread_ns = median_ns;
        }
        const double speedup = (double)single_thread_ns / (double)median_ns;
        const double amdahl_speedup = 1.0 / (serial_fraction + (1.0 - serial_fraction) / (double)thread_count);
        const int is_sum_consistent = total_sum == reference_sum;
        printf("%8zu %12.1f %10.2f %10.2f %11.0f%%   %s\n", thread_count, (double)median_ns / 1e6, speedup,
               amdahl_speedup, 100.0 * speedup / (double)thread_count, is_sum_consistent ? "일치" : "불일치");
        fflush(stdout);
        if (!is_sum_consistent) {
            status = EXIT_FAILURE;
        }
    }
    free(array_values);
    return status;
}
