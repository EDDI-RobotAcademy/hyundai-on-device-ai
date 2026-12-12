/*
 * Lab 3: Copy-on-Write와 보호 위반 (본문 07, 09, 11, 15절).
 *
 *   memory_protection cow [size_mib 1~256, 기본 64]
 *     Linux  : 부모가 모든 페이지에 'A'를 쓴 뒤 fork. 자식이 읽기만 할 때와 'B'를 쓸 때의 페이지 폴트·시간을 잰다.
 *              자식이 끝난 뒤 부모의 값이 여전히 'A'인지 확인한다.
 *     Windows: fork가 없다. 같은 메모리 영역을 일반 보기와 **쓰기 시 복사 보기(FILE_MAP_COPY)** 로 두 번 연결해
 *              같은 원리를 한 프로세스 안에서 본다.
 *
 *   memory_protection protect
 *     자식 프로세스에서 다음 접근을 하나씩 시도하고, 자식이 어떻게 끝났는지 부모가 보고한다.
 *       read-readonly  : 읽기 전용 페이지 읽기 (대조군: 정상)
 *       write-readonly : 읽기 전용 페이지에 쓰기 (권한 위반)
 *       read-noaccess  : 접근 금지 페이지 읽기 (권한 위반)
 *       read-unmapped  : 해제한 페이지 읽기 (매핑 없음)
 *     Linux 자식은 SIGSEGV 처리기에서 si_code(SEGV_MAPERR / SEGV_ACCERR)를 종료 코드로 알려 준다.
 *     처리기가 없으면 SIGSEGV의 기본 동작은 프로세스 종료다("Segmentation fault").
 *     잘못된 접근은 자식 안에서만 일어난다. 부모와 시스템은 영향을 받지 않는다.
 */
#if defined(__linux__)
#define _GNU_SOURCE
#elif !defined(_WIN32)
#define _DEFAULT_SOURCE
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
#include <psapi.h>
#else
#include <signal.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

static const long MIN_SIZE_MIB = 1;
static const long MAX_SIZE_MIB = 256; /* CoW로 최대 2배까지 쓴다 */
static const long DEFAULT_SIZE_MIB = 64;
static const size_t BYTES_PER_MEBIBYTE = 1024u * 1024u;
static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const unsigned char PARENT_VALUE = 'A';
static const unsigned char CHILD_VALUE = 'B';

enum child_exit_code {
    CHILD_SURVIVED = 0,
    CHILD_USAGE_ERROR = 2,
    CHILD_SETUP_FAILED = 3,
    CHILD_FAULT_MAPPING_ERROR = 20, /* Linux SEGV_MAPERR: 그 주소에 매핑이 없다 */
    CHILD_FAULT_ACCESS_ERROR = 21,  /* Linux SEGV_ACCERR: 매핑은 있지만 권한이 없다 */
    CHILD_FAULT_OTHER = 22
};

typedef struct {
    long fault_count;
    uint64_t elapsed_ns;
    size_t page_count;
    int all_pages_match; /* 읽기에서만 의미가 있다 */
} touch_measurement;

static const char *const PROTECTION_CASES[] = {"read-readonly", "write-readonly", "read-noaccess", "read-unmapped"};
enum { PROTECTION_CASE_COUNT = (int)(sizeof PROTECTION_CASES / sizeof PROTECTION_CASES[0]) };

static uint64_t read_monotonic_timestamp_ns(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return 0;
    }
    return (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
}

static size_t read_page_size_bytes(void)
{
#if defined(_WIN32)
    SYSTEM_INFO system_information;
    GetSystemInfo(&system_information);
    return (size_t)system_information.dwPageSize;
#else
    const long page_size = sysconf(_SC_PAGESIZE);
    return page_size > 0 ? (size_t)page_size : 4096u;
#endif
}

/* 이 프로세스가 지금까지 겪은 페이지 폴트 수. Linux는 minor + major, Windows는 PageFaultCount. 실패하면 -1. */
static long read_fault_count(void)
{
#if defined(_WIN32)
    PROCESS_MEMORY_COUNTERS counters;
    if (!GetProcessMemoryInfo(GetCurrentProcess(), &counters, sizeof counters)) {
        return -1;
    }
    return (long)counters.PageFaultCount;
#else
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) != 0) {
        return -1;
    }
    return usage.ru_minflt + usage.ru_majflt;
