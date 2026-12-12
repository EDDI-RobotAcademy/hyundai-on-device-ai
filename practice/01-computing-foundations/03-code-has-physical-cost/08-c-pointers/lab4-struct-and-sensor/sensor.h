/*
 * Lab 4 연습 문제의 계약: 센서 구조체를 포인터로 다루는 함수 (본문 18~23절).
 *
 * 이 파일은 바꾸지 않는다. 구현은 sensor.c에 작성한다.
 *
 * 온도 범위와 경고 기준은 본문 23절의 "학습을 위한 임의의 규칙"이다. 실제 장비 사양이나 안전 기준이 아니다.
 * 실패하면 구조체와 출력 매개변수를 바꾸지 않는다.
 */
#ifndef SENSOR_H
#define SENSOR_H

#include <stddef.h>

#define SENSOR_MINIMUM_CELSIUS (-40.0f)
#define SENSOR_MAXIMUM_CELSIUS (125.0f)
#define SENSOR_CAUTION_CELSIUS (30.0f)    /* 이 값 이상이면 주의 */
#define SENSOR_DANGER_CELSIUS (40.0f)     /* 이 값 이상이면 위험 */

typedef enum {
    SENSOR_STATUS_NORMAL = 0,
    SENSOR_STATUS_CAUTION = 1,
    SENSOR_STATUS_DANGER = 2
} SensorStatus;

typedef struct {
    int id;
    float temperature_celsius;
    SensorStatus status;
} Sensor;

typedef enum {
    SENSOR_RESULT_OK = 0,
    SENSOR_RESULT_NULL_ARGUMENT,     /* 필요한 포인터가 NULL이다 */
    SENSOR_RESULT_OUT_OF_RANGE,      /* 온도나 상태 값이 허용 범위 밖이다 */
    SENSOR_RESULT_NOT_FOUND          /* 입력은 올바르지만 찾는 센서가 없다 */
} SensorResult;

/*
 * 새 온도를 기록하고 상태를 다시 정한다 (본문 23절 update_sensor).
 *   DANGER_CELSIUS 이상 → SENSOR_STATUS_DANGER, CAUTION_CELSIUS 이상 → CAUTION, 그 밖 → NORMAL
 * new_temperature_celsius가 [MINIMUM, MAXIMUM] 밖이거나 숫자가 아니면(NaN) SENSOR_RESULT_OUT_OF_RANGE.
 * sensor가 NULL이면 SENSOR_RESULT_NULL_ARGUMENT. id는 바꾸지 않는다.
 */
SensorResult update_sensor(Sensor *sensor, float new_temperature_celsius);

/*
 * sensors[0] ~ sensors[count - 1] 중 status인 센서 수를 *matched에 쓴다. count가 0이면 0이고 OK다.
 * status가 SensorStatus의 세 값이 아니면 SENSOR_RESULT_OUT_OF_RANGE.
 * sensors나 matched가 NULL이면 SENSOR_RESULT_NULL_ARGUMENT.
 */
SensorResult count_sensors_with_status(const Sensor *sensors, size_t count, SensorStatus status, size_t *matched);

/*
 * 온도가 가장 높은 센서의 주소를 *hottest에 쓴다. 같은 온도면 앞의 센서다.
 * 복사본이 아니라 sensors 배열 안의 요소 주소다. 그 주소는 sensors 배열이 살아 있는 동안만 유효하다.
 * count가 0이면 SENSOR_RESULT_NOT_FOUND. sensors나 hottest가 NULL이면 SENSOR_RESULT_NULL_ARGUMENT.
 */
SensorResult find_hottest_sensor(const Sensor *sensors, size_t count, const Sensor **hottest);

#endif
