/*
 * Lab 2 계산 함수의 공개 계약.
 * 구현(isa_kernels.c)은 C 표준 헤더 중 컴파일러가 제공하는 것(stddef, stdint, stdatomic)만 쓴다.
 * 그래서 대상 OS의 라이브러리 없이도 다른 ISA용 어셈블리를 만들 수 있다(make assembly-cross).
 */
#ifndef ISA_KERNELS_H
#define ISA_KERNELS_H

#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>

/* int8 두 배열의 내적. left, right는 element_count개 이상이어야 한다. 결과가 int32 범위를 넘지 않도록
 * 호출자가 element_count를 131071 이하로 제한한다(곱 하나의 최댓값 128 x 128 = 16384, 16384 x 131071 < 2^31). */
int32_t dot_product_int8(const int8_t *left, const int8_t *right, size_t element_count);

/* counter를 1씩 increment_count번 원자적으로 증가시키고 마지막 증가 직후의 값을 돌려준다. */
uint64_t increment_counter_repeatedly(_Atomic uint64_t *counter, uint64_t increment_count);

/* 이 파일이 어떤 ISA·확장 기능을 켜고 컴파일됐는지 설명하는 정적 문자열. */
const char *describe_build_target(void);

#endif
