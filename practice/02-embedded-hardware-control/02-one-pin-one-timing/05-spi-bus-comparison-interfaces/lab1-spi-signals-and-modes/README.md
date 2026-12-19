# Lab 1 · SPI의 네 신호, 전이중 교환, Mode 0~3, 선 위의 시간

**본문 02~06, 10, 22절 · 1시수**

SPI는 컨트롤러가 클록(SCLK)을 만들고, 그 클록 하나에 맞춰 **보내는 비트(MOSI)와 받는 비트(MISO)가 동시에** 움직이는 통신이다(본문 03, 04절).
- 언제 비트를 읽고 언제 바꾸는지는 **모드(CPOL, CPHA)**가 정한다(본문 06절).
- 양쪽 모드가 다르면 값이 한 비트씩 밀리거나, 맞아 보여도 타이밍 여유가 없다(본문 22절 사례 C).

이 Lab에서 하는 것:
- 0xAC(`10101100`)를 보내는 동안 주변장치의 0x69가 돌아오는 과정을 시프트 레지스터 8단계로 본다.
- Mode 0~3의 파형을 그리고, 16가지 모드 조합에서 양쪽이 무엇을 읽는지 표로 확인한다.
- 클록 주파수로 1비트·1바이트·3바이트 시간을 계산한다(본문 10절: 1MHz에서 24µs).

**시뮬레이션 전용**이다. SPI 장치 파일·GPIO에 접근하지 않는다.

## 숫자의 출처

- 다음은 **본문 값**이다.
  - 보내는 바이트 `10101100`(본문 04절)
  - 1MHz → 1비트 1µs, 1바이트 8µs, 3바이트 24µs(본문 10절)
  - Mode 0~3의 CPOL·CPHA 표(본문 06절)
  - 500kHz(본문 19절 예시의 설정값)
- 다음은 **SPI의 일반 규칙**이다. 실제 장치의 모드·비트 순서는 데이터시트로 확인한다.
  - CPOL은 유휴 클록 레벨, CPHA는 첫 에지에서 읽는지(0) 둘째 에지에서 읽는지(1)
  - 이 Lab은 MSB부터 보낸다.
- 다음은 **설명용 가정**이다.
  - 주변장치가 돌려주는 0x69
  - 모드가 다를 때의 '경계 읽기' 판정: 상대가 비트를 바꾸는 바로 그 에지에서 읽으면 값이 맞아도 믿을 수 없다고 본다. 실제 결과는 전파 지연과 회로에 따라 다르다.
  - 한 모드만 따르는 장치 모델

## 파일

| 파일 | 역할 |
| --- | --- |
| `spi_mode_lab.py` | `signals`, `exchange`, `modes`, `mismatch`, `wire-time` 계산. `explore`: 양쪽 모드·보낼 값·돌아올 값 슬라이더 창. `animate`: 한 바이트 교환의 느린 파형. `draw`: 그림 6개 |
| `mode_exercises.py` | **연습 문제** (학습자가 작성): 모드 → CPOL/CPHA, 읽는 에지, 선 위의 시간 |
| `check_mode_exercises.py` | 연습 문제 점검기 |
| `test_spi_mode_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 spi_mode_lab.py signals
python3 spi_mode_lab.py exchange
python3 spi_mode_lab.py modes
python3 spi_mode_lab.py mismatch
python3 spi_mode_lab.py wire-time
```

| 명령 | 핵심 결과 |
| --- | --- |
| `signals` | SCLK·MOSI·CS는 컨트롤러 → 주변장치, MISO만 반대. 공통 GND 필요 |
| `exchange` | 클록 8번 뒤 두 레지스터가 `10101100` ↔ `01101001`로 서로 바뀐다 |
| `exchange --send 0x55 --reply 0xF0` | 다른 바이트로도 같은 규칙인지 본다 |
| `modes` | CPOL = CPHA이면 상승 에지, 다르면 하강 에지에서 읽는다 |
| `mismatch` | 대각선(같은 모드)만 양쪽 모두 깨끗하다. 컨트롤러 Mode 3 · 주변장치 Mode 0 → 컨트롤러가 `1101001?`를 읽는다(한 비트 밀림). `*`는 값이 맞아도 경계 읽기 |
| `wire-time` | 100kHz 240µs, 500kHz 48µs, 1MHz 24µs, 8MHz 3µs (3바이트). 이론 하한일 뿐이다 |
| `wire-time --clock-hertz 0` | 종료 코드 2: 클록은 0보다 커야 한다 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 spi_mode_lab.py explore
python3 spi_mode_lab.py explore --controller-mode 3 --peripheral-mode 0 --snapshot figures/mode-explore.png
```

- 위: CS·SCLK·MOSI·MISO 파형과 양쪽이 비트를 읽는 지점
- 아래: 양쪽 시프트 레지스터에 쌓인 비트
- 오른쪽 칸: `Controller got …`, `Peripheral got …`, 경계 읽기 횟수(`Switching-edge reads`)

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값(둘 다 Mode 0) | 양쪽 모두 정확히 받는다 |
| Controller mode 3, Peripheral mode 0 | 컨트롤러가 받은 값이 한 비트 밀린다 |
| Controller mode 0, Peripheral mode 2 | 값은 맞지만 경계 읽기가 생긴다. 왜 '운 좋게 맞은 값'인가? |
| MOSI byte·MISO byte 바꾸기 | 어떤 값에서 밀림이 눈에 잘 띄는가? |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 spi_mode_lab.py animate
python3 spi_mode_lab.py animate --mode 3 --save figures/mode3-exchange.gif
```

에지를 하나씩 진행한다. 상태 줄에 지금의 에지 번호와 양쪽 레지스터 값이 나온다. 마지막에는 두 값이 서로 바뀌어 있다.

## 4. 그림 (`draw`)

```bash
python3 spi_mode_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `spi-four-signals` | 03 | 네 신호의 방향과 다른 이름 |
| `full-duplex-exchange` | 04 | 두 시프트 레지스터가 고리처럼 이어져 한 바이트씩 맞바꾼다 |
| `mode0-waveform` | 05 | Mode 0: 상승 에지에서 읽고 하강 에지에서 바꾼다 |
| `four-modes` | 06 | 같은 바이트, 네 가지 모드의 파형 |
| `mode-mismatch-matrix` | 06, 22 | 4×4 모드 조합의 결과 |
| `wire-time-vs-clock` | 05, 10 | 클록과 전송 시간(로그 축), 1MHz 24µs·500kHz 48µs |

## 5. 연습 문제

```bash
python3 check_mode_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `mode_settings` | 10 | 모드 번호 → (CPOL, CPHA). 0~3이 아니면 거절 |
| `sample_edge` | 10 | `"rising"` 또는 `"falling"`. 규칙 하나로 네 모드를 설명할 수 있다 |
| `wire_time_microseconds` | 10 | 바이트 × 8 ÷ 클록. 단위(µs)에 주의 |

## 생각해 볼 것

- 본문 04절은 "SPI는 읽기만 해도 무언가를 보내야 한다"는 뜻을 담고 있다. `exchange`의 표로 그 이유를 설명한다.
- `mismatch`에서 `*`가 붙은 칸은 실제 회로에서 어떤 날은 맞고 어떤 날은 틀릴 수 있다. 클록을 낮추면 해결되는가?
