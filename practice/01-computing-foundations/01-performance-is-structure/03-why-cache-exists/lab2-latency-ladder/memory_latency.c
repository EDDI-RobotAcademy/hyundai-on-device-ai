/*
 * Lab 2: 메모리 접근 지연의 계단 (L1 -> L2 -> L3 -> RAM).
 *
 * 크기별 버퍼마다 두 가지를 잰다.
 *   latency   : 포인터 추적(pointer chasing). 다음에 읽을 위치가 방금 읽은 값으로 정해진다.
 *               앞 읽기가 끝나야 다음 읽기를 시작할 수 있으므로 "한 번 기다리는 시간"이 그대로 드러난다.
 *               캐시 라인(64 B)마다 하나씩, 무작위 순서의 한 바퀴 고리로 연결해 하드웨어 선인출을 피한다.
 *   bandwidth : 같은 버퍼를 처음부터 끝까지 연속으로 읽는다. 1초에 몇 GB를 옮기는지 본다.
 * 버퍼가 각 캐시 단계보다 커지는 순간 latency가 계단처럼 뛴다 (본문 03절, 13절).
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), GCC/Clang, C11 + POSIX clock_gettime.
 * 사용법: memory_latency [buffer_size_kib ...]   (인자가 없으면 4 KiB ~ 64 MiB를 2배씩)
 */
#define _POSIX_C_SOURCE 199309L

#include <errno.h>
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum {
    ASSUMED_LINE_SIZE_BYTES = 64, /* 실제 값은 README의 sysfs 명령으로 확인한다 */
    REPETITION_COUNT = 3,
    MAX_SIZE_COUNT = 24,
    BAR_WIDTH_CHARACTERS = 40
};

static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const uint64_t BYTES_PER_KIB = 1024u;
static const uint64_t MIN_SIZE_KIB = 4u;
static const uint64_t MAX_SIZE_KIB = 256u * 1024u;
static const uint64_t LATENCY_LOAD_COUNT = 8u * 1024u * 1024u;
static const uint64_t MIN_BANDWIDTH_BYTES = 256u * 1024u * 1024u;
static const uint64_t SHUFFLE_SEED = 0x2545F4914F6CDD1Du;
static const size_t SLOTS_PER_LINE = ASSUMED_LINE_SIZE_BYTES / sizeof(size_t);

typedef struct {
    uint64_t buffer_size_kib;
    double latency_ns;
    double bandwidth_gb_per_second;
    size_t chase_end_position;
    uint64_t read_checksum;
} size_measurement;

static uint64_t next_pseudo_random(uint64_t *generator_state)
{
    uint64_t state = *generator_state;
    state ^= state << 13;
    state ^= state >> 7;
    state ^= state << 17;
    *generator_state = state;
    return state;
}

/* 성공 시 0, 실패 시 -1 (*timestamp_ns는 바꾸지 않음). */
static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

/*
 * 각 캐시 라인의 첫 칸에 "다음에 읽을 칸의 위치"를 적어 하나의 고리를 만든다.
 * Sattolo 알고리즘은 모든 라인을 정확히 한 번씩 지나 제자리로 돌아오는 순열을 만든다.
 * 그래서 고리를 따라가면 모든 라인을 빠짐없이 방문하고, 짧은 고리에 갇히지 않는다.
 */
static void build_random_line_cycle(size_t *chase_slots, size_t line_count)
{
    for (size_t line = 0u; line < line_count; ++line) {
        chase_slots[line * SLOTS_PER_LINE] = line;
    }
    uint64_t generator_state = SHUFFLE_SEED;
    for (size_t line = line_count - 1u; line > 0u; --line) {
        const size_t swap_line = (size_t)(next_pseudo_random(&generator_state) % line);
        const size_t moved_target = chase_slots[line * SLOTS_PER_LINE];
        chase_slots[line * SLOTS_PER_LINE] = chase_slots[swap_line * SLOTS_PER_LINE];
        chase_slots[swap_line * SLOTS_PER_LINE] = moved_target;
    }
    for (size_t line = 0u; line < line_count; ++line) {
        chase_slots[line * SLOTS_PER_LINE] *= SLOTS_PER_LINE; /* 라인 번호 -> 배열 위치 */
    }
}

/* 의존적인 읽기: position이 정해져야 다음 읽기를 시작할 수 있다. */
static size_t chase_pointers(const size_t *chase_slots, size_t start_position, uint64_t load_count)
{
    size_t position = start_position;
    for (uint64_t i = 0u; i < load_count; ++i) {
        position = chase_slots[position];
    }
    return position;
}

