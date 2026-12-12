/*
 * Lab 2 연습 점검기. 학습자의 byte_exercises.c와 함께 빌드해 실행한다 (make check).
 * 종료 코드: 0 모두 통과, 1 통과하지 못한 사례가 있음, 그 밖의 값은 학습자 코드가 프로그램을 멈춘 것.
 *
 * 필드 함수는 가능한 모든 (shift, width)와 0~255의 모든 값을, to_signed_16은 0~65535의 모든 값을 확인한다.
 * 기대값은 비트 연산자 없이 곱셈·나눗셈·나머지로 계산한다.
 */
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "byte_exercises.h"
#include "exercise_check.h"

enum {
    VALUE_COUNT = 256,
    GUARD_BYTE = 0xEE
};

static const uint8_t UNTOUCHED_FIELD = 0x77u;
static const uint16_t UNTOUCHED_WORD = 0xBEEFu;

static unsigned power_of_two(unsigned exponent)
{
    unsigned power = 1u;
    for (unsigned i = 0u; i < exponent; ++i) {
        power *= 2u;
    }
    return power;
}

static unsigned expected_field(unsigned value, unsigned shift, unsigned width)
{
    return (value / power_of_two(shift)) % power_of_two(width);
}

static unsigned expected_inserted(unsigned value, unsigned shift, unsigned width, unsigned field)
{
    const unsigned old_field = expected_field(value, shift, width);
    return value - old_field * power_of_two(shift) + field * power_of_two(shift);
}

static const char *result_name(ByteResult result)
{
    switch (result) {
    case BYTE_RESULT_OK:
        return "BYTE_RESULT_OK";
    case BYTE_RESULT_NULL_ARGUMENT:
        return "BYTE_RESULT_NULL_ARGUMENT";
    case BYTE_RESULT_INVALID_FIELD:
        return "BYTE_RESULT_INVALID_FIELD";
    case BYTE_RESULT_VALUE_TOO_LARGE:
        return "BYTE_RESULT_VALUE_TOO_LARGE";
    case BYTE_RESULT_OUT_OF_BOUNDS:
        return "BYTE_RESULT_OUT_OF_BOUNDS";
    }
    return "(알 수 없는 값)";
}

static void check_result(ByteResult expected, ByteResult actual, const char *description)
{
    check_text(result_name(expected), result_name(actual), description);
}

static void check_extract_field(void)
{
    check_function("extract_field");
    for (unsigned width = 1u; width <= 8u; ++width) {
        bool all_match = true;
        for (unsigned shift = 0u; shift + width <= 8u; ++shift) {
            for (unsigned value = 0u; value < VALUE_COUNT; ++value) {
                uint8_t field = UNTOUCHED_FIELD;
                const ByteResult result = extract_field((uint8_t)value, shift, width, &field);
                all_match = all_match && result == BYTE_RESULT_OK && field == expected_field(value, shift, width);
            }
        }
        char description[96];
        snprintf(description, sizeof description, "폭 %u: 가능한 모든 shift와 0~255의 모든 값", width);
        check_that(all_match, description);
    }
    uint8_t field = UNTOUCHED_FIELD;
    extract_field(0xB2u, 4u, 3u, &field);
    check_integer(3, field, "0xB2의 bit 6~4 → 3 (본문 11절)");
    extract_field(0xB2u, 0u, 4u, &field);
    check_integer(2, field, "0xB2의 bit 3~0 → 2");

    field = UNTOUCHED_FIELD;
    check_result(BYTE_RESULT_INVALID_FIELD, extract_field(0xB2u, 6u, 3u, &field), "shift 6, width 3은 bit 8을 넘는다");
    check_integer(UNTOUCHED_FIELD, field, "거절하면 *field를 바꾸지 않는다");
    check_result(BYTE_RESULT_INVALID_FIELD, extract_field(0xB2u, 0u, 0u, &field), "width 0");
    check_result(BYTE_RESULT_INVALID_FIELD, extract_field(0xB2u, 0u, 9u, &field), "width 9");
    check_result(BYTE_RESULT_INVALID_FIELD, extract_field(0xB2u, UINT_MAX - 1u, 3u, &field),
                 "shift UINT_MAX - 1 (shift + width가 넘쳐 작은 수가 되어도 거절)");
    check_result(BYTE_RESULT_NULL_ARGUMENT, extract_field(0xB2u, 4u, 3u, NULL), "field가 NULL");
}

