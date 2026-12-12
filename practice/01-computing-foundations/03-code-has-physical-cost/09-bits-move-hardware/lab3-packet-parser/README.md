# Lab 3 · 4바이트 센서 패킷 파서

**핵심 질문: 장치에서 온 바이트를 믿기 전에 무엇을 어떤 순서로 확인하고, 그 결과를 어떻게 돌려주는가?**

본문 18~22절의 가상 온도 센서 패킷을 해석하는 함수를 작성하고, 본문 20절의 일곱 사례가 같은 결과를 내는지 확인한다. 본문 22절의 `assert`가 언제 사라지는지도 본다.

| 파일 | 역할 |
| --- | --- |
| `sensor_packet.h` | 패킷 형식과 연습 문제의 계약. 바꾸지 않는다 |
| `sensor_packet.c` | **작성할 파일** |
| `check_sensor_packet.c` | 점검기 (`make check`) |
| `packet_demo.c` | 학습자의 파서로 본문 20절의 일곱 사례를 출력한다 (`make demo`) |
| `assert_demo.c` | 본문 22절의 `assert` 예제 (`make assert-demo`, `assert-fail`, `assert-fail-ndebug`) |

## 패킷 형식 (교육용 가상 프로토콜)

| 바이트 | 이름 | 규칙 |
| --- | --- | --- |
| 0 | HEADER | `0xA5` |
| 1 | STATUS | bit 7 VALID = 1, bit 1 ALERT, **나머지 비트(마스크 `0x7D`)는 0** |
| 2 | RAW 상위 | 상위 바이트 먼저 (big-endian) |
| 3 | RAW 하위 | RAW는 0.1 °C 단위, 0~1000 |

프로그램 경고 기준 "30.0 °C 초과"와 범위 0.0~100.0 °C는 **학습용 임의 규칙**이다. 실제 센서 사양이나 안전 기준이 아니다.

## 본문 20절 코드와 계약이 다른 점

| 본문 20절 | 이 실습의 `sensor_packet.h` | 이유 |
| --- | --- | --- |
| `packet == NULL`이면 `BAD_LENGTH` | `PACKET_NULL_ARGUMENT`를 따로 둔다 | "호출하는 코드의 실수"와 "길이가 틀린 패킷"은 원인도, 고칠 사람도 다르다. 같은 이름으로 알리면 로그만 보고 구별할 수 없다 |
| `float temperature_c = raw / 10.0f` | `uint16_t temperature_decicelsius` (0.1 °C 정수) | 30.0 °C 경계를 정수로 정확히 비교한다. 표시할 때만 `format_temperature`로 소수로 바꾼다 |
| 실패해도 `*out`의 일부가 바뀔 수 있음 | 실패하면 `*reading`을 바꾸지 않는다 | 호출한 쪽이 실패를 놓쳐도 반쯤 쓴 값을 쓰지 않게 한다 |

## 1단계 · 연습 문제 (`sensor_packet.c`, worksheet 3번)

| 함수 | 하는 일 | 생각할 점 |
| --- | --- | --- |
| `parse_sensor_packet(packet, length, &reading)` | NULL → 길이 → HEADER → STATUS → 범위 순서로 확인하고 해석한다 | VALID만 보면 `0x84`를 받아들인다. `status == 0x80`으로 비교하면 `0x82`를 거절한다 |
| `format_temperature(value, text, capacity)` | `350` → `"35.0"` | 공간이 모자라면 잘린 문자열도 남기지 않는다 |

`sensor_alert`(장치가 보고한 상태)와 `app_warning`(프로그램의 판단)은 **다른 필드**다 (본문 21절). 30.1 °C인데 장치는 경고하지 않을 수 있고, 10.0 °C인데 장치가 경고할 수도 있다. 점검기는 두 경우를 모두 넣었다.

```bash
make check
make demo
```

점검기는 본문 22절 표의 일곱 프레임, 경계값(0, 300, 301, 1000, 1001), 여러 오류가 겹친 프레임, **STATUS 0~255 전부**, **RAW 0~65535 전부**를 확인한다.

`make demo`의 출력이 본문 20절의 "실행 결과"와 같아야 한다.

```text
case 1: OK / 25.0 C / sensor_alert=0 / app_warning=0
case 2: OK / 35.0 C / sensor_alert=1 / app_warning=1
case 3: OK / 30.0 C / sensor_alert=0 / app_warning=0
case 4: BAD_HEADER
case 5: BAD_STATUS
case 6: BAD_STATUS
case 7: BAD_RANGE
```

## 2단계 · assert는 언제 사라지는가 (본문 22절)

```bash
make assert-demo
make assert-fail
make assert-fail-ndebug
```

이 PC(MSYS2 UCRT64 GCC 16.2)에서 본 것:

- `assert-demo`: 아무것도 출력하지 않고 종료 상태 0.
- `assert-fail`: `Assertion failed: combine_big_endian(0x2Cu, 0x01u) == 300u, file assert_demo.c, line 34`를 출력하고 0이 아닌 종료 상태로 멈췄다.
- `assert-fail-ndebug`: 같은 코드를 `-DNDEBUG`로 빌드하자 틀린 기대가 있는데도 **종료 상태 0**이었다. GCC는 `is_status_valid`와 `combine_big_endian`이 "정의되었지만 쓰이지 않는다"(`-Wunused-function`)고 경고했다. assert가 통째로 사라졌다는 증거다.

그래서 `assert`는 **개발 중 내 가정을 확인하는 도구**이고, 장치에서 온 바이트를 거절하는 일은 `parse_sensor_packet`처럼 항상 실행되는 코드가 맡는다.

## 생각해 볼 것

1. HEADER가 `0xA5`인 바이트가 데이터 중간에도 나올 수 있다 (예: RAW 하위 바이트가 0xA5). 끊김 없는 바이트 흐름에서 패킷 경계를 잘못 잡으면 이 파서는 무엇을 막고 무엇을 못 막는가? 실제 프로토콜은 CRC 같은 체크섬을 덧붙인다.
2. 확인 순서를 범위 → STATUS로 바꾸면 `A5 00 04 01`의 결과가 무엇이 되는가? 결과가 달라지는 것이 왜 문제인가?
3. `PACKET_BAD_RANGE`를 받은 프로그램은 무엇을 해야 하는가? 마지막 정상값을 계속 쓰는가, 표시를 바꾸는가? 이것은 파서가 아니라 **판단 단계**가 정할 일이다.
