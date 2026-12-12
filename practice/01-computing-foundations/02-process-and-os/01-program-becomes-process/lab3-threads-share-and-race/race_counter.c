/*
 * Lab 3-B: 같은 변수를 여러 스레드가 고치면 (본문 17, 18절).
 *
 * thread_count개 스레드가 각자 increments_per_thread번 공유 카운터를 1씩 올린다. 기대값 = 둘의 곱.
 *   unsafe : **일부러 틀린 구현 (교육용, 실제 코드에 쓰지 않는다).** 동기화 없이 읽고-더하고-쓴다.
 *            C11에서 이것은 데이터 경쟁이며 정의되지 않은 동작이다. 결과를 예측할 수 없고 매번 달라질 수 있다.
 *            volatile은 컴파일러가 반복문을 한 번의 덧셈으로 줄이지 못하게 해 "읽기-쓰기"를 눈에 보이게 할 뿐,
 *            동기화 수단이 아니다.
 *   mutex  : pthread_mutex로 증가 한 번마다 잠근다. 정확하지만 잠금 비용이 든다
 *   atomic : C11 atomic_fetch_add. 정확하고 보통 mutex보다 싸다
 * 각 방식의 결과값, 잃어버린 증가 수, 걸린 시간을 출력한다.
 *
 * 사용법: race_counter [unsafe|mutex|atomic|all] [thread_count 2~8] [increments_per_thread 1000~20000000]
 *         (기본 all 4 1000000)
 */
#if !defined(_WIN32)
#define _POSIX_C_SOURCE 200809L
#endif

#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { MIN_THREADS = 2, MAX_THREADS = 8, DEFAULT_THREADS = 4 };
static const long long MIN_INCREMENTS = 1000;
static const long long MAX_INCREMENTS = 20000000;
static const long long DEFAULT_INCREMENTS = 1000000;
static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;

typedef enum { UPDATE_UNSAFE, UPDATE_MUTEX, UPDATE_ATOMIC, UPDATE_KIND_COUNT } update_kind;
static const char *const UPDATE_KIND_NAMES[UPDATE_KIND_COUNT] = {"unsafe", "mutex", "atomic"};

/* 공유 카운터. 방식마다 하나씩, 실행 전에 0으로 되돌린다. */
static volatile long long unsafe_counter; /* 교육용 결함: 동기화되지 않은 공유 변수 */
static long long mutex_counter;
static pthread_mutex_t counter_mutex = PTHREAD_MUTEX_INITIALIZER;
static _Atomic long long atomic_counter;

