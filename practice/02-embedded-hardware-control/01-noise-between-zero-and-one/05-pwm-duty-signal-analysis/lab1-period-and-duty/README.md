# Lab 1 · 주기와 듀티비: 핀은 3.3V 아니면 0V다

**본문 01~07, 13, 20절 · 1시수**

PWM은 중간 전압을 내보내지 않는다. HIGH와 LOW를 시간에 배치한다. **주파수**는 그 배치를 얼마나 자주 반복하는지, **듀티비**는 한 주기 중 HIGH가 차지하는 비율이다. 평균 전압은 시간에 대해 평균한 값이지 핀의 전압이 아니다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `pwm_model.py` | 이상적 PWM 식 모음 (Lab 1~4 도구가 함께 쓴다): 주기, ON·OFF 시간, 평균 전압, 파형 |
| `explorer_tool.py` | 슬라이더 창(`explore`) 공통 도구 (Lab 1~4가 함께 쓴다) |
| `duty_lab.py` | `calculate`: 본문 13절 순서의 계산. `simulate`: 본문 20절 예제. `explore`: 슬라이더 창. `draw`: 그림 4개 |
| `duty_exercises.py` | **연습 문제** (학습자가 작성): 주기, 듀티비, ON·OFF 시간, 평균 전압 |
| `check_duty_exercises.py` | 연습 문제 점검기 |
| `test_duty_lab.py` | 도구 테스트 |

## 1. 계산 (`calculate`, `simulate`)

worksheet 1번에 먼저 손으로 2kHz 80%의 주기·ON·OFF·평균을 구한다.

```bash
python3 duty_lab.py calculate --hertz 2000 --duty 80
python3 duty_lab.py simulate
```

출력:

```text
① 주기 T = 1 / 2000 Hz = 0.5 ms
② ON 시간 = 0.5 ms × 80% = 0.4 ms
③ OFF 시간 = 0.5 - 0.4 = 0.1 ms
④ 이상적 평균 = 0.8 × 3.3 V + 0.2 × 0 V = 2.64 V
1초에 켜고 끄기 2000번 (상승 에지 2000개)
→ 핀의 순간 전압은 3.3 V 또는 0 V다. 2.64 V는 시간 평균이다 (본문 07절)
주기: 1.00 ms
ON 시간: 0.25 ms
이상적 평균: 0.825 V
배열: 4001점 중 HIGH 1001점 (25.02%), 배열 평균 0.8256 V, 4주기
→ Python 배열로 만든 시뮬레이션이다. 하드웨어의 타이밍 정밀도를 시험한 결과가 아니다 (본문 20절)
```

`simulate`의 앞 세 줄은 본문 20절의 "예상 출력"과 같다. 넷째 줄은 본문 코드의 배열(`np.linspace(0, 0.004, 4001)`)을 그대로 세어 본 것이다. 4ms의 끝점(t = 4ms)은 다섯째 주기의 시작이라 HIGH로 하나 더 세어진다. 그래서 25%가 아니라 25.02%다.

`--duty 0`이나 `--duty 100`을 넣어 "에지가 없다"는 줄을 확인한다(본문 05절).

## 2. 슬라이더 창 (`explore`)

```bash
python3 duty_lab.py explore
python3 duty_lab.py explore --frequency-hertz 500 --duty-percent 60 --snapshot figures/explore-500hz-60.png
```

- 위 그림: 10ms 동안의 핀 전압과 시간 평균(빨간 점선). 주파수를 올리면 같은 10ms에 주기가 많아진다.
- 아래 그림: 한 주기를 확대. ON(주황)과 OFF(회색)의 길이 비율이 듀티비다.
- 오른쪽 숫자: 주기, ON, OFF, 듀티비, 평균, 1초당 상승 에지 수.

해 볼 것: 듀티비를 50%에 두고 주파수만 바꿔 본다. 평균은 그대로인데 무엇이 바뀌는가? 듀티비를 0%·100%로 두면 에지는?

창을 띄울 수 없는 환경이면 종료 코드 3과 함께 `--snapshot` 사용 안내가 나온다.

## 3. 그림 (`draw`)

```bash
python3 duty_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `duty-25-timeline` | 02, 04 | 1kHz 25%: T 1ms = T_ON 0.25ms + T_OFF 0.75ms |
| `five-duties` | 05 | 같은 1kHz에서 0·25·50·75·100%. 0%와 100%는 에지가 없는 평평한 선 |
| `same-duty-two-frequencies` | 06 | 250Hz 50%(주기 4ms)와 1000Hz 50%(주기 1ms). 평균은 둘 다 1.65V |
| `average-is-not-instant` | 07 | 평균 = D × 3.3V 표. 50% 파형은 0V에 50%, 3.3V에 50%, 1.65V에는 0% 머문다 |

## 4. 연습 문제

```bash
python3 check_duty_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `period_seconds` | 9 | 1 / f |
| `duty_percent` | 10 | T_ON / T × 100. ON이 주기보다 길면 거절 |
| `on_off_seconds` | 12 | 주기를 먼저 구하고 ON, OFF 순서. 듀티비는 퍼센트(25.0이 25%) |
| `average_volts` | 13 | D × V_HIGH + (1 - D) × V_LOW. LOW가 0V가 아닐 수도 있다 |

## 생각해 볼 것

- 멀티미터를 50% PWM 핀에 대면 1.65V 근처가 보일 수도 있다. 그 숫자를 보고 "핀이 1.65V를 낸다"고 말하면 무엇이 틀렸는가? (본문 07, 18절)
- 같은 25%라도 10Hz와 1kHz는 LED에서 무엇이 다르게 보일까? (본문 08절, Lab 4)
