/*
 * Lab 4: 같은 클록, 같은 연산 개수, 다른 실행 시간.
 *
 * 두 워크로드는 모두 "64비트 곱셈 + 덧셈"을 operation_count번 수행한다.
 *   - dependent:   매 연산이 직전 연산의 결과를 입력으로 쓴다 (한 줄로 이어진 사슬).
 *   - independent: 서로 무관한 사슬 4개를 번갈아 계산한다 (같은 총 연산 수).
 * 두 반복문 모두 1회에 연산 4개를 수행하므로 명령어 수는 같다.
 * 다른 것은 의존성뿐이며, 그 때문에 CPU가 겹쳐 실행할 수 있는 정도가 달라진다.
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), GCC/Clang, C11 + POSIX clock_gettime.
 * 사용법: dependency_chain [operation_count] [repetition_count] [both|dependent|independent]
 */
#define _POSIX_C_SOURCE 199309L

#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum {
    INDEPENDENT_CHAIN_COUNT = 4,
    DEFAULT_REPETITION_COUNT = 7,
    MAX_REPETITION_COUNT = 101
};

static const uint64_t DEFAULT_OPERATION_COUNT = 200000000u;
static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;

/* 64비트 선형 합동 생성기(LCG) 상수 (Knuth MMIX). 곱셈 결과를 다음 입력으로 쓰는 사슬을 만든다. */
static const uint64_t CHAIN_MULTIPLIER = 6364136223846793005u;
static const uint64_t CHAIN_INCREMENT = 1442695040888963407u;
static const uint64_t CHAIN_SEED = 12345u;

/*
 * 최적화 장벽. 명령어를 하나도 만들지 않지만, 컴파일러에게 "이 변수가 레지스터 안에서 알 수 없게 바뀌었다"고 알린다.
 * 장벽이 없으면 컴파일러는 x*M+C를 연속 4번 하는 코드를 x*M^4+C' 한 번으로 합쳐 버린다.
 * 즉 측정하려던 연산 자체가 사라진다. (GCC 16.2 -O2에서 실제로 확인됨, README 참고)
 * 두 워크로드의 모든 연산 뒤에 똑같이 적용하므로 명령어 수는 여전히 같다.
 */
#if defined(__GNUC__) || defined(__clang__)
#define KEEP_IN_REGISTER(chain_state) __asm__ volatile("" : "+r"(chain_state))
#else
#error "GCC 또는 Clang이 필요하다 (최적화 장벽에 GNU inline asm을 사용한다)"
#endif

typedef uint64_t (*chain_workload)(uint64_t operation_count, uint64_t seed);

typedef enum {
    WORKLOAD_SELECTION_BOTH,
    WORKLOAD_SELECTION_DEPENDENT,
    WORKLOAD_SELECTION_INDEPENDENT
} workload_selection;

typedef struct {
    uint64_t minimum_elapsed_ns;
    uint64_t median_elapsed_ns;
    uint64_t checksum;
} workload_measurement;

/*
 * 전제: operation_count는 INDEPENDENT_CHAIN_COUNT의 배수 (main에서 검증).
 * 반복 1회에 연산 4개를 넣어 independent와 반복문 관리 명령(카운터 증가, 비교, 분기)의 비율을 맞춘다.
 * 그래야 두 워크로드의 명령어 수가 같아지고, 차이는 의존성(CPI)에서만 나온다.
 */
static uint64_t run_dependent_chain(uint64_t operation_count, uint64_t seed)
{
    uint64_t chain_state = seed;
    const uint64_t round_count = operation_count / INDEPENDENT_CHAIN_COUNT;
    for (uint64_t i = 0u; i < round_count; ++i) {
        chain_state = chain_state * CHAIN_MULTIPLIER + CHAIN_INCREMENT;
        KEEP_IN_REGISTER(chain_state);
        chain_state = chain_state * CHAIN_MULTIPLIER + CHAIN_INCREMENT;
        KEEP_IN_REGISTER(chain_state);
        chain_state = chain_state * CHAIN_MULTIPLIER + CHAIN_INCREMENT;
        KEEP_IN_REGISTER(chain_state);
        chain_state = chain_state * CHAIN_MULTIPLIER + CHAIN_INCREMENT;
        KEEP_IN_REGISTER(chain_state);
    }
    return chain_state;
}

