/*
 * Lab 1 연습 문제의 계약: 8비트 값의 한 비트를 확인하고 바꾸는 함수 (본문 07·08절).
 *
 * 이 파일은 바꾸지 않는다. 구현은 bit_exercises.c에 작성한다.
 *
 * 비트 위치(position)는 0~7이다. 가장 오른쪽(값 1의 자리)이 0번이다 (본문 03절).
 * 위치가 8 이상이면 BIT_RESULT_INVALID_POSITION이고, 출력과 값을 바꾸지 않는다.
 * 바꾸는 함수는 지정한 비트만 바꾸고 나머지 7비트는 그대로 둔다.
 */
#ifndef BIT_EXERCISES_H
#define BIT_EXERCISES_H

#include <stdbool.h>
#include <stdint.h>

#define BIT_POSITION_COUNT 8u

typedef enum {
    BIT_RESULT_OK = 0,
    BIT_RESULT_NULL_ARGUMENT,       /* 필요한 포인터가 NULL이다 */
    BIT_RESULT_INVALID_POSITION     /* 비트 위치가 0~7 밖이다 */
} BitResult;

/* value의 position번 비트가 1이면 *is_set = true, 0이면 false. is_set이 NULL이면 BIT_RESULT_NULL_ARGUMENT. */
BitResult test_bit(uint8_t value, unsigned position, bool *is_set);

/* *value의 position번 비트를 1로 만든다 (본문 08절 OR). value가 NULL이면 BIT_RESULT_NULL_ARGUMENT. */
BitResult set_bit(uint8_t *value, unsigned position);

/* *value의 position번 비트를 0으로 만든다 (본문 08절 AND NOT). */
BitResult clear_bit(uint8_t *value, unsigned position);

/* *value의 position번 비트를 뒤집는다 (본문 08절 XOR). */
BitResult toggle_bit(uint8_t *value, unsigned position);

/* value에서 1인 비트의 수 (0~8). 실패하는 경우가 없다. */
unsigned count_set_bits(uint8_t value);

#endif