typedef struct {
    update_kind kind;
    long long increments;
    int lock_failed;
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

static void *increment_shared_counter(void *assignment_pointer)
{
    worker_assignment *assignment = assignment_pointer;
    for (long long i = 0; i < assignment->increments; ++i) {
        switch (assignment->kind) {
        case UPDATE_UNSAFE:
            unsafe_counter = unsafe_counter + 1; /* 읽기, 더하기, 쓰기 사이에 다른 스레드가 끼어들 수 있다 */
            break;
        case UPDATE_MUTEX:
            if (pthread_mutex_lock(&counter_mutex) != 0) {
                assignment->lock_failed = 1;
                return NULL;
            }
            mutex_counter += 1;
            pthread_mutex_unlock(&counter_mutex);
            break;
        case UPDATE_ATOMIC:
            atomic_fetch_add_explicit(&atomic_counter, 1, memory_order_relaxed);
            break;
        case UPDATE_KIND_COUNT:
            return NULL;
        }
    }
    return NULL;
}

static long long read_counter(update_kind kind)
{
    switch (kind) {
    case UPDATE_UNSAFE:
        return unsafe_counter;
    case UPDATE_MUTEX:
        return mutex_counter;
    case UPDATE_ATOMIC:
        return atomic_load(&atomic_counter);
    case UPDATE_KIND_COUNT:
        break;
    }
    return -1;
}

static void reset_counters(void)
{
    unsafe_counter = 0;
    mutex_counter = 0;
    atomic_store(&atomic_counter, 0);
}

/* 한 방식으로 실행하고 결과를 출력한다. 스레드 생성·시계 실패 시 -1. */
static int run_update_kind(update_kind kind, int thread_count, long long increments)
{
    pthread_t workers[MAX_THREADS];
    worker_assignment assignments[MAX_THREADS];
    uint64_t start_ns = 0u;
    uint64_t finish_ns = 0u;
    int created_count = 0;
    int status = 0;

    reset_counters();
    if (read_monotonic_timestamp_ns(&start_ns) != 0) {
        return -1;
    }
    for (int i = 0; i < thread_count; ++i) {
        assignments[i] = (worker_assignment){.kind = kind, .increments = increments, .lock_failed = 0};
        if (pthread_create(&workers[i], NULL, increment_shared_counter, &assignments[i]) != 0) {
            fprintf(stderr, "스레드 생성 실패\n");
            status = -1;
            break;
        }
        created_count += 1;
    }
    for (int i = 0; i < created_count; ++i) {
        pthread_join(workers[i], NULL);
        if (assignments[i].lock_failed) {
            status = -1;
        }
    }
    if (status != 0 || read_monotonic_timestamp_ns(&finish_ns) != 0) {
        return -1;
    }

    const long long expected = (long long)thread_count * increments;
    const long long actual = read_counter(kind);
    printf("%-7s 기대 %12lld  실제 %12lld  잃어버린 증가 %12lld (%5.1f%%)  %9.1f ms  %s\n", UPDATE_KIND_NAMES[kind],
           expected, actual, expected - actual, 100.0 * (double)(expected - actual) / (double)expected,
           (double)(finish_ns - start_ns) / 1e6, actual == expected ? "일치" : "불일치");
    return 0;
}

static int parse_bounded_long_long(const char *number_text, long long minimum, long long maximum,
                                   long long *parsed_number)
{
    if (number_text[0] == '\0') {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const long long candidate = strtoll(number_text, &parse_end, 10);
    if (errno != 0 || parse_end == number_text || *parse_end != '\0' || candidate < minimum ||
        candidate > maximum) {
        return -1;
    }
    *parsed_number = candidate;
    return 0;
}

int main(int argc, char *argv[])
{
    int first_kind = UPDATE_UNSAFE;
    int last_kind = UPDATE_ATOMIC;
    long long thread_count = DEFAULT_THREADS;
    long long increments = DEFAULT_INCREMENTS;
    int arguments_valid = argc <= 4;
    if (arguments_valid && argc > 1 && strcmp(argv[1], "all") != 0) {
        arguments_valid = 0;
        for (int kind = 0; kind < UPDATE_KIND_COUNT; ++kind) {
            if (strcmp(argv[1], UPDATE_KIND_NAMES[kind]) == 0) {
                first_kind = kind;
                last_kind = kind;
                arguments_valid = 1;
            }
        }
    }
    if (!arguments_valid ||
        (argc > 2 && parse_bounded_long_long(argv[2], MIN_THREADS, MAX_THREADS, &thread_count) != 0) ||
        (argc > 3 && parse_bounded_long_long(argv[3], MIN_INCREMENTS, MAX_INCREMENTS, &increments) != 0)) {
        fprintf(stderr, "사용법: %s [unsafe|mutex|atomic|all] [thread_count %d~%d] [increments_per_thread %lld~%lld]\n",
                argv[0], MIN_THREADS, MAX_THREADS, MIN_INCREMENTS, MAX_INCREMENTS);
        return EXIT_FAILURE;
    }

    printf("스레드 %lld개 × 스레드당 %lld번 증가\n", thread_count, increments);
    for (int kind = first_kind; kind <= last_kind; ++kind) {
        if (run_update_kind((update_kind)kind, (int)thread_count, increments) != 0) {
            return EXIT_FAILURE;
        }
    }
    return EXIT_SUCCESS;
}
