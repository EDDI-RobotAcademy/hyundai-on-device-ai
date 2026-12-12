/*
 * ============================================================================
 *  의도적 결함 예제 (교육용) — 이 파일의 코드를 다른 프로그램에 복사하지 않는다.
 * ============================================================================
 *
 * Lab 3: 본문 09절의 메모리 오류를 직접 일으키고, 도구(AddressSanitizer)로 잡는다.
 * 시나리오 하나를 골라 실행한다. correct를 제외한 모든 시나리오는 의도적으로 잘못된 코드다.
 *
 *   correct                정상 수명주기: 할당 -> 사용 -> 해제 (본문 07절 예제)
 *   leak                   해제하지 않은 할당 (Memory Leak)
 *   use-after-free         해제한 블록을 다시 읽기 (Use After Free, 정의되지 않은 동작)
 *   heap-overflow          할당한 크기를 넘어 쓰기 (경계 초과, 정의되지 않은 동작)
 *   double-free            같은 블록을 두 번 해제 (정의되지 않은 동작)
 *   invalid-address        NULL 주소에 쓰기 (잘못된 주소 접근)
 *   deep-recursion [깊이]  깊이만큼 재귀 호출. 깊이가 크면 Stack Overflow
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), GCC/Clang. Makefile 참고.
 */
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    NUMBER_COUNT = 3,
    LEAKED_BLOCK_COUNT = 10,
    LEAKED_BLOCK_BYTES = 1024,
    STACK_FRAME_PADDING_BYTES = 1024
};

static const uint32_t DEFAULT_RECURSION_DEPTH = 1000u;
static const uint32_t MAX_RECURSION_DEPTH = 10000000u;

typedef int (*fault_scenario)(const char *scenario_argument);

typedef struct {
    const char *scenario_name;
    const char *scenario_description;
    fault_scenario run_scenario;
} scenario_entry;

/* 정상 예제. 모든 경로에서 할당한 블록을 정확히 한 번 해제한다. */
static int run_correct_lifecycle(const char *scenario_argument)
{
    (void)scenario_argument;
    int32_t *numbers = malloc(NUMBER_COUNT * sizeof *numbers);
    if (numbers == NULL) {
        fprintf(stderr, "메모리 확보 실패\n");
        return EXIT_FAILURE;
    }
    numbers[0] = 10;
    numbers[1] = 20;
    numbers[2] = 30;
    printf("numbers = {%" PRId32 ", %" PRId32 ", %" PRId32 "}\n", numbers[0], numbers[1], numbers[2]);

    free(numbers);
    numbers = NULL; /* 해제한 주소를 다시 쓰지 않도록 포인터를 비운다 */
    printf("할당 -> 사용 -> 해제 완료\n");
    return EXIT_SUCCESS;
}

/* 의도적 결함: 블록을 할당만 하고 해제하지 않는다. 포인터를 잃어버리면 다시는 해제할 수 없다. */
static int run_memory_leak(const char *scenario_argument)
{
    (void)scenario_argument;
    size_t touched_byte_total = 0u;
    for (size_t i = 0u; i < LEAKED_BLOCK_COUNT; ++i) {
        unsigned char *leaked_block = malloc(LEAKED_BLOCK_BYTES);
        if (leaked_block == NULL) {
            fprintf(stderr, "메모리 확보 실패\n");
            return EXIT_FAILURE;
        }
        memset(leaked_block, 0xAB, LEAKED_BLOCK_BYTES);
        touched_byte_total += LEAKED_BLOCK_BYTES;
        /* free(leaked_block); 가 빠져 있다 — 다음 반복에서 이 주소를 잃는다 */
    }
    printf("%zu바이트를 할당하고 해제하지 않았다\n", touched_byte_total);
    return EXIT_SUCCESS;
}

/* 의도적 결함: free 이후 같은 주소를 읽는다. */
static int run_use_after_free(const char *scenario_argument)
{
    (void)scenario_argument;
    int32_t *numbers = malloc(NUMBER_COUNT * sizeof *numbers);
    if (numbers == NULL) {
        fprintf(stderr, "메모리 확보 실패\n");
        return EXIT_FAILURE;
    }
    numbers[0] = 10;
    free(numbers);
    printf("해제 후 numbers[0] = %" PRId32 "\n", numbers[0]); /* 정의되지 않은 동작 */
    return EXIT_SUCCESS;
}

/* 의도적 결함: 원소 3개짜리 블록의 4번째 칸(numbers[3])에 쓴다. */
static int run_heap_overflow(const char *scenario_argument)
{
    (void)scenario_argument;
    const size_t element_count = NUMBER_COUNT;
    int32_t *numbers = malloc(element_count * sizeof *numbers);
    if (numbers == NULL) {
        fprintf(stderr, "메모리 확보 실패\n");
        return EXIT_FAILURE;
    }
    for (size_t i = 0u; i <= element_count; ++i) { /* <= 때문에 한 칸 넘어간다 */
        numbers[i] = (int32_t)(10u * (i + 1u));
    }
    printf("numbers[0..3]에 썼다 (마지막 칸은 할당 범위 밖)\n");
    free(numbers);
    return EXIT_SUCCESS;
}

