/*
 * Lab 3-A: 스레드는 무엇을 공유하고 무엇을 따로 가지는가 (본문 05, 07, 08, 10, 12절).
 *
 * 메인 스레드와 작업 스레드 N개가 각자 다음을 기록한다.
 *   PID          : 같아야 한다 (같은 프로세스)
 *   TID          : 달라야 한다 (Linux: gettid, Windows: GetCurrentThreadId). pthread_t와는 다른 값이다
 *   전역 변수 주소: 같아야 한다 (데이터 영역 공유)
 *   힙 블록 주소  : 같아야 한다 (메인이 malloc한 블록을 함께 본다)
 *   지역 변수 주소: 달라야 한다 (스레드마다 자기 스택)
 *
 * 동기화: 각 스레드는 자기 thread_reports[i] 칸만 쓴 뒤 reported_thread_count를 release로 올린다.
 *         메인은 acquire로 모든 보고를 확인한 뒤에만 표를 읽는다. 결과는 join 후에도 유효하다.
 * hold_seconds 동안 스레드가 잠들어 있으므로 그 사이 다른 터미널에서 ps -L, /proc/<PID>/task를 볼 수 있다.
 *
 * 사용법: thread_anatomy [thread_count 1~8] [hold_seconds 0~60]   (기본 3 0)
 */
#if defined(__linux__)
#define _GNU_SOURCE /* syscall(SYS_gettid) */
#elif !defined(_WIN32)
#define _POSIX_C_SOURCE 200809L
#endif

#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <unistd.h>
#if defined(__linux__)
#include <sys/syscall.h>
#endif
#endif

enum { MAX_THREADS = 8, DEFAULT_THREADS = 3, MAX_HOLD_SECONDS = 60, HEAP_BLOCK_INTEGERS = 16 };

typedef struct {
    int report_index;
    long process_id;
    long thread_id;
    uintptr_t stack_local_address;
    uintptr_t global_address;
    uintptr_t heap_address;
} thread_report;

typedef struct {
    int report_index;
    long hold_seconds;
    int *shared_heap_block;
} thread_assignment;

static int program_global_value = 7;
static thread_report thread_reports[MAX_THREADS + 1]; /* 0번은 메인 스레드 */
static atomic_int reported_thread_count;

static long read_process_id(void)
{
#if defined(_WIN32)
    return (long)GetCurrentProcessId();
#else
    return (long)getpid();
#endif
}

/* 커널이 이 스레드에 붙인 숫자 ID. 지원하지 않는 OS에서는 -1. */
static long read_kernel_thread_id(void)
{
#if defined(_WIN32)
    return (long)GetCurrentThreadId();
#elif defined(__linux__)
    return (long)syscall(SYS_gettid);
#else
    return -1L;
#endif
}

static void sleep_seconds(long seconds)
{
    struct timespec remaining = {(time_t)seconds, 0};
    while (nanosleep(&remaining, &remaining) != 0 && errno == EINTR) {
    }
}

static void record_report(int report_index, const int *shared_heap_block)
{
    int stack_local_value = report_index; /* 이 스레드의 스택에 놓인다 */
    thread_reports[report_index] = (thread_report){
        .report_index = report_index,
        .process_id = read_process_id(),
        .thread_id = read_kernel_thread_id(),
        .stack_local_address = (uintptr_t)&stack_local_value,
        .global_address = (uintptr_t)&program_global_value,
        .heap_address = (uintptr_t)shared_heap_block,
    };
    atomic_fetch_add_explicit(&reported_thread_count, 1, memory_order_release);
}

static void *run_worker(void *assignment_pointer)
{
    const thread_assignment *assignment = assignment_pointer;
    record_report(assignment->report_index, assignment->shared_heap_block);
    if (assignment->hold_seconds > 0) {
        sleep_seconds(assignment->hold_seconds);
    }
    return NULL;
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

static void print_reports(int report_count)
{
    printf("\n%-8s %8s %8s %18s %18s %18s\n", "스레드", "PID", "TID", "전역 변수 주소", "힙 블록 주소",
           "지역 변수(스택) 주소");
    for (int i = 0; i < report_count; ++i) {
        const thread_report *report = &thread_reports[i];
        printf("%-8s %8ld %8ld %#18" PRIxPTR " %#18" PRIxPTR " %#18" PRIxPTR "\n", i == 0 ? "main" : "worker",
               report->process_id, report->thread_id, report->global_address, report->heap_address,
               report->stack_local_address);
    }
    int same_process = 1;
    int distinct_threads = 1;
    int distinct_stacks = 1;
    for (int i = 1; i < report_count; ++i) {
        same_process &= thread_reports[i].process_id == thread_reports[0].process_id;
        for (int j = 0; j < i; ++j) {
            distinct_threads &= thread_reports[i].thread_id != thread_reports[j].thread_id;
            distinct_stacks &= thread_reports[i].stack_local_address != thread_reports[j].stack_local_address;
        }
    }
    printf("\nPID 모두 같음: %s / TID 모두 다름: %s / 지역 변수 주소 모두 다름(스레드별 스택): %s\n",
           same_process ? "예" : "아니오", distinct_threads ? "예" : "아니오", distinct_stacks ? "예" : "아니오");
}

int main(int argc, char *argv[])
{
    long thread_count = DEFAULT_THREADS;
    long hold_seconds = 0;
    if (argc > 3 || (argc > 1 && parse_bounded_long(argv[1], 1, MAX_THREADS, &thread_count) != 0) ||
        (argc > 2 && parse_bounded_long(argv[2], 0, MAX_HOLD_SECONDS, &hold_seconds) != 0)) {
        fprintf(stderr, "사용법: %s [thread_count 1~%d] [hold_seconds 0~%d]\n", argv[0], MAX_THREADS,
                MAX_HOLD_SECONDS);
        return EXIT_FAILURE;
    }

    int *shared_heap_block = calloc(HEAP_BLOCK_INTEGERS, sizeof *shared_heap_block);
    if (shared_heap_block == NULL) {
        fprintf(stderr, "힙 할당 실패\n");
        return EXIT_FAILURE;
    }
    atomic_init(&reported_thread_count, 0);
    record_report(0, shared_heap_block);

    pthread_t workers[MAX_THREADS];
    thread_assignment assignments[MAX_THREADS];
    int created_count = 0;
    int status = EXIT_SUCCESS;
    for (int i = 0; i < (int)thread_count; ++i) {
        assignments[i] = (thread_assignment){.report_index = i + 1, .hold_seconds = hold_seconds,
                                             .shared_heap_block = shared_heap_block};
        if (pthread_create(&workers[i], NULL, run_worker, &assignments[i]) != 0) {
            fprintf(stderr, "스레드 %d 생성 실패\n", i + 1);
            status = EXIT_FAILURE;
            break;
        }
        created_count += 1;
    }

    if (status == EXIT_SUCCESS) {
        while (atomic_load_explicit(&reported_thread_count, memory_order_acquire) < created_count + 1) {
            sleep_seconds(0); /* 다른 스레드에 차례를 넘긴다 */
        }
        print_reports(created_count + 1);
        if (hold_seconds > 0) {
            printf("\n작업 스레드가 %ld초 동안 잠들어 있다. 다른 터미널에서:\n"
                   "    ps -L -p %ld -o pid,tid,stat,comm\n"
                   "    ls /proc/%ld/task\n",
                   hold_seconds, thread_reports[0].process_id, thread_reports[0].process_id);
        }
        fflush(stdout);
    }

    for (int i = 0; i < created_count; ++i) {
        pthread_join(workers[i], NULL);
    }
    free(shared_heap_block);
    return status;
}
