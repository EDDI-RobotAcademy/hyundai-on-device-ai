/*
 * Lab 2: 함수 호출과 시스템 콜은 얼마나 다른가 (본문 09~12, 16, 18절).
 *
 * 같은 일을 iterations번 반복하고 1번 평균 시간(ns)을 잰다. 5회 반복해 중앙값을 출력한다.
 *
 *   function_call : 일반 함수 호출 (사용자 공간에서 끝난다)
 *   clock_read    : clock_gettime(CLOCK_MONOTONIC). Linux에서는 보통 vDSO로 처리되어 커널에 들어가지 않는다.
 *                   Windows에서는 QueryPerformanceCounter 경로로 대개 사용자 공간에서 끝난다
 *   process_id    : Linux  syscall(SYS_getpid) — 반드시 커널에 들어가는 가장 가벼운 시스템 콜
 *                   Windows GetCurrentProcessId — 스레드 정보 블록(TEB)에서 읽어 커널에 들어가지 않는다
 *   write_null    : 1바이트를 /dev/null(Windows: NUL)에 쓴다 — 시스템 콜
 *   read_zero     : 1바이트를 /dev/zero에서 읽는다 (Windows: NUL에서 읽기, 0바이트) — 시스템 콜
 *
 * "어떤 라이브러리 함수가 커널에 들어가는가"는 이름만으로 알 수 없다. Linux에서는 strace로 확인한다:
 *   strace -c ./syscall_cost 100000
 *
 * 사용법: syscall_cost [iterations 1000~10000000] [all|function_call|clock_read|process_id|write_null|read_zero]
 *         (기본 1000000 all)
 */
#if defined(__linux__)
#define _GNU_SOURCE /* syscall() */
#elif !defined(_WIN32)
#define _POSIX_C_SOURCE 200809L
#endif

#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <fcntl.h>
#include <unistd.h>
#if defined(__linux__)
#include <sys/syscall.h>
#endif
#endif

enum { TRIAL_COUNT = 5 };
static const long MIN_ITERATIONS = 1000;
static const long MAX_ITERATIONS = 10000000;
static const long DEFAULT_ITERATIONS = 1000000;
static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;

typedef struct {
#if defined(_WIN32)
    HANDLE null_device;
#else
    int null_device;
    int zero_device;
#endif
    uint64_t sink; /* 결과를 모아 컴파일러가 반복을 없애지 못하게 한다 */
} operation_resources;

typedef int (*operation_runner)(operation_resources *resources, long iterations);

typedef struct {
    const char *name;
    const char *kernel_entry; /* 이 플랫폼에서 커널에 들어가는가 */
    operation_runner run;
} measured_operation;

static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

__attribute__((noinline)) static uint64_t add_one(uint64_t value)
{
    __asm__ volatile("" ::: "memory"); /* 컴파일러가 호출을 접어 없애지 못하게 한다 */
    return value + 1u;
}

static int run_function_call(operation_resources *resources, long iterations)
{
    uint64_t value = resources->sink;
    for (long i = 0; i < iterations; ++i) {
        value = add_one(value);
    }
    resources->sink = value;
    return 0;
}

static int run_clock_read(operation_resources *resources, long iterations)
{
    for (long i = 0; i < iterations; ++i) {
        struct timespec now;
        if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
            return -1;
        }
        resources->sink += (uint64_t)now.tv_nsec;
    }
    return 0;
}

static int run_process_id(operation_resources *resources, long iterations)
{
    for (long i = 0; i < iterations; ++i) {
#if defined(_WIN32)
        resources->sink += GetCurrentProcessId();
#elif defined(__linux__)
        resources->sink += (uint64_t)syscall(SYS_getpid);
#else
        resources->sink += (uint64_t)getpid();
#endif
    }
    return 0;
}

static int run_write_null(operation_resources *resources, long iterations)
{
    const char byte = 'x';
    for (long i = 0; i < iterations; ++i) {
#if defined(_WIN32)
        DWORD written = 0;
        if (!WriteFile(resources->null_device, &byte, 1, &written, NULL) || written != 1u) {
            return -1;
        }
#else
        if (write(resources->null_device, &byte, 1) != 1) {
            return -1;
        }
#endif
    }
    resources->sink += (uint64_t)iterations;
    return 0;
}

static int run_read_zero(operation_resources *resources, long iterations)
{
    char byte = 0;
    for (long i = 0; i < iterations; ++i) {
#if defined(_WIN32)
        DWORD read_count = 0;
        if (!ReadFile(resources->null_device, &byte, 1, &read_count, NULL)) { /* NUL은 0바이트(EOF)를 돌려준다 */
            return -1;
        }
        resources->sink += read_count;
#else
        if (read(resources->zero_device, &byte, 1) != 1) {
            return -1;
        }
        resources->sink += (uint64_t)(unsigned char)byte;
#endif
    }
    return 0;
}

