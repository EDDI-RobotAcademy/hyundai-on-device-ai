/*
 * Lab 3-A: 스레드가 실제로 CPU를 얼마씩 받는지 본다 (본문 05~07, 12절).
 *
 * 스레드 N개가 duration_ms 동안 계속 시계만 읽는다(계산만 하는 CPU-bound 작업).
 * 이웃한 두 번의 시계 읽기 사이가 gap_threshold_us보다 벌어지면 "그 사이 CPU를 빼앗겼다"고 본다.
 *   실행 구간: 빼앗기지 않고 연속으로 달린 시간 (≈ 이 조건에서 받은 시간 조각)
 *   공백     : 빼앗겨 있던 시간 (그동안 다른 스레드가 달렸다)
 *
 * pin  : 프로세스 전체를 CPU 하나에 고정한다 → N개 스레드가 한 코어를 번갈아 쓴다 (기본)
 * free : 운영체제가 코어를 고른다 → 코어가 충분하면 공백이 거의 없다
 *
 * 공백에는 인터럽트 처리처럼 짧은 중단도 섞인다. 문턱값보다 짧은 중단은 세지 않는다.
 * 이것은 관찰 도구이지 스케줄러 설정값을 읽는 도구가 아니다: 결과는 커널, 부하, 전원 상태에 따라 달라진다.
 *
 * 사용법: time_slice_observer [thread_count 1~8] [duration_ms 200~10000] [gap_threshold_us 20~10000] [pin|free]
 *         (기본 3 2000 200 pin)
 */
#if defined(__linux__)
#define _GNU_SOURCE /* sched_setaffinity, CPU_SET */
#elif !defined(_WIN32)
#define _POSIX_C_SOURCE 200809L
#endif

#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

enum { MAX_THREADS = 8, DEFAULT_THREADS = 3, MAX_SEGMENTS = 16384 };
static const long MIN_DURATION_MS = 200;
static const long MAX_DURATION_MS = 10000;
static const long DEFAULT_DURATION_MS = 2000;
static const long MIN_GAP_US = 20;
static const long MAX_GAP_US = 10000;
static const long DEFAULT_GAP_US = 200;
static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const uint64_t NANOSECONDS_PER_MICROSECOND = 1000u;
static const double NANOSECONDS_PER_MILLISECOND = 1e6;

typedef struct {
    int thread_number;
    uint64_t deadline_ns;
    uint64_t gap_threshold_ns;
    uint64_t *run_segments_ns; /* MAX_SEGMENTS칸. 이 스레드만 쓴다 */
    uint64_t *gaps_ns;         /* MAX_SEGMENTS칸. 이 스레드만 쓴다 */
    size_t run_segment_count;
    size_t gap_count;
    size_t dropped_count; /* 칸이 모자라 기록하지 못한 구간 수 */
    uint64_t run_total_ns;
    uint64_t gap_total_ns;
    int clock_failed;
} slice_recorder;

static atomic_int start_signal;

static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

static void record_interval(uint64_t *intervals, size_t *count, size_t *dropped_count, uint64_t interval_ns)
{
    if (*count < MAX_SEGMENTS) {
        intervals[*count] = interval_ns;
        *count += 1;
    } else {
        *dropped_count += 1;
    }
}

static void *observe_time_slices(void *recorder_pointer)
{
    slice_recorder *recorder = recorder_pointer;
    while (atomic_load_explicit(&start_signal, memory_order_acquire) == 0) {
        sched_yield();
    }
    uint64_t previous_ns = 0;
    if (read_monotonic_timestamp_ns(&previous_ns) != 0) {
        recorder->clock_failed = 1;
        return NULL;
    }
    uint64_t segment_start_ns = previous_ns;
    while (previous_ns < recorder->deadline_ns) {
        uint64_t now_ns = 0;
        if (read_monotonic_timestamp_ns(&now_ns) != 0) {
            recorder->clock_failed = 1;
            return NULL;
        }
        const uint64_t step_ns = now_ns - previous_ns;
        if (step_ns > recorder->gap_threshold_ns) {
            const uint64_t run_ns = previous_ns - segment_start_ns;
            record_interval(recorder->run_segments_ns, &recorder->run_segment_count, &recorder->dropped_count, run_ns);
            record_interval(recorder->gaps_ns, &recorder->gap_count, &recorder->dropped_count, step_ns);
            recorder->run_total_ns += run_ns;
            recorder->gap_total_ns += step_ns;
            segment_start_ns = now_ns;
        }
        previous_ns = now_ns;
    }
    const uint64_t final_run_ns = previous_ns - segment_start_ns;
    record_interval(recorder->run_segments_ns, &recorder->run_segment_count, &recorder->dropped_count, final_run_ns);
    recorder->run_total_ns += final_run_ns;
    return NULL;
}

