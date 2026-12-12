/*
 * Lab 3 연습 문제 — 이 파일을 작성해 제출한다. 계약은 sensor_packet.h에 있다.
 *
 * 각 함수의 EXERCISE_NOT_WRITTEN(); 줄과 (void) 줄을 지우고 작성한다.
 * 점검: make check      본문 20절의 일곱 사례 출력: make demo
 *
 * 힌트 (format_temperature): snprintf(NULL, 0, ...)는 아무것도 쓰지 않고 필요한 글자 수를 돌려준다.
 *       정수 나눗셈 / 10과 나머지 % 10으로 정수 부분과 소수 한 자리를 만든다.
 */
#include "sensor_packet.h"

#include <stdio.h>    /* snprintf */

#include "exercise_todo.h"

PacketResult parse_sensor_packet(const uint8_t *packet, size_t length, SensorReading *reading)
{
    (void)packet;
    (void)length;
    (void)reading;
    EXERCISE_NOT_WRITTEN();
    return PACKET_NULL_ARGUMENT;
}

FormatResult format_temperature(uint16_t temperature_decicelsius, char *text, size_t capacity)
{
    (void)temperature_decicelsius;
    (void)text;
    (void)capacity;
    EXERCISE_NOT_WRITTEN();
    return FORMAT_NULL_ARGUMENT;
}
