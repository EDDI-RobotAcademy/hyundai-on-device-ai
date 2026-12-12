/*
 * ============================================================================
 *  의도적 결함 예제 (교육용) — 이 파일의 코드를 다른 프로그램에 복사하지 않는다.
 * ============================================================================
 *
 * Lab 3: 본문 13~17절의 포인터 사고를 일으키고, 컴파일러 경고와 AddressSanitizer가 무엇을 잡는지 본다.
 * correct를 제외한 모든 시나리오는 의도적으로 잘못된 코드다. 결과는 정의되지 않은 동작이라 보장되지 않는다.
 *
 *   correct                정상: 할당 -> 사용 -> 해제, 해제 후 포인터를 NULL로 (본문 14절)
 *   null-dereference       찾지 못해 NULL을 돌려받고 확인 없이 역참조 (본문 16절)
 *   stack-out-of-bounds    지역 배열을 <= 로 한 칸 더 읽기 (본문 10·12절)
 *   dangling-local         끝난 함수의 지역 변수 주소를 돌려받아 읽기 (본문 13절 자동 저장 기간)
 *   uninitialized-heap     malloc한 공간을 쓰기 전에 읽기 (본문 14절)
 *   use-after-free-alias   한 포인터로 free하고 NULL로 만든 뒤, 같은 주소를 든 다른 포인터로 읽기 (본문 14·15절)
 *   double-free-copy       구조체를 복사해 두 구조체가 같은 버퍼를 가리키고, 둘 다 해제 (본문 16·21절)
 *
 * 각 시나리오 함수 바로 위의 "scenario:" 주석은 warning_survey.py가 경고 위치를 시나리오에 연결할 때 쓴다.
 * 대상: Linux (Raspberry Pi OS, Jetson Linux)의 GCC/Clang. Windows의 MSYS2 UCRT64에는 sanitizer 런타임이 없다.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    READING_COUNT = 4,
    MISSING_SENSOR_ID = 99
};

typedef struct {
    int id;
    int temperature_celsius;
} SensorReading;

typedef struct {
    unsigned char *pixels;      /* 소유권이 누구에게 있는지 타입만으로는 알 수 없다 */
    size_t pixel_count;
} FrameBuffer;

static const SensorReading READINGS[READING_COUNT] = {{1, 21}, {2, 24}, {3, 26}, {4, 23}};

/* 찾으면 그 요소의 주소, 없으면 NULL. 호출한 쪽은 NULL을 확인해야 한다. */
static const SensorReading *find_reading(const SensorReading *readings, size_t count, int sensor_id)
{
    for (size_t i = 0u; i < count; ++i) {
        if (readings[i].id == sensor_id) {
            return &readings[i];
        }
    }
    return NULL;
}

/* scenario: correct */
static int run_correct(void)
{
    int *values = malloc(READING_COUNT * sizeof *values);
    if (values == NULL) {
        fprintf(stderr, "메모리 할당 실패\n");
        return EXIT_FAILURE;
    }
    for (size_t i = 0u; i < READING_COUNT; ++i) {
        values[i] = READINGS[i].temperature_celsius;       /* 읽기 전에 모든 칸을 쓴다 */
    }
    int sum = 0;
    for (size_t i = 0u; i < READING_COUNT; ++i) {          /* < 로 경계 안만 읽는다 */
        sum += values[i];
    }
    free(values);
    values = NULL;                                         /* 이 변수로는 다시 쓰지 못하게 한다 */

    const SensorReading *found = find_reading(READINGS, READING_COUNT, 3);
    if (found == NULL) {
        printf("센서 3을 찾지 못했다\n");
        return EXIT_FAILURE;
    }
    printf("합계 %d, 센서 3의 온도 %d\n", sum, found->temperature_celsius);
    return EXIT_SUCCESS;
}

/* scenario: null-dereference */
static int run_null_dereference(void)
{
    const SensorReading *found = find_reading(READINGS, READING_COUNT, MISSING_SENSOR_ID);
    printf("센서 %d를 찾았다고 가정하고 읽는다\n", MISSING_SENSOR_ID);
    fflush(stdout);
    printf("온도 %d\n", found->temperature_celsius);       /* found는 NULL이다 */
    return EXIT_SUCCESS;
}

/* scenario: stack-out-of-bounds */
static int run_stack_out_of_bounds(void)
{
    int temperatures[READING_COUNT] = {21, 24, 26, 23};
    int sum = 0;
    for (size_t i = 0u; i <= READING_COUNT; ++i) {         /* <= 때문에 temperatures[4]까지 읽는다 */
        sum += temperatures[i];
    }
    printf("합계 %d (네 값의 합은 94)\n", sum);
    return EXIT_SUCCESS;
}

