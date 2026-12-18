# Lab 3 · 출력은 구동 회로다: Push-Pull, Open-Drain, LED, 5V, 큰 부하

**본문 10~12, 19, 20절 · 1시수**

출력 핀에 1을 쓴다고 언제나 3.3V가 나오는 것은 아니다.
- Push-Pull: 위·아래 구동 소자가 HIGH와 LOW를 모두 만든다.
- Open-Drain: LOW만 당긴다. 1은 선을 **놓는 것(Hi-Z)** 이고, HIGH는 풀업 저항이 만든다.

이 Lab에서는 다음을 숫자와 그림으로 본다.
- Open-Drain이 여러 장치가 한 선을 나눠 쓰는 I²C에 쓰이는 이유
- LED 직렬 저항과 전류
- 5V 센서 신호를 3.3V 입력에 넣는 방법
- 모터·릴레이를 GPIO에 바로 연결하면 안 되는 이유

Raspberry Pi를 가정한 **시뮬레이션**이다. GPIO·I²C·LED에 접근하지 않는다.

## 숫자의 출처

- 본문의 숫자는 그대로 쓴다: 3.3V, LED 순방향 2.0V, 330Ω → 3.94mA(11절).
- 아래 값은 모두 **설명용 가정값**이다. 핀·보드 전체 전류 한계는 하드웨어 문서로 확인한다.
  - 핀 전류 한계 16mA
  - 출력 구동 저항 30Ω
  - 공유선 정전용량 100pF, 핀 정전용량 10pF
  - 파란·흰 LED 순방향 3.0V
  - 릴레이 코일 70mA, 소형 모터 기동 500mA
- I²C 상승 시간 한계(Standard 1000ns, Fast 300ns, 0.3→0.7 V_DD로 잼)는 I²C 규격의 값이다. 규격 문서로 확인한다.
- GPIO2·3의 보드 풀업 1.8kΩ은 Raspberry Pi 보드 문서로 확인할 값이다.
- 분압 10kΩ/15kΩ → 3.0V는 모듈 1 · 2차시의 분압 식을 쓴 예다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `output_lab.py` | `led`, `divider`, `bus`, `contention` 계산. `explore`: LED·공유선 슬라이더 창. `animate`: Open-Drain 장치 두 개가 한 선을 나눠 쓰기. `draw`: 그림 5개 |
| `output_exercises.py` | **연습 문제** (학습자가 작성): LED 전류, 분압 출력, Open-Drain 선의 값 |
| `check_output_exercises.py` | 연습 문제 점검기 |
| `test_output_lab.py` | 도구 테스트 |

## 1. 계산 (`led`, `divider`, `bus`, `contention`)

```bash
python3 output_lab.py led
python3 output_lab.py led --driver-ohms 30
python3 output_lab.py divider
python3 output_lab.py bus
python3 output_lab.py contention
```

| 명령 | 핵심 결과 |
| --- | --- |
| `led` | 330Ω → 3.939mA. 100Ω → 13mA(가정 한계 16mA에 가까워진다) |
| `led --driver-ohms 30` | 330Ω → 3.611mA. HIGH라고 LED 쪽에 3.3V가 손실 없이 걸리는 것은 아니다 |
| `divider` | 5V → 10k/15k → 3V. 분압점 저항 6kΩ × 핀 10pF = τ 60ns만큼 가장자리가 느려진다 |
| `bus` | 1.8kΩ 152.5ns(Fast 만족), 4.7kΩ 398.2ns, 10kΩ 847.3ns(Standard만 만족) |
| `contention` | Push-Pull 둘이 반대로 구동하면 3.3V / (30+30)Ω = 55mA(가정). Open-Drain이면 이 경로가 없다 |

## 2. 슬라이더 창 (`explore`)

```bash
python3 output_lab.py explore
```

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 | LED 3.939mA. 풀업 1.8kΩ, 100pF → 152.5ns, Fast·Standard 모두 OK |
| LED resistor 47Ω | 핀 한계(가정)를 넘는다: "TOO MUCH" |
| LED forward 3.0V 이상 | 3.3V 여유가 거의 없어 전류가 크게 줄어든다 |
| Bus pull-up 10kΩ | 비트가 둥글어지고 Fast "too slow" |
| Bus pull-up 10kΩ + Bus capacitance 200pF | Standard도 "too slow". 회색(보장되지 않는 구간)에 오래 머문다 |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 output_lab.py animate
python3 output_lab.py animate --pull-up-kilohms 10 --save figures/bus.gif
```

- 왼쪽: 공유선, 풀업, 장치 A·B. 당기는 장치는 빨간 스위치로 표시된다.
- 오른쪽 위: 선의 전압.
- 오른쪽 아래: 누가 당기는지.

둘 중 하나라도 당기면 0, 아무도 안 당기면 풀업이 RC로 끌어올려 1이 된다(wired-AND). 둘이 동시에 당겨도 충돌이 아니다.

## 4. 그림 (`draw`)

```bash
python3 output_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `push-pull-vs-open-drain` | 10 | 같은 비트열을 Push-Pull, Open-Drain + 풀업, 풀업 없는 Open-Drain으로 낸 결과. 마지막은 1에서 전압이 정해지지 않는다 |
| `led-current` | 11 | 저항에 따른 LED 전류. 330Ω → 3.94mA |
| `shared-bus` | 12 | 장치 A·B와 공유선, 풀업 값에 따른 상승 시간과 I²C 한계 |
| `five-volt-input` | 15, 19 | 5V 직접 연결 vs 분압 3.0V. 큰 저항으로 분압하면 가장자리가 느려진다 |
| `load-needs-driver` | 11, 20 | LED·핀 한계·릴레이·모터 전류 비교(로그 축). GPIO → 드라이버 → 외부 전원 부하 |

## 5. 연습 문제

```bash
python3 check_output_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `led_current_amps` | 11 | (V − Vf) / R. Vf가 전원 이상이면 0(음수 전류가 아니다) |
| `divider_output_volts` | 10 | V × R_bottom / (R_top + R_bottom) |
| `open_drain_line_level` | 9 | 하나라도 당기면 0, 아무도 안 당기면 1. 장치가 없어도 풀업 때문에 1 |

## 생각해 볼 것

- I²C 선을 Push-Pull로 구동하면 어떤 일이 생기는가? `contention` 결과로 설명한다.
- 5V 센서 신호에 분압을 쓰면 안 되는 경우는 언제인가? (신호 방향, 속도, 공통 GND)
- 모터 드라이버를 썼는데도 Raspberry Pi가 재부팅된다면 무엇을 의심하는가? (본문 20절: 전원 분리, 공통 GND, 역기전력)