/* 전제: operation_count는 INDEPENDENT_CHAIN_COUNT의 배수 (main에서 검증). */
static uint64_t run_independent_chains(uint64_t operation_count, uint64_t seed)
{
    uint64_t first_chain = seed;
    uint64_t second_chain = seed + 1u;
    uint64_t third_chain = seed + 2u;
    uint64_t fourth_chain = seed + 3u;
    const uint64_t round_count = operation_count / INDEPENDENT_CHAIN_COUNT;
    for (uint64_t i = 0u; i < round_count; ++i) {
        first_chain = first_chain * CHAIN_MULTIPLIER + CHAIN_INCREMENT;
        KEEP_IN_REGISTER(first_chain);
        second_chain = second_chain * CHAIN_MULTIPLIER + CHAIN_INCREMENT;
        KEEP_IN_REGISTER(second_chain);
        third_chain = third_chain * CHAIN_MULTIPLIER + CHAIN_INCREMENT;
        KEEP_IN_REGISTER(third_chain);
        fourth_chain = fourth_chain * CHAIN_MULTIPLIER + CHAIN_INCREMENT;
        KEEP_IN_REGISTER(fourth_chain);
    }
    /* 네 사슬의 결과를 모두 사용해야 컴파일러가 계산을 지우지 않는다. */
    return first_chain ^ second_chain ^ third_chain ^ fourth_chain;
}

/* 성공 시 0을 반환하고 *timestamp_ns를 채운다. 실패 시 -1을 반환하며 *timestamp_ns는 바꾸지 않는다. */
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
 * 성공 시 0을 반환하고 *parsed_number를 채운다.
 * 실패(숫자가 아님, 음수 부호, 범위 초과, 뒤에 남는 문자) 시 -1을 반환하며 *parsed_number는 바꾸지 않는다.
 */
static int parse_unsigned_argument(const char *argument_text, uint64_t *parsed_number)
{
    if (argument_text[0] == '\0' || argument_text[0] == '-' || argument_text[0] == '+') {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const unsigned long long candidate = strtoull(argument_text, &parse_end, 10);
    if (errno != 0 || parse_end == argument_text || *parse_end != '\0') {
        return -1;
    }
    *parsed_number = (uint64_t)candidate;
    return 0;
}

static int compare_elapsed_ns(const void *left_pointer, const void *right_pointer)
{
    const uint64_t left_elapsed_ns = *(const uint64_t *)left_pointer;
    const uint64_t right_elapsed_ns = *(const uint64_t *)right_pointer;
    return (left_elapsed_ns > right_elapsed_ns) - (left_elapsed_ns < right_elapsed_ns);
}

/*
 * warm-up 1회 후 repetition_count회 측정한다.
 * 전제: 1 <= repetition_count <= MAX_REPETITION_COUNT.
 * 성공 시 0, 시계 읽기 실패 시 -1을 반환한다. 실패 시 *measurement는 바꾸지 않는다.
 */
static int measure_workload(chain_workload workload,
                            uint64_t operation_count,
                            size_t repetition_count,
                            workload_measurement *measurement)
{
    uint64_t elapsed_samples_ns[MAX_REPETITION_COUNT];
    uint64_t checksum = workload(operation_count, CHAIN_SEED); /* warm-up: 클록 상승, 캐시 적재 */

    for (size_t repetition = 0u; repetition < repetition_count; ++repetition) {
        uint64_t start_ns = 0u;
        uint64_t finish_ns = 0u;
        if (read_monotonic_timestamp_ns(&start_ns) != 0) {
            return -1;
        }
        checksum ^= workload(operation_count, CHAIN_SEED + repetition);
        if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
            return -1;
        }
        elapsed_samples_ns[repetition] = finish_ns - start_ns;
    }

    qsort(elapsed_samples_ns, repetition_count, sizeof elapsed_samples_ns[0], compare_elapsed_ns);
    measurement->minimum_elapsed_ns = elapsed_samples_ns[0];
    measurement->median_elapsed_ns = elapsed_samples_ns[repetition_count / 2u];
    measurement->checksum = checksum;
    return 0;
}

