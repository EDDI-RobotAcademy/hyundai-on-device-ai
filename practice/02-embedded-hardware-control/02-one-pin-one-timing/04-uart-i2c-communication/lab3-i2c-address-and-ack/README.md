# Lab 3 · I²C는 두 선을 함께 쓴다: 오픈 드레인, 주소와 R/W, ACK, WHO_AM_I, 주소 충돌

**본문 10~17, 21, 22, 25, 27절 · 1시수**

I²C에서는 여러 장치가 SDA·SCL 두 선을 함께 쓴다.
- 장치는 선을 **LOW로 당기거나 놓기만** 한다. HIGH는 풀업 저항이 만든다(본문 11절).
- 컨트롤러는 **7비트 주소**로 상대를 고르고, 상대는 9번째 클록에 **ACK**로 답한다(본문 13, 14절).

이 Lab에서 하는 것:
- 가상 버스에서 MPU-6050의 `WHO_AM_I`를 본문 16절 9단계 그대로 비트 단위로 읽는다.
- 주소가 틀리거나, 전원이 없거나, 풀업이 없거나, 주소가 겹칠 때 무엇이 보이는지 확인한다.

**시뮬레이션 전용**이다. I²C 버스·GPIO·센서에 접근하지 않는다. 본문 21절(MicroPython)·22절(`smbus2`) 코드는 저장하지 않았고 실행하지 않았다. 출력의 `WHO_AM_I: 0x68`은 가상 장치가 낸 값이다.

## 숫자의 출처

- 다음은 **본문 값**이다. 실제 제품에서는 데이터시트로 확인한다.
  - MPU-6050 주소 0x68(AD0 LOW)·0x69(AD0 HIGH)
  - `WHO_AM_I` 레지스터 0x75, 값 0x68
  - 0xD0·0xD1
  - 본문 16절의 9단계
- 다음은 **I²C 규격의 일반 규칙**이다(본문에 없는 내용은 규격 원문으로 확인한다).
  - 바이트는 MSB부터 보낸다.
  - 데이터 비트는 SCL이 HIGH인 동안 바뀌지 않는다.
  - 스캔은 보통 0x08~0x77을 훑는다(라이브러리 문서로 확인).
- 다음은 **설명용 가정**이다.
  - 가상 온도 센서(주소 0x48, 레지스터 0x00 = 0x19)
  - 충돌용 가상 장치 B(주소 0x68, 0x75 = 0x3C)
  - 없는 레지스터를 읽으면 0x00
  - 풀업이 없으면 아무것도 찾지 못한다는 모델. 실제 증상은 회로마다 다르다.
- 그림의 MPU-6050 레지스터 이름(0x3B `ACCEL_XOUT_H`, 0x6B `PWR_MGMT_1`)은 데이터시트로 확인할 값이다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `i2c_bus_lab.py` | `address`, `open-drain`, `whoami`, `scan`, `conflict`, `nack` 계산. `explore`: 주소·AD0·두 번째 장치·레지스터·풀업 슬라이더 창. `animate`: WHO_AM_I 읽기의 느린 파형. `draw`: 그림 6개 |
| `i2c_exercises.py` | **연습 문제** (학습자가 작성): 첫 바이트 만들기·나누기, 오픈 드레인 레벨 |
| `check_i2c_exercises.py` | 연습 문제 점검기 |
| `test_i2c_bus_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 i2c_bus_lab.py address
python3 i2c_bus_lab.py open-drain
python3 i2c_bus_lab.py whoami
python3 i2c_bus_lab.py whoami --ad0 high
python3 i2c_bus_lab.py scan
python3 i2c_bus_lab.py conflict
python3 i2c_bus_lab.py nack
```