static void check_insert_field(void)
{
    check_function("insert_field");
    for (unsigned width = 1u; width <= 8u; ++width) {
        bool all_match = true;
        for (unsigned shift = 0u; shift + width <= 8u; ++shift) {
            const unsigned field_limit = power_of_two(width);
            for (unsigned value = 0u; value < VALUE_COUNT; ++value) {
                for (unsigned field = 0u; field < field_limit; field += (field_limit > 16u) ? 37u : 1u) {
                    uint8_t changed = (uint8_t)value;
                    const ByteResult result = insert_field(&changed, shift, width, (uint8_t)field);
                    all_match = all_match && result == BYTE_RESULT_OK &&
                                changed == expected_inserted(value, shift, width, field);
                }
            }
        }
        char description[120];
        snprintf(description, sizeof description, "폭 %u: 필드만 바뀌고 다른 비트는 그대로 (모든 shift, 0~255)", width);
        check_that(all_match, description);
    }
    uint8_t value = 0xB2u;
    insert_field(&value, 4u, 3u, 5u);
    check_integer(0xD2, value, "0xB2의 모드를 5로 → 0xD2");
    value = 0xA1u;
    insert_field(&value, 2u, 1u, 1u);
    check_integer(0xA5, value, "0xA1의 bit 2를 1로 → 0xA5 (본문 10절)");

    value = 0xB2u;
    check_result(BYTE_RESULT_VALUE_TOO_LARGE, insert_field(&value, 4u, 3u, 8u), "폭 3에 8은 담기지 않는다");
    check_integer(0xB2, value, "거절하면 값을 바꾸지 않는다");
    check_result(BYTE_RESULT_INVALID_FIELD, insert_field(&value, 7u, 2u, 1u), "shift 7, width 2는 bit 8을 넘는다");
    check_integer(0xB2, value, "필드가 틀리면 값을 바꾸지 않는다");
    check_result(BYTE_RESULT_NULL_ARGUMENT, insert_field(NULL, 4u, 3u, 1u), "value가 NULL");
}

static void check_read_u16_big_endian(void)
{
    check_function("read_u16_big_endian");
    const uint8_t packet[] = {0xA5u, 0x82u, 0x01u, 0x5Eu, GUARD_BYTE};
    uint16_t value = UNTOUCHED_WORD;
    check_result(BYTE_RESULT_OK, read_u16_big_endian(packet, 4u, 2u, &value), "{A5 82 01 5E}의 offset 2");
    check_integer(350, value, "0x01, 0x5E → 350 (본문 18절)");
    read_u16_big_endian(packet, 4u, 0u, &value);
    check_integer(0xA582, value, "offset 0 → 0xA582 (상위 바이트 먼저)");
    const uint8_t extremes[] = {0xFFu, 0xFFu, 0x00u, 0x00u};
    read_u16_big_endian(extremes, 4u, 0u, &value);
    check_integer(0xFFFF, value, "FF FF → 65535");
    read_u16_big_endian(extremes, 4u, 1u, &value);
    check_integer(0xFF00, value, "FF 00 → 65280");

    value = UNTOUCHED_WORD;
    check_result(BYTE_RESULT_OUT_OF_BOUNDS, read_u16_big_endian(packet, 4u, 3u, &value),
                 "길이 4에서 offset 3 (bytes[4]는 배열 밖)");
    check_integer(UNTOUCHED_WORD, value, "범위 밖이면 *value를 바꾸지 않는다");
    check_result(BYTE_RESULT_OUT_OF_BOUNDS, read_u16_big_endian(packet, 1u, 0u, &value), "길이 1");
    check_result(BYTE_RESULT_OUT_OF_BOUNDS, read_u16_big_endian(packet, 4u, SIZE_MAX, &value),
                 "offset SIZE_MAX (offset + 2가 넘쳐도 거절)");
    check_result(BYTE_RESULT_NULL_ARGUMENT, read_u16_big_endian(NULL, 4u, 0u, &value), "bytes가 NULL");
    check_result(BYTE_RESULT_NULL_ARGUMENT, read_u16_big_endian(packet, 4u, 0u, NULL), "value가 NULL");
}

