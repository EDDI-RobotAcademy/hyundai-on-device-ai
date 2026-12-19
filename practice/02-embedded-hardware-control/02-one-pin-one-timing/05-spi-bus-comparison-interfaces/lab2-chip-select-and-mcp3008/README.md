# Lab 2 · SPI에는 공통 주소가 없다: CS로 고르기, 장치마다 다른 프레임, MCP3008 세 바이트

**본문 07, 08, 17, 18, 22절 · 1시수**

SPI에는 I²C 같은 공통 장치 주소도, ACK도 없다. 컨트롤러는 **CS 선을 LOW로 내려** 대화할 장치를 고른다(본문 07절).
- 무엇을 보내고 무엇이 돌아오는지는 **그 장치의 데이터시트**가 정한다(본문 08절).
- MCP3008은 세 바이트를 주고받아 10비트 값 하나를 돌려준다(본문 17, 18절).

이 Lab에서 하는 것:
- CS0·CS1 레벨에 따라 누가 MISO를 구동하는지, 아무도 구동하지 않으면 무엇이 읽히는지 본다.
- 두 CS를 동시에 LOW로 만들면 MISO에서 무슨 일이 생기는지 I²C와 비교한다.
- 본문 18절의 `[1, 128, 0]` → `[0x00, 0x02, 0x34]` → 564를 비트 단위로 따라간다.
- '모두 0xFF'가 나오는 서로 다른 원인을 나란히 놓는다(본문 22절 사례 B).

**시뮬레이션 전용**이다. SPI 장치 파일·GPIO·MCP3008에 접근하지 않는다. 본문 19절 코드는 저장하지 않았고 실행하지 않았다. 출력의 564는 가상 MCP3008이 낸 값이다.

## 숫자의 출처

- 다음은 **본문 값**이다.
  - 명령 `[1, (8 + channel) << 4, 0]`, 채널 0이면 `[1, 128, 0]`
  - 가상 응답 `[0x00, 0x02, 0x34]` → `((rx[1] & 0x03) << 8) | rx[2]` = 564
  - 10비트(0~1023), 8채널
- 다음은 **MCP3008 데이터시트로 확인할 값**이다.
  - 변환식: 코드 = 1024 × Vin / Vref (1023에서 멈춤), 반대로 Vin = 코드 × Vref / 1024
  - 단일 입력/차동 입력 비트와 차동 채널 쌍 표(CH0−CH1, CH1−CH0, …)
  - 응답 비트 배치: 정해지지 않은 비트 → 널 비트 0 → B9~B0
  - 선택되지 않았을 때 MISO(DOUT)를 놓는다(high-Z)는 동작
- 다음은 **설명용 가정**이다.
  - 기준 전압 3.3V, 채널 입력 전압(채널 0 = 1.82V → 564)
  - 정해지지 않은 응답 비트를 0으로 읽음(본문 18절 가상 응답과 같게)
  - MISO 대기 레벨(풀업이면 0xFF, 풀다운이면 0x00, 떠 있으면 알 수 없음). 보드마다 다르다.
  - SPI 플래시의 읽기 명령 0x03 + 24비트 주소(흔한 형식)와 그 내용
  - SPI 디스플레이의 D/C 핀과 명령 값 0x2C, MISO를 쓰지 않는다는 점
  - 같은 버스의 두 번째 MCP3008과 그 입력 전압

## 파일

| 파일 | 역할 |
| --- | --- |
| `spi_device_lab.py` | `select`, `contention`, `frames`, `mcp3008`, `decode`, `faults` 계산. `explore`: 채널·입력 전압·CS0·CS1·MISO 대기 레벨 슬라이더 창. `animate`: MCP3008 24클록의 느린 파형. `draw`: 그림 6개 |
| `device_exercises.py` | **연습 문제** (학습자가 작성): MCP3008 명령, 10비트 코드 복원, 코드 → 전압 |
| `check_device_exercises.py` | 연습 문제 점검기 |
| `test_spi_device_lab.py` | 도구 테스트 |

Lab 1의 `spi_mode_lab.py`를 불러 파형을 그린다. 두 폴더를 같이 둔다.

## 1. 계산

```bash
python3 spi_device_lab.py select
python3 spi_device_lab.py select --cs0 1
python3 spi_device_lab.py contention
python3 spi_device_lab.py frames
python3 spi_device_lab.py mcp3008
python3 spi_device_lab.py decode
python3 spi_device_lab.py faults
```

