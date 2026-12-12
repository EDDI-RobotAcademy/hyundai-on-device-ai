/*
 * Lab 1 연습 문제의 계약 (본문 06·09절: 포인터로 원본을 바꾸는 함수).
 *
 * 이 파일은 바꾸지 않는다. 구현은 pointer_exercises.c에 작성한다.
 *
 * 공통 규칙
 *   - 결과는 반환값(PointerResult)으로 알리고, 계산한 값은 포인터 매개변수(출력 매개변수)로 돌려준다.
 *   - 실패하면 출력 매개변수가 가리키는 값을 바꾸지 않는다. 호출한 쪽은 반환값이 OK일 때만 출력을 쓴다.
 *   - NULL 확인은 첫 번째 방어선일 뿐이다 (본문 09절). NULL이 아닌 포인터는 유효한 객체를 가리킨다고 가정한다.
 */
#ifndef POINTER_EXERCISES_H
#define POINTER_EXERCISES_H

typedef enum {
    POINTER_RESULT_OK = 0,
    POINTER_RESULT_NULL_ARGUMENT,    /* 필요한 포인터가 NULL이다 */
    POINTER_RESULT_INVALID_VALUE     /* 포인터는 있지만 값이나 조합이 허용되지 않는다 */
} PointerResult;

/*
 * first와 second가 가리키는 두 정수를 맞바꾼다.
 * 둘 중 하나라도 NULL이면 POINTER_RESULT_NULL_ARGUMENT, 아무것도 바꾸지 않는다.
 * 같은 주소를 두 번 넘기면 OK이고 값은 그대로다.
 */
PointerResult swap_values(int *first, int *second);

/*
 * dividend를 divisor로 나눈 몫과 나머지를 *quotient, *remainder에 쓴다 (C의 / 와 % 규칙, 0 쪽으로 버림).
 * quotient 또는 remainder가 NULL이면 POINTER_RESULT_NULL_ARGUMENT.
 * divisor가 0이면 POINTER_RESULT_INVALID_VALUE (0으로 나누기는 정의되지 않은 동작이다).
 * dividend가 INT_MIN이고 divisor가 -1이면 POINTER_RESULT_INVALID_VALUE (몫이 int 범위를 넘는다).
 * quotient와 remainder가 같은 주소면 POINTER_RESULT_INVALID_VALUE (나중에 쓴 값이 먼저 쓴 값을 덮는다).
 * 실패하면 *quotient, *remainder를 바꾸지 않는다.
 */
PointerResult divide_with_remainder(int dividend, int divisor, int *quotient, int *remainder);

/*
 * *value를 [minimum, maximum] 범위로 제한한다. 범위 밖이면 가까운 경계값으로 바꾼다.
 * value가 NULL이면 POINTER_RESULT_NULL_ARGUMENT.
 * minimum > maximum이면 POINTER_RESULT_INVALID_VALUE, *value를 바꾸지 않는다.
 */
PointerResult clamp_in_place(int *value, int minimum, int maximum);

#endif
