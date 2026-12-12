/*
 * Lab 2 연습 문제의 계약 (본문 10~12절, 16절 "크기와 인덱스를 함께 관리").
 *
 * 이 파일은 바꾸지 않는다. 구현은 array_exercises.c에 작성한다.
 *
 * 공통 규칙
 *   - 배열은 항상 "시작 주소 + 요소 수(count) 또는 용량(capacity)"으로 받는다. 함수는 그 범위 밖을 읽거나 쓰지 않는다.
 *   - 배열 포인터나 출력 포인터가 NULL이면 ARRAY_RESULT_NULL_ARGUMENT (count가 0이어도 같다).
 *   - 실패하면 출력 매개변수와 배열을 바꾸지 않는다.
 *   - 표본(sample)은 센서에서 받은 int16_t 값이라고 가정한다. 단위는 이 실습에서 다루지 않는다.
 */
#ifndef ARRAY_EXERCISES_H
#define ARRAY_EXERCISES_H

#include <stddef.h>
#include <stdint.h>

typedef enum {
    ARRAY_RESULT_OK = 0,
    ARRAY_RESULT_NULL_ARGUMENT,     /* 필요한 포인터가 NULL이다 */
    ARRAY_RESULT_TOO_SMALL,         /* 결과를 담을 공간이 부족하다 */
    ARRAY_RESULT_NOT_FOUND          /* 입력은 올바르지만 조건에 맞는 요소가 없다 */
} ArrayResult;

/*
 * samples[0] ~ samples[count - 1]의 합을 *sum에 쓴다. count가 0이면 합은 0이고 OK다.
 * 합은 int64_t라 int16_t 표본이 아무리 많아도 (count < 2^47) 넘치지 않는다.
 */
ArrayResult sum_samples(const int16_t *samples, size_t count, int64_t *sum);

/*
 * source의 source_count개 표본을 destination 앞부분에 복사한다.
 * destination_capacity < source_count이면 ARRAY_RESULT_TOO_SMALL이고 destination에 아무것도 쓰지 않는다
 * (앞부분만 잘라 복사하지 않는다).
 * source_count가 0이면 아무것도 쓰지 않고 OK다. 두 배열은 서로 겹치지 않는다고 가정한다.
 */
ArrayResult copy_samples(int16_t *destination, size_t destination_capacity,
                         const int16_t *source, size_t source_count);

/*
 * threshold 이상인 첫 번째 표본의 인덱스를 *index에 쓴다.
 * 그런 표본이 없으면 (count가 0인 경우 포함) ARRAY_RESULT_NOT_FOUND이고 *index를 바꾸지 않는다.
 * "없음"을 인덱스 0이나 -1로 표현하지 않는다: 0은 올바른 인덱스이고, size_t에는 -1이 없다.
 */
ArrayResult find_first_at_least(const int16_t *samples, size_t count, int16_t threshold, size_t *index);

/*
 * samples의 순서를 제자리에서 뒤집는다 ({1, 2, 3} → {3, 2, 1}). count가 0이나 1이면 바꿀 것이 없고 OK다.
 * 힌트: 앞에서 오는 포인터와 뒤에서 오는 포인터를 만나기 전까지 맞바꾼다.
 *       count가 0일 때 samples + count - 1 같은 주소를 만들지 않도록 주의한다 (배열 앞쪽 범위 밖이다).
 */
ArrayResult reverse_samples(int16_t *samples, size_t count);

#endif
