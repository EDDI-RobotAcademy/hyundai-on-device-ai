/*
 * Lab 4 연습 점검기. 학습자의 sensor.c와 함께 빌드해 실행한다 (make check).
 * 종료 코드: 0 모두 통과, 1 통과하지 못한 사례가 있음, 그 밖의 값은 학습자 코드가 프로그램을 멈춘 것.
 *
 * 범위 밖 읽기 확인: 배열의 뒷부분에 "읽으면 결과가 틀어지는" 센서를 두고, count로 앞부분만 넘긴다.
 */
#include <math.h>
#include <stdbool.h>
#include <stddef.h>

#include "exercise_check.h"
#include "sensor.h"

static const size_t UNTOUCHED_MATCHED = 999u;
static const Sensor UNTOUCHED_SENSOR = {7, 25.0f, SENSOR_STATUS_NORMAL};

static const char *result_name(SensorResult result)
{
    switch (result) {
    case SENSOR_RESULT_OK:
        return "SENSOR_RESULT_OK";
    case SENSOR_RESULT_NULL_ARGUMENT:
        return "SENSOR_RESULT_NULL_ARGUMENT";
    case SENSOR_RESULT_OUT_OF_RANGE:
        return "SENSOR_RESULT_OUT_OF_RANGE";
    case SENSOR_RESULT_NOT_FOUND:
        return "SENSOR_RESULT_NOT_FOUND";
    }
    return "(알 수 없는 값)";
}

static const char *status_name(SensorStatus status)
{
    switch (status) {
    case SENSOR_STATUS_NORMAL:
        return "SENSOR_STATUS_NORMAL";
    case SENSOR_STATUS_CAUTION:
        return "SENSOR_STATUS_CAUTION";
    case SENSOR_STATUS_DANGER:
        return "SENSOR_STATUS_DANGER";
    }
    return "(알 수 없는 상태)";
}

static void check_result(SensorResult expected, SensorResult actual, const char *description)
{
    check_text(result_name(expected), result_name(actual), description);
}

static bool same_sensor(const Sensor *left, const Sensor *right)
{
    return left->id == right->id && left->temperature_celsius == right->temperature_celsius &&
           left->status == right->status;
}

static void check_update(float temperature, SensorStatus expected_status, const char *description)
{
    Sensor sensor = UNTOUCHED_SENSOR;
    const SensorResult result = update_sensor(&sensor, temperature);
    check_that(result == SENSOR_RESULT_OK && sensor.temperature_celsius == temperature && sensor.id == 7,
               description);
    check_text(status_name(expected_status), status_name(sensor.status), description);
}

static void check_rejected_update(float temperature, const char *description)
{
    Sensor sensor = UNTOUCHED_SENSOR;
    sensor.status = SENSOR_STATUS_CAUTION;           /* 거절하면 이 상태도 그대로여야 한다 */
    const Sensor before = sensor;
    check_result(SENSOR_RESULT_OUT_OF_RANGE, update_sensor(&sensor, temperature), description);
    check_that(same_sensor(&sensor, &before), "거절하면 구조체를 바꾸지 않는다");
}

static void check_update_sensor(void)
{
    check_function("update_sensor");
    check_update(42.0f, SENSOR_STATUS_DANGER, "42.0 → 위험 (본문 23절)");
    check_update(40.0f, SENSOR_STATUS_DANGER, "40.0 → 위험 (경계값)");
    check_update(39.9f, SENSOR_STATUS_CAUTION, "39.9 → 주의");
    check_update(30.0f, SENSOR_STATUS_CAUTION, "30.0 → 주의 (경계값)");
    check_update(29.9f, SENSOR_STATUS_NORMAL, "29.9 → 정상");
    check_update(-40.0f, SENSOR_STATUS_NORMAL, "-40.0 → 정상 (허용 범위의 끝)");
    check_update(125.0f, SENSOR_STATUS_DANGER, "125.0 → 위험 (허용 범위의 끝)");
    check_rejected_update(125.5f, "125.5는 범위 밖");
    check_rejected_update(-40.5f, "-40.5는 범위 밖");
    check_rejected_update(NAN, "NaN은 거절 (본문 23절의 조건으로는 통과한다)");
    check_rejected_update(INFINITY, "무한대는 거절");
    check_result(SENSOR_RESULT_NULL_ARGUMENT, update_sensor(NULL, 25.0f), "sensor가 NULL");
}

static void check_counted(const Sensor *sensors, size_t count, SensorStatus status, size_t expected,
                          const char *description)
{
    size_t matched = UNTOUCHED_MATCHED;
    const SensorResult result = count_sensors_with_status(sensors, count, status, &matched);
    check_that(result == SENSOR_RESULT_OK && matched == expected, description);
}