/* scenario: dangling-local */
static int *make_reading_address(void)
{
    int reading = 25;
    return &reading;                                       /* 함수가 끝나면 reading의 수명도 끝난다 */
}

static int run_dangling_local(void)
{
    int *reading_pointer = make_reading_address();
    printf("돌려받은 주소 %p\n", (void *)reading_pointer);
    fflush(stdout);
    printf("그 주소의 값 %d\n", *reading_pointer);
    return EXIT_SUCCESS;
}

/* scenario: uninitialized-heap */
static int run_uninitialized_heap(void)
{
    int *values = malloc(READING_COUNT * sizeof *values);
    if (values == NULL) {
        fprintf(stderr, "메모리 할당 실패\n");
        return EXIT_FAILURE;
    }
    values[0] = 21;                                        /* 나머지 세 칸은 쓰지 않았다 */
    int sum = 0;
    for (size_t i = 0u; i < READING_COUNT; ++i) {
        sum += values[i];
    }
    printf("합계 %d (malloc은 공간을 초기화하지 않는다)\n", sum);
    free(values);
    return EXIT_SUCCESS;
}

/* scenario: use-after-free-alias */
static int run_use_after_free_alias(void)
{
    int *values = malloc(READING_COUNT * sizeof *values);
    if (values == NULL) {
        fprintf(stderr, "메모리 할당 실패\n");
        return EXIT_FAILURE;
    }
    values[0] = 21;
    int *saved = values;                                   /* 같은 주소를 든 두 번째 포인터 */
    free(values);
    values = NULL;                                         /* values만 NULL이 된다. saved는 그대로다 */
    if (saved != NULL) {                                   /* NULL이 아니라고 유효한 것은 아니다 (본문 09절) */
        printf("해제 후 saved[0] = %d\n", saved[0]);
    }
    return EXIT_SUCCESS;
}

/* scenario: double-free-copy */
static int run_double_free_copy(void)
{
    FrameBuffer original = {malloc(16u), 16u};
    if (original.pixels == NULL) {
        fprintf(stderr, "메모리 할당 실패\n");
        return EXIT_FAILURE;
    }
    memset(original.pixels, 0, original.pixel_count);
    FrameBuffer copy = original;                           /* 구조체 복사는 포인터 값만 복사한다 */
    free(original.pixels);
    original.pixels = NULL;
    free(copy.pixels);                                     /* 같은 블록을 두 번째로 해제한다 */
    printf("두 구조체가 같은 버퍼를 각각 해제했다\n");
    return EXIT_SUCCESS;
}

typedef int (*FaultScenario)(void);

typedef struct {
    const char *name;
    const char *description;
    FaultScenario run;
} ScenarioEntry;

static const ScenarioEntry SCENARIOS[] = {
    {"correct", "정상: 할당 -> 사용 -> 해제", run_correct},
    {"null-dereference", "[결함] NULL 확인 없이 역참조", run_null_dereference},
    {"stack-out-of-bounds", "[결함] 지역 배열을 한 칸 더 읽기", run_stack_out_of_bounds},
    {"dangling-local", "[결함] 끝난 함수의 지역 변수 주소 읽기", run_dangling_local},
    {"uninitialized-heap", "[결함] malloc한 공간을 쓰기 전에 읽기", run_uninitialized_heap},
    {"use-after-free-alias", "[결함] 다른 포인터로 해제 후 읽기", run_use_after_free_alias},
    {"double-free-copy", "[결함] 복사한 구조체로 두 번 해제", run_double_free_copy},
};

static void print_usage(const char *program_name)
{
    fprintf(stderr, "사용법: %s <시나리오>\n", program_name);
    for (size_t i = 0u; i < sizeof SCENARIOS / sizeof SCENARIOS[0]; ++i) {
        fprintf(stderr, "  %-22s %s\n", SCENARIOS[i].name, SCENARIOS[i].description);
    }
}

int main(int argc, char *argv[])
{
    if (argc != 2) {
        print_usage(argv[0]);
        return EXIT_FAILURE;
    }
    for (size_t i = 0u; i < sizeof SCENARIOS / sizeof SCENARIOS[0]; ++i) {
        if (strcmp(argv[1], SCENARIOS[i].name) == 0) {
            return SCENARIOS[i].run();
        }
    }
    fprintf(stderr, "알 수 없는 시나리오: %s\n", argv[1]);
    print_usage(argv[0]);
    return EXIT_FAILURE;
}
