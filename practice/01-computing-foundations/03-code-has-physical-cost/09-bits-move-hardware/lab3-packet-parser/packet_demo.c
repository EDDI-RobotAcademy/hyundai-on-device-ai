/*
 * Lab 3 · 학습자의 parse_sensor_packet으로 본문 20절의 일곱 사례를 해석해 본문과 같은 형식으로 출력한다.
 *
 *   make demo
 *
 * 본문의 "실행 결과"와 한 줄씩 비교한다. 다른 줄이 있으면 make check로 원인을 찾는다.
 */
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

#include "sensor_packet.h"

enum {
    TEMPERATURE_TEXT_BYTES = 16
};

static const uint8_t LECTURE_EXAMPLES[][SENSOR_PACKET_LENGTH] = {
    {0xA5u, 0x80u, 0x00u, 0xFAu},   /* 25.0 °C, 정상 */
    {0xA5u, 0x82u, 0x01u, 0x5Eu},   /* 35.0 °C, 센서 경고 */
    {0xA5u, 0x80u, 0x01u, 0x2Cu},   /* 30.0 °C, 경계값 */
    {0xFFu, 0x80u, 0x00u, 0xFAu},   /* 헤더 오류 */
    {0xA5u, 0x00u, 0x00u, 0xFAu},   /* 유효 플래그 없음 */
    {0xA5u, 0x84u, 0x00u, 0xFAu},   /* 예약 비트 사용 */
    {0xA5u, 0x80u, 0x04u, 0x01u},   /* 범위 초과: 102.5 °C */
};

static const char *lecture_result_name(PacketResult result)
{
    switch (result) {
    case PACKET_OK:
        return "OK";
    case PACKET_NULL_ARGUMENT:
        return "NULL_ARGUMENT";
    case PACKET_BAD_LENGTH:
        return "BAD_LENGTH";
    case PACKET_BAD_HEADER:
        return "BAD_HEADER";
    case PACKET_BAD_STATUS:
        return "BAD_STATUS";
    case PACKET_BAD_RANGE:
        return "BAD_RANGE";
    }
    return "UNKNOWN";
}

int main(void)
{
    for (size_t i = 0u; i < sizeof LECTURE_EXAMPLES / sizeof LECTURE_EXAMPLES[0]; ++i) {
        SensorReading reading = {0u, false, false};
        const PacketResult result = parse_sensor_packet(LECTURE_EXAMPLES[i], SENSOR_PACKET_LENGTH, &reading);
        printf("case %zu: %s", i + 1u, lecture_result_name(result));
        if (result == PACKET_OK) {
            char temperature_text[TEMPERATURE_TEXT_BYTES];
            if (format_temperature(reading.temperature_decicelsius, temperature_text, sizeof temperature_text) !=
                FORMAT_OK) {
                snprintf(temperature_text, sizeof temperature_text, "(표시 실패)");
            }
            printf(" / %s C / sensor_alert=%d / app_warning=%d", temperature_text, (int)reading.sensor_alert,
                   (int)reading.app_warning);
        }
        putchar('\n');
    }
    return 0;
}
