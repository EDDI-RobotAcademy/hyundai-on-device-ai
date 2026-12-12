/*
 * Lab 1 연습 점검기. 학습자의 pointer_exercises.c와 함께 빌드해 실행한다 (make check).
 * 종료 코드: 0 모두 통과, 1 통과하지 못한 사례가 있음.
 */
#include <limits.h>
#include <stddef.h>

#include "exercise_check.h"
#include "pointer_exercises.h"

static const char *result_name(PointerResult result)
{
    switch (result) {
    case POINTER_RESULT_OK:
        return "POINTER_RESULT_OK";
    case POINTER_RESULT_NULL_ARGUMENT:
        return "POINTER_RESULT_NULL_ARGUMENT";
    case POINTER_RESULT_INVALID_VALUE:
        return "POINTER_RESULT_INVALID_VALUE";
    }
    return "(알 수 없는 값)";
}

static void check_result(PointerResult expected, PointerResult actual, const char *description)
{
    check_text(result_name(expected), result_name(actual), description);
}

static void check_swap_values(void)
{
    check_function("swap_values");

    int first = 3;
    int second = 8;
    check_result(POINTER_RESULT_OK, swap_values(&first, &second), "swap_values(&3, &8) 반환값");
    check_integer(8, first, "swap_values(&3, &8) 뒤 첫째 값");
    check_integer(3, second, "swap_values(&3, &8) 뒤 둘째 값");

    int negative = -5;
    int zero = 0;
    swap_values(&negative, &zero);
    check_that(negative == 0 && zero == -5, "swap_values(&-5, &0) 뒤 0과 -5");

    int same = 42;
    check_result(POINTER_RESULT_OK, swap_values(&same, &same), "같은 주소를 두 번 넘김");
    check_integer(42, same, "같은 주소를 두 번 넘긴 뒤 값");

    int kept = 7;
    check_result(POINTER_RESULT_NULL_ARGUMENT, swap_values(&kept, NULL), "swap_values(&7, NULL)");
    check_integer(7, kept, "swap_values(&7, NULL) 뒤 첫째 값은 그대로");
    check_result(POINTER_RESULT_NULL_ARGUMENT, swap_values(NULL, &kept), "swap_values(NULL, &7)");
    check_integer(7, kept, "swap_values(NULL, &7) 뒤 둘째 값은 그대로");
}

static void check_division(int dividend, int divisor, int expected_quotient, int expected_remainder,
                           const char *description)
{
    int quotient = -999;
    int remainder = -999;
    const PointerResult result = divide_with_remainder(dividend, divisor, &quotient, &remainder);
    check_that(result == POINTER_RESULT_OK && quotient == expected_quotient && remainder == expected_remainder,
               description);
}

static void check_refused_division(int dividend, int divisor, PointerResult expected, const char *description)
{
    int quotient = -999;
    int remainder = -999;
    const PointerResult result = divide_with_remainder(dividend, divisor, &quotient, &remainder);
    check_result(expected, result, description);
    check_that(quotient == -999 && remainder == -999, "실패하면 출력 매개변수를 바꾸지 않는다");
}

static void check_divide_with_remainder(void)
{
    check_function("divide_with_remainder");
    check_division(17, 5, 3, 2, "17 / 5 → 몫 3, 나머지 2");
    check_division(20, 4, 5, 0, "20 / 4 → 몫 5, 나머지 0");
    check_division(-17, 5, -3, -2, "-17 / 5 → 몫 -3, 나머지 -2 (0 쪽으로 버림)");
    check_division(17, -5, -3, 2, "17 / -5 → 몫 -3, 나머지 2");
    check_division(0, 9, 0, 0, "0 / 9 → 몫 0, 나머지 0");
    check_division(INT_MAX, 1, INT_MAX, 0, "INT_MAX / 1");
    check_division(INT_MIN, 1, INT_MIN, 0, "INT_MIN / 1");
    check_refused_division(7, 0, POINTER_RESULT_INVALID_VALUE, "7 / 0 은 거절");
    check_refused_division(INT_MIN, -1, POINTER_RESULT_INVALID_VALUE, "INT_MIN / -1 은 몫이 넘쳐 거절");

    int remainder = -999;
    check_result(POINTER_RESULT_NULL_ARGUMENT, divide_with_remainder(7, 2, NULL, &remainder), "quotient가 NULL");
    check_integer(-999, remainder, "quotient가 NULL이면 remainder도 그대로");
    int quotient = -999;
    check_result(POINTER_RESULT_NULL_ARGUMENT, divide_with_remainder(7, 2, &quotient, NULL), "remainder가 NULL");
    check_integer(-999, quotient, "remainder가 NULL이면 quotient도 그대로");

    int shared = -999;
    check_result(POINTER_RESULT_INVALID_VALUE, divide_with_remainder(7, 2, &shared, &shared),
                 "quotient와 remainder가 같은 주소");
    check_integer(-999, shared, "같은 주소로 거절하면 값은 그대로");
}

static void check_clamp(int start, int minimum, int maximum, int expected, const char *description)
{
    int value = start;
    const PointerResult result = clamp_in_place(&value, minimum, maximum);
    check_that(result == POINTER_RESULT_OK && value == expected, description);
}

static void check_clamp_in_place(void)
{
    check_function("clamp_in_place");
    check_clamp(25, -40, 125, 25, "25를 [-40, 125]로 → 25 (범위 안)");
    check_clamp(130, -40, 125, 125, "130을 [-40, 125]로 → 125");
    check_clamp(-50, -40, 125, -40, "-50을 [-40, 125]로 → -40");
    check_clamp(125, -40, 125, 125, "경계값 125는 그대로");
    check_clamp(-40, -40, 125, -40, "경계값 -40은 그대로");
    check_clamp(9, 5, 5, 5, "범위가 한 점 [5, 5]");

    int value = 50;
    check_result(POINTER_RESULT_INVALID_VALUE, clamp_in_place(&value, 10, 0), "minimum > maximum");
    check_integer(50, value, "minimum > maximum이면 값은 그대로");
    check_result(POINTER_RESULT_NULL_ARGUMENT, clamp_in_place(NULL, 0, 10), "value가 NULL");
}

int main(void)
{
    check_swap_values();
    check_divide_with_remainder();
    check_clamp_in_place();
    return check_summary();
}
