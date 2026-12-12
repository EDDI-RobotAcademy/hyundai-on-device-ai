/*
 * Lab 4-B: 처음 성능이 계속 유지되는가 (본문 11절).
 *
 * thread_count개 스레드가 duration_seconds 동안 정수 해시 계산을 쉬지 않고 반복한다.
 * main은 1초마다 그동안 처리한 양(초당 해시 수)을 출력하고, Linux에서는 온도와 현재 클록도 함께 읽는다.
 *   온도: /sys/class/thermal/thermal_zone<N>/temp (밀리 °C), 종류: .../type
 *   클록: /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq (kHz)
 * 읽을 수 없는 값은 n/a로 표시한다(지어내지 않는다).
 *
 * 동기화 계약:
 *   - 스레드마다 자기 진행 카운터(_Atomic)만 증가시킨다. 카운터는 128 B 간격으로 떨어뜨려 false sharing을 피한다(3차시 Lab 4).
 *   - main은 카운터를 읽기만 한다. 정지 신호는 release/acquire로 전달하고, 모든 스레드를 join한 뒤 종료한다.
 *
 * 안전: 기판이 뜨거워질 수 있다. 실행 중 기판을 만지지 않는다. 최대 600초로 제한한다. 중단은 Ctrl+C.
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), Windows(MSYS2) 호스트(온도·클록은 n/a).
 * 사용법: sustained_load [duration_seconds 10~600] [thread_count 1~16] [thermal_zone 0~31]  (기본 60 4 0)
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

enum { MAX_THREAD_COUNT = 16, COUNTER_SEPARATION_BYTES = 128, PATH_CAPACITY = 96, SUMMARY_WINDOW_SECONDS = 5 };

static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const uint64_t HASHES_PER_CHUNK = 1u << 16;
static const uint64_t DEFAULT_DURATION_SECONDS = 60u;
static const uint64_t MIN_DURATION_SECONDS = 10u;
static const uint64_t MAX_DURATION_SECONDS = 600u;
static const uint64_t DEFAULT_THREAD_COUNT = 4u;
static const uint64_t MAX_THERMAL_ZONE = 31u;
static const char CLOCK_PATH[] = "/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq";

typedef struct {
    alignas(COUNTER_SEPARATION_BYTES) _Atomic uint64_t completed_hashes;
} progress_counter;

typedef struct {
    progress_counter *progress;
    const atomic_bool *stop_signal;
    uint64_t hash_total; /* 계산 결과를 남겨 컴파일러가 작업을 지우지 못하게 한다. join 뒤 main이 읽는다 */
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

static uint64_t mix_bits(uint64_t input_value)
{
    uint64_t mixed = input_value + 0x9E3779B97F4A7C15u;
    mixed = (mixed ^ (mixed >> 30)) * 0xBF58476D1CE4E5B9u;
    mixed = (mixed ^ (mixed >> 27)) * 0x94D049BB133111EBu;
    return mixed ^ (mixed >> 31);
}

static void *run_until_stopped(void *assignment_pointer)
{
    worker_assignment *assignment = assignment_pointer;
    uint64_t next_input = 0u;
    uint64_t running_total = 0u;
    while (!atomic_load_explicit(assignment->stop_signal, memory_order_acquire)) {
        for (uint64_t i = 0u; i < HASHES_PER_CHUNK; ++i) {
            running_total += mix_bits(next_input++);
        }
        atomic_fetch_add_explicit(&assignment->progress->completed_hashes, HASHES_PER_CHUNK, memory_order_relaxed);
    }
    assignment->hash_total = running_total;
    return NULL;
}

