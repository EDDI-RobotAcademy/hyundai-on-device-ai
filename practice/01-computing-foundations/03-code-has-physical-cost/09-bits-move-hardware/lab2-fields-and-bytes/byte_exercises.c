/*
 * Lab 2 연습 문제 — 이 파일을 작성해 제출한다. 계약은 byte_exercises.h에 있다.
 *
 * 각 함수의 EXERCISE_NOT_WRITTEN(); 줄과 (void) 줄을 지우고 작성한다.
 * 점검: make check
 *
 * 힌트: width비트 필드의 마스크는 (1u << width) - 1u이다. width가 8이어도 unsigned 연산이라 넘치지 않는다.
 */
#include "byte_exercises.h"

#include "exercise_todo.h"

ByteResult extract_field(uint8_t value, unsigned shift, unsigned width, uint8_t *field)
{
    (void)value;
    (void)shift;
    (void)width;
    (void)field;
    EXERCISE_NOT_WRITTEN();
    return BYTE_RESULT_NULL_ARGUMENT;
}

ByteResult insert_field(uint8_t *value, unsigned shift, unsigned width, uint8_t field)
{
    (void)value;
    (void)shift;
    (void)width;
    (void)field;
    EXERCISE_NOT_WRITTEN();
    return BYTE_RESULT_NULL_ARGUMENT;
}

ByteResult read_u16_big_endian(const uint8_t *bytes, size_t length, size_t offset, uint16_t *value)
{
    (void)bytes;
    (void)length;
    (void)offset;
    (void)value;
    EXERCISE_NOT_WRITTEN();
    return BYTE_RESULT_NULL_ARGUMENT;
}

ByteResult write_u16_big_endian(uint16_t value, uint8_t *bytes, size_t length, size_t offset)
{
    (void)value;
    (void)bytes;
    (void)length;
    (void)offset;
    EXERCISE_NOT_WRITTEN();
    return BYTE_RESULT_NULL_ARGUMENT;
}

int32_t to_signed_16(uint16_t raw)
{
    (void)raw;
    EXERCISE_NOT_WRITTEN();
    return 0;
}