/* 독립적인 연속 읽기: 다음 주소가 앞 읽기 결과와 무관하므로 CPU가 여러 읽기를 겹쳐 진행할 수 있다. */
static uint64_t read_sequentially(const size_t *chase_slots, size_t slot_count, uint64_t pass_count)
{
    uint64_t first_total = 0u;
    uint64_t second_total = 0u;
    uint64_t third_total = 0u;
    uint64_t fourth_total = 0u;
    for (uint64_t pass = 0u; pass < pass_count; ++pass) {
        for (size_t i = 0u; i + 3u < slot_count; i += 4u) {
            first_total += chase_slots[i];
            second_total += chase_slots[i + 1u];
            third_total += chase_slots[i + 2u];
            fourth_total += chase_slots[i + 3u];
        }
    }
    return first_total + second_total + third_total + fourth_total;
}

static int compare_doubles(const void *left_pointer, const void *right_pointer)
{
    const double left_value = *(const double *)left_pointer;
    const double right_value = *(const double *)right_pointer;
    return (left_value > right_value) - (left_value < right_value);
}

/* 버퍼 하나를 할당·측정·해제한다. 성공 시 0, 실패 시 -1. 모든 경로에서 버퍼를 해제한다. */
static int measure_buffer_size(uint64_t buffer_size_kib, size_measurement *measurement)
{
    const size_t buffer_bytes = (size_t)(buffer_size_kib * BYTES_PER_KIB);
    const size_t slot_count = buffer_bytes / sizeof(size_t);
    const size_t line_count = buffer_bytes / ASSUMED_LINE_SIZE_BYTES;
    size_t *chase_slots = calloc(slot_count, sizeof *chase_slots);
    if (chase_slots == NULL) {
        fprintf(stderr, "%" PRIu64 " KiB 버퍼를 할당하지 못했다\n", buffer_size_kib);
        return -1;
    }
    build_random_line_cycle(chase_slots, line_count);

    double latency_samples_ns[REPETITION_COUNT];
    double bandwidth_samples[REPETITION_COUNT];
    const uint64_t pass_count = (MIN_BANDWIDTH_BYTES + buffer_bytes - 1u) / buffer_bytes;
    size_t position = chase_pointers(chase_slots, 0u, line_count); /* warm-up: 고리 한 바퀴 */
    uint64_t read_checksum = read_sequentially(chase_slots, slot_count, 1u); /* warm-up */
    int status = 0;

    for (size_t repetition = 0u; repetition < REPETITION_COUNT && status == 0; ++repetition) {
        uint64_t start_ns = 0u;
        uint64_t finish_ns = 0u;
        if (read_monotonic_timestamp_ns(&start_ns) != 0) {
            status = -1;
            break;
        }
        position = chase_pointers(chase_slots, position, LATENCY_LOAD_COUNT);
        if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
            status = -1;
            break;
        }
        latency_samples_ns[repetition] = (double)(finish_ns - start_ns) / (double)LATENCY_LOAD_COUNT;

        if (read_monotonic_timestamp_ns(&start_ns) != 0) {
            status = -1;
            break;
        }
        read_checksum ^= read_sequentially(chase_slots, slot_count, pass_count);
        if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
            status = -1;
            break;
        }
        const double bytes_read = (double)buffer_bytes * (double)pass_count;
        bandwidth_samples[repetition] = bytes_read / (double)(finish_ns - start_ns); /* bytes/ns = GB/s */
    }
    free(chase_slots);
    if (status != 0) {
        perror("clock_gettime");
        return -1;
    }

    qsort(latency_samples_ns, REPETITION_COUNT, sizeof latency_samples_ns[0], compare_doubles);
    qsort(bandwidth_samples, REPETITION_COUNT, sizeof bandwidth_samples[0], compare_doubles);
    measurement->buffer_size_kib = buffer_size_kib;
    measurement->latency_ns = latency_samples_ns[REPETITION_COUNT / 2];
    measurement->bandwidth_gb_per_second = bandwidth_samples[REPETITION_COUNT / 2];
    measurement->chase_end_position = position;
    measurement->read_checksum = read_checksum;
    return 0;
}

