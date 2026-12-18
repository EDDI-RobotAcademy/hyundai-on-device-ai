# Lab 1 · 클록의 출발점: 주기, 발진기, 클록 트리, PLL

**본문 01~05, 08, 17, 18절 · 1시수**

MCU와 Raspberry Pi는 시간을 "느끼지" 않는다. 일정하게 반복되는 신호를 세어 시간을 계산한다. 이 Lab에서는 그 신호의 길이(주기)를 계산한다. 그리고 하나의 수정 발진기가 PLL과 분주기를 거쳐 서로 다른 클록으로 나뉘는 모습을 **느린 애니메이션**과 **슬라이더 창**으로 본다. 마지막으로 Raspberry Pi에서 지금 쓰고 있는 클록을 **읽기만** 한다.

## 숫자의 출처

- 40MHz, 80·160·240MHz는 본문 03·04·18절의 고전적인 ESP32 예시다.
- 다음은 모두 **설명용 가정**이며 특정 칩의 사양이 아니다.
  - 40MHz × 12 = 480MHz라는 PLL 배수
  - 내부 RC 1% 오차와 오차 곡선 모양
  - 명령 사이클 수와 메모리 대기 166.7ns
- PLL은 **장난감 모델**이다. 위상 차이를 보고 발진 주파수를 고치는 이산 루프이며, 실제 칩의 회로나 잠금 시간이 아니다.
- Raspberry Pi의 클록 값은 `pi_clock_probe.py`가 **그 보드에서 읽은 값**만 쓴다. 저장소에 Pi의 클록 숫자를 적어 두지 않았다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `clock_lab.py` | `period`, `pll`, `lock` 계산. `explore`: PLL 잠금 슬라이더 창. `animate`: 클록 트리 느린 애니메이션. `draw`: 그림 5개 |
| `pi_clock_probe.py` | Raspberry Pi의 CPU 클록(cpufreq), Linux 시간원, Python 시계 해상도, (선택) `vcgencmd measure_clock`을 **읽기만** 한다 |
| `clock_model.py` | 이번 차시 Lab 1~4가 함께 쓰는 계산 (주기, 분주, 사각파, 단위 표기, 장난감 PLL) |
| `animation_tool.py` | Lab 1~3이 함께 쓰는 `animate` 명령 (창 또는 GIF) |
| `clock_exercises.py` | **연습 문제** (학습자가 작성): 주기, 주파수, PLL 결과 관계 |
| `check_clock_exercises.py` | 연습 문제 점검기 |
| `test_clock_lab.py` | 도구 테스트 |

## 1. 계산 (`period`, `pll`, `lock`)

```bash
python3 clock_lab.py period --hertz 1 1e3 1e6 40e6 240e6
python3 clock_lab.py pll --reference-hertz 40e6 --multiplier 12 --dividers 2 3 6
python3 clock_lab.py lock --loop-gain 0.3
python3 clock_lab.py lock --loop-gain 1.9
```

출력 (일부):

```text
40 MHz: 한 주기 25 ns, 1초에 40000000주기
240 MHz: 한 주기 4.167 ns, 1초에 240000000주기
기준 40 MHz × 12 = 480 MHz (잠긴 PLL의 결과 관계)
  ÷2 → 240 MHz
  ÷3 → 160 MHz
  ÷6 → 80 MHz
잠김: 기준 클록 41주기 뒤 (기준 40 MHz이면 1.025 µs)
400주기 안에 잠기지 않았다: 이득이 너무 크면 고치려다 지나쳐 흔들린다
```

"40MHz × 6 = 240MHz"와 "40MHz × 12 ÷ 2 = 240MHz"는 결과가 같다. 하지만 칩 안의 경로는 다를 수 있다(본문 05절). 실제 값과 경로는 칩별 공식 Clock Tree 문서를 따른다.

## 2. 느린 애니메이션 (`animate`): 클록 트리의 펄스를 센다

```bash
python3 clock_lab.py animate
python3 clock_lab.py animate --multiplier 6 --peripheral-divider 2
python3 clock_lab.py animate --save figures/clock-tree.gif      # 창이 없는 장비
```

- 위에서부터 네 줄이 나온다: 기준(수정 발진기), PLL 출력, CPU(PLL ÷ 2), 주변장치(PLL ÷ 6)
- 검은 세로선이 지나가면 그 클록이 그려지고, 아래 상태 줄에 지금까지의 **상승 에지 수**가 나온다.
- 화면 속도는 실제의 수백만 배 느리다. 100ns 동안 기준 에지는 5개다. 그동안 PLL은 49개, CPU는 25개, 주변장치는 9개를 센다.
- 같은 발진기에서 나와도 CPU와 주변장치는 **다른 클록**이다. 이것이 Lab 2의 "타이머는 어느 클록으로 계산하는가"로 이어진다.

