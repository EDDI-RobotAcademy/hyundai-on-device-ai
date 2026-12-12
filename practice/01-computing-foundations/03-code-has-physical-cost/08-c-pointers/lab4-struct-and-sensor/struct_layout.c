/*
 * Lab 4 · 구조체의 메모리 배치를 출력한다 (본문 20절).
 *
 *   make layout     (빌드하고 실행)
 *
 * 1) 구조체마다 sizeof, alignof, 필드 크기의 합, 패딩 바이트 수, 필드 시작 위치(offsetof)
 * 2) Example의 12바이트를 그대로 출력한다. 먼저 모든 바이트를 0xAA로 채우고 필드만 쓴 뒤 출력하므로,
 *    필드가 아닌 패딩 바이트에는 0xAA가 남는다. 패딩의 값은 C가 정하지 않는다.
 * 결과는 컴파일러·CPU·ABI에 따라 다를 수 있다. 장비마다 다시 실행해 비교한다.
 */
#include <stdalign.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    char flag;
    int value;
    char state;
} Example;

typedef struct {
    int value;
    char flag;
    char state;
} Reordered;

typedef struct {
    int id;
    float temperature_celsius;
    int status;
} Sensor;

typedef struct {
    double value;
    char flag;
} Reading;

enum {
    PADDING_FILL = 0xAA
};

static const unsigned char EXAMPLE_FLAG = 0x01u;
static const int EXAMPLE_VALUE = 0x01020304;
static const unsigned char EXAMPLE_STATE = 0x02u;

static void print_layout(const char *name, size_t size, size_t alignment, size_t field_total,
                         const char *offsets)
{
    printf("%-10s %6zu %8zu %12zu %8zu   %s\n", name, size, alignment, field_total, size - field_total, offsets);
}

static void print_layouts(void)
{
    char offsets[128];
    /* 한글은 화면에서 두 칸을 차지하지만 printf의 폭은 바이트로 센다. 그래서 머리글은 직접 맞춘다. */
    printf("구조체     sizeof  alignof 필드 크기 합     패딩   필드 시작 위치\n");

    snprintf(offsets, sizeof offsets, "flag@%zu value@%zu state@%zu", offsetof(Example, flag),
             offsetof(Example, value), offsetof(Example, state));
    print_layout("Example", sizeof(Example), alignof(Example), sizeof(char) + sizeof(int) + sizeof(char), offsets);

    snprintf(offsets, sizeof offsets, "value@%zu flag@%zu state@%zu", offsetof(Reordered, value),
             offsetof(Reordered, flag), offsetof(Reordered, state));
    print_layout("Reordered", sizeof(Reordered), alignof(Reordered), sizeof(int) + sizeof(char) + sizeof(char),
                 offsets);

    snprintf(offsets, sizeof offsets, "id@%zu temperature_celsius@%zu status@%zu", offsetof(Sensor, id),
             offsetof(Sensor, temperature_celsius), offsetof(Sensor, status));
    print_layout("Sensor", sizeof(Sensor), alignof(Sensor), sizeof(int) + sizeof(float) + sizeof(int), offsets);

    snprintf(offsets, sizeof offsets, "value@%zu flag@%zu", offsetof(Reading, value), offsetof(Reading, flag));
    print_layout("Reading", sizeof(Reading), alignof(Reading), sizeof(double) + sizeof(char), offsets);
}

static void print_example_bytes(void)
{
    Example example;
    memset(&example, PADDING_FILL, sizeof example);
    example.flag = (char)EXAMPLE_FLAG;
    example.value = EXAMPLE_VALUE;
    example.state = (char)EXAMPLE_STATE;

    unsigned char bytes[sizeof(Example)];
    memcpy(bytes, &example, sizeof example);
    printf("\nExample {flag 0x%02X, value 0x%08X, state 0x%02X}의 %zu바이트 (0xAA로 채운 뒤 필드만 썼다):\n",
           EXAMPLE_FLAG, (unsigned)EXAMPLE_VALUE, EXAMPLE_STATE, sizeof example);
    for (size_t i = 0u; i < sizeof bytes; ++i) {
        printf("%02X%s", bytes[i], (i + 1u < sizeof bytes) ? " " : "\n");
    }
    printf("이 바이트를 그대로 보내면 받는 쪽은 패딩 위치, 바이트 순서, int 크기까지 같아야 읽을 수 있다.\n");
}

int main(void)
{
    print_layouts();
    print_example_bytes();
    return 0;
}
