# Lab 2 · 레지스터, 비트 필드, 바이트 순서, 부호

**핵심 질문: 한 바이트에 여러 정보가 들어 있고, 하나의 값이 여러 바이트에 나뉘어 올 때 어떻게 정확히 꺼내고 조립하는가?**

본문 09~13절을 C 조각으로 예측하고 확인한 뒤, 필드를 꺼내고 넣는 함수와 바이트 순서를 다루는 함수를 작성한다.

| 파일 | 역할 |
| --- | --- |
| `fields_lab.py` | 조각 19개 predict / reveal |
| `byte_exercises.h` | 연습 문제의 계약. 바꾸지 않는다 |
| `byte_exercises.c` | **작성할 파일** |
| `check_byte_exercises.c` | 점검기 (`make check`) |

값을 비트 위치로 볼 때는 Lab 1의 `bit_view.py`를 쓴다: `python3 ../lab1-bits-and-masks/bit_view.py 0xB2 --field 6-4=MODE --field 3-0=RANGE`

## 1단계 · 예측 → 확인 (worksheet 2번)

```bash
python3 fields_lab.py predict 1
python3 fields_lab.py reveal 1
```

| 구역 | 내용 | 본문 |
| --- | --- | --- |
| 1 | `0xA1 | 0x04`, **읽지 않고 마스크만 쓰면**, Active Low 입력 | 09~10 |
| 2 | `(0xB2 >> 4) & 0x07`, 마스크를 빼먹으면, 모드 필드만 바꾸기 | 11 |
| 3 | `0x01, 0x2C` → 300, 순서를 바꾸면, **더하면**, 16비트 값 나누기, `memcpy`로 본 CPU 바이트 순서, `uint8_t << 24` | 12, 25 |
| 4 | `0xFF9C` → -100, `0x0064` → 100, 부호 해석을 잊으면, `0x8000`, `(int16_t)` 변환 | 13 |

### 이 PC(Windows x86-64, GCC 16.2)에서 본 것

- 1-2: 읽지 않고 `register_value = 1u << 2`라고 쓰면 `0xA1`의 다른 비트가 모두 지워져 `0x04`가 되었다. RMW의 R을 빼먹은 것이다.
- 2-3: `0xB2 >> 4`만 하면 `11`이었다. bit 7(VALID)이 함께 딸려 왔다. `& 0x07`이 bit 6~4만 남긴다.
- 3-2, 3-3: 순서를 바꾸면 `11265`, 그냥 더하면 `45`였다. 둘 다 컴파일 경고가 없었다. 바이트 순서는 컴파일러가 알 수 없는 **프로토콜의 약속**이다.
- 3-5: 같은 `0x0102`를 `memcpy`로 바이트에 옮기면 `02 01`이었다. 이 CPU는 **리틀 엔디언**이다. 시프트로 나눈 3-4(`01 02`)는 CPU와 상관없이 항상 같다. 그래서 통신 형식은 시프트로 만든다.
- 3-6: `uint8_t` 0x80을 `<< 24` 하면, `int`(32비트, 부호 있음)로 승격된 뒤 부호 비트까지 넘쳐 **정의되지 않은 동작**이다. 그래서 실행하지 않는다. 3-7처럼 먼저 `(uint32_t)`로 바꾼다.
- 4-3: 부호 해석을 잊으면 `-100`이 `65436`으로 보였다. 4-5의 `(int16_t)raw`는 C11에서 **구현이 정하는 동작**이다. 이 PC는 -100이었지만, 본문 13절의 비교식이 모든 컴파일러에서 같은 결과를 보장한다.

## 2단계 · 연습 문제 (`byte_exercises.c`)

| 함수 | 하는 일 | 생각할 점 |
| --- | --- | --- |
| `extract_field(value, shift, width, &field)` | bit `shift`부터 `width`개를 꺼낸다 | shift + width가 8을 넘으면? **shift가 아주 크면 덧셈이 넘친다** |
| `insert_field(&value, shift, width, field)` | 그 필드만 바꾼다 (RMW) | field가 폭보다 크면? 지울 때의 마스크 |
| `read_u16_big_endian(bytes, length, offset, &value)` | 두 바이트를 상위 먼저 결합 | `offset + 2 > length`는 offset이 `SIZE_MAX`일 때 넘친다 |
| `write_u16_big_endian(value, bytes, length, offset)` | 16비트 값을 상위 먼저 쓴다 | 범위 밖이면 한 칸도 쓰지 않는다 |
| `to_signed_16(raw)` | 16비트 2의 보수 해석 | 경계: 0x7FFF, 0x8000, 0xFFFF |

```bash
make check
```

점검기는 가능한 모든 (shift, width)와 0~255 값, 0~65535의 모든 raw 값을 확인한다. 길이 확인은 `offset > length || length - offset < 2`처럼 **빼기로** 쓰면 넘치지 않는다 (8차시 Lab 2의 경계 확인과 같은 생각).

## 생각해 볼 것

1. 버스가 같은 레지스터에서 상위 바이트를 읽은 직후 센서가 새 값으로 바뀌고, 하위 바이트는 새 값에서 읽혔다면? (`0x00FF` → `0x0100`으로 바뀌는 순간) 실제 센서는 이 문제를 어떻게 막는지 데이터시트에서 찾아본다.
2. W1C(1을 써서 지우는) 상태 레지스터에 `insert_field`처럼 RMW를 쓰면 어떤 일이 생기는가? (본문 09절) 읽은 값에 이미 1이었던 다른 플래그는?
3. 3-5의 `memcpy` 결과를 Raspberry Pi·Jetson에서도 확인한다. 같다면, 왜 그래도 통신 형식에 `memcpy`를 쓰면 안 되는가?
