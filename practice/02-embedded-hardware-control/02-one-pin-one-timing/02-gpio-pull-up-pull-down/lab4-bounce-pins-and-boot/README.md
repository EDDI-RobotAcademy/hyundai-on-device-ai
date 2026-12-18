# Lab 4 · 버튼 하나, LED 하나가 시스템이 되기까지: 바운스, 핀 번호, 가상 실행, 부팅 중 핀 상태

**본문 13, 15, 16, 21, 22, 24절 · 1시수**

회로와 풀 저항이 맞아도 버튼 하나를 제대로 읽으려면 몇 가지를 더 알아야 한다.
- 기계 접점은 붙는 순간 수 ms 동안 붙었다 떨어지기를 반복한다(바운스).
- `Button(17)`의 17은 헤더 17번 핀이 아니다.
- 프로그램이 핀을 설정하기 **전**(부팅·재부팅 중)에도 핀은 어떤 전압을 낸다.

이 Lab에서는 다음을 한다.
- 디바운스 방식 넷을 시뮬레이션해 비교한다.
- 40핀 헤더 지도를 그린다.
- 본문 16절의 gpiozero 코드를 **가상 Raspberry Pi**에서 돌려 본다. 틀린 설정도 함께 돌린다.
- 부팅 중 모터 드라이버 Enable 핀이 받는 전압을 본다.

**시뮬레이션 전용**이다. gpiozero를 불러오지 않고 GPIO에 접근하지 않는다. 같은 코드를 실물 Raspberry Pi에서 돌리는 실습은 다음 차시에서 한다.

## 숫자의 출처

- `bounce_time=0.03`, GPIO17·27, 물리 1·6·11·13번은 본문 15·16절의 값이다.
- 40핀 헤더 배치는 Raspberry Pi 40핀 헤더 기준이다. 내 보드의 핀맵으로 한 번 더 확인한다.
- 아래 값은 모두 **설명용 가정 모델**이다.
  - 바운스 길이(보통 5ms, 낡은 버튼 25ms)와 무작위 간격
  - 읽기 간격 20ms, 안정 시간 10ms
  - 부팅 3초, 부팅 중 내부 풀업 50kΩ
- 'lockout' 방식은 gpiozero `bounce_time`처럼 "받아들인 변화 뒤 일정 시간 다른 변화를 무시"하는 **설명용 모델**이다. 라이브러리의 실제 동작은 버전에 따라 다를 수 있다.
- 부팅 중 각 핀의 기본 풀 방향은 핀·보드마다 다르다. 보드 문서로 확인한다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `button_system_lab.py` | `bounce`, `header`, `virtual-run`, `boot` 계산. `explore`: 디바운스 슬라이더 창. `animate`: 가상 Raspberry Pi. `draw`: 그림 5개 |
| `button_exercises.py` | **연습 문제** (학습자가 작성): 변화 세기, 안정 시간 디바운스, BCM → 물리 번호 |
| `check_button_exercises.py` | 연습 문제 점검기 |
| `test_button_system_lab.py` | 도구 테스트 |

## 1. 계산

```bash
python3 button_system_lab.py bounce
python3 button_system_lab.py header --bcm 17 27 --physical 11 13 17
python3 button_system_lab.py virtual-run
python3 button_system_lab.py virtual-run --bounce-time-ms 0
python3 button_system_lab.py virtual-run --no-pull-up
python3 button_system_lab.py boot
python3 button_system_lab.py boot --external-pull-down-ohms 10000
python3 button_system_lab.py boot --internal-pull none
```

| 명령 | 핵심 결과 |
| --- | --- |
| `bounce` | 한 번 누르고 뗐는데 raw는 사건 16번. 20ms마다 읽기·10ms 안정·30ms 무시는 모두 2번 |
| `header` | GPIO17 → 물리 11번, GPIO27 → 13번. **물리 17번은 3V3**. 버튼을 여기와 GND 사이에 두면 누를 때 전원 단락이다 |
| `virtual-run` | `pull_up=True, bounce_time=0.03`: 두 번 누르면 LED가 두 번 켜진다 |
| `virtual-run --bounce-time-ms 0` | 바운스 25ms(가정)에서 LED가 15번 켜졌다 꺼진다 |
| `virtual-run --no-pull-up` | 버튼이 GND에 연결된 회로에서 `pull_up=False`이면 핀이 0에 머물러 'pressed'가 한 번도 생기지 않는다 |
| `boot` | 부팅 중 내부 풀업(가정) → Enable 3.3V → **모터가 켜진다** |
| `boot --external-pull-down-ohms 10000` | 외부 10kΩ 풀다운이 이겨 550mV → 모터는 꺼져 있다 |
| `boot --internal-pull none` | 정해지지 않는다(플로팅) |