| 명령 | 핵심 결과 |
| --- | --- |
| `address` | 0x68 = `1101000`. 쓰기 첫 바이트 `11010000` = 0xD0, 읽기 `11010001` = 0xD1. 라이브러리에는 0x68을 넘긴다 |
| `address --address 0xD0` | 종료 코드 2: 7비트를 넘는다. 7비트 주소는 0x68이라고 알려 준다 |
| `open-drain` | 둘 다 놓음 → HIGH(풀업 없으면 FLOATING). 하나라도 당김 → LOW |
| `whoami` | 단계 1 START부터 단계 9 NACK·STOP까지 11개 구간과 각 구간에 SDA를 잡는 쪽. 결과 `WHO_AM_I: 0x68` |
| `whoami --ad0 high` | 0x68+W 뒤에 아무도 당기지 않아 NACK → STOP. 결과 `no ACK for the address` |
| `scan` | 기본 `['0x48', '0x68']`, AD0 HIGH `['0x48', '0x69']`, MPU 전원 없음 `['0x48']`, 0x68에 장치 둘 `['0x48', '0x68']`(하나로 보임), 풀업 없음 `[]` |
| `conflict` | 0x68 → 0x68 `01101000`, 장치 B → 0x3C `00111100`. 둘 다 있으면 두 장치 모두 ACK하고 읽은 값은 0x28 `00101000`(AND) |
| `nack` | 주소 틀림·전원 없음 → `no ACK`, 풀업 없음 → `bus never goes HIGH`, 0xD0을 주소로 넘김 → 거절 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 i2c_bus_lab.py explore
python3 i2c_bus_lab.py explore --snapshot figures/i2c-explore.png
```

- 위: 이번 읽기의 SCL·SDA. 파랑 = 컨트롤러, 주황 = 장치, 회색 = 놓음(풀업이 HIGH)
- 괄호 숫자는 본문 16절 단계
- 오른쪽 칸: 버스의 장치, 스캔 결과, 첫 바이트, ACK한 장치 수, 읽은 값

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 | `Scan: 0x48, 0x68`, `ACK from 1 device(s)`, `Data 0x68` |
| AD0 pin 1 | MPU가 0x69로 옮겨 가 `no ACK for the address` |
| Second device addr 104(0x68) | `Scan: 0x68` 하나뿐인데 `ACK from 2 device(s)`, `Data 0x28` |
| Address 72(0x48), Register 0 | 첫 바이트 `0x90/0x91`, `Data 0x19` |
| Pull-up 0 | `Scan: nothing`, START조차 만들 수 없다 |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 i2c_bus_lab.py animate
python3 i2c_bus_lab.py animate --ad0-level 1 --save figures/whoami-nack.gif
```

SCL 클록을 하나씩 그린다. 상태 줄에 지금의 본문 16절 단계와 SDA를 잡은 쪽이 나온다.
- 끝에서 `result WHO_AM_I: 0x68`
- `--ad0-level 1`이면 `no ACK for the address`

## 4. 그림 (`draw`)

```bash
python3 i2c_bus_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `open-drain-wired-and` | 11 | 두 장치의 당김/놓음과 버스 레벨, 풀업이 없을 때 |
| `start-stop-conditions` | 12 | START, 주소 바이트(MSB부터), ACK, STOP |
| `address-byte-0x68` | 13, 14 | 7비트 주소 + R/W + ACK, 0xD0·0xD1 |
| `whoami-transaction` | 16 | WHO_AM_I 읽기 전체 파형과 단계 번호 |
| `address-conflict` | 17 | 0x68 AND 0x3C = 0x28, 다른 비트에서는 0이 이긴다 |
| `device-vs-register-address` | 15 | 장치 주소(집)와 레지스터 주소(서랍) |

## 5. 연습 문제

```bash
python3 check_i2c_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `address_byte` | 10 | `(주소 << 1) \| R/W`. 0xD0 같은 8비트 값을 주소로 받으면 거절 |
| `split_address_byte` | 10 | 반대 방향. R/W는 가장 아래 비트 |
| `bus_level` | 10 | 하나라도 0이면 0. 빈 버스는 풀업이 1로 만든다 |

## 생각해 볼 것

- 본문 14절: "ACK는 해당 단계에서 응답했다는 의미이지, 측정값 전체가 정확하다는 보증이 아니다." `conflict`의 결과로 이 문장을 설명한다.
- 실물 실습에서 `i2cdetect` 같은 스캔 도구가 0x68을 보여 줬다면, 그다음 무엇을 확인해야 MPU-6050이라고 말할 수 있는가?
