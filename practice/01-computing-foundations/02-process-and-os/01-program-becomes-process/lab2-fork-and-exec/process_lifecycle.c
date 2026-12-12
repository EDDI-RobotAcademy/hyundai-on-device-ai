/*
 * Lab 2: 새 실행 그릇(fork)과 내용 교체(execve) (본문 03, 04, 14, 15절).
 *
 * Linux:
 *   1. 부모가 전역 변수 lifecycle_value(=100)의 주소와 값을 출력한다.
 *   2. fork(): 자식은 새 PID를 받는다. 자식이 값을 200으로 바꿔도 부모의 값은 그대로다.
 *      주소(가상 주소)는 같아 보여도 서로 다른 주소 공간이다 (Copy-on-Write로 바뀔 때 페이지가 나뉜다).
 *   3. 자식이 execve()로 이 프로그램을 --after-exec 인자와 함께 다시 실행한다.
 *      프로그램 이미지는 새로 바뀌어 값이 다시 100이지만, PID는 그대로다 (execve는 새 프로세스를 만들지 않는다).
 *   4. hold_seconds > 0이면 부모가 그 시간 동안 자식을 회수(waitpid)하지 않는다.
 *      그동안 자식은 이미 끝났지만 회수되지 않은 좀비(ps의 Z 상태)로 남는다.
 *
 * Windows: fork가 없다. CreateProcess가 "새 프로세스 생성 + 실행할 프로그램 지정"을 한 번에 한다.
 *   부모가 값을 150으로 바꾼 뒤 자기 자신을 새 프로세스로 실행하면, 자식은 부모의 메모리를 물려받지 않아 100에서 시작한다.
 *
 * 사용법: process_lifecycle [hold_seconds 0~30]   (기본 0)
 * fork는 한 번만 하고 부모는 반드시 자식을 회수한다.
 */
#if !defined(_WIN32)
#define _POSIX_C_SOURCE 200809L
#endif

#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#endif

enum { MAX_HOLD_SECONDS = 30, PID_TEXT_CAPACITY = 32 };
enum { INITIAL_VALUE = 100, CHILD_VALUE = 200, PARENT_VALUE_BEFORE_SPAWN = 150 };

/* 프로세스마다 자기 사본을 가진다. 이 값의 변화로 주소 공간이 분리되어 있는지 본다. */
static int lifecycle_value = INITIAL_VALUE;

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

static void print_value(const char *role)
{
    printf("[%-14s] lifecycle_value 주소 0x%" PRIxPTR ", 값 %d\n", role, (uintptr_t)&lifecycle_value,
           lifecycle_value);
}

#if defined(_WIN32)

static const char WINDOWS_CHILD_FLAG[] = "--windows-child";

static int run_windows_child(const char *parent_pid_text)
{
    printf("[자식 %5lu] 부모가 알려 준 부모 PID %s. 새 프로세스로 시작했다\n", GetCurrentProcessId(), parent_pid_text);
    print_value("자식 (새 이미지)");
    printf("  → 부모는 150으로 바꾼 뒤 실행했지만 자식은 %d에서 시작한다: 부모 메모리를 복사하지 않는다\n",
           lifecycle_value);
    return lifecycle_value == INITIAL_VALUE ? EXIT_SUCCESS : EXIT_FAILURE;
}

