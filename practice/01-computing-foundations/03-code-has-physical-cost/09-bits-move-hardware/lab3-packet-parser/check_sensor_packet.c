/*
 * Lab 3 연습 점검기. 학습자의 sensor_packet.c와 함께 빌드해 실행한다 (make check).
 * 종료 코드: 0 모두 통과, 1 통과하지 못한 사례가 있음, 그 밖의 값은 학습자 코드가 프로그램을 멈춘 것.
 *
 * 1) 본문 22절 표의 일곱 프레임 2) 경계값 3) STATUS 0~255 전부 4) RAW 0~65535 전부를 확인한다.
 * 기대값은 이 파일 안에서 비트 연산자 없이 따로 계산한다 (학습자 코드와 다른 방법으로 만든 기준).
 */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "exercise_check.h"
#include "sensor_packet.h"

enum {
    TEXT_GUARD = '#',
    TEXT_STORAGE_BYTES = 16
};

static const SensorReading UNTOUCHED_READING = {4321u, true, false};

static const char *result_name(PacketResult result)
{
    switch (result) {
    case PACKET_OK:
        return "PACKET_OK";
    case PACKET_NULL_ARGUMENT:
        return "PACKET_NULL_ARGUMENT";
    case PACKET_BAD_LENGTH:
        return "PACKET_BAD_LENGTH";
    case PACKET_BAD_HEADER:
        return "PACKET_BAD_HEADER";
    case PACKET_BAD_STATUS:
        return "PACKET_BAD_STATUS";
    case PACKET_BAD_RANGE:
        return "PACKET_BAD_RANGE";
    }
    return "(알 수 없는 값)";
}

static bool same_reading(const SensorReading *left, const SensorReading *right)
{
    return left->temperature_decicelsius == right->temperature_decicelsius &&
           left->sensor_alert == right->sensor_alert && left->app_warning == right->app_warning;
}

/* STATUS 규칙: bit 7은 1, bit 6~2와 bit 0은 0. 비트 연산자 없이 자리 숫자로 확인한다. */
static bool expected_status_valid(unsigned status)
{
    if (status / 128u != 1u) {
        return false;
    }
    const unsigned lower = status % 128u;           /* bit 6~0 */
    return lower == 0u || lower == 2u;              /* bit 1만 1이거나 모두 0 */
}

static void check_accepted(const uint8_t *packet, uint16_t temperature, bool sensor_alert, bool app_warning,
                           const char *description)
{
    SensorReading reading = UNTOUCHED_READING;
    const PacketResult result = parse_sensor_packet(packet, SENSOR_PACKET_LENGTH, &reading);
    const SensorReading expected = {temperature, sensor_alert, app_warning};
    check_text(result_name(PACKET_OK), result_name(result), description);
    check_that(same_reading(&reading, &expected), description);
}

static void check_refused(const uint8_t *packet, size_t length, PacketResult expected, const char *description)
{
    SensorReading reading = UNTOUCHED_READING;
    check_text(result_name(expected), result_name(parse_sensor_packet(packet, length, &reading)), description);
    check_that(same_reading(&reading, &UNTOUCHED_READING), "거절하면 *reading을 바꾸지 않는다");
}