## 3. 슬라이더 창 (`explore`): PLL이 잠기는 과정

```bash
python3 clock_lab.py explore
python3 clock_lab.py explore --loop-gain 1.9 --snapshot figures/pll-unstable.png
```

- 위 그림: PLL 출력 주파수. 회색 띠는 목표의 ±0.1%이고, 초록 점선은 잠긴 시점이다.
- 아래 그림: 기준과 분주된 피드백 사이의 위상 차이(기준 클록 주기 단위)
- 오른쪽 숫자 칸: 목표 주파수, ÷2와 ÷3의 결과, 가장 멀었던 정도, 잠금까지 걸린 기준 주기 수와 시간

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (40MHz, ×12, 이득 0.3, 시작 -10%) | 41주기(1.025µs) 뒤 잠김. 가는 동안 목표를 6.77%까지 넘었다 |
| 이득 0.05 | 천천히 붙는다 (250주기) |
| 이득 1.5 | 빨리 붙지만 목표를 크게 넘었다가 돌아온다 |
| 이득 1.9 | 잠기지 않는다. 고치려다 지나쳐 흔들린다 |
| 배수 N | 목표 주파수만 바뀐다. 장난감 모델에서는 잠금 주기 수가 같다 |

PLL이 잠기기 전의 클록으로 통신·타이머를 돌리면 안 된다. 실제 잠금 시간은 칩 문서를 따른다.

## 4. 그림 (`draw`)

```bash
python3 clock_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `period-and-frequency` | 02 | 같은 50ns에 40MHz는 2번, 240MHz는 12번 반복된다 |
| `rc-vs-crystal` | 03, 14 | 1%(가정)와 20ppm: 1ms 타이머 오차 10µs 대 0.02µs, 하루 864초 대 1.728초 |
| `clock-tree` | 04, 07, 17, 18 | ESP32 예시와 Raspberry Pi 개념도. 둘 다 소스 → PLL → 선택 → 분주 → CPU·주변장치 순서이고, 저속 클록은 따로 간다 |
| `pll-lock` | 05 | 이득 0.1·0.3·1.5의 잠금: 124·41·15주기 |
| `cycles-are-not-instructions` | 08 | 명령 3개 = 240MHz에서 175.0ns, 80MHz에서 191.7ns. 클록을 3배로 올려도 약 1.1배만 빨라진다 (가정한 메모리 대기 때문) |

## 5. Raspberry Pi에서 읽기 (`pi_clock_probe.py`)

**읽기 전용**이다. GPIO·PWM·UART를 열지 않고, 클록이나 governor를 바꾸지 않는다. root가 필요 없다.

```bash
python3 pi_clock_probe.py
python3 pi_clock_probe.py --samples 10          # 0.2초 간격으로 CPU 현재 주파수 10번
python3 pi_clock_probe.py --vcgencmd            # arm, core, uart, pwm 클록도 읽는다 (Raspberry Pi OS)
```

- 다음을 worksheet 0번과 1번에 옮겨 적는다.
  - 보드 이름
  - cpufreq의 현재·최소·최대 주파수와 governor
  - clocksource
  - `vcgencmd`의 arm·core·uart·pwm 값
- arm과 uart 값이 서로 다르면, 한 보드 안에 클록 도메인이 여럿 있다는 뜻이다(본문 07절).
- `--samples` 동안 다른 창에서 부하를 주면 CPU 주파수가 바뀔 수 있다(본문 16절). **governor를 바꾸지 않는다.**
- Windows PC에서는 cpufreq 항목이 `보고되지 않음`으로 나온다. 이 저장소에서 확인한 것은 이 경우뿐이다.

## 6. 연습 문제

```bash
python3 check_clock_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `period_seconds` | 10 | T = 1/f. 40MHz → 25ns. 0·음수·nan·bool은 거절한다 |
| `frequency_hertz` | 8 | f = 1/T |
| `pll_output_hertz` | 12 | 기준 × 배수 ÷ 분주. 배수·분주는 1 이상의 **정수**이고, 12.0이나 True는 거절한다 |

## 생각해 볼 것

- 40MHz 수정이 +20ppm 틀리면 PLL로 만든 240MHz도 +20ppm 틀릴까? (PLL은 기준을 "따라간다")
- `cycles-are-not-instructions`에서 CPU 클록을 올려도 거의 빨라지지 않았다. 1장 모듈 1의 캐시 실습에서 본 숫자와 연결해 본다.