static int compare_u64(const void *left, const void *right)
{
    const uint64_t left_value = *(const uint64_t *)left;
    const uint64_t right_value = *(const uint64_t *)right;
    return (left_value > right_value) - (left_value < right_value);
}

/* 정렬된 배열의 nearest-rank 백분위수. count가 0이면 0. */
static uint64_t percentile_of_sorted(const uint64_t *sorted_values, size_t count, unsigned percent)
{
    if (count == 0u) {
        return 0u;
    }
    size_t rank = (count * percent + 99u) / 100u;
    if (rank == 0u) {
        rank = 1u;
    }
    return sorted_values[rank - 1u];
}

/* 프로세스 전체를 지금 허용된 CPU 중 번호가 가장 작은 하나에 고정한다. 성공하면 CPU 번호, 실패하면 -1. */
static int pin_process_to_one_cpu(void)
{
#if defined(__linux__)
    cpu_set_t allowed;
    CPU_ZERO(&allowed);
    if (sched_getaffinity(0, sizeof allowed, &allowed) != 0) {
        return -1;
    }
    for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) {
        if (CPU_ISSET(cpu, &allowed)) {
            cpu_set_t single;
            CPU_ZERO(&single);
            CPU_SET(cpu, &single);
            return sched_setaffinity(0, sizeof single, &single) == 0 ? cpu : -1;
        }
    }
    return -1;
#elif defined(_WIN32)
    DWORD_PTR process_mask = 0;
    DWORD_PTR system_mask = 0;
    if (!GetProcessAffinityMask(GetCurrentProcess(), &process_mask, &system_mask) || process_mask == 0) {
        return -1;
    }
    const DWORD_PTR lowest_bit = process_mask & (~process_mask + 1u);
    if (!SetProcessAffinityMask(GetCurrentProcess(), lowest_bit)) {
        return -1;
    }
    int cpu = 0;
    for (DWORD_PTR remaining = lowest_bit; remaining > 1u; remaining >>= 1u) {
        cpu += 1;
    }
    return cpu;
#else
    return -1;
#endif
}

