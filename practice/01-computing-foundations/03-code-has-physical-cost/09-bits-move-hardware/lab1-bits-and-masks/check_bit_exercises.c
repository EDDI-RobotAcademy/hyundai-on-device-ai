/*
 * Lab 1 연습 점검기. 학습자의 bit_exercises.c와 함께 빌드해 실행한다 (make check).
 * 종료 코드: 0 모두 통과, 1 통과하지 못한 사례가 있음, 그 밖의 값은 학습자 코드가 프로그램을 멈춘 것.
 *
 * 기대값은 비트 연산자를 쓰지 않고 나눗셈과 나머지로 계산한다 (학습자 코드와 다른 방법으로 계산한 기준).
 * 위치마다 0~255의 모든 값을 확인한다.
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

#include "bit_exercises.h"
#include "exercise_check.h"

enum {
    VALUE_COUNT = 256
};

static const uint8_t UNTOUCHED_VALUE = 0x5Au;

static unsigned place_value(unsigned position)
{
    unsigned place = 1u;
    for (unsigned i = 0u; i < position; ++i) {
        place *= 2u;
    }
    return place;
}

/* value의 position번 자리 숫자 (2진수). 비트 연산자 없이 계산한다. */
static unsigned expected_digit(unsigned value, unsigned position)
{
    return (value / place_value(position)) % 2u;
}

static const char *result_name(BitResult result)
{
    switch (result) {
    case BIT_RESULT_OK:
        return "BIT_RESULT_OK";
    case BIT_RESULT_NULL_ARGUMENT:
        return "BIT_RESULT_NULL_ARGUMENT";
    case BIT_RESULT_INVALID_POSITION:
        return "BIT_RESULT_INVALID_POSITION";
    }
    return "(알 수 없는 값)";
}

static void check_result(BitResult expected, BitResult actual, const char *description)
{
    check_text(result_name(expected), result_name(actual), description);
}

static void check_test_bit(void)
{
    check_function("test_bit");
    for (unsigned position = 0u; position < BIT_POSITION_COUNT; ++position) {
        bool all_match = true;
        for (unsigned value = 0u; value < VALUE_COUNT; ++value) {
            bool is_set = !expected_digit(value, position);      /* 일부러 틀린 값으로 시작한다 */
            const BitResult result = test_bit((uint8_t)value, position, &is_set);
            all_match = all_match && result == BIT_RESULT_OK && is_set == (expected_digit(value, position) == 1u);
        }
        char description[96];
        snprintf(description, sizeof description, "0~255 모든 값의 bit %u", position);
        check_that(all_match, description);
    }
    bool is_set = true;
    check_that(test_bit(0x82u, 7u, &is_set) == BIT_RESULT_OK && is_set, "0x82의 bit 7 (VALID) → 1");
    check_that(test_bit(0x82u, 1u, &is_set) == BIT_RESULT_OK && is_set, "0x82의 bit 1 (ALERT) → 1");
    check_that(test_bit(0x82u, 2u, &is_set) == BIT_RESULT_OK && !is_set, "0x82의 bit 2 → 0");
    is_set = true;
    check_result(BIT_RESULT_INVALID_POSITION, test_bit(0xFFu, 8u, &is_set), "위치 8은 거절");
    check_that(is_set, "거절하면 *is_set을 바꾸지 않는다");
    check_result(BIT_RESULT_INVALID_POSITION, test_bit(0xFFu, 31u, &is_set), "위치 31은 거절");
    check_result(BIT_RESULT_NULL_ARGUMENT, test_bit(0x82u, 1u, NULL), "is_set이 NULL");
}

typedef BitResult (*BitChange)(uint8_t *value, unsigned position);

/* 0: 0으로, 1: 1로, 2: 뒤집기 */
static unsigned expected_after(unsigned value, unsigned position, unsigned change_kind)
{
    const unsigned place = place_value(position);
    const unsigned digit = expected_digit(value, position);
    unsigned new_digit = change_kind;
    if (change_kind == 2u) {
        new_digit = 1u - digit;
    }
    return value - digit * place + new_digit * place;
}

static void check_change(const char *function_name, BitChange change, unsigned change_kind,
                         uint8_t example_before, unsigned example_position, uint8_t example_after,
                         const char *example_description)
{
    check_function(function_name);
    for (unsigned position = 0u; position < BIT_POSITION_COUNT; ++position) {
        bool all_match = true;
        for (unsigned value = 0u; value < VALUE_COUNT; ++value) {
            uint8_t changed = (uint8_t)value;
            const BitResult result = change(&changed, position);
            all_match = all_match && result == BIT_RESULT_OK &&
                        changed == expected_after(value, position, change_kind);
        }
        char description[120];
        snprintf(description, sizeof description, "0~255 모든 값에서 bit %u만 바뀌고 나머지 7비트는 그대로", position);
        check_that(all_match, description);
    }
    uint8_t example = example_before;
    change(&example, example_position);
    check_integer(example_after, example, example_description);

    uint8_t untouched = UNTOUCHED_VALUE;
    check_result(BIT_RESULT_INVALID_POSITION, change(&untouched, 8u), "위치 8은 거절");
    check_integer(UNTOUCHED_VALUE, untouched, "거절하면 값을 바꾸지 않는다");
    check_result(BIT_RESULT_NULL_ARGUMENT, change(NULL, 1u), "value가 NULL");
}

static void check_count_set_bits(void)
{
    check_function("count_set_bits");
    bool all_match = true;
    for (unsigned value = 0u; value < VALUE_COUNT; ++value) {
        unsigned expected = 0u;
        for (unsigned position = 0u; position < BIT_POSITION_COUNT; ++position) {
            expected += expected_digit(value, position);
        }
        all_match = all_match && count_set_bits((uint8_t)value) == expected;
    }
    check_that(all_match, "0~255 모든 값");
    check_integer(4, count_set_bits(0xA5u), "0xA5 = 1010 0101 → 4");
    check_integer(2, count_set_bits(0x82u), "0x82 = 1000 0010 → 2");
    check_integer(8, count_set_bits(0xFFu), "0xFF → 8");
    check_integer(0, count_set_bits(0x00u), "0x00 → 0");
}

int main(void)
{
    check_test_bit();
    check_change("set_bit", set_bit, 1u, 0xA1u, 2u, 0xA5u, "0xA1의 bit 2를 켠다 → 0xA5 (본문 10절)");
    check_change("clear_bit", clear_bit, 0u, 0x82u, 1u, 0x80u, "0x82의 bit 1을 끈다 → 0x80 (본문 08절)");
    check_change("toggle_bit", toggle_bit, 2u, 0x80u, 1u, 0x82u, "0x80의 bit 1을 뒤집는다 → 0x82 (본문 08절)");
    check_count_set_bits();
    return check_summary();
}
