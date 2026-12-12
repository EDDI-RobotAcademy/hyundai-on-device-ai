# Lab 4 · 구조체, 패딩, 구조체 포인터

**핵심 질문: 센서 하나를 구조체로 묶으면 메모리에는 어떻게 놓이고, 함수는 그것을 어떻게 안전하게 바꾸는가?**

본문 18~23, 26절을 조각으로 확인하고, 구조체 크기를 직접 재고, 센서 구조체를 다루는 함수 세 개를 작성한다.

| 파일 | 역할 |
| --- | --- |
| `struct_lab.py` | 조각 19개 predict / reveal. 모든 조각 앞에 `Sensor` 선언이 붙는다 |
| `struct_layout.c` | 구조체의 sizeof·alignof·패딩·필드 위치와 실제 바이트를 출력한다 (`make layout`) |
| `sensor.h` | 연습 문제의 계약. 바꾸지 않는다 |
| `sensor.c` | **작성할 파일** |
| `check_sensor.c` | 점검기 (`make check`) |

## 1단계 · 예측 → 확인 (worksheet 4번)

```bash
python3 struct_lab.py predict 1
python3 struct_lab.py reveal 1
```

| 구역 | 내용 | 본문 |
| --- | --- | --- |
| 1 | `.` 접근, 구조체 대입은 복사, 이름으로 초기화, **구조체 안의 배열 vs 포인터의 복사** | 18~19 |
| 2 | `char, int, char`의 크기, `offsetof`, 필드 순서, `double` 뒤의 `char`, 구조체 배열 | 20 |
| 3 | `->`, `(*p).id`, 괄호 없는 `*p.id`, 값/포인터로 받은 함수, `const`, 개념 확인 | 21~22, 26 |

### 이 PC(Windows x86-64, GCC 16.2)에서 본 것

- 1-4와 1-5: 구조체 안의 **배열**은 통째로 복사되어 원본이 그대로(`1 9`)였고, 구조체 안의 **포인터**는 주소만 복사되어 원본도 바뀌었다(`9 9`). Lab 3 `double-free-copy`가 생기는 이유다.
- 2구역: `Example`은 필드 합 6바이트인데 **12바이트**, 순서를 바꾼 `Reordered`는 **8바이트**, `double` 뒤 `char` 하나인 구조체는 **16바이트**였다.
- 3-2에서 GCC는 `(*p).id == p->id`에 "자기 자신과 비교한다"(`-Wtautological-compare`)고 경고했다. 컴파일러도 두 식을 같은 것으로 본다.
- 3-3 `*sensor_pointer.id`와 3-5 `const` 경로로 쓰기는 **컴파일 오류**였다. `.`이 `*`보다 먼저 결합한다는 것과, `const`가 이 경로의 변경을 막는다는 것을 컴파일러가 확인해 준다.
- 3-7(본문 26절)은 **30**이었다. 정답 ②.

## 2단계 · 구조체의 메모리 배치

```bash
make layout
```

```text
구조체     sizeof  alignof 필드 크기 합     패딩   필드 시작 위치
Example        12        4            6        6   flag@0 value@4 state@8
Reordered       8        4            6        2   value@0 flag@4 state@5
Sensor         12        4           12        0   id@0 temperature_celsius@4 status@8
Reading        16        8            9        7   value@0 flag@8

Example {flag 0x01, value 0x01020304, state 0x02}의 12바이트 (0xAA로 채운 뒤 필드만 썼다):
01 AA AA AA 04 03 02 01 02 AA AA AA
```

(이 PC의 결과다. Raspberry Pi·Jetson에서도 실행해 비교한다.)

- `AA`가 남은 칸이 **패딩**이다. 필드에 값을 써도 패딩은 바뀌지 않았다. 패딩의 값은 C가 정하지 않는다.
- `value` 0x01020304가 `04 03 02 01`로 놓였다. 리틀 엔디언이다 (모듈 1 · 2차시 Lab 1).
- 이 12바이트를 그대로 통신이나 파일에 쓰면, 받는 쪽은 패딩 위치·바이트 순서·`int` 크기까지 같아야 읽을 수 있다. 그래서 통신 형식은 필드마다 순서·크기·바이트 순서를 따로 정한다 (본문 20절). 다음 차시의 비트·바이트 연산이 그 도구다.

## 3단계 · 연습 문제 (`sensor.c`)

| 함수 | 하는 일 | 생각할 점 |
| --- | --- | --- |
| `update_sensor(Sensor *sensor, float new_temperature_celsius)` | 본문 23절의 갱신 | 거절하면 **구조체 전체**를 그대로 둔다. NaN은? |
| `count_sensors_with_status(sensors, count, status, &matched)` | 상태별 센서 수 | `SensorStatus`가 아닌 값(예: 7)은 거절 |
| `find_hottest_sensor(sensors, count, &hottest)` | 가장 뜨거운 센서의 **주소** | 복사본이 아니라 배열 안 요소의 주소. 모두 영하일 때 0과 비교해 시작하면? |

온도 범위(-40~125 °C)와 기준(30 °C 주의, 40 °C 위험)은 본문 23절의 **학습용 임의 규칙**이다. 실제 장비 사양이나 안전 기준이 아니다.

```bash
make check
```

### NaN과 본문 23절의 조건

본문 23절은 `if (new_temp < -40.0f || new_temp > 125.0f) return 0;`으로 범위를 확인한다. NaN(숫자가 아님)은 **어떤 비교에서도 거짓**이라 이 조건을 통과해 기록된다. 그러면 상태는 "정상"이 된다 (NaN ≥ 40도 거짓, NaN ≥ 30도 거짓이므로). 센서가 고장 나 NaN을 보낸 것인데 "정상"으로 보인다.

점검기의 `NaN은 거절` 사례가 이것을 확인한다. 허용 범위 **안에 있는지**를 확인하도록 조건을 쓰면(`!(t >= 최소 && t <= 최대)`) NaN도 거절된다.

## 생각해 볼 것

1. `find_hottest_sensor`가 돌려준 주소를 저장해 두었다가, `sensors` 배열이 지역 변수인 함수가 끝난 뒤 사용하면 어떻게 되는가? (Lab 3 `dangling-local`)
2. `Sensor`를 함수에 값으로 넘기는 것과 `const Sensor *`로 넘기는 것을, 복사 비용과 "바꾸지 않는다는 약속" 두 가지 면에서 비교한다. 12바이트 구조체에서도 포인터가 반드시 빠를까? (본문 21·24절)
3. `Example`의 필드 순서를 바꿔 크기를 줄일 수 있었다. 센서 패킷 구조체라면 필드 순서를 바꾸는 것이 왜 위험할 수 있는가?
