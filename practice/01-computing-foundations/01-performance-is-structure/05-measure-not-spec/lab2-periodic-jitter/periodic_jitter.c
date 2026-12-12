/*
 * Lab 2: 정해진 주기로 깨어나는 작업은 얼마나 정확한가 (본문 03절 "센서 값을 1초마다 읽기", 05절, 08절).
 *
 * 센서를 주기적으로 읽는 프로그램처럼 period_us마다 깨어나 work_us만큼 일한다.
 * 깨어나야 할 시각(deadline)은 시작 시각 + k x period로 미리 정하고 clock_nanosleep(TIMER_ABSTIME)으로 기다린다.
 * 그래서 한 번 늦어도 오차가 다음 주기로 쌓이지 않는다.
 *   lateness      : 실제로 깨어난 시각 - deadline (작을수록 좋다)
 *   missed period : 일을 마쳤을 때 이미 다음 deadline이 지나 있어 건너뛴 주기 (센서 샘플 누락에 해당)
 * 결과는 평균이 아니라 분포(p50, p95, p99, max)로 출력한다.
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), Windows(MSYS2) 호스트. C11 + POSIX clock_nanosleep.
 * 사용법: periodic_jitter [period_us 1000~1000000] [duration_seconds 5~300] [work_us 0~period/2]
 *         (기본 10000 30 0: 100 Hz, 30초, 일 없음)
 */
#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const uint64_t NANOSECONDS_PER_MICROSECOND = 1000u;
static const uint64_t DEFAULT_PERIOD_US = 10000u;
static const uint64_t MIN_PERIOD_US = 1000u;
static const uint64_t MAX_PERIOD_US = 1000000u;
static const uint64_t DEFAULT_DURATION_SECONDS = 30u;
static const uint64_t MIN_DURATION_SECONDS = 5u;
static const uint64_t MAX_DURATION_SECONDS = 300u;

/* lateness 구간 경계(us). 마지막 구간은 그 이상 전부. */
static const uint64_t LATENESS_BUCKET_LIMITS_US[] = {50u, 100u, 500u, 1000u, 5000u};
enum { LATENESS_BUCKET_COUNT = sizeof LATENESS_BUCKET_LIMITS_US / sizeof LATENESS_BUCKET_LIMITS_US[0] + 1 };

static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

/* 절대 시각 deadline_ns(CLOCK_MONOTONIC 기준)까지 잠든다. 신호로 깨면 다시 잔다. 실패 시 -1. */
static int sleep_until(uint64_t deadline_ns)
{
    const struct timespec deadline = {(time_t)(deadline_ns / NANOSECONDS_PER_SECOND),
                                      (long)(deadline_ns % NANOSECONDS_PER_SECOND)};
    int sleep_error = 0;
    do {
        sleep_error = clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &deadline, NULL);
    } while (sleep_error == EINTR);
    return (sleep_error == 0) ? 0 : -1;
}

/* 센서 값 처리처럼 CPU를 work_ns만큼 사용한다. 실패 시 -1. */
static int spend_cpu_time(uint64_t work_ns)
{
    uint64_t start_ns = 0u;
    uint64_t now_ns = 0u;
    if (work_ns == 0u) {
        return 0;
    }
    if (read_monotonic_timestamp_ns(&start_ns) != 0) {
        return -1;
    }
    do {
        if (read_monotonic_timestamp_ns(&now_ns) != 0) {
            return -1;
        }
    } while (now_ns - start_ns < work_ns);
    return 0;
}

static int compare_u64(const void *left_pointer, const void *right_pointer)
{
    const uint64_t left_value = *(const uint64_t *)left_pointer;
    const uint64_t right_value = *(const uint64_t *)right_pointer;
    return (left_value > right_value) - (left_value < right_value);
}