## 2. 슬라이더 창 (`explore`)

```bash
python3 button_system_lab.py explore
```

- 위: GPIO17의 raw 값과 읽는 시각(파란 세로선)
- 아래: 방식별로 사건으로 받아들인 시각
- 오른쪽 칸: 방식별 사건 수(2가 정답)와, 마지막 값이 틀렸을 때 "END WRONG"

| 해 볼 것 | 볼 것 |
| --- | --- |
| 기본값 (바운스 5ms) | raw 16번, 나머지 2번 |
| Bounce 0 | raw도 2번. 바운스가 없으면 디바운스가 필요 없다 |
| Bounce 25 (Read every 20) | seed 7은 read 2번이지만 seed 1은 4번, seed 9는 6번이다. 읽는 시각이 바운스에 걸리면 사건이 늘어난다. stable 10ms는 여전히 2번 |
| Bounce 40 (Ignore 30) | seed 7에서 ignore가 3번이고 "END WRONG": 무시하는 동안 바뀐 값을 놓쳐 버튼을 뗐는데도 눌림으로 남는다 |
| Bounce 5, Stable for 50 | 사건은 2번이지만 아래 그림의 초록 표시가 오른쪽으로 밀린다. `bounce --stable-ms 50`에서 첫 반응 55ms |

## 3. 느린 애니메이션 (`animate`): 가상 Raspberry Pi

```bash
python3 button_system_lab.py animate
python3 button_system_lab.py animate --bounce-time-ms 0 --save figures/no-debounce.gif
python3 button_system_lab.py animate --pull-up 0
```

- 왼쪽: 헤더 지도. GPIO17(물리 11), GPIO27(물리 13), GND(물리 6)가 강조된다.
- 가운데: 버튼과 LED. 버튼은 누르는 동안 빨갛고, LED는 켜지면 노랗다.
- 오른쪽: GPIO17 값과 LED 상태.
- 상태 줄: raw 변화 수와 받아들인 사건 수가 함께 나온다.

GPIO는 건드리지 않는다.

## 4. 그림 (`draw`)

```bash
python3 button_system_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `contact-bounce` | 13 | 누르는 순간 확대(수 ms 동안 0·1 반복)와 안정 시간 디바운스 결과 |
| `debounce-methods` | 13, 16 | 바운스 길이별 200번 시뮬레이션. 사건 수가 틀린 비율과 마지막 값이 틀린 비율 |
| `header-map` | 15 | 40핀 헤더. 본문 15절 배선과 "17번 핀은 GPIO17이 아니다" |
| `virtual-button-led` | 16, 24 | 같은 손가락 동작에 세 설정: 바른 설정, `bounce_time` 없음, `pull_up=False` |
| `boot-glitch` | 21 | 전원 인가·재부팅 동안 Enable 핀 전압: 내부 풀업만, 외부 10kΩ 풀다운 추가, 풀 없음 |

## 5. 연습 문제

```bash
python3 check_button_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `count_changes` | 9 | 앞 값과 다른 값이 나온 횟수 |
| `debounce_levels` | 10 | 새 값이 N번 연속이어야 출력이 바뀐다. N이 너무 크면 누름을 놓친다 |
| `physical_pin_for` | 9 | `HEADER_PIN_NAMES`에서 "GPIO<번호>"를 찾는다. 헤더에 없는 번호는 거절 |

## 생각해 볼 것

- 본문 22절 진단 표의 증상 하나를 골라, 이 차시의 어느 Lab·그림이 그 원인을 보여 주는지 짝지어 본다.
- 다음 차시에서 실물 Raspberry Pi로 같은 코드를 돌릴 때, 이 시뮬레이션과 달라질 수 있는 것을 세 가지 적어 둔다(바운스 모양, 라이브러리 `bounce_time` 동작, 부팅 중 풀 방향 등).
