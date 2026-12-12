# Lab 4 · 가상 I²C 버스와 단계별 검증

**핵심 질문: 장치 주소와 레지스터 주소는 어떻게 다르고, "켜라고 요청했다"와 "켜졌다"는 어떻게 따로 확인하는가?**

본문 14~17절의 센서 인터페이스와 21·23·24절의 검증 단계를 **메모리 안의 가상 장치**로 연습한다. 실제 `/dev/i2c-*`, GPIO, 센서, LED는 쓰지 않는다. 이 Lab은 C 컴파일러가 필요 없다.

| 파일 | 역할 |
| --- | --- |
| `virtual_i2c.py` | 가상 I²C 버스, 가상 동작 센서, 거래 기록. `scan` / `read` / `dump` 명령 |
| `sensor_driver.py` | **작성할 파일** (Python) |
| `check_sensor_driver.py` | 점검기 (`python3 check_sensor_driver.py`) |
| `verification_stages.py` | 입력 → 해석 → 판단 → 출력 네 단계를 표로 보여 준다. 출력은 고장을 넣을 수 있는 가상 표시등이다 |

## 가상 동작 센서의 규격

| 레지스터 | 주소 | 가상 장치에서의 동작 | 출처 |
| --- | --- | --- | --- |
| WHO_AM_I | `0x75` | 읽기 전용, `0x68` | 본문 17절 (MPU-6050 예) |
| PWR_MGMT_1 | `0x6B` | 읽기/쓰기. **bit 6 = SLEEP**, 처음 값 `0x41` | 레지스터 주소는 본문 17절. SLEEP 비트와 처음 값은 **이 실습의 가상 규격** |
| ACCEL_XOUT_H / L | `0x3B` / `0x3C` | 읽기 전용, 16비트 2의 보수를 상위 바이트 먼저 | 레지스터 주소는 본문 17절. 바이트 순서·부호는 가상 규격 |

장치 주소는 `0x68`이다. 본문 17절에서 AD0 핀에 따라 `0x69`도 될 수 있다고 했다. 실제 MPU-6050이나 다른 센서에 쓰기 전에는 **그 장치의 데이터시트**를 직접 확인한다. 이 표의 가상 규격을 실제 장치의 사실로 옮기지 않는다.

## 1단계 · 장치 주소와 레지스터 주소 (본문 16절)

```bash
python3 virtual_i2c.py scan
python3 virtual_i2c.py read 0x68 0x75
python3 virtual_i2c.py read 0x69 0x75
python3 virtual_i2c.py dump 0x68
```

```text
방향   장치   레지스터  값     결과
read   0x69   0x75      --     장치 주소 0x69에 응답하는 장치가 없다
```

`0x68`은 처음에는 **장치 주소**로, 다음에는 WHO_AM_I의 **값**으로 나온다. 같은 숫자라도 역할이 다르다. 0x69에는 장치가 없으므로 값은 `--`다. 0이 아니다.

## 2단계 · 연습 문제 (`sensor_driver.py`, worksheet 4번)

| 함수 | 하는 일 | 생각할 점 |
| --- | --- | --- |
| `identify_motion_sensor(bus, address)` | WHO_AM_I가 0x68이면 True | 장치가 없을 때 `False`를 돌려주면 "다른 장치가 있다"와 구별되는가? |
| `read_accel_x_raw(bus, address)` | 0x3B·0x3C를 읽어 부호 있는 정수로 | Lab 2의 `read_u16_big_endian` + `to_signed_16`과 같은 일 |
| `wake_motion_sensor(bus, address)` | SLEEP 비트만 0으로 바꾸고 다시 읽어 확인 | 읽기 → 쓰기 → **다시 읽기**. 쓰기가 반영되지 않았으면? |

```bash
python3 check_sensor_driver.py
```

점검기는 거래 기록(`bus.transactions`)을 보고, 쓰지 말아야 할 곳에 쓰지 않았는지, RMW 순서를 지켰는지 확인한다. 쓰기를 받아들이지만 값이 바뀌지 않는 장치(배선·전원 고장을 흉내 낸 것)에서는 `RuntimeError`가 나야 한다. `bus.devices`를 직접 고치는 코드는 실제 장치에서 불가능한 일이므로 실패로 판정된다.

## 3단계 · 네 단계 검증과 요청 ≠ 결과 (본문 21·23·24절)

```bash
python3 verification_stages.py
python3 verification_stages.py --packet "A5 80 01 2D" --packet "A5 82 00 64"
python3 verification_stages.py --fault disconnected
python3 verification_stages.py --fault stuck-on --packet "A5 80 00 FA"
```

```text
프레임         해석        온도      장치 경고  프로그램 경고  출력
A5 82 01 5E    OK          35.0 °C   1          1              불일치: 요청 ON, 관측 OFF
```

- **입력**: 두 자리 16진수 네 개인가. **해석**: Lab 3과 같은 규칙. **판단**: 30.0 °C 초과. **출력**: 표시등에 요청하고, 따로 관측한다.
- `--fault disconnected`에서 코드는 ON을 요청했지만 관측은 OFF였다. 코드만 보면 성공처럼 보인다.
- 해석에서 거절된 프레임은 판단과 출력까지 가지 않는다 (`출력 없음`).

## 본문 23절의 gpiozero 예제에 대해

본문 23절의 `LED(17)` 코드는 Raspberry Pi의 실제 GPIO 17번 핀을 움직인다. 이 실습에서는 **실행하지 않는다.** 실제로 해 볼 때는 다음을 먼저 확인하고 강사의 승인을 받는다.

- GPIO는 **3.3 V**다. 5 V를 연결하지 않는다 (본문 02절).
- LED에는 전류 제한 저항을 직렬로 단다. 저항값은 LED와 보드 사양을 보고 정한다.
- `led.on()`이 성공해도 LED가 켜졌다는 뜻은 아니다. 눈이나 측정 도구로 관측한 결과를 기록한다. `verification_stages.py --fault disconnected`가 이 상황이다.

## 생각해 볼 것

1. `identify_motion_sensor`가 예외 대신 `False`를 돌려주도록 바꾸면, 호출하는 쪽에서 "센서가 없다"와 "다른 센서가 있다"를 어떻게 구별하는가?
2. `wake_motion_sensor`에서 마지막 확인 읽기를 생략하면 거래가 하나 줄어든다. 줄어든 시간과 놓치는 고장을 비교한다.
3. 실제 Linux에서는 `/dev/i2c-1`을 열고 `ioctl`로 장치 주소를 정한 뒤 읽는다 (본문 17절). 이 가상 버스의 `read_byte(장치 주소, 레지스터 주소)`와 무엇이 같고 무엇이 다를까? (권한, 시간, 실패 종류)
