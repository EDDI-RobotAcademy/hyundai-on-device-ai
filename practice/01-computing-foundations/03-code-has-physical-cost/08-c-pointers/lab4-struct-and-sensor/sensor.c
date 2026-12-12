/*
 * Lab 4 연습 문제 — 이 파일을 작성해 제출한다. 계약은 sensor.h에 있다.
 *
 * 각 함수의 EXERCISE_NOT_WRITTEN(); 줄과 (void) 줄을 지우고 작성한다.
 * 점검: make check
 *
 * 힌트 (update_sensor): 본문 23절은 "new_temp < -40.0f || new_temp > 125.0f"이면 거절한다.
 *       NaN은 어떤 비교에서도 거짓이다. 이 조건으로 NaN이 거절되는가?
 */
#include "sensor.h"

#include "exercise_todo.h"

SensorResult update_sensor(Sensor *sensor, float new_temperature_celsius)
{
    (void)sensor;
    (void)new_temperature_celsius;
    EXERCISE_NOT_WRITTEN();
    return SENSOR_RESULT_NULL_ARGUMENT;
}

SensorResult count_sensors_with_status(const Sensor *sensors, size_t count, SensorStatus status, size_t *matched)
{
    (void)sensors;
    (void)count;
    (void)status;
    (void)matched;
    EXERCISE_NOT_WRITTEN();
    return SENSOR_RESULT_NULL_ARGUMENT;
}

SensorResult find_hottest_sensor(const Sensor *sensors, size_t count, const Sensor **hottest)
{
    (void)sensors;
    (void)count;
    (void)hottest;
    EXERCISE_NOT_WRITTEN();
    return SENSOR_RESULT_NULL_ARGUMENT;
}
