"""Lab 4 · 구조체, 패딩, 구조체 포인터, const — 예측하고 확인하기 (본문 18~22, 26절).

    python3 struct_lab.py predict 1
    python3 struct_lab.py reveal 1

모든 조각 앞에 본문 18절의 Sensor 구조체 선언이 붙는다 (온도 필드 이름에는 단위를 붙였다).
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lab1-pointer-basics"))

from c_snippets import Snippet, main as run_snippet_lab  # noqa: E402

PRELUDE = r"""
typedef struct {
    int id;
    float temperature_celsius;
    int status;              /* 0: 정상, 1: 주의, 2: 위험 (본문 23절) */
} Sensor;
"""

EXAMPLE_STRUCT = r"""
typedef struct {
    char flag;
    int value;
    char state;
} Example;
"""

STRUCTS = [
    Snippet("필드는 점(.)으로 꺼낸다 (본문 19절)", r"""
Sensor sensor = {7, 25.5f, 0};
printf("%d %.1f\n", sensor.id, sensor.temperature_celsius);
"""),
    Snippet("구조체를 대입하면 복사본이 생긴다", r"""
Sensor sensor = {7, 25.5f, 0};
Sensor copy = sensor;
copy.temperature_celsius = 99.0f;
printf("%.1f %.1f\n", sensor.temperature_celsius, copy.temperature_celsius);
"""),
    Snippet("일부 필드만 이름으로 초기화하면", r"""
Sensor sensor = {.id = 3};
printf("%d %.1f %d\n", sensor.id, sensor.temperature_celsius, sensor.status);
"""),
    Snippet("구조체 안의 배열은 통째로 복사된다", r"""
Window original = {{1, 2, 3}};
Window copy = original;
copy.samples[0] = 9;
printf("%d %d\n", original.samples[0], copy.samples[0]);
""", declarations=r"""
typedef struct {
    int samples[3];
} Window;
"""),
    Snippet("구조체 안의 포인터는 주소만 복사된다", r"""
int samples[3] = {1, 2, 3};
WindowView original = {samples, 3};
WindowView copy = original;
copy.samples[0] = 9;
printf("%d %d\n", original.samples[0], copy.samples[0]);
""", declarations=r"""
typedef struct {
    int *samples;
    size_t count;
} WindowView;
"""),
]

SIZES_AND_PADDING = [
    Snippet("char, int, char 구조체의 크기 (본문 20절)", r"""
printf("%zu\n", sizeof(Example));
""", declarations=EXAMPLE_STRUCT),
    Snippet("필드 크기의 합", r"""
printf("%zu\n", sizeof(char) + sizeof(int) + sizeof(char));
"""),
    Snippet("각 필드가 시작하는 위치 (offsetof)", r"""
printf("%zu %zu %zu\n", offsetof(Example, flag), offsetof(Example, value), offsetof(Example, state));
""", declarations=EXAMPLE_STRUCT),
    Snippet("같은 필드, 다른 순서", r"""
printf("%zu\n", sizeof(Reordered));
""", declarations=r"""
typedef struct {
    int value;
    char flag;
    char state;
} Reordered;
"""),
    Snippet("Sensor의 크기", r"""
printf("%zu\n", sizeof(Sensor));
"""),
    Snippet("double 뒤에 char 하나", r"""
printf("%zu\n", sizeof(Reading));
""", declarations=r"""
typedef struct {
    double value;
    char flag;
} Reading;
"""),
    Snippet("Example 10개짜리 배열의 크기", r"""
Example examples[10];
printf("%zu\n", sizeof(examples));
""", declarations=EXAMPLE_STRUCT),
]

POINTERS_AND_CONST = [
    Snippet("화살표(->)로 원본 필드를 바꾼다 (본문 21절)", r"""
Sensor sensor = {7, 25.5f, 0};
Sensor *sensor_pointer = &sensor;
sensor_pointer->temperature_celsius = 30.0f;
printf("%.1f\n", sensor.temperature_celsius);
"""),
    Snippet("p->id와 (*p).id", r"""
Sensor sensor = {7, 25.5f, 0};
Sensor *sensor_pointer = &sensor;
printf("%d\n", (*sensor_pointer).id == sensor_pointer->id);
"""),
    Snippet("괄호를 빼면: *p.id", r"""
Sensor sensor = {7, 25.5f, 0};
Sensor *sensor_pointer = &sensor;
printf("%d\n", *sensor_pointer.id);
"""),
    Snippet("구조체를 값으로 받은 함수와 포인터로 받은 함수", r"""
Sensor sensor = {7, 25.5f, 0};
heat_copy(sensor);
printf("%.1f\n", sensor.temperature_celsius);
heat_original(&sensor);
printf("%.1f\n", sensor.temperature_celsius);
""", declarations=r"""
static void heat_copy(Sensor sensor)
{
    sensor.temperature_celsius = 40.0f;
    (void)sensor;
}

static void heat_original(Sensor *sensor)
{
    if (sensor != NULL) {
        sensor->temperature_celsius = 40.0f;
    }
}
"""),
    Snippet("const 포인터로 받은 함수가 값을 바꾸려 하면 (본문 22절)", r"""
Sensor sensor = {7, 25.5f, 0};
print_sensor(&sensor);
""", declarations=r"""
static void print_sensor(const Sensor *sensor)
{
    if (sensor == NULL) {
        return;
    }
    sensor->temperature_celsius = 99.0f;
    printf("Sensor %d: %.1f\n", sensor->id, sensor->temperature_celsius);
}
"""),
    Snippet("const는 이 경로의 변경만 막는다", r"""
Sensor sensor = {7, 25.5f, 0};
const Sensor *read_only_view = &sensor;
sensor.temperature_celsius = 31.0f;
printf("%.1f\n", read_only_view->temperature_celsius);
"""),
    Snippet("개념 확인 (본문 26절)", r"""
SmallSensor s = {1, 25};
SmallSensor *p = &s;
p->temperature += 5;
printf("%d\n", s.temperature);
""", declarations=r"""
typedef struct {
    int id;
    int temperature;
} SmallSensor;
"""),
]

SECTIONS = [
    ("구조체는 여러 필드를 하나로 묶는다", STRUCTS),
    ("구조체의 크기와 패딩", SIZES_AND_PADDING),
    ("구조체 포인터와 const", POINTERS_AND_CONST),
]


def main(arguments: Sequence[str] | None = None) -> int:
    return run_snippet_lab(arguments, SECTIONS, "Lab 4 · 구조체, 패딩, 구조체 포인터, const", PRELUDE)


if __name__ == "__main__":
    sys.exit(main())