static void print_measurement(const char *workload_name,
                              const workload_measurement *measurement,
                              uint64_t operation_count)
{
    const double operation_total = (double)operation_count;
    printf("%-12s %14.3f %16.3f   0x%016" PRIx64 "\n",
           workload_name,
           (double)measurement->minimum_elapsed_ns / operation_total,
           (double)measurement->median_elapsed_ns / operation_total,
           measurement->checksum);
}

static void print_usage(const char *program_name)
{
    fprintf(stderr,
            "사용법: %s [operation_count] [repetition_count] [both|dependent|independent]\n"
            "  operation_count : %d의 배수, 1 이상 (기본 %" PRIu64 ")\n"
            "  repetition_count: 1~%d (기본 %d)\n",
            program_name, INDEPENDENT_CHAIN_COUNT, DEFAULT_OPERATION_COUNT,
            MAX_REPETITION_COUNT, DEFAULT_REPETITION_COUNT);
}

static int parse_workload_selection(const char *selection_text, workload_selection *selection)
{
    if (strcmp(selection_text, "both") == 0) {
        *selection = WORKLOAD_SELECTION_BOTH;
    } else if (strcmp(selection_text, "dependent") == 0) {
        *selection = WORKLOAD_SELECTION_DEPENDENT;
    } else if (strcmp(selection_text, "independent") == 0) {
        *selection = WORKLOAD_SELECTION_INDEPENDENT;
    } else {
        return -1;
    }
    return 0;
}

int main(int argc, char *argv[])
{
    uint64_t operation_count = DEFAULT_OPERATION_COUNT;
    uint64_t requested_repetition_count = DEFAULT_REPETITION_COUNT;
    workload_selection selection = WORKLOAD_SELECTION_BOTH;

    if (argc > 4) {
        print_usage(argv[0]);
        return EXIT_FAILURE;
    }
    if (argc > 1 && (parse_unsigned_argument(argv[1], &operation_count) != 0 ||
                     operation_count == 0u ||
                     operation_count % INDEPENDENT_CHAIN_COUNT != 0u)) {
        fprintf(stderr, "operation_count가 올바르지 않다: %s\n", argv[1]);
        print_usage(argv[0]);
        return EXIT_FAILURE;
    }
    if (argc > 2 && (parse_unsigned_argument(argv[2], &requested_repetition_count) != 0 ||
                     requested_repetition_count == 0u ||
                     requested_repetition_count > MAX_REPETITION_COUNT)) {
        fprintf(stderr, "repetition_count가 올바르지 않다: %s\n", argv[2]);
        print_usage(argv[0]);
        return EXIT_FAILURE;
    }
    if (argc > 3 && parse_workload_selection(argv[3], &selection) != 0) {
        fprintf(stderr, "워크로드 이름이 올바르지 않다: %s\n", argv[3]);
        print_usage(argv[0]);
        return EXIT_FAILURE;
    }
    const size_t repetition_count = (size_t)requested_repetition_count;

    printf("operation_count=%" PRIu64 " repetition_count=%zu (warm-up 1회 제외)\n",
           operation_count, repetition_count);
    printf("%-12s %14s %16s   %s\n", "workload", "min ns/op", "median ns/op", "checksum");

    workload_measurement dependent_measurement = {0u, 0u, 0u};
    workload_measurement independent_measurement = {0u, 0u, 0u};

    if (selection != WORKLOAD_SELECTION_INDEPENDENT) {
        if (measure_workload(run_dependent_chain, operation_count, repetition_count,
                             &dependent_measurement) != 0) {
            perror("clock_gettime");
            return EXIT_FAILURE;
        }
        print_measurement("dependent", &dependent_measurement, operation_count);
    }
    if (selection != WORKLOAD_SELECTION_DEPENDENT) {
        if (measure_workload(run_independent_chains, operation_count, repetition_count,
                             &independent_measurement) != 0) {
            perror("clock_gettime");
            return EXIT_FAILURE;
        }
        print_measurement("independent", &independent_measurement, operation_count);
    }

    if (selection == WORKLOAD_SELECTION_BOTH && independent_measurement.median_elapsed_ns > 0u) {
        printf("median 비율 (dependent / independent): %.2f\n",
               (double)dependent_measurement.median_elapsed_ns /
                   (double)independent_measurement.median_elapsed_ns);
    }
    return EXIT_SUCCESS;
}