/* 파일에서 0 이상의 정수 하나를 읽는다. 성공 시 0, 파일이 없거나 형식이 틀리면 -1(값은 바꾸지 않는다). */
static int read_unsigned_from_file(const char *path, uint64_t *parsed_number)
{
    FILE *input_file = fopen(path, "r");
    if (input_file == NULL) {
        return -1;
    }
    char line_text[32];
    const char *read_result = fgets(line_text, sizeof line_text, input_file);
    fclose(input_file);
    if (read_result == NULL) {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const unsigned long long candidate = strtoull(line_text, &parse_end, 10);
    if (errno != 0 || parse_end == line_text || line_text[0] == '-') {
        return -1;
    }
    *parsed_number = (uint64_t)candidate;
    return 0;
}

static void read_thermal_zone_type(uint64_t thermal_zone, char *zone_type, size_t capacity)
{
    char type_path[PATH_CAPACITY];
    snprintf(type_path, sizeof type_path, "/sys/class/thermal/thermal_zone%" PRIu64 "/type", thermal_zone);
    snprintf(zone_type, capacity, "n/a");
    FILE *type_file = fopen(type_path, "r");
    if (type_file == NULL) {
        return;
    }
    if (fgets(zone_type, (int)capacity, type_file) != NULL) {
        zone_type[strcspn(zone_type, "\r\n")] = '\0';
    } else {
        snprintf(zone_type, capacity, "n/a");
    }
    fclose(type_file);
}

static void format_optional_reading(char *text, size_t capacity, int read_status, double reading, const char *unit)
{
    if (read_status == 0) {
        snprintf(text, capacity, "%.1f %s", reading, unit);
    } else {
        snprintf(text, capacity, "n/a");
    }
}

static int sleep_one_second(void)
{
    struct timespec remaining = {1, 0};
    while (nanosleep(&remaining, &remaining) != 0) {
        if (errno != EINTR) {
            return -1;
        }
    }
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

static uint64_t sum_progress(progress_counter *counters, size_t thread_count)
{
    uint64_t completed_total = 0u;
    for (size_t i = 0u; i < thread_count; ++i) {
        completed_total += atomic_load_explicit(&counters[i].completed_hashes, memory_order_relaxed);
    }
    return completed_total;
}

static double average_of(const double *values, size_t begin_position, size_t end_position)
{
    double running_total = 0.0;
    for (size_t i = begin_position; i < end_position; ++i) {
        running_total += values[i];
    }
    return running_total / (double)(end_position - begin_position);
}

int main(int argc, char *argv[])
{
    uint64_t duration_seconds = DEFAULT_DURATION_SECONDS;
    uint64_t thread_count = DEFAULT_THREAD_COUNT;
    uint64_t thermal_zone = 0u;
    if (argc > 4 ||
        (argc > 1 && parse_bounded_unsigned(argv[1], MIN_DURATION_SECONDS, MAX_DURATION_SECONDS, &duration_seconds) != 0) ||
        (argc > 2 && parse_bounded_unsigned(argv[2], 1u, MAX_THREAD_COUNT, &thread_count) != 0) ||
        (argc > 3 && parse_bounded_unsigned(argv[3], 0u, MAX_THERMAL_ZONE, &thermal_zone) != 0)) {
        fprintf(stderr, "사용법: %s [duration_seconds %" PRIu64 "~%" PRIu64 "] [thread_count 1~%d] [thermal_zone 0~%" PRIu64 "]\n",
                argv[0], MIN_DURATION_SECONDS, MAX_DURATION_SECONDS, MAX_THREAD_COUNT, MAX_THERMAL_ZONE);
        return EXIT_FAILURE;
    }

    double *rates_per_second = malloc((size_t)duration_seconds * sizeof *rates_per_second);
    if (rates_per_second == NULL) {
        fprintf(stderr, "기록 버퍼를 할당하지 못했다\n");
        return EXIT_FAILURE;
    }
    char temperature_path[PATH_CAPACITY];
    snprintf(temperature_path, sizeof temperature_path, "/sys/class/thermal/thermal_zone%" PRIu64 "/temp", thermal_zone);
    char zone_type[64];
    read_thermal_zone_type(thermal_zone, zone_type, sizeof zone_type);

    progress_counter counters[MAX_THREAD_COUNT];
    worker_assignment assignments[MAX_THREAD_COUNT];
    pthread_t workers[MAX_THREAD_COUNT];
    atomic_bool stop_signal;
    atomic_init(&stop_signal, false);

    printf("스레드 %" PRIu64 "개, %" PRIu64 "초 동안 정수 해시 계산. 온도 센서: thermal_zone%" PRIu64 " (%s)\n",
           thread_count, duration_seconds, thermal_zone, zone_type);
    printf("실행 중 기판을 만지지 않는다. 중단: Ctrl+C\n");
    printf("%6s %16s %10s %12s %12s\n", "second", "M_hashes_per_s", "vs_first", "temperature", "cpu0_clock");
    fflush(stdout);

    size_t created_count = 0u;
    int status = EXIT_SUCCESS;
    for (size_t i = 0u; i < thread_count; ++i) {
        atomic_init(&counters[i].completed_hashes, 0u);
        assignments[i] = (worker_assignment){&counters[i], &stop_signal, 0u};
        const int create_error = pthread_create(&workers[i], NULL, run_until_stopped, &assignments[i]);
        if (create_error != 0) {
            fprintf(stderr, "스레드 생성 실패: %s\n", strerror(create_error));
            status = EXIT_FAILURE;
            break;
        }
        created_count += 1u;
    }

    size_t recorded_seconds = 0u;
    uint64_t previous_total = 0u;
    uint64_t previous_ns = 0u;
    if (status == EXIT_SUCCESS && read_monotonic_timestamp_ns(&previous_ns) != 0) {
        status = EXIT_FAILURE;
    }
    while (status == EXIT_SUCCESS && recorded_seconds < duration_seconds) {
        uint64_t now_ns = 0u;
        if (sleep_one_second() != 0 || read_monotonic_timestamp_ns(&now_ns) != 0) {
            status = EXIT_FAILURE;
            break;
        }
        const uint64_t completed_total = sum_progress(counters, created_count);
        const double rate = (double)(completed_total - previous_total) / ((double)(now_ns - previous_ns) / 1e9) / 1e6;
        rates_per_second[recorded_seconds] = rate;
        previous_total = completed_total;
        previous_ns = now_ns;

        uint64_t temperature_millicelsius = 0u;
        uint64_t clock_khz = 0u;
        char temperature_text[24];
        char clock_text[24];
        format_optional_reading(temperature_text, sizeof temperature_text,
                                read_unsigned_from_file(temperature_path, &temperature_millicelsius),
                                (double)temperature_millicelsius / 1000.0, "C");
        format_optional_reading(clock_text, sizeof clock_text, read_unsigned_from_file(CLOCK_PATH, &clock_khz),
                                (double)clock_khz / 1000.0, "MHz");
        printf("%6zu %16.1f %9.0f%% %12s %12s\n", recorded_seconds + 1u, rate,
               100.0 * rate / rates_per_second[0], temperature_text, clock_text);
        fflush(stdout);
        recorded_seconds += 1u;
    }

    atomic_store_explicit(&stop_signal, true, memory_order_release);
    uint64_t combined_hash_total = 0u;
    for (size_t i = 0u; i < created_count; ++i) {
        const int join_error = pthread_join(workers[i], NULL);
        if (join_error != 0) {
            fprintf(stderr, "스레드 join 실패: %s\n", strerror(join_error));
            status = EXIT_FAILURE;
            continue;
        }
        combined_hash_total ^= assignments[i].hash_total;
    }

    if (status == EXIT_SUCCESS && recorded_seconds >= 2u * SUMMARY_WINDOW_SECONDS) {
        const double first_average = average_of(rates_per_second, 0u, SUMMARY_WINDOW_SECONDS);
        const double last_average = average_of(rates_per_second, recorded_seconds - SUMMARY_WINDOW_SECONDS,
                                                recorded_seconds);
        printf("처음 %d초 평균 %.1f, 마지막 %d초 평균 %.1f M_hashes/s → 유지율 %.0f%% (결과 확인값 %016" PRIx64 ")\n",
               SUMMARY_WINDOW_SECONDS, first_average, SUMMARY_WINDOW_SECONDS, last_average,
               100.0 * last_average / first_average, combined_hash_total);
    }
    free(rates_per_second);
    return status;
}
