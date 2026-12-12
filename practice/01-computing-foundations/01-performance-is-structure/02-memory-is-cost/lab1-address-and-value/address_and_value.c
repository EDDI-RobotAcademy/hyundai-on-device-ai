/*
 * Lab 1: 주소는 위치, 값은 내용, 자료형은 크기와 해석 방식이다.
 *
 * 출력되는 주소는 가상 주소이며 실행할 때마다 달라질 수 있다(ASLR, Lab 2).
 * 대상: C11 호스트 환경 (Linux, Raspberry Pi OS, Jetson Linux, 기타 PC).
 */
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { READING_COUNT = 4 };

static void print_type_sizes(void)
{
    printf("[1] 자료형 크기 (바이트) — 이 컴파일러와 플랫폼 기준\n");
    printf("  char=%zu  short=%zu  int=%zu  long=%zu  long long=%zu\n",
           sizeof(char), sizeof(short), sizeof(int), sizeof(long), sizeof(long long));
    printf("  float=%zu  double=%zu  pointer(void *)=%zu  size_t=%zu\n\n",
           sizeof(float), sizeof(double), sizeof(void *), sizeof(size_t));
}

/* 정수 300(0x0000012C)이 4바이트 안에 어떤 순서로 놓이는지 바이트 단위로 본다. */
static void print_integer_bytes(void)
{
    const uint32_t stored_number = 300u;
    const unsigned char *first_byte = (const unsigned char *)&stored_number;

    printf("[2] uint32_t 값 %" PRIu32 " (0x%08" PRIX32 ")을 저장한 4바이트\n",
           stored_number, stored_number);
    for (size_t i = 0u; i < sizeof stored_number; ++i) {
        printf("  주소 %p : 0x%02X\n", (const void *)(first_byte + i), (unsigned int)first_byte[i]);
    }
    if (first_byte[0] == 0x2Cu) {
        printf("  -> 가장 낮은 주소에 최하위 바이트(0x2C)가 있다: little-endian\n\n");
    } else {
        printf("  -> 가장 낮은 주소에 최상위 바이트(0x00)가 있다: big-endian\n\n");
    }
}

/* 같은 4바이트를 다른 자료형으로 해석하면 다른 값이 된다. memcpy는 비트를 그대로 옮긴다. */
static void print_same_bits_different_types(void)
{
    const uint32_t bit_pattern = 0x41200000u;
    float as_float = 0.0f;
    unsigned char as_bytes[sizeof bit_pattern];

    memcpy(&as_float, &bit_pattern, sizeof as_float);
    memcpy(as_bytes, &bit_pattern, sizeof as_bytes);

    printf("[3] 같은 비트 0x%08" PRIX32 ", 다른 해석\n", bit_pattern);
    printf("  uint32_t로 읽으면 : %" PRIu32 "\n", bit_pattern);
    printf("  float로 읽으면    : %g\n", (double)as_float);
    printf("  바이트 4개로 읽으면: %u %u %u %u (메모리 순서)\n\n",
           (unsigned int)as_bytes[0], (unsigned int)as_bytes[1],
           (unsigned int)as_bytes[2], (unsigned int)as_bytes[3]);
}

static void print_value_address_pointer(void)
{
    int32_t lap_count = 7;
    int32_t *lap_count_pointer = &lap_count;

    printf("[4] 값, 주소, 포인터\n");
    printf("  lap_count의 값                : %" PRId32 "\n", lap_count);
    printf("  lap_count의 주소 (&lap_count) : %p\n", (void *)&lap_count);
    printf("  포인터 변수에 담긴 값          : %p\n", (void *)lap_count_pointer);
    printf("  포인터 변수 자신의 주소        : %p\n", (void *)&lap_count_pointer);
    printf("  포인터를 따라간 값 (*pointer)  : %" PRId32 "\n", *lap_count_pointer);

    *lap_count_pointer = 8;
    printf("  *pointer = 8 실행 후 lap_count : %" PRId32 "\n\n", lap_count);
}

/* 배열 원소는 연속된 주소에 놓이고, 원소 사이 거리는 자료형 크기와 같다. */
static void print_array_layout(void)
{
    const int32_t wide_readings[READING_COUNT] = {10, 20, 30, 40};
    const uint8_t narrow_readings[READING_COUNT] = {10u, 20u, 30u, 40u};

    printf("[5] 배열 원소의 주소\n");
    for (size_t i = 0u; i < READING_COUNT; ++i) {
        printf("  wide_readings[%zu]   주소 %p  값 %" PRId32 "\n",
               i, (const void *)&wide_readings[i], wide_readings[i]);
    }
    for (size_t i = 0u; i < READING_COUNT; ++i) {
        printf("  narrow_readings[%zu] 주소 %p  값 %u\n",
               i, (const void *)&narrow_readings[i], (unsigned int)narrow_readings[i]);
    }
    printf("  인접 원소 주소 차이: int32_t %td바이트, uint8_t %td바이트\n",
           (const unsigned char *)&wide_readings[1] - (const unsigned char *)&wide_readings[0],
           (const unsigned char *)&narrow_readings[1] - (const unsigned char *)&narrow_readings[0]);
    printf("  배열 전체 크기   : int32_t %zu바이트, uint8_t %zu바이트\n",
           sizeof wide_readings, sizeof narrow_readings);
}

int main(void)
{
    print_type_sizes();
    print_integer_bytes();
    print_same_bits_different_types();
    print_value_address_pointer();
    print_array_layout();
    return 0;
}