static void check_count_sensors_with_status(void)
{
    check_function("count_sensors_with_status");
    /* 앞 4개만 넘기는 사례가 있다. 뒤의 두 위험 센서를 읽으면 수가 틀린다. */
    const Sensor sensors[] = {
        {1, 21.0f, SENSOR_STATUS_NORMAL}, {2, 41.0f, SENSOR_STATUS_DANGER},
        {3, 33.0f, SENSOR_STATUS_CAUTION}, {4, 45.0f, SENSOR_STATUS_DANGER},
        {5, 50.0f, SENSOR_STATUS_DANGER}, {6, 60.0f, SENSOR_STATUS_DANGER},
    };
    check_counted(sensors, 4u, SENSOR_STATUS_DANGER, 2u, "앞 4개 중 위험 → 2");
    check_counted(sensors, 4u, SENSOR_STATUS_NORMAL, 1u, "앞 4개 중 정상 → 1");
    check_counted(sensors, 4u, SENSOR_STATUS_CAUTION, 1u, "앞 4개 중 주의 → 1");
    check_counted(sensors, 6u, SENSOR_STATUS_DANGER, 4u, "6개 중 위험 → 4");
    check_counted(sensors, 1u, SENSOR_STATUS_DANGER, 0u, "1개 중 위험 → 0");
    check_counted(sensors, 0u, SENSOR_STATUS_NORMAL, 0u, "count 0 → 0");

    size_t matched = UNTOUCHED_MATCHED;
    check_result(SENSOR_RESULT_OUT_OF_RANGE, count_sensors_with_status(sensors, 4u, (SensorStatus)7, &matched),
                 "상태 값 7은 SensorStatus가 아니다");
    check_integer((long long)UNTOUCHED_MATCHED, (long long)matched, "거절하면 *matched는 그대로");
    check_result(SENSOR_RESULT_NULL_ARGUMENT,
                 count_sensors_with_status(NULL, 4u, SENSOR_STATUS_NORMAL, &matched), "sensors가 NULL");
    check_result(SENSOR_RESULT_NULL_ARGUMENT,
                 count_sensors_with_status(sensors, 4u, SENSOR_STATUS_NORMAL, NULL), "matched가 NULL");
}

static void check_find_hottest_sensor(void)
{
    check_function("find_hottest_sensor");
    const Sensor sensors[] = {
        {1, 21.0f, SENSOR_STATUS_NORMAL}, {2, 33.0f, SENSOR_STATUS_CAUTION},
        {3, 41.0f, SENSOR_STATUS_DANGER}, {4, 41.0f, SENSOR_STATUS_DANGER},
        {5, 10.0f, SENSOR_STATUS_NORMAL}, {6, 99.0f, SENSOR_STATUS_DANGER},
    };
    const Sensor *hottest = NULL;
    check_result(SENSOR_RESULT_OK, find_hottest_sensor(sensors, 5u, &hottest), "앞 5개에서 찾기");
    check_that(hottest == &sensors[2], "앞 5개: 같은 41.0 중 앞의 센서 3의 주소 (복사본이 아니라 배열 요소의 주소)");
    check_that(hottest == &sensors[2] && hottest->id == 3, "찾은 주소로 id 3을 읽는다");

    hottest = NULL;
    find_hottest_sensor(sensors, 6u, &hottest);
    check_that(hottest == &sensors[5], "6개: 센서 6 (99.0)");
    hottest = NULL;
    find_hottest_sensor(sensors, 1u, &hottest);
    check_that(hottest == &sensors[0], "1개: 센서 1");

    const Sensor cold[] = {{1, -30.0f, SENSOR_STATUS_NORMAL}, {2, -5.0f, SENSOR_STATUS_NORMAL},
                           {3, -20.0f, SENSOR_STATUS_NORMAL}};
    hottest = NULL;
    find_hottest_sensor(cold, 3u, &hottest);
    check_that(hottest == &cold[1], "모두 영하: -5.0인 센서 2 (0과 비교해 시작하면 틀린다)");

    const Sensor *untouched = &sensors[4];
    hottest = untouched;
    check_result(SENSOR_RESULT_NOT_FOUND, find_hottest_sensor(sensors, 0u, &hottest), "count 0");
    check_that(hottest == untouched, "찾지 못하면 *hottest는 그대로");
    check_result(SENSOR_RESULT_NULL_ARGUMENT, find_hottest_sensor(NULL, 3u, &hottest), "sensors가 NULL");
    check_result(SENSOR_RESULT_NULL_ARGUMENT, find_hottest_sensor(sensors, 3u, NULL), "hottest가 NULL");
}

int main(void)
{
    check_update_sensor();
    check_count_sensors_with_status();
    check_find_hottest_sensor();
    return check_summary();
}