#endif
}

static touch_measurement write_each_page(volatile unsigned char *base, size_t size_bytes, size_t page_size_bytes,
                                         unsigned char value)
{
    touch_measurement measurement = {0, 0, 0, 1};
    const long faults_before = read_fault_count();
    const uint64_t start_ns = read_monotonic_timestamp_ns();
    for (size_t offset = 0; offset < size_bytes; offset += page_size_bytes) {
        base[offset] = value;
        measurement.page_count++;
    }
    measurement.elapsed_ns = read_monotonic_timestamp_ns() - start_ns;
    measurement.fault_count = read_fault_count() - faults_before;
    return measurement;
}

static touch_measurement read_each_page(const volatile unsigned char *base, size_t size_bytes, size_t page_size_bytes,
                                        unsigned char expected)
{
    touch_measurement measurement = {0, 0, 0, 1};
    const long faults_before = read_fault_count();
    const uint64_t start_ns = read_monotonic_timestamp_ns();
    for (size_t offset = 0; offset < size_bytes; offset += page_size_bytes) {
        if (base[offset] != expected) {
            measurement.all_pages_match = 0;
        }
        measurement.page_count++;
    }
    measurement.elapsed_ns = read_monotonic_timestamp_ns() - start_ns;
    measurement.fault_count = read_fault_count() - faults_before;
    return measurement;
}

