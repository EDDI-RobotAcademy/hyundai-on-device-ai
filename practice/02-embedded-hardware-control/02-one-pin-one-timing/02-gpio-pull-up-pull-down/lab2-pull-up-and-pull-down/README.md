# Lab 2 · 기본값을 정한다: 풀업, 풀다운, Active-Low

**본문 05~09, 14, 26절 · 1시수**

풀 저항은 버튼을 누르지 않았을 때 핀이 볼 전압을 **정해 두는** 저항이다.
- 풀업: 버튼 → GND. 누르면 0이 되므로 Active-Low다.
- 풀다운: 버튼 → 3.3V. 누르면 1이 되므로 Active-High다.

이 Lab에서는 네 가지를 숫자로 본다.
- 누를 때 저항에 흐르는 전류(10kΩ → 330µA)
- 저항이 없으면 왜 전원 단락인가
- 저항 값의 절충(전류·전력 vs 상승 시간·누설·잡음)
- 내부 풀과 외부 풀의 차이

마지막으로 버튼을 누르고 떼는 과정을 **느린 애니메이션**으로 보며 `is_pressed`가 무엇을 뜻하는지 확인한다.

Raspberry Pi GPIO17에 버튼을 연결했다고 가정한 **시뮬레이션**이다. GPIO에 접근하지 않고 gpiozero를 불러오지 않는다.

## 숫자의 출처

- 3.3V, 10kΩ, 330µA는 본문 08절의 숫자다. 10kΩ은 교육용 외부 풀 저항에서 자주 쓰는 예일 뿐 절대 규격이 아니다.
- 아래 값은 모두 **설명용 가정값**이다.
  - 내부 풀 50kΩ
  - 배선+핀 정전용량 50pF
  - 핀 누설 전류 1µA
  - 배선 저항 0.1Ω
  - VIL 0.8V, VIH 2.0V
- GPIO2·3(I²C)의 보드 풀업 1.8kΩ은 Raspberry Pi 보드 문서로 확인할 값이다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `pull_resistor_lab.py` | `button`, `choose` 계산. `explore`: 풀 저항 슬라이더 창. `animate`: 버튼 누름 → 핀 전압 → `is_pressed` → 화면 속 LED. `draw`: 그림 5개 |
| `pull_exercises.py` | **연습 문제** (학습자가 작성): 누를 때 전류, 상승 시간, Active-Low 해석 |
| `check_pull_exercises.py` | 연습 문제 점검기 |
| `test_pull_resistor_lab.py` | 도구 테스트 |

## 1. 계산 (`button`, `choose`)

```bash
python3 pull_resistor_lab.py button --pull up
python3 pull_resistor_lab.py button --pull down
python3 pull_resistor_lab.py button --pull none
python3 pull_resistor_lab.py choose
```

```text
up: 저항 → 3.3V, 버튼 → GND (Active-Low), R = 10 kΩ
  안 누름: 핀 3.3 V → HIGH (1) → not pressed, 저항 전류 0 A
  누름  : 핀 0 V → LOW (0) → pressed, 저항 전류 330 µA
누를 때 전류 3.3 V / 10 kΩ = 330 µA, 전력 1.089 mW (본문 08절)
```

- `--pull none`: 누르지 않은 상태의 핀 전압이 "정해지지 않음"으로 나온다.
- `choose`: 1kΩ~10MΩ을 나란히 비교한다. 비교 항목은 누를 때 전류, 뗀 뒤 HIGH까지 걸리는 시간, 누설 전류로 떨어진 전압, 60Hz 잡음이다.
  - 누설이 있으면 핀은 3.3V가 아니라 뗀 상태 전압(3.3V − 누설 × R)을 향해 올라간다. 1MΩ이면 2.3V를 향하므로 VIH까지 101.8µs가 걸린다(누설이 없을 때의 46.58µs보다 두 배 넘게 느리다).
  - 10MΩ이면 누설 1µA × 10MΩ = 10V가 떨어져야 하므로 뗀 상태에서도 핀이 0V로 남는다("도달 못함"). 저항이 너무 크면 풀업이 이기지 못한다.

## 2. 슬라이더 창 (`explore`)

```bash
python3 pull_resistor_lab.py explore
```

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (풀업 10kΩ, 누설 0) | 누를 때 330µA, 뗀 뒤 465.8ns 만에 HIGH |
| Resistance exponent 3 (1kΩ) | 3.3mA. 46.58ns로 빨라지지만 전류가 10배 |
| Resistance exponent 6 (1MΩ) + Leakage 1µA | 뗀 상태가 2.3V로 내려가고, 2.3V를 향해 올라가므로 VIH까지 101.8µs |
| Resistance exponent 7 (10MΩ) + Leakage 1µA | 뗀 상태도 0V로 읽혀 '눌림'이 된다. HIGH에 도달하지 못한다("never (leakage)") |
| Pull 2 (풀다운) | Active-High. 뗀 뒤 VIL(0.8V)까지 내려가는 시간은 문턱 위치가 달라 풀업과 다르다(1kΩ에서 70.85ns) |

## 3. 느린 애니메이션 (`animate`)

```bash
python3 pull_resistor_lab.py animate
python3 pull_resistor_lab.py animate --save figures/button.gif
```

버튼을 누르는 동안 GPIO17 전압이 0V로 떨어진다.
- 읽은 값: 0
- `is_pressed`: True
- 저항 전류: 330µA

상태 줄에서 "0이 읽혔는데 눌림"이라는 Active-Low의 뜻을 확인한다. 화면 속 LED는 그림이다.

## 4. 그림 (`draw`)

```bash
python3 pull_resistor_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `pull-up-pull-down` | 05~07 | 풀업·풀다운 회로 네 가지(누름/안 누름)와 핀 전압 |
| `pressed-current` | 05, 08 | 10kΩ → 330µA. 저항이 없으면 이론상 33A(단락) |
| `resistor-tradeoff` | 08 | 저항이 작으면 전류↑, 크면 상승 시간·누설 전압 강하·잡음↑ |
| `internal-vs-external` | 09 | 내부 50kΩ(가정) 2.329µs, 외부 10kΩ 465.8ns, 보드 1.8kΩ 83.84ns |
| `active-low-meaning` | 07, 14 | 핀 값 0 ↔ `is_pressed` True |

## 5. 연습 문제

```bash
python3 check_pull_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `pull_current_amps` | 11 | V / R |
| `rise_time_seconds` | 10 | RC × ln(V / (V − VIH)) |
| `button_pressed` | 10 | Active-Low면 0이 눌림, Active-High면 1이 눌림 |

## 생각해 볼 것

- 본문 26절 문제의 보기 넷을 이 Lab의 그림으로 하나씩 확인한다. 답은 worksheet에 근거와 함께 쓴다.
- 내부 풀업만으로 충분한 경우와 외부 풀 저항을 달아야 하는 경우를 하나씩 들어 본다.