static void check_parse_sensor_packet(void)
{
    check_function("parse_sensor_packet");
    /* 본문 22절 표 */
    check_accepted((const uint8_t[]){0xA5u, 0x80u, 0x00u, 0xFAu}, 250u, false, false, "A5 80 00 FA → 25.0 °C, 정상");
    check_accepted((const uint8_t[]){0xA5u, 0x82u, 0x01u, 0x5Eu}, 350u, true, true, "A5 82 01 5E → 35.0 °C, 장치 경고");
    check_accepted((const uint8_t[]){0xA5u, 0x80u, 0x01u, 0x2Cu}, 300u, false, false,
                   "A5 80 01 2C → 30.0 °C, 프로그램 경고 없음 (> 30.0이 아니다)");
    check_refused((const uint8_t[]){0xFFu, 0x80u, 0x00u, 0xFAu}, 4u, PACKET_BAD_HEADER, "FF 80 00 FA → 헤더 오류");
    check_refused((const uint8_t[]){0xA5u, 0x00u, 0x00u, 0xFAu}, 4u, PACKET_BAD_STATUS, "A5 00 00 FA → VALID=0");
    check_refused((const uint8_t[]){0xA5u, 0x84u, 0x00u, 0xFAu}, 4u, PACKET_BAD_STATUS, "A5 84 00 FA → 예약 비트");
    check_refused((const uint8_t[]){0xA5u, 0x80u, 0x04u, 0x01u}, 4u, PACKET_BAD_RANGE, "A5 80 04 01 → 1025, 범위 초과");

    /* 경계값과 장치·프로그램 판단의 불일치 (본문 21절) */
    check_accepted((const uint8_t[]){0xA5u, 0x80u, 0x01u, 0x2Du}, 301u, false, true,
                   "A5 80 01 2D → 30.1 °C: 장치는 경고 없음, 프로그램은 경고");
    check_accepted((const uint8_t[]){0xA5u, 0x82u, 0x00u, 0x64u}, 100u, true, false,
                   "A5 82 00 64 → 10.0 °C: 장치는 경고, 프로그램은 경고 없음");
    check_accepted((const uint8_t[]){0xA5u, 0x80u, 0x03u, 0xE8u}, 1000u, false, true, "RAW 1000 (100.0 °C)은 허용");
    check_accepted((const uint8_t[]){0xA5u, 0x80u, 0x00u, 0x00u}, 0u, false, false, "RAW 0 (0.0 °C)은 허용");
    check_refused((const uint8_t[]){0xA5u, 0x80u, 0x03u, 0xE9u}, 4u, PACKET_BAD_RANGE, "RAW 1001은 범위 초과");
    check_refused((const uint8_t[]){0xFFu, 0x00u, 0x04u, 0x01u}, 4u, PACKET_BAD_HEADER,
                  "헤더·상태·범위가 모두 틀리면 먼저 확인하는 헤더 오류");
    check_refused((const uint8_t[]){0xA5u, 0x00u, 0x04u, 0x01u}, 4u, PACKET_BAD_STATUS,
                  "상태·범위가 모두 틀리면 상태 오류");

    /* 길이와 NULL */
    const uint8_t longer[] = {0xA5u, 0x80u, 0x00u, 0xFAu, 0x00u};
    check_refused(longer, 3u, PACKET_BAD_LENGTH, "길이 3");
    check_refused(longer, 5u, PACKET_BAD_LENGTH, "길이 5");
    check_refused(longer, 0u, PACKET_BAD_LENGTH, "길이 0");
    check_refused(NULL, 4u, PACKET_NULL_ARGUMENT, "packet이 NULL (본문 20절 코드는 BAD_LENGTH로 알린다)");
    check_text(result_name(PACKET_NULL_ARGUMENT), result_name(parse_sensor_packet(longer, 4u, NULL)), "reading이 NULL");

    /* STATUS 0~255 전부 (HEADER와 RAW는 올바름) */
    bool all_status_match = true;
    for (unsigned status = 0u; status < 256u; ++status) {
        const uint8_t packet[] = {0xA5u, (uint8_t)status, 0x01u, 0x5Eu};
        SensorReading reading = UNTOUCHED_READING;
        const PacketResult result = parse_sensor_packet(packet, 4u, &reading);
        if (expected_status_valid(status)) {
            const bool alert = (status % 4u) / 2u == 1u;
            all_status_match = all_status_match && result == PACKET_OK && reading.sensor_alert == alert;
        } else {
            all_status_match = all_status_match && result == PACKET_BAD_STATUS;
        }
    }
    check_that(all_status_match, "STATUS 0x00~0xFF 전부: VALID=1이고 예약 비트가 0인 두 값(0x80, 0x82)만 허용");

    /* RAW 0~65535 전부 (STATUS 0x80) */
    bool all_raw_match = true;
    for (unsigned raw = 0u; raw <= 0xFFFFu; ++raw) {
        const uint8_t packet[] = {0xA5u, 0x80u, (uint8_t)(raw / 256u), (uint8_t)(raw % 256u)};
        SensorReading reading = UNTOUCHED_READING;
        const PacketResult result = parse_sensor_packet(packet, 4u, &reading);
        if (raw <= SENSOR_RAW_MAXIMUM) {
            all_raw_match = all_raw_match && result == PACKET_OK && reading.temperature_decicelsius == raw &&
                            reading.app_warning == (raw > APP_WARNING_ABOVE_DECICELSIUS);
        } else {
            all_raw_match = all_raw_match && result == PACKET_BAD_RANGE;
        }
    }
    check_that(all_raw_match, "RAW 0~65535 전부: 상위 바이트 먼저 결합, 0~1000만 허용, 300 초과면 프로그램 경고");
}

static void check_formatted(uint16_t temperature, const char *expected, const char *description)
{
    char storage[TEXT_STORAGE_BYTES];
    memset(storage, TEXT_GUARD, sizeof storage);
    const size_t capacity = strlen(expected) + 1u;        /* 딱 맞는 크기 */
    const FormatResult result = format_temperature(temperature, storage, capacity);
    check_that(result == FORMAT_OK && strcmp(storage, expected) == 0, description);
    check_that(storage[capacity] == TEXT_GUARD, "주어진 capacity 밖에 쓰지 않는다");
}

static void check_format_temperature(void)
{
    check_function("format_temperature");
    check_formatted(350u, "35.0", "350 → \"35.0\"");
    check_formatted(250u, "25.0", "250 → \"25.0\"");
    check_formatted(5u, "0.5", "5 → \"0.5\" (정수 부분 0)");
    check_formatted(0u, "0.0", "0 → \"0.0\"");
    check_formatted(1000u, "100.0", "1000 → \"100.0\"");
    check_formatted(65535u, "6553.5", "65535 → \"6553.5\"");

    char storage[TEXT_STORAGE_BYTES];
    memset(storage, TEXT_GUARD, sizeof storage);
    check_that(format_temperature(350u, storage, 4u) == FORMAT_BUFFER_TOO_SMALL,
               "\"35.0\"(4글자 + '\\0')을 capacity 4에 → FORMAT_BUFFER_TOO_SMALL");
    check_that(storage[0] == TEXT_GUARD && storage[3] == TEXT_GUARD && storage[4] == TEXT_GUARD,
               "공간이 부족하면 아무것도 쓰지 않는다 (잘린 문자열을 남기지 않는다)");
    check_that(format_temperature(350u, storage, 0u) == FORMAT_BUFFER_TOO_SMALL, "capacity 0");
    check_that(format_temperature(350u, NULL, 8u) == FORMAT_NULL_ARGUMENT, "text가 NULL");
}

int main(void)
{
    check_parse_sensor_packet();
    check_format_temperature();
    return check_summary();
}
