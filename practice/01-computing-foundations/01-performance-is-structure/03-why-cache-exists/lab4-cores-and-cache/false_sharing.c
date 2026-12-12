/*
 * Lab 4: 여러 코어가 같은 캐시 라인을 쓰면 무슨 일이 생기는가 (본문 12절, 15절).
 *
 * 스레드마다 카운터를 increment_count번 1씩 증가시킨다. 세 가지 배치를 비교한다.
 *   shared_counter : 모든 스레드가 카운터 하나를 함께 증가시킨다 (진짜 공유).
 *   packed_counters: 스레드마다 자기 카운터가 있지만, 카운터들이 8 B씩 붙어 있어 같은 캐시 라인에 들어간다.
 *                    서로 다른 변수인데도 캐시 일관성 때문에 라인이 코어 사이를 오간다 (false sharing).
 *   padded_counters: 스레드마다 자기 카운터가 있고, 카운터마다 128 B 간격을 둬 서로 다른 캐시 라인에 놓는다.
 *                    (64 B가 아니라 128 B인 이유: 인접한 두 라인을 함께 가져오는 CPU가 있어서다. README 참고)
 *
 * 동기화 계약:
 *   - 카운터는 C11 _Atomic이며 relaxed 순서로 증가시킨다. 각 카운터의 최종값만 필요하고, 다른 메모리와의 순서는 필요 없다.
 *   - 모든 카운터는 main의 Stack에 있고 main이 모든 스레드를 join한 뒤에만 읽는다. join 이후에는 경쟁이 없다.
 *   - 시작 신호(start_signal)는 release/acquire로 전달해 모든 스레드가 최대한 동시에 출발하게 한다.
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), GCC/Clang, C11 + POSIX threads (-pthread).
 * 사용법: false_sharing [thread_count] [increment_count]   (기본 4, 20000000)
 */
#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdalign.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { MAX_THREAD_COUNT = 8, COUNTER_SEPARATION_BYTES = 128 };

static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const uint64_t DEFAULT_THREAD_COUNT = 4u;
static const uint64_t DEFAULT_INCREMENT_COUNT = 20000000u;
static const uint64_t MAX_INCREMENT_COUNT = 1000000000u;

typedef struct {
    alignas(COUNTER_SEPARATION_BYTES) _Atomic uint64_t counter;
} separated_counter;

typedef struct {
    alignas(COUNTER_SEPARATION_BYTES) _Atomic uint64_t counters[MAX_THREAD_COUNT];
} adjacent_counters;

typedef struct {
    _Atomic uint64_t *owned_counter;
    uint64_t increment_count;
    const atomic_bool *start_signal;
    atomic_uint *ready_thread_count;
} worker_assignment;

typedef enum { LAYOUT_SHARED, LAYOUT_PACKED, LAYOUT_PADDED } counter_layout;

static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

static void *increment_counter(void *assignment_pointer)
{
    const worker_assignment *assignment = assignment_pointer;
    atomic_fetch_add_explicit(assignment->ready_thread_count, 1u, memory_order_relaxed);
    while (!atomic_load_explicit(assignment->start_signal, memory_order_acquire)) {
        /* 시작 신호를 기다린다. 대기 시간은 측정 구간에 포함되지 않는다. */
    }
    for (uint64_t i = 0u; i < assignment->increment_count; ++i) {
        atomic_fetch_add_explicit(assignment->owned_counter, 1u, memory_order_relaxed);
    }
    return NULL;
}

/*
 * 배치 하나를 실행하고 경과 시간을 돌려준다. 성공 시 0, 실패 시 -1.
 * 스레드 생성에 실패해도 이미 만든 스레드는 시작 신호를 받고 끝까지 실행한 뒤 모두 join한다.
 */
