/*
 * Lab 3 연습 문제의 계약: 교육용 가상 온도 센서의 4바이트 패킷 (본문 18~21절).
 *
 * 이 파일은 바꾸지 않는다. 구현은 sensor_packet.c에 작성한다.
 * 이 형식은 강의용으로 정의한 가상 프로토콜이다. 실제 제품(MPU-6050 등)의 패킷 형식이 아니다.
 *
 *   바이트 0  HEADER   0xA5
 *   바이트 1  STATUS   bit 7 VALID (1이면 유효), bit 1 ALERT (1이면 장치가 경고를 보고), 나머지 비트는 0이어야 한다
 *   바이트 2  RAW 상위 바이트 (상위 바이트를 먼저 보낸다)
 *   바이트 3  RAW 하위 바이트
 *   RAW는 0.1 °C 단위 정수이고 0~1000 (0.0~100.0 °C)이어야 한다.
 *
 * 본문 20절 코드와 다른 점
 *   - NULL 인자를 길이 오류(BAD_LENGTH)와 구분해 PACKET_NULL_ARGUMENT로 알린다 (원인이 다른 실패를 뭉개지 않는다).
 *   - 실패하면 *reading을 바꾸지 않는다.
 *   - 온도를 float로 나누지 않고 0.1 °C 단위 정수 그대로 둔다. 30.0 °C 비교가 정확해지고, 표시할 때만 소수로 바꾼다.
 */
#ifndef SENSOR_PACKET_H
#define SENSOR_PACKET_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define SENSOR_PACKET_LENGTH 4u
#define SENSOR_PACKET_HEADER 0xA5u
#define SENSOR_STATUS_VALID 0x80u          /* bit 7 */
#define SENSOR_STATUS_ALERT 0x02u          /* bit 1 */
#define SENSOR_STATUS_RESERVED 0x7Du       /* bit 6~2, bit 0: 반드시 0 */
#define SENSOR_RAW_MAXIMUM 1000u           /* 100.0 °C */
#define APP_WARNING_ABOVE_DECICELSIUS 300u /* 프로그램 기준: 30.0 °C 초과면 경고 (학습용 임의 기준) */

typedef enum {
    PACKET_OK = 0,
    PACKET_NULL_ARGUMENT,     /* packet이나 reading이 NULL이다 */
    PACKET_BAD_LENGTH,        /* 길이가 4가 아니다 */
    PACKET_BAD_HEADER,        /* 첫 바이트가 0xA5가 아니다 */
    PACKET_BAD_STATUS,        /* VALID가 0이거나 예약 비트가 1이다 */
    PACKET_BAD_RANGE          /* RAW가 1000보다 크다 */
} PacketResult;

/* 관측값, 장치가 알려 준 상태, 프로그램의 판단을 따로 담는다 (본문 21절). */
typedef struct {
    uint16_t temperature_decicelsius;   /* 관측값: 0.1 °C 단위. 350이면 35.0 °C */
    bool sensor_alert;                  /* 장치가 보고한 경고 (STATUS bit 1) */
    bool app_warning;                   /* 프로그램의 판단: 30.0 °C 초과 */
} SensorReading;

/*
 * packet[0] ~ packet[length - 1]을 위 형식으로 해석해 *reading에 쓴다.
 * 확인 순서: NULL → 길이 → HEADER → STATUS → RAW 범위. 여러 문제가 있으면 먼저 확인한 것을 돌려준다.
 * PACKET_OK가 아니면 *reading을 바꾸지 않는다.
 */
PacketResult parse_sensor_packet(const uint8_t *packet, size_t length, SensorReading *reading);

typedef enum {
    FORMAT_OK = 0,
    FORMAT_NULL_ARGUMENT,       /* text가 NULL이다 */
    FORMAT_BUFFER_TOO_SMALL     /* 글자와 끝의 '\0'까지 담을 공간이 없다 */
} FormatResult;

/*
 * 0.1 °C 단위 값을 "35.0"처럼 소수 한 자리 문자열로 text에 쓴다 (끝에 '\0'). 예: 350 → "35.0", 5 → "0.5".
 * capacity는 text 배열의 바이트 수다. 부족하면 FORMAT_BUFFER_TOO_SMALL이고 text에 아무것도 쓰지 않는다.
 */
FormatResult format_temperature(uint16_t temperature_decicelsius, char *text, size_t capacity);

#endif