static void print_measurements(const size_measurement *measurements, size_t measurement_count)
{
    double maximum_latency_ns = 0.0;
    for (size_t i = 0u; i < measurement_count; ++i) {
        if (measurements[i].latency_ns > maximum_latency_ns) {
            maximum_latency_ns = measurements[i].latency_ns;
        }
    }
    printf("\n%10s %11s  %-*s %12s %15s\n", "size_KiB", "latency_ns", BAR_WIDTH_CHARACTERS,
           "latency (막대 길이 = 최대값 대비)", "read_GB/s", "64B/latency");
    for (size_t i = 0u; i < measurement_count; ++i) {
        const size_measurement *measurement = &measurements[i];
        char latency_bar[BAR_WIDTH_CHARACTERS + 1];
        const double bar_fraction = (maximum_latency_ns > 0.0) ? measurement->latency_ns / maximum_latency_ns : 0.0;
        size_t bar_length = (size_t)(bar_fraction * (double)BAR_WIDTH_CHARACTERS + 0.5);
        if (bar_length < 1u) {
            bar_length = 1u;
        }
        memset(latency_bar, '#', bar_length);
        latency_bar[bar_length] = '\0';
        printf("%10" PRIu64 " %11.2f  %-*s %12.2f %15.2f\n", measurement->buffer_size_kib,
               measurement->latency_ns, BAR_WIDTH_CHARACTERS, latency_bar,
               measurement->bandwidth_gb_per_second,
               (double)ASSUMED_LINE_SIZE_BYTES / measurement->latency_ns);
    }
    printf("\n64B/latency: 읽기마다 지연을 그대로 기다린다면 낼 수 있는 대역폭(GB/s). read_GB/s와 비교한다.\n");
}

/* 성공 시 0. 숫자가 아니거나 MIN~MAX 범위 밖이면 -1 (*size_kib는 바꾸지 않음). */
static int parse_size_kib(const char *size_text, uint64_t *size_kib)
{
    if (size_text[0] == '\0' || size_text[0] == '-' || size_text[0] == '+') {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const unsigned long long candidate = strtoull(size_text, &parse_end, 10);
    if (errno != 0 || parse_end == size_text || *parse_end != '\0' ||
        candidate < MIN_SIZE_KIB || candidate > MAX_SIZE_KIB) {
        return -1;
    }
    *size_kib = (uint64_t)candidate;
    return 0;
}

int main(int argc, char *argv[])
{
    uint64_t sizes_kib[MAX_SIZE_COUNT];
    size_t size_count = 0u;

    if (argc == 1) {
        for (uint64_t size_kib = MIN_SIZE_KIB; size_kib <= 64u * 1024u; size_kib *= 2u) {
            sizes_kib[size_count++] = size_kib;
        }
    } else if ((size_t)(argc - 1) > MAX_SIZE_COUNT) {
        fprintf(stderr, "버퍼 크기는 최대 %d개까지 줄 수 있다\n", MAX_SIZE_COUNT);
        return EXIT_FAILURE;
    } else {
        for (int i = 1; i < argc; ++i) {
            if (parse_size_kib(argv[i], &sizes_kib[size_count]) != 0) {
                fprintf(stderr, "버퍼 크기는 %" PRIu64 "~%" PRIu64 " KiB 범위의 정수여야 한다: %s\n",
                        MIN_SIZE_KIB, MAX_SIZE_KIB, argv[i]);
                return EXIT_FAILURE;
            }
            size_count += 1u;
        }
    }

    printf("가정한 캐시 라인 %d B, latency는 %" PRIu64 "회 의존 읽기, read는 최소 %" PRIu64
           " MiB 연속 읽기. 각 %d회 측정의 median\n",
           ASSUMED_LINE_SIZE_BYTES, LATENCY_LOAD_COUNT, MIN_BANDWIDTH_BYTES / (BYTES_PER_KIB * BYTES_PER_KIB),
           REPETITION_COUNT);

    size_measurement measurements[MAX_SIZE_COUNT];
    for (size_t i = 0u; i < size_count; ++i) {
        if (measure_buffer_size(sizes_kib[i], &measurements[i]) != 0) {
            return EXIT_FAILURE;
        }
        printf("  %" PRIu64 " KiB 측정 완료 (latency %.2f ns, checksum %zu/%" PRIu64 ")\n",
               sizes_kib[i], measurements[i].latency_ns, measurements[i].chase_end_position,
               measurements[i].read_checksum);
        fflush(stdout);
    }
    print_measurements(measurements, size_count);
    return EXIT_SUCCESS;
}
