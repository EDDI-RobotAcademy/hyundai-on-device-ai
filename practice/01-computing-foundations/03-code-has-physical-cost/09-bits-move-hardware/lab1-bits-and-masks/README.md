# Lab 1 · 비트, 16진수, 마스크

**핵심 질문: 한 바이트 안의 비트 하나를 어떻게 확인하고, 다른 비트를 건드리지 않고 어떻게 바꾸는가?**

본문 03~08절과 26절을 C 조각으로 예측하고 확인한다. 값을 비트 위치와 함께 보는 도구를 써 본 뒤, 비트 하나를 다루는 함수 다섯 개를 작성한다.

| 파일 | 역할 |
| --- | --- |
| `bits_lab.py` | 조각 18개 predict / reveal |
| `bit_view.py` | 값을 2진수와 비트 위치로 보여 준다. 필드 이름을 붙일 수 있다 (Lab 2에서도 쓴다) |
| `bit_exercises.h` | 연습 문제의 계약. 바꾸지 않는다 |
| `bit_exercises.c` | **작성할 파일** |
| `check_bit_exercises.c` | 점검기 (`make check`) |

조각 실행기(`c_snippets.py`)와 점검 틀(`exercise_check.c`)은 [8차시 Lab 1](../../08-c-pointers/lab1-pointer-basics/)의 것을 그대로 쓴다. 두 폴더가 같은 모듈 폴더 안에 있어야 한다.

## 1단계 · 예측 → 확인 (worksheet 1번)

```bash
python3 bits_lab.py predict 1
python3 bits_lab.py reveal 1
```

| 구역 | 내용 | 본문 |
| --- | --- | --- |
| 1 | `0xA5`의 10진수, 165의 16진수, `uint8_t`/`uint16_t`/`uint32_t`의 크기, 255 + 1, `uint8_t`에 256 넣기 | 03~04 |
| 2 | `1010 & 1100`, `|`, `^`, **`&`와 `&&`의 차이** | 05 |
| 3 | `1u << 2`, `0xA0 >> 5`, **`uint8_t`에 `~`를 쓰면 생기는 정수 승격** | 06 |
| 4 | 마스크로 bit 1 확인, set / clear / toggle, 개념 확인 ②③④ | 07~08, 26 |

### 이 PC(Windows x86-64, GCC 16.2, Clang 23.1)에서 본 것

- 1-5: `uint8_t too_large = 256;`은 오류가 아니라 **경고**였고 값은 0이 되었다. GCC는 `-Woverflow`, Clang은 `-Wconstant-conversion`으로 알렸다.
- 2-2, 2-3: `0x82 & 0x02`는 `2`(비트 연산 결과)이고 `0x82 && 0x02`는 `1`(참)이었다. `0x80 & 0x02`는 `0`인데 `0x80 && 0x02`는 여전히 `1`이었다. `&&`로는 특정 비트를 확인할 수 없다.
- 3-3: `uint8_t alarm = 0x02;`의 `~alarm`은 `0xFD`가 아니라 **`0xFFFFFFFD`**였다. `~`를 계산하기 전에 `alarm`이 `int`로 승격되기 때문이다 (본문 06절 주의).
- 3-5: 그래서 `~alarm == 0xFD`는 **거짓(0)**이었다. GCC는 `-Wsign-compare`로 경고했고, Clang은 이 PC에서 경고하지 않았다.
- 4-2: 본문 08절의 출력(`set 0x82`, `alarm ON`, `clear 0x80`, `toggle 0x82`)과 같았다.
- 4-5: `0x82 << 1`은 `0x104`였다. `<<`는 값을 옮길 뿐 비트를 확인하지 않는다. 결과를 `uint8_t`에 넣으면 `0x04`로 잘린다.

## 2단계 · 비트 위치로 보기

```bash
python3 bit_view.py 0x82 --field 7=VALID --field 1=ALERT
python3 bit_view.py 0x84 --field 7=VALID --field 1=ALERT
python3 bit_view.py 0xB2 --field 7=VALID --field 6-4=MODE --field 3-0=RANGE
```

```text
값 0x84 = 132 = 1000 0100 (8비트)

위치  7  6  5  4  3  2  1  0
비트  1  0  0  0  0  1  0  0

필드:
  bit 7      VALID        = 1₂ = 1
  bit 1      ALERT        = 0₂ = 0
  필드가 아닌 위치 중 1인 비트: 2
```

필드 이름과 의미는 **사용자가 정한다**. 도구는 장치 규격을 모른다. 같은 `0x84`도 규격이 다르면 다르게 읽힌다 (본문 01절). `필드가 아닌 위치 중 1인 비트`는 Lab 3의 예약 비트 검사와 같은 생각이다.

## 3단계 · 연습 문제 (`bit_exercises.c`)

| 함수 | 하는 일 | 생각할 점 |
| --- | --- | --- |
| `test_bit(value, position, &is_set)` | position번 비트가 1인지 | `&`인가 `&&`인가? 결과를 `== 1`과 비교하면? |
| `set_bit(&value, position)` | 그 비트만 1로 | 이미 1이면? |
| `clear_bit(&value, position)` | 그 비트만 0으로 | `~`를 쓴 뒤 `uint8_t`로 좁히는 위치 |
| `toggle_bit(&value, position)` | 그 비트만 뒤집기 | 두 번 뒤집으면? |
| `count_set_bits(value)` | 1인 비트의 수 | 0x00과 0xFF |

위치는 0~7이다. 8 이상이면 `BIT_RESULT_INVALID_POSITION`을 돌려주고 값을 바꾸지 않는다. 왜 막아야 할까? `1u << 32`는 C에서 **정의되지 않은 동작**이다.

```bash
make check
```

점검기는 위치마다 **0~255의 모든 값**을 확인한다. 기대값은 비트 연산자 없이 나눗셈과 나머지로 따로 계산한다. 한 비트만 바꿔야 하는데 다른 비트까지 바뀌면 그 위치의 사례가 실패한다.

## 생각해 볼 것

1. `register_value & ~alarm`은 `uint8_t` 변수에 다시 넣으면 결과가 맞다. 그런데 왜 3-5처럼 비교할 때는 틀릴까? 승격이 결과를 바꾸는 경우와 바꾸지 않는 경우를 구별한다.
2. `test_bit`이 `bool`이 아니라 마스크 값(`value & mask`)을 그대로 돌려주면, 호출하는 쪽에서 `if (test_bit(...) == 1)`이라고 썼을 때 어떤 비트에서 틀리는가?
3. 마이크로컨트롤러의 상태 레지스터를 `toggle`로 다루는 것이 위험할 수 있는 이유는? (다른 코드가 그 사이에 같은 비트를 바꿨다면)