/* 의도적 결함: 같은 블록을 두 번 해제한다. */
static int run_double_free(const char *scenario_argument)
{
    (void)scenario_argument;
    int32_t *numbers = malloc(NUMBER_COUNT * sizeof *numbers);
    if (numbers == NULL) {
        fprintf(stderr, "메모리 확보 실패\n");
        return EXIT_FAILURE;
    }
    int32_t *same_block_alias = numbers; /* 실제 코드에서는 다른 함수가 같은 주소를 들고 있는 경우가 많다 */
    free(numbers);
    free(same_block_alias); /* 정의되지 않은 동작 */
    printf("같은 블록을 두 번 해제했다\n");
    return EXIT_SUCCESS;
}

/* 의도적 결함: 주소 0(NULL)에 쓴다. 이 주소는 프로세스에 매핑되어 있지 않다. */
static int run_invalid_address(const char *scenario_argument)
{
    (void)scenario_argument;
    volatile int32_t *invalid_pointer = NULL;
    printf("주소 %p에 쓰기를 시도한다\n", (void *)invalid_pointer);
    fflush(stdout);
    *invalid_pointer = 7; /* 정의되지 않은 동작: Linux에서는 보통 Segmentation fault */
    printf("이 줄이 출력되면 안 된다\n");
    return EXIT_SUCCESS;
}

/*
 * 호출마다 약 STACK_FRAME_PADDING_BYTES 이상의 Stack을 사용한다.
 * 재귀 호출 뒤에도 frame_padding을 읽으므로 컴파일러가 프레임을 재사용(꼬리 호출 최적화)할 수 없다.
 */
static uint32_t descend_recursively(uint32_t remaining_depth)
{
    volatile unsigned char frame_padding[STACK_FRAME_PADDING_BYTES];
    frame_padding[0] = (unsigned char)(remaining_depth & 0xFFu);
    if (remaining_depth == 0u) {
        return frame_padding[0];
    }
    const uint32_t deeper_total = descend_recursively(remaining_depth - 1u);
    return deeper_total + frame_padding[0];
}

/* 깊이가 작으면 정상 동작, 크면 Stack Overflow. 어느 깊이에서 넘치는지가 이 시나리오의 질문이다. */
static int run_deep_recursion(const char *scenario_argument)
{
    uint32_t recursion_depth = DEFAULT_RECURSION_DEPTH;
    if (scenario_argument != NULL) {
        char *parse_end = NULL;
        errno = 0;
        const unsigned long long candidate = strtoull(scenario_argument, &parse_end, 10);
        if (scenario_argument[0] == '-' || errno != 0 || parse_end == scenario_argument ||
            *parse_end != '\0' || candidate > MAX_RECURSION_DEPTH) {
            fprintf(stderr, "깊이는 0~%" PRIu32 " 정수여야 한다: %s\n", MAX_RECURSION_DEPTH,
                    scenario_argument);
            return EXIT_FAILURE;
        }
        recursion_depth = (uint32_t)candidate;
    }
    printf("재귀 깊이 %" PRIu32 " (호출당 최소 %d바이트 -> 최소 약 %" PRIu64 " KiB의 Stack 필요)\n",
           recursion_depth, STACK_FRAME_PADDING_BYTES,
           ((uint64_t)recursion_depth + 1u) * STACK_FRAME_PADDING_BYTES / 1024u);
    fflush(stdout);
    const uint32_t checksum = descend_recursively(recursion_depth);
    printf("정상 종료 (checksum %" PRIu32 ")\n", checksum);
    return EXIT_SUCCESS;
}

static const scenario_entry SCENARIOS[] = {
    {"correct", "정상 수명주기: 할당 -> 사용 -> 해제", run_correct_lifecycle},
    {"leak", "[결함] 해제하지 않은 할당", run_memory_leak},
    {"use-after-free", "[결함] 해제한 블록 다시 읽기", run_use_after_free},
    {"heap-overflow", "[결함] 할당 크기를 넘어 쓰기", run_heap_overflow},
    {"double-free", "[결함] 같은 블록 두 번 해제", run_double_free},
    {"invalid-address", "[결함] NULL 주소에 쓰기", run_invalid_address},
    {"deep-recursion", "깊이 인자만큼 재귀 (기본 1000, 크면 Stack Overflow)", run_deep_recursion},
};

static void print_usage(const char *program_name)
{
    fprintf(stderr, "사용법: %s <시나리오> [깊이]\n", program_name);
    for (size_t i = 0u; i < sizeof SCENARIOS / sizeof SCENARIOS[0]; ++i) {
        fprintf(stderr, "  %-16s %s\n", SCENARIOS[i].scenario_name, SCENARIOS[i].scenario_description);
    }
}

int main(int argc, char *argv[])
{
    if (argc < 2 || argc > 3) {
        print_usage(argv[0]);
        return EXIT_FAILURE;
    }
    const char *scenario_argument = (argc == 3) ? argv[2] : NULL;
    for (size_t i = 0u; i < sizeof SCENARIOS / sizeof SCENARIOS[0]; ++i) {
        if (strcmp(argv[1], SCENARIOS[i].scenario_name) == 0) {
            if (scenario_argument != NULL && SCENARIOS[i].run_scenario != run_deep_recursion) {
                fprintf(stderr, "%s 시나리오는 추가 인자를 받지 않는다\n", argv[1]);
                return EXIT_FAILURE;
            }
            return SCENARIOS[i].run_scenario(scenario_argument);
        }
    }
    fprintf(stderr, "알 수 없는 시나리오: %s\n", argv[1]);
    print_usage(argv[0]);
    return EXIT_FAILURE;
}
