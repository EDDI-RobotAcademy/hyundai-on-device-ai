/*
 * Lab 1: 소스 코드 한 줄과 기계어 명령의 관계를 관찰한다.
 *
 * main 함수가 없다. 실행 파일이 아니라 -S(어셈블리) 또는 -c(오브젝트)로만 컴파일한다.
 * 모든 함수는 외부 연결(non-static)이어야 컴파일러가 지우지 않고 출력에 남긴다.
 *
 * 정수 타입으로 uint32_t를 쓴다. 부호 있는 int의 오버플로는 정의되지 않은 동작(UB)이지만
 * 부호 없는 정수는 2^32로 나눈 나머지로 감싸지는(wrap) 동작이 표준에 정의되어 있다.
 */
#include <stdint.h>

/* 본문 03절 예제와 같은 계산. 상수끼리의 덧셈이 최적화 수준에 따라 어떻게 바뀌는지 본다. */
uint32_t add_constants(void)
{
    uint32_t first_operand = 3u;
    uint32_t second_operand = 5u;
    uint32_t operand_sum = first_operand + second_operand;
    return operand_sum;
}

/* 값을 실행 시점에 받으므로 컴파일러가 미리 계산할 수 없다. 실제 add 명령이 남는다. */
uint32_t add_numbers(uint32_t first_operand, uint32_t second_operand)
{
    return first_operand + second_operand;
}

/* 조건문: 분기 명령(b.hi 등)이 생기는지, 분기 없는 조건 선택 명령(csel 등)이 생기는지 본다. */
uint32_t clamp_to_limit(uint32_t sensor_reading, uint32_t upper_limit)
{
    if (sensor_reading > upper_limit) {
        return upper_limit;
    }
    return sensor_reading;
}

/*
 * 반복문: 1 + 2 + ... + last_term.
 * i < last_term 조건이므로 last_term이 UINT32_MAX여도 반복은 끝난다.
 * 합계는 2^32를 넘으면 감싸진다(uint32_t 정의 동작).
 */
uint32_t sum_up_to(uint32_t last_term)
{
    uint32_t running_total = 0u;
    for (uint32_t i = 0u; i < last_term; ++i) {
        running_total += i + 1u;
    }
    return running_total;
}