static int run_parent(long hold_seconds)
{
    char module_path[MAX_PATH];
    const DWORD path_length = GetModuleFileNameA(NULL, module_path, (DWORD)sizeof module_path);
    if (path_length == 0u || path_length >= sizeof module_path) {
        fprintf(stderr, "실행 파일 경로를 읽지 못했다\n");
        return EXIT_FAILURE;
    }
    if (hold_seconds > 0) {
        printf("(Windows에는 좀비 상태가 없어 hold_seconds는 쓰지 않는다)\n");
    }
    printf("[부모 %5lu] Windows에는 fork가 없다. CreateProcess로 새 프로세스를 만든다\n", GetCurrentProcessId());
    lifecycle_value = PARENT_VALUE_BEFORE_SPAWN;
    print_value("부모 (실행 전)");

    char command_line[MAX_PATH + 64];
    const int written = snprintf(command_line, sizeof command_line, "\"%s\" %s %lu", module_path,
                                 WINDOWS_CHILD_FLAG, GetCurrentProcessId());
    if (written < 0 || (size_t)written >= sizeof command_line) {
        fprintf(stderr, "명령줄이 너무 길다\n");
        return EXIT_FAILURE;
    }
    STARTUPINFOA startup_information;
    PROCESS_INFORMATION process_information;
    memset(&startup_information, 0, sizeof startup_information);
    startup_information.cb = sizeof startup_information;
    memset(&process_information, 0, sizeof process_information);
    fflush(stdout);
    if (!CreateProcessA(module_path, command_line, NULL, NULL, FALSE, 0, NULL, NULL, &startup_information,
                        &process_information)) {
        fprintf(stderr, "CreateProcess 실패 (오류 %lu)\n", GetLastError());
        return EXIT_FAILURE;
    }
    printf("[부모 %5lu] 자식 PID %lu 생성\n", GetCurrentProcessId(), process_information.dwProcessId);
    fflush(stdout);
    WaitForSingleObject(process_information.hProcess, INFINITE);
    DWORD child_exit_code = 0u;
    const BOOL exit_code_read = GetExitCodeProcess(process_information.hProcess, &child_exit_code);
    CloseHandle(process_information.hThread);
    CloseHandle(process_information.hProcess);
    if (!exit_code_read) {
        fprintf(stderr, "자식 종료 코드를 읽지 못했다\n");
        return EXIT_FAILURE;
    }
    printf("[부모 %5lu] 자식 종료 코드 %lu\n", GetCurrentProcessId(), child_exit_code);
    print_value("부모 (자식 후)");
    return child_exit_code == 0u ? EXIT_SUCCESS : EXIT_FAILURE;
}

int main(int argc, char *argv[])
{
    if (argc == 3 && strcmp(argv[1], WINDOWS_CHILD_FLAG) == 0) {
        return run_windows_child(argv[2]);
    }
    long hold_seconds = 0;
    if (argc > 2 || (argc == 2 && parse_bounded_long(argv[1], 0, MAX_HOLD_SECONDS, &hold_seconds) != 0)) {
        fprintf(stderr, "사용법: %s [hold_seconds 0~%d]\n", argv[0], MAX_HOLD_SECONDS);
        return EXIT_FAILURE;
    }
    return run_parent(hold_seconds);
}

#else /* Linux */

static const char AFTER_EXEC_FLAG[] = "--after-exec";

static void sleep_seconds(long seconds)
{
    struct timespec remaining = {(time_t)seconds, 0};
    while (nanosleep(&remaining, &remaining) != 0 && errno == EINTR) {
    }
}

static int run_after_exec(const char *pid_before_exec_text)
{
    long pid_before_exec = 0;
    if (parse_bounded_long(pid_before_exec_text, 1, INT32_MAX, &pid_before_exec) != 0) {
        fprintf(stderr, "잘못된 PID 인자\n");
        return EXIT_FAILURE;
    }
    const long pid_now = (long)getpid();
    printf("[자식 %6ld] execve 후 새 프로그램 이미지. exec 전 PID %ld → 지금 PID %ld (%s)\n", pid_now,
           pid_before_exec, pid_now, pid_now == pid_before_exec ? "같다" : "다르다");
    print_value("자식 (exec 후)");
    printf("  → 값이 %d로 돌아왔다: 이전 이미지의 메모리는 사라지고 새 이미지가 시작했다\n", lifecycle_value);
    return (pid_now == pid_before_exec && lifecycle_value == INITIAL_VALUE) ? EXIT_SUCCESS : EXIT_FAILURE;
}