/* 정렬된 배열의 nearest-rank 백분위수: ceil(percent/100 x count)번째 값. count는 1 이상. */
static uint64_t percentile_nearest_rank(const uint64_t *sorted_values, size_t count, unsigned percent)
{
    size_t rank = (count * percent + 99u) / 100u;
    if (rank == 0u) {
        rank = 1u;
    }
    return sorted_values[rank - 1u];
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

static void print_summary(uint64_t *lateness_ns, size_t cycle_count, uint64_t period_us, uint64_t missed_periods)
{
    size_t bucket_counts[LATENESS_BUCKET_COUNT] = {0};
    for (size_t i = 0u; i < cycle_count; ++i) {
        const uint64_t lateness_us = lateness_ns[i] / NANOSECONDS_PER_MICROSECOND;
        size_t bucket = LATENESS_BUCKET_COUNT - 1u;
        for (size_t limit = 0u; limit + 1u < LATENESS_BUCKET_COUNT; ++limit) {
            if (lateness_us < LATENESS_BUCKET_LIMITS_US[limit]) {
                bucket = limit;
                break;
            }
        }
        bucket_counts[bucket] += 1u;
    }
    qsort(lateness_ns, cycle_count, sizeof lateness_ns[0], compare_u64);
    printf("\n깨어난 주기 %zu개, 건너뛴 주기(누락) %" PRIu64 "개\n", cycle_count, missed_periods);
    printf("lateness (us): p50 %.1f  p95 %.1f  p99 %.1f  max %.1f   (주기 %" PRIu64 " us 대비 max %.1f%%)\n",
           (double)percentile_nearest_rank(lateness_ns, cycle_count, 50u) / 1000.0,
           (double)percentile_nearest_rank(lateness_ns, cycle_count, 95u) / 1000.0,
           (double)percentile_nearest_rank(lateness_ns, cycle_count, 99u) / 1000.0,
           (double)lateness_ns[cycle_count - 1u] / 1000.0, period_us,
           100.0 * (double)lateness_ns[cycle_count - 1u] / 1000.0 / (double)period_us);
    printf("lateness 구간별 횟수:\n");
    for (size_t bucket = 0u; bucket < LATENESS_BUCKET_COUNT; ++bucket) {
        if (bucket + 1u < LATENESS_BUCKET_COUNT) {
            printf("  < %5" PRIu64 " us : %zu\n", LATENESS_BUCKET_LIMITS_US[bucket], bucket_counts[bucket]);
        } else {
            printf("  >= %4" PRIu64 " us : %zu\n", LATENESS_BUCKET_LIMITS_US[bucket - 1u], bucket_counts[bucket]);
        }
    }
}

int main(int argc, char *argv[])
{
    uint64_t period_us = DEFAULT_PERIOD_US;
    uint64_t duration_seconds = DEFAULT_DURATION_SECONDS;
    uint64_t work_us = 0u;
    if (argc > 4 || (argc > 1 && parse_bounded_unsigned(argv[1], MIN_PERIOD_US, MAX_PERIOD_US, &period_us) != 0) ||
        (argc > 2 && parse_bounded_unsigned(argv[2], MIN_DURATION_SECONDS, MAX_DURATION_SECONDS, &duration_seconds) != 0) ||
        (argc > 3 && parse_bounded_unsigned(argv[3], 0u, period_us / 2u, &work_us) != 0)) {
        fprintf(stderr, "사용법: %s [period_us %" PRIu64 "~%" PRIu64 "] [duration_seconds %" PRIu64 "~%" PRIu64
                        "] [work_us 0~period/2]\n",
                argv[0], MIN_PERIOD_US, MAX_PERIOD_US, MIN_DURATION_SECONDS, MAX_DURATION_SECONDS);
        return EXIT_FAILURE;
    }

    const uint64_t period_ns = period_us * NANOSECONDS_PER_MICROSECOND;
    const uint64_t work_ns = work_us * NANOSECONDS_PER_MICROSECOND;
    const size_t planned_cycles = (size_t)(duration_seconds * NANOSECONDS_PER_SECOND / period_ns);
    uint64_t *lateness_ns = malloc(planned_cycles * sizeof *lateness_ns);
    if (lateness_ns == NULL) {
        fprintf(stderr, "기록 버퍼를 할당하지 못했다\n");
        return EXIT_FAILURE;
    }

    printf("주기 %" PRIu64 " us (%.1f Hz), %" PRIu64 "초, 주기마다 일 %" PRIu64 " us. 진행 중...\n", period_us,
           1e6 / (double)period_us, duration_seconds, work_us);
    fflush(stdout);

    uint64_t start_ns = 0u;
    if (read_monotonic_timestamp_ns(&start_ns) != 0) {
        free(lateness_ns);
        return EXIT_FAILURE;
    }
    const uint64_t finish_deadline_ns = start_ns + duration_seconds * NANOSECONDS_PER_SECOND;
    uint64_t deadline_ns = start_ns + period_ns;
    uint64_t missed_periods = 0u;
    size_t cycle_count = 0u;
    int status = EXIT_SUCCESS;

    while (cycle_count < planned_cycles && deadline_ns <= finish_deadline_ns) {
        uint64_t woke_ns = 0u;
        uint64_t done_ns = 0u;
        if (sleep_until(deadline_ns) != 0 || read_monotonic_timestamp_ns(&woke_ns) != 0 ||
            spend_cpu_time(work_ns) != 0 || read_monotonic_timestamp_ns(&done_ns) != 0) {
            fprintf(stderr, "시계 또는 대기 실패\n");
            status = EXIT_FAILURE;
            break;
        }
        lateness_ns[cycle_count] = (woke_ns > deadline_ns) ? woke_ns - deadline_ns : 0u;
        cycle_count += 1u;
        deadline_ns += period_ns;
        while (deadline_ns <= done_ns) { /* 이미 지나간 deadline은 건너뛴다: 그 주기의 샘플은 누락이다 */
            deadline_ns += period_ns;
            missed_periods += 1u;
        }
    }

    if (status == EXIT_SUCCESS && cycle_count > 0u) {
        print_summary(lateness_ns, cycle_count, period_us, missed_periods);
    }
    free(lateness_ns);
    return status;
}