static int run_layout(counter_layout layout, size_t thread_count, uint64_t increment_count,
                      uint64_t *elapsed_ns, bool *is_total_correct)
{
    _Atomic uint64_t shared_counter;
    adjacent_counters packed_counters;
    separated_counter padded_counters[MAX_THREAD_COUNT];
    worker_assignment assignments[MAX_THREAD_COUNT];
    pthread_t workers[MAX_THREAD_COUNT];
    atomic_bool start_signal;
    atomic_uint ready_thread_count;

    atomic_init(&shared_counter, 0u);
    atomic_init(&start_signal, false);
    atomic_init(&ready_thread_count, 0u);
    for (size_t i = 0u; i < MAX_THREAD_COUNT; ++i) {
        atomic_init(&packed_counters.counters[i], 0u);
        atomic_init(&padded_counters[i].counter, 0u);
    }

    size_t created_count = 0u;
    int status = 0;
    for (size_t i = 0u; i < thread_count; ++i) {
        _Atomic uint64_t *owned_counter = &shared_counter;
        if (layout == LAYOUT_PACKED) {
            owned_counter = &packed_counters.counters[i];
        } else if (layout == LAYOUT_PADDED) {
            owned_counter = &padded_counters[i].counter;
        }
        assignments[i] = (worker_assignment){owned_counter, increment_count, &start_signal, &ready_thread_count};
        const int create_error = pthread_create(&workers[i], NULL, increment_counter, &assignments[i]);
        if (create_error != 0) {
            fprintf(stderr, "스레드 생성 실패: %s\n", strerror(create_error));
            status = -1;
            break;
        }
        created_count += 1u;
    }

    while (atomic_load_explicit(&ready_thread_count, memory_order_relaxed) < created_count) {
        /* 만든 스레드가 모두 출발선에 설 때까지 기다린다. */
    }
    uint64_t start_ns = 0u;
    uint64_t finish_ns = 0u;
    if (read_monotonic_timestamp_ns(&start_ns) != 0) {
        status = -1;
    }
    atomic_store_explicit(&start_signal, true, memory_order_release);
    for (size_t i = 0u; i < created_count; ++i) {
        const int join_error = pthread_join(workers[i], NULL);
        if (join_error != 0) {
            fprintf(stderr, "스레드 join 실패: %s\n", strerror(join_error));
            status = -1;
        }
    }
    if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
        status = -1;
    }
    if (status != 0) {
        return -1;
    }

    /* join 이후: 모든 증가가 끝났으므로 최종값을 검증한다. */
    bool is_correct = true;
    if (layout == LAYOUT_SHARED) {
        is_correct = atomic_load(&shared_counter) == increment_count * thread_count;
    } else {
        for (size_t i = 0u; i < thread_count; ++i) {
            const uint64_t final_count = (layout == LAYOUT_PACKED) ? atomic_load(&packed_counters.counters[i])
                                                                   : atomic_load(&padded_counters[i].counter);
            is_correct = is_correct && (final_count == increment_count);
        }
    }
    *elapsed_ns = finish_ns - start_ns;
    *is_total_correct = is_correct;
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

int main(int argc, char *argv[])
{
    uint64_t thread_count = DEFAULT_THREAD_COUNT;
    uint64_t increment_count = DEFAULT_INCREMENT_COUNT;
    if (argc > 3 ||
        (argc > 1 && parse_bounded_unsigned(argv[1], 1u, MAX_THREAD_COUNT, &thread_count) != 0) ||
        (argc > 2 && parse_bounded_unsigned(argv[2], 1u, MAX_INCREMENT_COUNT, &increment_count) != 0)) {
        fprintf(stderr, "사용법: %s [thread_count 1~%d] [increment_count 1~%" PRIu64 "]\n", argv[0],
                MAX_THREAD_COUNT, MAX_INCREMENT_COUNT);
        return EXIT_FAILURE;
    }

    static const struct {
        counter_layout layout;
        const char *layout_name;
        const char *layout_description;
    } LAYOUTS[] = {
        {LAYOUT_SHARED, "shared_counter", "카운터 1개를 모두 함께 사용 (진짜 공유)"},
        {LAYOUT_PACKED, "packed_counters", "자기 카운터, 같은 캐시 라인 (false sharing)"},
        {LAYOUT_PADDED, "padded_counters", "자기 카운터, 128 B 간격 (공유 없음)"},
    };

    printf("스레드 %" PRIu64 "개, 스레드당 증가 %" PRIu64 "회, 카운터 간격: packed %zu B / padded %zu B\n",
           thread_count, increment_count, sizeof(_Atomic uint64_t), sizeof(separated_counter));
    printf("%-16s %12s %14s %8s   %s\n", "layout", "elapsed_ms", "ns_per_add", "total", "설명");

    for (size_t i = 0u; i < sizeof LAYOUTS / sizeof LAYOUTS[0]; ++i) {
        uint64_t elapsed_ns = 0u;
        bool is_total_correct = false;
        if (run_layout(LAYOUTS[i].layout, (size_t)thread_count, increment_count, &elapsed_ns,
                       &is_total_correct) != 0) {
            return EXIT_FAILURE;
        }
        const double total_adds = (double)thread_count * (double)increment_count;
        printf("%-16s %12.1f %14.3f %8s   %s\n", LAYOUTS[i].layout_name, (double)elapsed_ns / 1e6,
               (double)elapsed_ns / total_adds, is_total_correct ? "정확" : "오류",
               LAYOUTS[i].layout_description);
        fflush(stdout);
        if (!is_total_correct) {
            return EXIT_FAILURE;
        }
    }
    return EXIT_SUCCESS;
}