/* 자식 프로세스에서만 호출한다. execve가 성공하면 이 이미지는 사라지고, 실패하면 _exit(127)로 끝난다. */
_Noreturn static void run_child_then_exec(void)
{
    printf("[자식 %6ld] fork 직후. 내 PPID %ld\n", (long)getpid(), (long)getppid());
    lifecycle_value = CHILD_VALUE;
    print_value("자식 (바꾼 뒤)");

    char pid_text[PID_TEXT_CAPACITY];
    snprintf(pid_text, sizeof pid_text, "%ld", (long)getpid());
    char after_exec_flag[sizeof AFTER_EXEC_FLAG];
    memcpy(after_exec_flag, AFTER_EXEC_FLAG, sizeof AFTER_EXEC_FLAG);
    char program_name[] = "process_lifecycle";
    char *const exec_arguments[] = {program_name, after_exec_flag, pid_text, NULL};
    char *const exec_environment[] = {NULL};
    fflush(stdout);
    execve("/proc/self/exe", exec_arguments, exec_environment);
    /* execve는 성공하면 돌아오지 않는다 */
    fprintf(stderr, "execve 실패: %s\n", strerror(errno));
    _exit(127);
}

static int run_parent(long hold_seconds)
{
    printf("[부모 %6ld] 시작. 내 PPID(이 프로그램을 실행한 셸) %ld\n", (long)getpid(), (long)getppid());
    print_value("부모");
    /* fork 전에 출력 버퍼를 비운다. 비우지 않으면 버퍼 내용이 자식에게도 복사되어 두 번 출력될 수 있다. */
    fflush(stdout);

    const pid_t child_pid = fork();
    if (child_pid < 0) {
        fprintf(stderr, "fork 실패: %s\n", strerror(errno));
        return EXIT_FAILURE;
    }
    if (child_pid == 0) {
        run_child_then_exec(); /* 돌아오지 않는다 */
    }

    printf("[부모 %6ld] fork가 돌려준 자식 PID %ld\n", (long)getpid(), (long)child_pid);
    if (hold_seconds > 0) {
        printf("[부모 %6ld] %ld초 동안 자식을 회수하지 않는다. 다른 터미널에서:\n"
               "    ps -o pid,ppid,stat,comm -p %ld\n",
               (long)getpid(), hold_seconds, (long)child_pid);
        fflush(stdout);
        sleep_seconds(hold_seconds);
    }
    fflush(stdout);

    int child_status = 0;
    pid_t waited_pid = 0;
    do {
        waited_pid = waitpid(child_pid, &child_status, 0);
    } while (waited_pid < 0 && errno == EINTR);
    if (waited_pid != child_pid) {
        fprintf(stderr, "waitpid 실패: %s\n", strerror(errno));
        return EXIT_FAILURE;
    }
    if (WIFEXITED(child_status)) {
        printf("[부모 %6ld] 자식 %ld 회수, 종료 코드 %d\n", (long)getpid(), (long)child_pid, WEXITSTATUS(child_status));
    } else {
        printf("[부모 %6ld] 자식 %ld 비정상 종료\n", (long)getpid(), (long)child_pid);
    }
    print_value("부모 (회수 후)");
    printf("  → 자식이 200으로 바꿨지만 부모의 값은 %d 그대로다: 주소는 같아 보여도 다른 주소 공간이다\n", lifecycle_value);
    return (WIFEXITED(child_status) && WEXITSTATUS(child_status) == 0) ? EXIT_SUCCESS : EXIT_FAILURE;
}

int main(int argc, char *argv[])
{
    if (argc == 3 && strcmp(argv[1], AFTER_EXEC_FLAG) == 0) {
        return run_after_exec(argv[2]);
    }
    long hold_seconds = 0;
    if (argc > 2 || (argc == 2 && parse_bounded_long(argv[1], 0, MAX_HOLD_SECONDS, &hold_seconds) != 0)) {
        fprintf(stderr, "사용법: %s [hold_seconds 0~%d]\n", argv[0], MAX_HOLD_SECONDS);
        return EXIT_FAILURE;
    }
    return run_parent(hold_seconds);
}

#endif
