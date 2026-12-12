/*
 * Lab 3 · assert()로 작은 함수를 확인한다 (본문 22절).
 *
 *   make assert-demo          본문의 assert만: 아무것도 출력하지 않고 종료 상태 0
 *   make assert-fail          일부러 틀린 assert 하나를 더한다: 프로그램이 멈춘다
 *   make assert-fail-ndebug   같은 코드를 -DNDEBUG로: assert가 사라져 틀린 것도 통과한다
 *
 * 마지막 빌드에서는 assert 안에서만 쓰던 함수가 "사용하지 않는 함수"라는 경고를 받을 수 있다.
 * assert가 컴파일 단계에서 통째로 사라졌다는 증거다. 그래서 assert를 운영 중 오류 처리로 쓰지 않는다.
 */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>

static bool is_status_valid(uint8_t status)
{
    return (status & 0x80u) != 0u && (status & 0x7Du) == 0u;
}

static uint16_t combine_big_endian(uint8_t high, uint8_t low)
{
    return (uint16_t)(((uint16_t)high << 8) | low);
}

int main(void)
{
    assert(is_status_valid(0x80u));
    assert(is_status_valid(0x82u));
    assert(!is_status_valid(0x00u));
    assert(!is_status_valid(0x84u));
    assert(combine_big_endian(0x01u, 0x2Cu) == 300u);
    assert(combine_big_endian(0x01u, 0x5Eu) == 350u);
#ifdef SHOW_FAILING_ASSERT
    assert(combine_big_endian(0x2Cu, 0x01u) == 300u);    /* 바이트 순서를 바꿔 넣은 틀린 기대 */
#endif
    return 0;
}