| 명령 | 핵심 결과 |
| --- | --- |
| `select` | CS0 LOW → MCP3008만 선택, 받은 바이트 `00 02 34`, 코드 564 |
| `select --cs0 1` | 아무도 선택되지 않아 풀업이 만든 `FF FF FF` |
| `select --cs0 1 --miso-idle floating` | `?? ?? ??`: 떠 있는 선은 값을 정할 수 없다 |
| `contention` | 두 MCP3008이 함께 구동: `00 ?? ??`, 서로 다른 값을 낸 비트 5개 |
| `frames` | MCP3008 `01 80 00`, 플래시 `03 00 10 00 00 00` → `.. 48 69`, 디스플레이는 받기만 한다 |
| `mcp3008 --channel 3 --volts 3.3` | `[1, 176, 0]`, 응답 `00 03 FF`, 코드 1023 |
| `decode` | `& 0x03` → 위 2비트, `<< 8` → 512, `\| 0x34` → 564 |
| `decode --received 0x00 0xFA 0x34` | 코드는 여전히 564. `& 0x03`을 빼면 64052가 된다 |
| `faults` | CS 미연결·MISO 단선·전원 없음·지운 플래시 모두 `FF`. 단일 입력 비트를 빠뜨리면 `00 01 7A`(차동 측정) |
| `mcp3008 --channel 8` | 종료 코드 2: 채널은 0~7 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 spi_device_lab.py explore
python3 spi_device_lab.py explore --chip-select-1 0 --snapshot figures/cs-clash.png
```

- 위: CS0·CS1·SCLK·MOSI·MISO 파형(Mode 0, 24클록). 점선 MISO는 아무도 구동하지 않거나 값을 정할 수 없는 구간
- 아래: 컨트롤러가 받은 세 바이트
- 오른쪽 칸: 보낸 바이트, 선택된 장치, 받은 바이트, 코드와 전압

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 | `Code 564`, `Volts 1.818 V` |
| Input on that channel (V) 움직이기 | 코드가 계단처럼 바뀐다. 전압 0.01V마다 코드가 몇 칸 움직이는가? |
| CS1 level 0 | `Clash on 5 bits!` |
| CS0 level 1, CS1 level 1 | `Selected nobody`, `Received FF FF FF` |
| 위 상태에서 MISO pull-up 0 | `Received 00 00 00`. 같은 고장이 보드에 따라 다른 값으로 보인다 |
| CS0 level 1, CS1 level 0 | 두 번째 ADC가 답한다. 슬라이더 입력과 상관없는 값이다 |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 spi_device_lab.py animate
python3 spi_device_lab.py animate --channel 2 --volts 3.3 --save figures/mcp3008-full-scale.gif
```

클록이 진행하며 MISO 비트가 아래 칸에 쌓인다. 주황 칸이 결과 10비트(B9~B0)다. 끝에서 `done: rx 00 02 34 → code 564 → 1.818 V`.

## 4. 그림 (`draw`)

```bash
python3 spi_device_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `chip-select-bus` | 07 | 공유하는 SCLK·MOSI·MISO와 장치마다 하나인 CS, CS 조합 표 |
| `miso-contention` | 07 | SPI(푸시풀, 값을 정할 수 없음)와 I²C(오픈 드레인, 0이 이김) |
| `device-defined-frames` | 08 | ADC·플래시·디스플레이가 각자 정한 바이트 구조 |
| `mcp3008-transaction` | 17, 18 | 24클록 파형, 시작·SGL·D2~D0, 널 비트, B9~B0 |
| `mcp3008-bit-assembly` | 18 | 세 바이트에서 10비트를 꺼내는 과정 |
| `all-ff-diagnosis` | 22 | 같은 `FF FF FF`, 서로 다른 원인 |

## 5. 연습 문제

```bash
python3 check_device_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `mcp3008_command` | 10 | `[1, (8 + channel) << 4, 0]`. 채널은 0~7의 정수 |
| `mcp3008_code` | 10 | rx[1]의 아래 2비트만 쓴다. 정해지지 않은 비트가 1이어도 결과가 같아야 한다 |
| `code_to_volts` | 10 | 코드 × Vref / 1024. 1023이 Vref가 아닌 이유 |

## 생각해 볼 것

- I²C에는 주소 ACK가 있어 '장치가 없다'를 알 수 있었다. SPI에서는 무엇으로 장치가 있는지 확인하는가? (`faults`의 결과를 근거로)
- 실물 실습에서 564가 나왔다. 이 값이 맞는지 확인하려면 무엇을 함께 재야 하는가?
