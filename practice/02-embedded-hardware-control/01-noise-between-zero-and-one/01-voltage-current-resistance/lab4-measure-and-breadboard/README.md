# Lab 4 · 계산은 예상값, 측정은 실제 상태 — 멀티미터와 브레드보드

**본문 02, 13~16, 19~21절 · 1시수**

계산값과 측정값이 왜 다를 수 있는지, 멀티미터는 어떻게 연결해야 하는지, 브레드보드에서 "맞아 보이는데 안 켜지는" 회로가 왜 생기는지를 그림과 판정 도구로 본다.

## 장비에 대해

- 이 Lab의 도구는 **실제 계측기·회로·GPIO에 접근하지 않는다.** 그림과 계산만 한다.
- 강사가 실물 회로 측정을 진행하는 경우에만 `compare`에 직접 잰 값을 넣는다. 실물 측정은 전원을 끈 상태에서 배선을 확인하고, 계측기의 모드·단자를 점검한 뒤 저전압(3.3V 등)에서 한다(본문 19절). **가정용 교류 전원(220V)은 다루지 않는다.**
- 그림의 저항 묶음과 전원 내부 저항은 설명용 **합성 값**이다. 실제 부품의 분포나 특정 전원의 값이 아니다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `measurement_lab.py` | `compare`: 측정값이 허용오차로 설명되는지. `draw`: 그림 3개 |
| `breadboard_lab.py` | `diagnose`: 브레드보드 배치 판정. `draw`: 배치 그림 6개 |
| `meter_model.py` | 측정할 값·연결 방식·판단의 이름 (`Quantity`, `Connection`, `MeterVerdict`) |
| `measurement_exercises.py` | **연습 문제** (학습자가 작성): 저항 범위, 전류 범위, 멀티미터 연결 판단 |
| `check_measurement_exercises.py` | 연습 문제 점검기 |
| `test_measurement_lab.py`, `test_breadboard_lab.py` | 도구 테스트 |

## 1. 계산값과 측정값 (`measurement_lab.py`)

```bash
python3 measurement_lab.py draw all
python3 measurement_lab.py compare --volts 3.3 --nominal-ohms 330 --tolerance-percent 5 --measured-milliamperes 9.7
python3 measurement_lab.py compare --volts 3.3 --nominal-ohms 330 --tolerance-percent 5 --measured-milliamperes 8.9
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `tolerance-spread` | 13, 21 | "330Ω" 2000개(합성)에 3.3V를 걸면 ±5%는 9.52~10.53mA, ±1%는 9.90~10.10mA로 퍼진다 |
| `supply-sag` | 19, 21 | 전원 내부 저항(설명용 0·1·5·20Ω)이 있으면 무거운 부하(10Ω)에서 단자 전압이 크게 떨어진다. 330Ω에서는 차이가 작다 |
| `meter-connections` | 14, 20 | 위: 올바른 연결 (전압 병렬, 전류 직렬, 저항은 전원 끄고). 아래: 직렬 전압계, 전원 양 끝의 전류계(단락), 통전 중 저항 측정 |

`compare`는 허용오차만으로 설명되는 범위를 보여 준다. 범위 밖이면 "어느 쪽이 틀렸다"가 아니라 **확인할 순서**(계측기 모드·접촉 → 실제 전압 → 저항 단독 측정 → 회로 구성)를 출력한다(본문 21절).

## 2. 브레드보드 (`breadboard_lab.py`)

```bash
python3 breadboard_lab.py list
python3 breadboard_lab.py diagnose all
python3 breadboard_lab.py draw all
```

브레드보드 모델: 줄 1~30, 같은 줄의 a~e가 한 그룹, f~j가 또 한 그룹(가운데 홈이 나눈다). 레일 T+/T-/B+/B-는 각각 한 그룹, 끊긴 보드는 15와 16 사이가 나뉜다. 전원 3.3V는 T+1, GND는 T-1이다. 판정 도구는 구멍을 그룹으로, 점퍼선으로 이어진 그룹을 net으로 묶은 뒤 전원 +에서 -까지 부품을 지나는 닫힌 경로를 찾는다.

| 배치 | 판정 | 원인 |
| --- | --- | --- |
| `working` | LED ON, 2.766mA | 3.3V → 470Ω → LED → GND (Lab 3과 같은 값) |
| `led-same-strip` | OPEN CIRCUIT | LED 두 다리가 같은 그룹(8번 줄 a-e): LED가 회로에 들어가지 않고 10번 줄은 열린 끝 |
| `reversed-led` | LED REVERSED | 경로는 있지만 애노드(긴 다리)가 - 쪽 |
| `no-resistor` | NO SERIES RESISTOR | 경로에 저항이 없다: 전류를 정할 수 없고 손상 위험 |
| `split-rail` | OPEN CIRCUIT | 외형은 `working`과 같지만 레일이 15/16 사이에서 끊겼다 |
| `split-rail-bridged` | LED ON | 레일 이음선 두 개를 더했다 |

그림에서 초록 띠는 닫힌 경로에 들어간 그룹이다. 실제 제품은 레일 위치·끊김·번호가 다를 수 있다. **자기 브레드보드는 제품 설명이나 (전원을 끈 상태의) 멀티미터 통전 확인으로 확인한다.**

## 3. 연습 문제

```bash
python3 check_measurement_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `resistance_range_ohms` | 8 | 330Ω ±5% → (313.5, 346.5). 100% 이상 허용오차는 거절 |
| `current_range_amperes` | 7 | 저항이 클 때 전류가 작다. 범위 순서에 주의 |
| `judge_meter_setup` | 12 | 전압·전류·저항 × 병렬·직렬 × 전원 켜짐·꺼짐의 모든 경우. 규칙 순서는 함수 설명 참고 |

`judge_meter_setup`은 `meter_model.py`의 `Quantity`, `Connection`, `MeterVerdict`를 쓴다. 문자열 대신 이름이 정해진 값을 쓰면 오타가 조용히 통과하지 않는다.

## 생각해 볼 것

- `led-same-strip`의 LED 다리를 하나만 옆 줄로 옮기면 어떻게 되는가? 어느 줄로 옮겨야 `working`과 같아지는가?
- 본문 19절 표의 "센서 데이터가 불안정함 — 기준 GND 문제"는 `supply-sag`나 브레드보드 그림의 어느 부분과 이어지는가?