static const measured_operation OPERATIONS[] = {
    {"function_call", "아니오", run_function_call},
#if defined(_WIN32)
    {"clock_read", "대개 아니오 (QPC)", run_clock_read},
    {"process_id", "아니오 (TEB에서 읽음)", run_process_id},
    {"write_null", "예 (WriteFile)", run_write_null},
    {"read_zero", "예 (ReadFile NUL, 0바이트)", run_read_zero},
#else
    {"clock_read", "대개 아니오 (vDSO)", run_clock_read},
    {"process_id", "예 (syscall SYS_getpid)", run_process_id},
    {"write_null", "예 (write)", run_write_null},
    {"read_zero", "예 (read)", run_read_zero},
#endif
};
enum { OPERATION_COUNT = (int)(sizeof OPERATIONS / sizeof OPERATIONS[0]) };

static int open_resources(operation_resources *resources)
{
    memset(resources, 0, sizeof *resources);
#if defined(_WIN32)
    resources->null_device = CreateFileA("NUL", GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL,
                                         OPEN_EXISTING, 0, NULL);
    return resources->null_device == INVALID_HANDLE_VALUE ? -1 : 0;
#else
    resources->null_device = open("/dev/null", O_WRONLY);
    resources->zero_device = open("/dev/zero", O_RDONLY);
    if (resources->null_device < 0 || resources->zero_device < 0) {
        if (resources->null_device >= 0) {
            close(resources->null_device);
        }
        if (resources->zero_device >= 0) {
            close(resources->zero_device);
        }
        return -1;
    }
    return 0;
#endif
}

static void close_resources(operation_resources *resources)
{
#if defined(_WIN32)
    CloseHandle(resources->null_device);
#else
    close(resources->null_device);
    close(resources->zero_device);
#endif
}

static int compare_double(const void *left, const void *right)
{
    const double left_value = *(const double *)left;
    const double right_value = *(const double *)right;
    return (left_value > right_value) - (left_value < right_value);
}

/* TRIAL_COUNT회 측정한 1번 평균 ns의 중앙값. 실패하면 음수. */
static double measure_operation(const measured_operation *operation, operation_resources *resources, long iterations)
{
    double trial_ns_per_operation[TRIAL_COUNT];
    for (int trial = 0; trial < TRIAL_COUNT; ++trial) {
        uint64_t start_ns = 0;
        uint64_t finish_ns = 0;
        if (read_monotonic_timestamp_ns(&start_ns) != 0 || operation->run(resources, iterations) != 0 ||
            read_monotonic_timestamp_ns(&finish_ns) != 0) {
            return -1.0;
        }
        trial_ns_per_operation[trial] = (double)(finish_ns - start_ns) / (double)iterations;
    }
    qsort(trial_ns_per_operation, TRIAL_COUNT, sizeof trial_ns_per_operation[0], compare_double);
    return trial_ns_per_operation[TRIAL_COUNT / 2];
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

int main(int argc, char *argv[])
{
    long iterations = DEFAULT_ITERATIONS;
    int selected = -1; /* -1 = all */
    int arguments_valid = argc <= 3 &&
                          (argc < 2 || parse_bounded_long(argv[1], MIN_ITERATIONS, MAX_ITERATIONS, &iterations) == 0);
    if (arguments_valid && argc == 3 && strcmp(argv[2], "all") != 0) {
        arguments_valid = 0;
        for (int i = 0; i < OPERATION_COUNT; ++i) {
            if (strcmp(argv[2], OPERATIONS[i].name) == 0) {
                selected = i;
                arguments_valid = 1;
            }
        }
    }
    if (!arguments_valid) {
        fprintf(stderr, "사용법: %s [iterations %ld~%ld] [all", argv[0], MIN_ITERATIONS, MAX_ITERATIONS);
        for (int i = 0; i < OPERATION_COUNT; ++i) {
            fprintf(stderr, "|%s", OPERATIONS[i].name);
        }
        fprintf(stderr, "]\n");
        return EXIT_FAILURE;
    }

    operation_resources resources;
    if (open_resources(&resources) != 0) {
        fprintf(stderr, "널 장치를 열지 못했다\n");
        return EXIT_FAILURE;
    }
    printf("반복 %ld번 × %d회, 1번 평균의 중앙값\n", iterations, TRIAL_COUNT);
    printf("%-15s %12s %10s  %s\n", "동작", "ns / 1번", "함수 대비", "커널 진입");
    double function_call_ns = 0.0;
    int status = EXIT_SUCCESS;
    for (int i = 0; i < OPERATION_COUNT; ++i) {
        if (selected >= 0 && i != selected && i != 0) {
            continue;
        }
        const double ns_per_operation = measure_operation(&OPERATIONS[i], &resources, iterations);
        if (ns_per_operation < 0.0) {
            fprintf(stderr, "%s 측정 실패\n", OPERATIONS[i].name);
            status = EXIT_FAILURE;
            break;
        }
        if (i == 0) {
            function_call_ns = ns_per_operation;
        }
        printf("%-15s %12.1f %9.0fx  %s\n", OPERATIONS[i].name, ns_per_operation,
               function_call_ns > 0.0 ? ns_per_operation / function_call_ns : 0.0, OPERATIONS[i].kernel_entry);
    }
    close_resources(&resources);
    printf("(검사값 %llu: 컴파일러가 반복을 없애지 않았는지 확인용)\n", (unsigned long long)(resources.sink % 1000u));
    return status;
}
