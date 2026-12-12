# 비트 하나가 하드웨어를 움직인다 — 실습

**1장 Computing Foundations · 모듈 3 코드는 추상적이지만, 비용은 물리적이다 · 4시수**

> 본문에서 "비트는 그 자체로 장치를 이해하지 않는다. **해석하고, 판단하고, 실제 동작까지 검증할 때** 시스템이 된다"를 배웠다.
> 실습에서는 **비트 연산과 바이트 결합의 결과를 예측하고 실제로 빌드해 확인하며(Lab 1, 2), 비트·필드·바이트를 다루는 함수와 4바이트 센서 패킷 파서를 계약에 맞게 작성하고 점검기로 검증하고(Lab 1~3), 가상 I²C 버스와 가상 표시등으로 장치 주소·레지스터·요청과 관측의 차이를 직접 다룬다(Lab 4).** 실제 GPIO·I²C 장비는 쓰지 않는다.

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 2진수·16진수·10진수를 오가며 비트 위치를 읽고, `&`·`|`·`^`·`~`·`<<`·`>>`의 결과와 `&`/`&&`의 차이, `~`의 정수 승격을 코드로 보일 수 있다. (Lab 1)
2. 마스크로 비트 하나를 확인·설정·해제·반전하되 다른 비트를 건드리지 않는 함수를 작성할 수 있다. (Lab 1)
3. Read-Modify-Write, 여러 비트 필드의 추출·삽입, big-endian 두 바이트 결합, 16비트 2의 보수 해석을 작성하고, 오버플로 없는 경계 확인을 할 수 있다. (Lab 2)
4. 장치에서 온 바이트를 길이·헤더·상태·예약 비트·범위 순서로 검증하는 파서를 작성하고, 실패 원인을 구분해 돌려주며, 장치가 보고한 상태와 프로그램의 판단을 분리할 수 있다. (Lab 3)
5. `assert`가 `NDEBUG`에서 사라진다는 것을 보이고, 입력 검증과 개발 중 가정 확인을 구분할 수 있다. (Lab 3)
6. 장치 주소와 레지스터 주소를 구분해 가상 I²C 장치를 식별·읽기·RMW 쓰기하고, 입력·해석·판단·출력 네 단계에서 "요청"과 "관측"을 따로 확인할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (비트 연산, 바이트 형식, 센서 인터페이스의 개념) |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 GCC/Clang, C11, Python 3.10+. Windows PC(MSYS2 UCRT64)에서도 모든 것이 동작한다 |
| 도구 | C 컴파일러(GCC 또는 Clang), `make`, Python 3.10+ (표준 라이브러리만 쓴다) |
| 물리 장비 | **사용하지 않는다.** I²C 장치와 표시등은 메모리 안의 가상 객체다. 본문 23절의 gpiozero 예제는 실행하지 않는다 (Lab 4 README) |
| 가상 규격 | 4바이트 패킷(본문 18절)은 강의용 가상 프로토콜이다. 가상 동작 센서의 레지스터 주소와 WHO_AM_I 값은 본문 17절의 MPU-6050 예를 따랐고, SLEEP 비트·처음 값·바이트 순서는 이 실습이 정한 가상 규격이다 |
| 학습자 코드 실행 | C 점검기는 학습자의 C 파일을 함께 빌드해 실행한다. Lab 4 점검기는 학습자의 Python 파일을 불러와 실행한다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기와 단위 테스트가 기대값을 확인한다 |
| 온도 규칙 | 0.0~100.0 °C 범위와 30.0 °C 초과 경고는 **학습용 임의 규칙**이다. 실제 장비 사양이나 안전 기준이 아니다 |
| 공유 도구 | C 조각 실행기·빌드 도구·점검 틀은 [8차시 Lab 1](../08-c-pointers/lab1-pointer-basics/)의 것을 쓴다. 두 차시 폴더를 함께 내려받는다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~08절 복습 → **Lab 1** 예측·확인, `bit_view.py`, 연습 문제 | worksheet 1번, `bit_exercises.c` |
| 2 | 본문 09~13절 복습 → **Lab 2** 예측·확인, 연습 문제 | worksheet 2번, `byte_exercises.c` |
| 3 | 본문 18~22절 복습 → **Lab 3** 파서 작성, `make demo`, assert | worksheet 3번, `sensor_packet.c` |
| 4 | 본문 14~17, 21, 23~24절 복습 → **Lab 4** 가상 버스, 드라이버, 단계별 검증 → 본문 25~27절 정리 | worksheet 4·5번, `sensor_driver.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 작성할 파일 |
| --- | --- | --- | --- |
| 1 | [`lab1-bits-and-masks`](lab1-bits-and-masks/) | 비트 하나를 어떻게 확인하고, 다른 비트를 건드리지 않고 어떻게 바꾸는가? | `bit_exercises.c` |
| 2 | [`lab2-fields-and-bytes`](lab2-fields-and-bytes/) | 한 바이트의 여러 필드와 여러 바이트의 한 값을 어떻게 정확히 꺼내고 조립하는가? | `byte_exercises.c` |
| 3 | [`lab3-packet-parser`](lab3-packet-parser/) | 장치에서 온 바이트를 믿기 전에 무엇을 어떤 순서로 확인하는가? | `sensor_packet.c` |
| 4 | [`lab4-virtual-bus`](lab4-virtual-bus/) | 장치 주소와 레지스터 주소는 어떻게 다르고, 요청과 결과는 어떻게 따로 확인하는가? | `sensor_driver.py` |

Lab 1·2는 `<도구>.py predict N`으로 예측 → `reveal N`으로 확인 → 헤더(`.h`)의 계약을 읽고 `.c`를 작성 → `make check` 순서로 진행한다. Lab 3은 `make check`와 `make demo`, Lab 4는 `python3 check_sensor_driver.py`로 점검한다.
기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 네 개와 worksheet를 제출한다. 빌드한 실행 파일은 `make clean`으로 지우고 저장소에 올리지 않는다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| C 컴파일러 | `gcc --version` 또는 `clang --version` | 1~3 |
| make | `make --version` | 1~3 |
| Python 3.10+ | `python3 --version` | 1~4 |

**검증한 환경:** Windows PC의 MSYS2 UCRT64 GCC 16.2.0과 Clang 23.1.6, GNU make, Python 3.12.16. Raspberry Pi OS·Jetson Linux(AArch64)에서는 아직 실행하지 않았다. 실제 I²C 장치·GPIO 출력은 이 실습의 범위 밖이며 실행하지 않았다.

| 차이 | 영향 |
| --- | --- |
| 컴파일러 종류·버전 | 경고의 종류와 문구가 다르다 (Lab 1 1-5, 3-5). 자기 결과를 기록한다 |
| CPU의 바이트 순서 | Lab 2 3-5의 `memcpy` 결과. x86-64와 보통의 AArch64 Linux는 모두 리틀 엔디언이다 |
| `assert` 실패의 종료 상태 | 운영체제와 C 런타임마다 숫자가 다르다. 0이 아니라는 점만 같다 |

컴파일러가 없으면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓰고, 한글이 깨지면 [1장 README](../../README.md#windows에서-실행하기)의 설정을 따른다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-bits-and-masks -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-fields-and-bytes -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-packet-parser -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-virtual-bus -v` | 모든 테스트 OK (컴파일러 불필요) |
| 연습 점검 | Lab 1~3에서 `make check`, Lab 4에서 `python3 check_sensor_driver.py` | 모두 통과, 종료 코드 0 |
| 본문 20절 출력 | `make -C lab3-packet-parser demo` | 본문의 일곱 줄과 같다 |