static void print_measurement(const char *label, touch_measurement measurement)
{
    printf("%-34s 페이지 %7zu  폴트 %7ld  %8.2f ms  %7.0f ns/페이지\n", label, measurement.page_count,
           measurement.fault_count, (double)measurement.elapsed_ns / 1e6,
           measurement.page_count ? (double)measurement.elapsed_ns / (double)measurement.page_count : 0.0);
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

/* ---------------- Copy-on-Write ---------------- */
#if defined(_WIN32)
static int run_copy_on_write(size_t size_bytes, size_t page_size_bytes)
{
    HANDLE mapping = CreateFileMappingA(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, (DWORD)((uint64_t)size_bytes >> 32),
                                        (DWORD)(size_bytes & 0xFFFFFFFFu), NULL);
    if (mapping == NULL) {
        fprintf(stderr, "CreateFileMapping 실패 (%lu)\n", GetLastError());
        return EXIT_FAILURE;
    }
    unsigned char *shared_view = MapViewOfFile(mapping, FILE_MAP_WRITE, 0, 0, size_bytes);
    unsigned char *copy_view = MapViewOfFile(mapping, FILE_MAP_COPY, 0, 0, size_bytes);
    int status = EXIT_FAILURE;
    if (shared_view == NULL || copy_view == NULL) {
        fprintf(stderr, "MapViewOfFile 실패 (%lu)\n", GetLastError());
    } else {
        print_measurement("원래 보기: 첫 쓰기 'A' (요구 페이징)",
                          write_each_page(shared_view, size_bytes, page_size_bytes, PARENT_VALUE));
        print_measurement("원래 보기: 다시 쓰기 'A'", write_each_page(shared_view, size_bytes, page_size_bytes, PARENT_VALUE));
        const touch_measurement copy_read = read_each_page(copy_view, size_bytes, page_size_bytes, PARENT_VALUE);
        print_measurement("복사 보기: 읽기 (같은 프레임 연결)", copy_read);
        print_measurement("복사 보기: 쓰기 'B' (CoW 복사)",
                          write_each_page(copy_view, size_bytes, page_size_bytes, CHILD_VALUE));
        print_measurement("복사 보기: 다시 쓰기 'B'", write_each_page(copy_view, size_bytes, page_size_bytes, CHILD_VALUE));
        const touch_measurement original_after = read_each_page(shared_view, size_bytes, page_size_bytes, PARENT_VALUE);
        const touch_measurement copy_after = read_each_page(copy_view, size_bytes, page_size_bytes, CHILD_VALUE);
        printf("원래 보기의 값: %s / 복사 보기의 값: %s\n", original_after.all_pages_match ? "모두 'A' 그대로" : "바뀌었다 (예상 밖)",
               copy_after.all_pages_match ? "모두 'B'" : "예상 밖");
        status = copy_read.all_pages_match && original_after.all_pages_match && copy_after.all_pages_match
                     ? EXIT_SUCCESS
                     : EXIT_FAILURE;
    }
    if (copy_view != NULL) {
        UnmapViewOfFile(copy_view);
    }
    if (shared_view != NULL) {
        UnmapViewOfFile(shared_view);
    }
    CloseHandle(mapping);
    return status;
}
#else
static int run_copy_on_write(size_t size_bytes, size_t page_size_bytes)
{
    unsigned char *base = mmap(NULL, size_bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (base == MAP_FAILED) {
        perror("mmap");
        return EXIT_FAILURE;
    }
    print_measurement("부모: 첫 쓰기 'A' (요구 페이징)", write_each_page(base, size_bytes, page_size_bytes, PARENT_VALUE));
    print_measurement("부모: 다시 쓰기 'A'", write_each_page(base, size_bytes, page_size_bytes, PARENT_VALUE));
    fflush(stdout); /* fork 전에 비워야 자식이 같은 출력을 한 번 더 내보내지 않는다 */

    const pid_t child = fork();
    if (child < 0) {
        perror("fork");
        munmap(base, size_bytes);
        return EXIT_FAILURE;
    }
    if (child == 0) {
        const touch_measurement child_read = read_each_page(base, size_bytes, page_size_bytes, PARENT_VALUE);
        print_measurement("자식: 읽기 (부모와 같은 프레임 공유)", child_read);
        print_measurement("자식: 쓰기 'B' (CoW 복사)", write_each_page(base, size_bytes, page_size_bytes, CHILD_VALUE));
        print_measurement("자식: 다시 쓰기 'B'", write_each_page(base, size_bytes, page_size_bytes, CHILD_VALUE));
        const touch_measurement child_after = read_each_page(base, size_bytes, page_size_bytes, CHILD_VALUE);
        fflush(stdout);
        _exit(child_read.all_pages_match && child_after.all_pages_match ? EXIT_SUCCESS : EXIT_FAILURE);
    }
    int child_status = 0;
    if (waitpid(child, &child_status, 0) != child) {
        perror("waitpid");
        munmap(base, size_bytes);
        return EXIT_FAILURE;
    }
    const touch_measurement parent_after = read_each_page(base, size_bytes, page_size_bytes, PARENT_VALUE);
    printf("부모의 값: %s\n", parent_after.all_pages_match ? "모두 'A' 그대로 (자식의 쓰기가 보이지 않는다)" : "바뀌었다 (예상 밖)");
    munmap(base, size_bytes);
    const int child_succeeded = WIFEXITED(child_status) && WEXITSTATUS(child_status) == EXIT_SUCCESS;
    return child_succeeded && parent_after.all_pages_match ? EXIT_SUCCESS : EXIT_FAILURE;
}
#endif

/* ---------------- 보호 위반 (자식 프로세스 안에서만) ---------------- */
#if defined(_WIN32)
static int run_protection_child(const char *case_name, size_t page_size_bytes)
{
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX); /* 오류 보고 창을 띄우지 않는다 */
    volatile unsigned char *page = VirtualAlloc(NULL, page_size_bytes, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    DWORD previous_protection = 0;
    if (page == NULL) {
        return CHILD_SETUP_FAILED;
    }
    page[0] = PARENT_VALUE;
    if (strcmp(case_name, "read-readonly") == 0 || strcmp(case_name, "write-readonly") == 0) {
        if (!VirtualProtect((void *)page, page_size_bytes, PAGE_READONLY, &previous_protection)) {
            return CHILD_SETUP_FAILED;
        }
        if (case_name[0] == 'r') {
            return page[0] == PARENT_VALUE ? CHILD_SURVIVED : CHILD_SETUP_FAILED;
        }
        page[0] = CHILD_VALUE;
    } else if (strcmp(case_name, "read-noaccess") == 0) {
        if (!VirtualProtect((void *)page, page_size_bytes, PAGE_NOACCESS, &previous_protection)) {
            return CHILD_SETUP_FAILED;
        }
        (void)page[0];
    } else if (strcmp(case_name, "read-unmapped") == 0) {
        if (!VirtualFree((void *)page, 0, MEM_RELEASE)) {
            return CHILD_SETUP_FAILED;
        }
        (void)page[0];
    } else {
        return CHILD_USAGE_ERROR;
    }
    return CHILD_SURVIVED;
}

/* 자식을 실행하고 종료 코드를 돌려준다. 실패하면 -1. */
static long long spawn_protection_child(const char *case_name)
{
    char executable_path[MAX_PATH];
    const DWORD path_length = GetModuleFileNameA(NULL, executable_path, MAX_PATH);
    if (path_length == 0 || path_length >= MAX_PATH) {
        return -1;
    }
    char command_line[MAX_PATH + 64];
    if (snprintf(command_line, sizeof command_line, "\"%s\" --child %s", executable_path, case_name) >=
        (int)sizeof command_line) {
        return -1;
    }
    STARTUPINFOA startup_information;
    PROCESS_INFORMATION process_information;
    memset(&startup_information, 0, sizeof startup_information);
    startup_information.cb = sizeof startup_information;
    if (!CreateProcessA(executable_path, command_line, NULL, NULL, FALSE, 0, NULL, NULL, &startup_information,
                        &process_information)) {
        return -1;
    }
    WaitForSingleObject(process_information.hProcess, INFINITE);
    DWORD exit_code = 0;
    const BOOL has_exit_code = GetExitCodeProcess(process_information.hProcess, &exit_code);
    CloseHandle(process_information.hThread);
    CloseHandle(process_information.hProcess);
    return has_exit_code ? (long long)exit_code : -1;
}

static const char *describe_child_end(long long exit_code)
{
    if (exit_code == CHILD_SURVIVED) {
        return "정상 종료 (접근 허용)";
    }
    if (exit_code == (long long)(DWORD)EXCEPTION_ACCESS_VIOLATION) {
        return "EXCEPTION_ACCESS_VIOLATION (0xC0000005)로 종료";
    }
    return "예상 밖의 종료";
}

static int run_protection(size_t page_size_bytes)
{
    (void)page_size_bytes;
    int status = EXIT_SUCCESS;
    for (int i = 0; i < PROTECTION_CASE_COUNT; ++i) {
        const long long exit_code = spawn_protection_child(PROTECTION_CASES[i]);
        printf("%-15s → 자식 %s\n", PROTECTION_CASES[i], exit_code < 0 ? "실행 실패" : describe_child_end(exit_code));
        const int expected_survival = i == 0;
        if (exit_code < 0 || (exit_code == CHILD_SURVIVED) != expected_survival ||
            (!expected_survival && exit_code != (long long)(DWORD)EXCEPTION_ACCESS_VIOLATION)) {
            status = EXIT_FAILURE;
        }
    }
    printf("부모는 계속 실행 중이다. 잘못된 접근은 그 접근을 한 프로세스만 끝낸다\n");
    return status;
}
#else
static void report_segmentation_fault(int signal_number, siginfo_t *signal_information, void *context)
{
    (void)signal_number;
    (void)context;
    /* 처리기 안에서는 async-signal-safe 함수만 쓴다: _exit */
    if (signal_information->si_code == SEGV_MAPERR) {
        _exit(CHILD_FAULT_MAPPING_ERROR);
    }
    if (signal_information->si_code == SEGV_ACCERR) {
        _exit(CHILD_FAULT_ACCESS_ERROR);
    }
    _exit(CHILD_FAULT_OTHER);
}

static int run_protection_child(const char *case_name, size_t page_size_bytes)
{
    struct sigaction action;
    memset(&action, 0, sizeof action);
    action.sa_sigaction = report_segmentation_fault;
    action.sa_flags = SA_SIGINFO;
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGSEGV, &action, NULL) != 0 || sigaction(SIGBUS, &action, NULL) != 0) {
        return CHILD_SETUP_FAILED;
    }
    volatile unsigned char *page = mmap(NULL, page_size_bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (page == MAP_FAILED) {
        return CHILD_SETUP_FAILED;
    }
    page[0] = PARENT_VALUE;
    if (strcmp(case_name, "read-readonly") == 0 || strcmp(case_name, "write-readonly") == 0) {
        if (mprotect((void *)page, page_size_bytes, PROT_READ) != 0) {
            return CHILD_SETUP_FAILED;
        }
        if (case_name[0] == 'r') {
            return page[0] == PARENT_VALUE ? CHILD_SURVIVED : CHILD_SETUP_FAILED;
        }
        page[0] = CHILD_VALUE;
    } else if (strcmp(case_name, "read-noaccess") == 0) {
        if (mprotect((void *)page, page_size_bytes, PROT_NONE) != 0) {
            return CHILD_SETUP_FAILED;
        }
        (void)page[0];
    } else if (strcmp(case_name, "read-unmapped") == 0) {
        if (munmap((void *)page, page_size_bytes) != 0) {
            return CHILD_SETUP_FAILED;
        }
        (void)page[0];
    } else {
        return CHILD_USAGE_ERROR;
    }
    return CHILD_SURVIVED;
}

static const char *describe_child_end(int child_status)
{
    if (WIFSIGNALED(child_status)) {
        return WTERMSIG(child_status) == SIGSEGV ? "SIGSEGV로 종료 (처리기 없이)" : "다른 신호로 종료";
    }
    switch (WIFEXITED(child_status) ? WEXITSTATUS(child_status) : -1) {
    case CHILD_SURVIVED:
        return "정상 종료 (접근 허용)";
    case CHILD_FAULT_MAPPING_ERROR:
        return "SIGSEGV, si_code=SEGV_MAPERR (그 주소에 매핑이 없다)";
    case CHILD_FAULT_ACCESS_ERROR:
        return "SIGSEGV, si_code=SEGV_ACCERR (매핑은 있지만 권한이 없다)";
    default:
        return "예상 밖의 종료";
    }
}

static int run_protection(size_t page_size_bytes)
{
    static const int EXPECTED_EXIT_CODES[PROTECTION_CASE_COUNT] = {CHILD_SURVIVED, CHILD_FAULT_ACCESS_ERROR,
                                                                   CHILD_FAULT_ACCESS_ERROR, CHILD_FAULT_MAPPING_ERROR};
    int status = EXIT_SUCCESS;
    for (int i = 0; i < PROTECTION_CASE_COUNT; ++i) {
        fflush(stdout);
        const pid_t child = fork();
        if (child < 0) {
            perror("fork");
            return EXIT_FAILURE;
        }
        if (child == 0) {
            _exit(run_protection_child(PROTECTION_CASES[i], page_size_bytes));
        }
        int child_status = 0;
        if (waitpid(child, &child_status, 0) != child) {
            perror("waitpid");
            return EXIT_FAILURE;
        }
        printf("%-15s → 자식 %s\n", PROTECTION_CASES[i], describe_child_end(child_status));
        if (!WIFEXITED(child_status) || WEXITSTATUS(child_status) != EXPECTED_EXIT_CODES[i]) {
            status = EXIT_FAILURE;
        }
    }
    printf("부모는 계속 실행 중이다. 잘못된 접근은 그 접근을 한 프로세스만 끝낸다\n");
    return status;
}
#endif

static void print_usage(const char *program_name)
{
    fprintf(stderr, "사용법: %s cow [size_mib %ld~%ld] | %s protect\n", program_name, MIN_SIZE_MIB, MAX_SIZE_MIB,
            program_name);
}

int main(int argc, char *argv[])
{
    const size_t page_size_bytes = read_page_size_bytes();
    if (argc == 3 && strcmp(argv[1], "--child") == 0) {
        return run_protection_child(argv[2], page_size_bytes);
    }
    if (argc >= 2 && argc <= 3 && strcmp(argv[1], "cow") == 0) {
        long size_mib = DEFAULT_SIZE_MIB;
        if (argc == 3 && parse_bounded_long(argv[2], MIN_SIZE_MIB, MAX_SIZE_MIB, &size_mib) != 0) {
            print_usage(argv[0]);
            return EXIT_FAILURE;
        }
        printf("페이지 크기 %zu 바이트, 영역 %ld MiB\n", page_size_bytes, size_mib);
        return run_copy_on_write((size_t)size_mib * BYTES_PER_MEBIBYTE, page_size_bytes);
    }
    if (argc == 2 && strcmp(argv[1], "protect") == 0) {
        return run_protection(page_size_bytes);
    }
    print_usage(argv[0]);
    return EXIT_FAILURE;
}