static int parse_bounded_long(const char *number_text, long minimum, long maximum, long *parsed_number)
{
    if (number_text[0] == '\0') {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const long candidate = strtol(number_text, &parse_end, 10);
    if (errno != 0 || parse_end == number_text || *parse_end != '\0' || candidate < minimum ||
        candidate > maximum) {
        return -1;
    }
    *parsed_number = candidate;
    return 0;
}

static void print_recorder(slice_recorder *recorder)
{
    qsort(recorder->run_segments_ns, recorder->run_segment_count, sizeof *recorder->run_segments_ns, compare_u64);
    qsort(recorder->gaps_ns, recorder->gap_count, sizeof *recorder->gaps_ns, compare_u64);
    const uint64_t observed_ns = recorder->run_total_ns + recorder->gap_total_ns;
    printf("스레드 %d  실행 %7.1f ms  공백 %7.1f ms  몫 %5.1f%%  빼앗김 %5zu회  "
           "실행 구간 중앙값 %7.3f ms (p95 %7.3f)  공백 중앙값 %7.3f ms%s\n",
           recorder->thread_number, (double)recorder->run_total_ns / NANOSECONDS_PER_MILLISECOND,
           (double)recorder->gap_total_ns / NANOSECONDS_PER_MILLISECOND,
           observed_ns > 0u ? 100.0 * (double)recorder->run_total_ns / (double)observed_ns : 0.0, recorder->gap_count,
           (double)percentile_of_sorted(recorder->run_segments_ns, recorder->run_segment_count, 50u) /
               NANOSECONDS_PER_MILLISECOND,
           (double)percentile_of_sorted(recorder->run_segments_ns, recorder->run_segment_count, 95u) /
               NANOSECONDS_PER_MILLISECOND,
           (double)percentile_of_sorted(recorder->gaps_ns, recorder->gap_count, 50u) / NANOSECONDS_PER_MILLISECOND,
           recorder->dropped_count > 0u ? "  (일부 구간 기록 생략)" : "");
}

int main(int argc, char *argv[])
{
    long thread_count = DEFAULT_THREADS;
    long duration_ms = DEFAULT_DURATION_MS;
    long gap_threshold_us = DEFAULT_GAP_US;
    int pin_requested = 1;
    if (argc > 5 || (argc > 1 && parse_bounded_long(argv[1], 1, MAX_THREADS, &thread_count) != 0) ||
        (argc > 2 && parse_bounded_long(argv[2], MIN_DURATION_MS, MAX_DURATION_MS, &duration_ms) != 0) ||
        (argc > 3 && parse_bounded_long(argv[3], MIN_GAP_US, MAX_GAP_US, &gap_threshold_us) != 0) ||
        (argc > 4 && strcmp(argv[4], "pin") != 0 && strcmp(argv[4], "free") != 0)) {
        fprintf(stderr, "사용법: %s [thread_count 1~%d] [duration_ms %ld~%ld] [gap_threshold_us %ld~%ld] [pin|free]\n",
                argv[0], MAX_THREADS, MIN_DURATION_MS, MAX_DURATION_MS, MIN_GAP_US, MAX_GAP_US);
        return EXIT_FAILURE;
    }
    if (argc > 4) {
        pin_requested = strcmp(argv[4], "pin") == 0;
    }

    if (pin_requested) {
        const int pinned_cpu = pin_process_to_one_cpu();
        if (pinned_cpu < 0) {
            fprintf(stderr, "CPU 고정 실패 (이 OS에서 지원하지 않거나 권한 없음). free로 다시 실행한다\n");
            return EXIT_FAILURE;
        }
        printf("배치: CPU %d 하나에 고정, 스레드 %ld개\n", pinned_cpu, thread_count);
    } else {
        printf("배치: 운영체제가 선택, 스레드 %ld개\n", thread_count);
    }
    printf("측정 %ld ms, 문턱값 %ld µs\n\n", duration_ms, gap_threshold_us);

    slice_recorder recorders[MAX_THREADS];
    pthread_t workers[MAX_THREADS];
    memset(recorders, 0, sizeof recorders);
    int status = EXIT_SUCCESS;
    for (int i = 0; i < (int)thread_count; ++i) {
        recorders[i].run_segments_ns = calloc(MAX_SEGMENTS, sizeof *recorders[i].run_segments_ns);
        recorders[i].gaps_ns = calloc(MAX_SEGMENTS, sizeof *recorders[i].gaps_ns);
        if (recorders[i].run_segments_ns == NULL || recorders[i].gaps_ns == NULL) {
            fprintf(stderr, "메모리 할당 실패\n");
            status = EXIT_FAILURE;
        }
    }

    int created_count = 0;
    atomic_init(&start_signal, 0);
    for (int i = 0; status == EXIT_SUCCESS && i < (int)thread_count; ++i) {
        recorders[i].thread_number = i + 1;
        recorders[i].gap_threshold_ns = (uint64_t)gap_threshold_us * NANOSECONDS_PER_MICROSECOND;
        if (pthread_create(&workers[i], NULL, observe_time_slices, &recorders[i]) != 0) {
            fprintf(stderr, "스레드 생성 실패\n");
            status = EXIT_FAILURE;
            break;
        }
        created_count += 1;
    }
    /* 모든 스레드를 만든 뒤 마감 시각을 정한다. 스레드는 start_signal을 acquire로 확인한 뒤에만
       deadline_ns를 읽으므로, release 저장 앞의 쓰기가 보인다. 생성에 실패해도 만든 스레드는 끝나게 한다. */
    uint64_t start_ns = 0;
    if (read_monotonic_timestamp_ns(&start_ns) != 0) {
        status = EXIT_FAILURE; /* deadline 0 → 스레드는 바로 끝난다 */
    }
    for (int i = 0; i < created_count; ++i) {
        recorders[i].deadline_ns = status == EXIT_SUCCESS ? start_ns + (uint64_t)duration_ms * 1000000u : 0u;
    }
    atomic_store_explicit(&start_signal, 1, memory_order_release);
    for (int i = 0; i < created_count; ++i) {
        pthread_join(workers[i], NULL);
    }

    if (status == EXIT_SUCCESS) {
        for (int i = 0; i < created_count; ++i) {
            if (recorders[i].clock_failed) {
                fprintf(stderr, "시계 읽기 실패\n");
                status = EXIT_FAILURE;
                break;
            }
            print_recorder(&recorders[i]);
        }
    }
    for (int i = 0; i < (int)thread_count; ++i) {
        free(recorders[i].run_segments_ns);
        free(recorders[i].gaps_ns);
    }
    return status;
}