단위 테스트는 C 코드를 임시 폴더에서 빌드한다. 컴파일러가 없으면 해당 테스트를 건너뛴다(skip). 학습자의 연습 파일이 비어 있어도 통과한다. 테스트 안의 정답 구현에 결함을 하나씩 넣어 점검기가 잡는지도 확인한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 비트의 의미는 규격이 정한다 | Lab 1 `bit_view.py --field` |
| 02 논리 수준과 전압 | Lab 4 README의 gpiozero 안내 (실행하지 않음) |
| 03 8비트와 16진수 | Lab 1 1구역, `bit_view.py` |
| 04 고정 폭 정수 | Lab 1 1-3 ~ 1-5 |
| 05 AND, OR, XOR, `&`와 `&&` | Lab 1 2구역, `test_bit` |
| 06 NOT과 Shift, 정수 승격 | Lab 1 3구역, `clear_bit` |
| 07 마스크 | Lab 1 4-1, `test_bit` |
| 08 set / clear / toggle | Lab 1 4-2, `set_bit`, `clear_bit`, `toggle_bit` |
| 09 상태 레지스터, Active Low, W1C | Lab 2 1-3, Lab 2 생각해 볼 것 2 |
| 10 Read-Modify-Write | Lab 2 1구역, `insert_field`, Lab 4 `wake_motion_sensor` |
| 11 비트 필드 | Lab 2 2구역, `extract_field`, `insert_field` |
| 12 두 바이트와 바이트 순서 | Lab 2 3구역, `read_u16_big_endian`, `write_u16_big_endian` |
| 13 2의 보수 | Lab 2 4구역, `to_signed_16`, Lab 4 `read_accel_x_raw` |
| 14 센서 → 버스 → 드라이버 → 프로그램 | Lab 4 `virtual_i2c.py` |
| 15 GPIO / I²C / SPI / UART | worksheet 5번 Q3 |
| 16 장치 주소와 레지스터 주소 | Lab 4 1단계, `identify_motion_sensor` |
| 17 MPU-6050 레지스터 | Lab 4 가상 동작 센서 (가상 규격과 출처 구분) |
| 18~20 4바이트 패킷 파서 | Lab 3 `parse_sensor_packet`, `make demo` |
| 21 장치 경고와 프로그램 판단 | Lab 3 `sensor_alert` / `app_warning`, Lab 4 `verification_stages.py` |
| 22 검증 표, assert | Lab 3 점검기, `assert_demo.c` |
| 23 gpiozero LED, 요청 ≠ 결과 | Lab 4 `VirtualIndicator`, `--fault`, `wake_motion_sensor`의 확인 읽기 |
| 24 네 단계 검증 | Lab 4 `verification_stages.py` |
| 25 자주 발생하는 오해 | worksheet 5번 Q2 |
| 26 개념 확인 | Lab 1 4-3 ~ 4-5, worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **모듈 1 · 2차시**("메모리는 공간이 아니라 비용이다")의 엔디언과 **8차시 Lab 4** `make layout`의 `04 03 02 01`을, 이번에는 시프트로 직접 꺼내고 조립해 CPU와 상관없는 형식으로 만들었다 (Lab 2 3-4, 3-5).
- **8차시 Lab 2**의 "시작 주소 + 길이" 경계 확인이 Lab 2 `read_u16_big_endian`과 Lab 3 파서의 길이 확인으로 이어진다. **8차시 Lab 4**의 NaN 사례처럼, 이번에도 "통과하는 조건"을 쓰는 방식이 예약 비트 검사의 성패를 가른다.
- **다음 장 "가설에 전원을 꽂는다 (Embedded Systems & Hardware Control)"** 의 첫 차시 **["전기는 추측으로 다루지 않는다"](../../../02-embedded-hardware-control/01-noise-between-zero-and-one/01-voltage-current-resistance/README.md)** 부터 이번에 가상으로 다룬 비트가 실제 회로에서 어떤 전압·타이밍·통신 신호로 나타나는지를 전압·전류·저항, ADC, PWM, MCU와 함께 다룬다. Lab 4의 가상 버스를 실제 버스로 바꿀 때 무엇이 새로 필요한지(권한, 배선, 전압 수준, 시간 제한)를 worksheet 5번 Q4에 미리 적어 둔다.