static void check_write_u16_big_endian(void)
{
    check_function("write_u16_big_endian");
    uint8_t bytes[5];
    memset(bytes, GUARD_BYTE, sizeof bytes);
    check_result(BYTE_RESULT_OK, write_u16_big_endian(0x0102u, bytes, 4u, 1u), "0x0102를 offset 1에");
    const uint8_t expected[] = {GUARD_BYTE, 0x01u, 0x02u, GUARD_BYTE, GUARD_BYTE};
    check_that(memcmp(bytes, expected, sizeof bytes) == 0, "→ ?? 01 02 ?? (다른 칸은 그대로)");

    memset(bytes, GUARD_BYTE, sizeof bytes);
    write_u16_big_endian(300u, bytes, 4u, 2u);
    check_that(bytes[2] == 0x01u && bytes[3] == 0x2Cu && bytes[4] == GUARD_BYTE,
               "300을 offset 2에 → 01 2C, 배열 밖(bytes[4])은 그대로");

    memset(bytes, GUARD_BYTE, sizeof bytes);
    check_result(BYTE_RESULT_OUT_OF_BOUNDS, write_u16_big_endian(0x0102u, bytes, 4u, 3u), "길이 4에서 offset 3");
    check_that(bytes[3] == GUARD_BYTE && bytes[4] == GUARD_BYTE, "범위 밖이면 아무 칸도 쓰지 않는다");
    check_result(BYTE_RESULT_OUT_OF_BOUNDS, write_u16_big_endian(0x0102u, bytes, 4u, SIZE_MAX), "offset SIZE_MAX");
    check_result(BYTE_RESULT_NULL_ARGUMENT, write_u16_big_endian(0x0102u, NULL, 4u, 0u), "bytes가 NULL");

    bool round_trip = true;
    for (unsigned number = 0u; number <= 0xFFFFu; number += 251u) {
        uint8_t pair[2] = {0u, 0u};
        uint16_t read_back = 0u;
        write_u16_big_endian((uint16_t)number, pair, 2u, 0u);
        round_trip = round_trip && pair[0] == number / 256u && pair[1] == number % 256u;
        round_trip = round_trip && read_u16_big_endian(pair, 2u, 0u, &read_back) == BYTE_RESULT_OK &&
                     read_back == number;
    }
    check_that(round_trip, "쓰고 다시 읽으면 같은 값 (여러 값)");
}

static void check_to_signed_16(void)
{
    check_function("to_signed_16");
    bool all_match = true;
    for (long raw = 0; raw <= 65535L; ++raw) {
        const long expected = (raw >= 32768L) ? raw - 65536L : raw;
        all_match = all_match && to_signed_16((uint16_t)raw) == expected;
    }
    check_that(all_match, "0~65535의 모든 값");
    check_integer(-100, to_signed_16(0xFF9Cu), "0xFF9C → -100 (본문 13절)");
    check_integer(100, to_signed_16(0x0064u), "0x0064 → 100");
    check_integer(-32768, to_signed_16(0x8000u), "0x8000 → -32768");
    check_integer(32767, to_signed_16(0x7FFFu), "0x7FFF → 32767");
    check_integer(-1, to_signed_16(0xFFFFu), "0xFFFF → -1");
}

int main(void)
{
    check_extract_field();
    check_insert_field();
    check_read_u16_big_endian();
    check_write_u16_big_endian();
    check_to_signed_16();
    return check_summary();
}
