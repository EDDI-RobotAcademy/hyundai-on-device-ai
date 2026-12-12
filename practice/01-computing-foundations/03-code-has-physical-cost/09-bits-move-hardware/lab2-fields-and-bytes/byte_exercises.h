/*
 * Lab 2 연습 문제의 계약: 비트 필드와 바이트 순서 (본문 10~13절).
 *
 * 이 파일은 바꾸지 않는다. 구현은 byte_exercises.c에 작성한다.
 * 실패하면 출력 매개변수와 바이트 배열을 바꾸지 않는다.
 */
#ifndef BYTE_EXERCISES_H
#define BYTE_EXERCISES_H

#include <stddef.h>
#include <stdint.h>

typedef enum {
    BYTE_RESULT_OK = 0,
    BYTE_RESULT_NULL_ARGUMENT,      /* 필요한 포인터가 NULL이다 */
    BYTE_RESULT_INVALID_FIELD,      /* 필드 폭이 0이거나, 필드가 8비트 밖으로 나간다 */
    BYTE_RESULT_VALUE_TOO_LARGE,    /* 넣을 값이 필드 폭에 담기지 않는다 */
    BYTE_RESULT_OUT_OF_BOUNDS       /* 읽거나 쓸 2바이트가 배열 길이 밖이다 */
} ByteResult;

/*
 * 필드: 8비트 값 안에서 bit shift부터 위로 width개의 비트 (본문 11절). 예: bit 6~4는 shift 4, width 3.
 * width는 1~8이고 shift + width ≤ 8이어야 한다. 아니면 BYTE_RESULT_INVALID_FIELD.
 */

/* value에서 필드를 꺼내 *field에 쓴다. 0xB2의 shift 4, width 3 → 3. */
ByteResult extract_field(uint8_t value, unsigned shift, unsigned width, uint8_t *field);

/*
 * *value의 필드만 field로 바꾸고 다른 비트는 그대로 둔다 (Read-Modify-Write, 본문 10절).
 * field가 width비트에 담기지 않으면 (예: width 3에 8) BYTE_RESULT_VALUE_TOO_LARGE.
 */
ByteResult insert_field(uint8_t *value, unsigned shift, unsigned width, uint8_t field);

/*
 * bytes[offset], bytes[offset + 1]을 상위 바이트 먼저(big-endian)로 결합해 *value에 쓴다 (본문 12절).
 * offset + 2가 length보다 크면 BYTE_RESULT_OUT_OF_BOUNDS (offset이 아주 커도 덧셈이 넘치지 않게 비교한다).
 */
ByteResult read_u16_big_endian(const uint8_t *bytes, size_t length, size_t offset, uint16_t *value);

/* value를 상위 바이트 먼저 bytes[offset], bytes[offset + 1]에 쓴다. 범위 규칙은 read와 같다. */
ByteResult write_u16_big_endian(uint16_t value, uint8_t *bytes, size_t length, size_t offset);

/* 16비트 2의 보수로 해석한 값 (본문 13절). 0xFF9C → -100, 0x0064 → 100. 실패하는 경우가 없다. */
int32_t to_signed_16(uint16_t raw);

#endif
