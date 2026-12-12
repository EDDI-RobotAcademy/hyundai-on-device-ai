# 전기는 추측으로 다루지 않는다 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 1 0과 1 사이에는 잡음이 산다 · 4시수**

> 본문에서 "전기를 다룬다는 것은 불빛이 켜지는 것을 보는 일이 아니라, 왜 켜졌는지 수치로 설명하는 일"이라고 배웠다.
> 실습에서는 숫자만 보면 지루한 옴의 법칙을 **그림으로 본다.** 단위를 붙여 계산하고 1000배 실수를 그려 보고(Lab 1), 직렬·병렬에서 전압과 전류가 나뉘는 모습을 보고(Lab 2), LED 앞의 저항과 발열·색 띠를 다루고(Lab 3), 계산값과 측정값의 차이, 멀티미터 연결, 브레드보드의 "맞아 보이는데 안 켜지는" 회로를 판정한다(Lab 4).

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 단위가 붙은 값을 기본 단위로 바꾸고, 옴의 법칙의 세 식 중 질문에 맞는 식을 골라 단계별로 계산할 수 있다. 단위 하나를 놓치면 1000배가 달라짐을 보일 수 있다. (Lab 1)
2. 저항의 전압-전류 그래프가 원점을 지나는 직선이고, 저항이 클수록 덜 가파르며, 같은 전압에서 전류는 저항에 반비례함을 그림으로 설명할 수 있다. (Lab 1)
3. 직렬에서는 전류가 같고 전압이 저항값 비율로 나뉘며, 병렬에서는 전압이 같고 전원 전류가 가지 전류의 합임을 계산과 그림으로 보일 수 있다. (Lab 2)
4. LED 회로에서 저항 양단 전압(전원 - Vf)으로 전류를 구하고, 저항을 빼면 왜 위험한지, 저항의 발열이 전압의 제곱에 비례함을 설명할 수 있다. 4색 띠를 읽고 허용오차 범위를 구할 수 있다. (Lab 3)
5. 계산값이 '예상 범위'이고 측정값이 그 범위를 벗어날 때 확인할 순서를 말할 수 있다. 전압·전류·저항 측정의 연결 방식과 위험한 연결을 구분할 수 있다. (Lab 4)
6. 브레드보드의 연결 그룹을 기준으로 닫힌 경로를 찾고, 같은 그룹에 꽂힌 LED·반대 극성·끊긴 레일·저항 없는 경로를 판정할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (전기 회로 기초의 계산과 시각화) |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·Matplotlib. Windows·macOS PC에서도 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (1장 모듈 3 · 4, 5차시와 같은 패키지). 아래 "준비 사항"의 버전에서 검증했다. 설치는 강사 안내에 따른다 |
| 물리 장비 구동 | **없음.** 모든 도구는 계산과 그림만 한다. GPIO·계측기·전원에 접근하지 않는다 |
| 숫자의 출처 | 그림과 계산은 이상적인 저항·전원의 **이론값**이다. LED는 고정 Vf 모델이고 Vf 1.8·2.0·2.2V는 **가정값**이다. 저항 묶음과 전원 내부 저항은 **합성·설명용 값**이다. 0.25W는 본문의 예다. 어느 것도 특정 부품의 사양이나 측정값이 아니다 |
| 실물 회로 | 강사가 실물 측정을 진행할 때만 한다. 전원을 끄고 배선 확인, 계측기 모드·단자 점검, 저전압에서 측정 (본문 19절). 가정용 교류 전원(220V)은 다루지 않는다 |
| 화면 | 그림은 창을 띄우지 않고 PNG 파일로 저장한다. 모니터 없는 장비에서도 실행된다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다(`python3 파일.py`와 같다). 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 차시 도구 재사용 | Lab 1 `circuit_check.py`가 1장 모듈 3 · 1차시 Lab 2의 `exercise_checker.py`를 불러 쓴다. 그 파일은 바꾸지 않았다. Lab 2~4는 Lab 1의 `circuit_check.py`, `figure_tool.py`를 불러 쓴다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~08절 복습 → **Lab 1** 손 계산 → `calc` → 그림, 연습 문제 | worksheet 1번, `ohm_exercises.py` |
| 2 | 본문 09, 10절 → **Lab 2** 직렬·병렬 / 본문 11절 → **Lab 3** 1~2 (LED 전류) | worksheet 2번, 3번 일부, `network_exercises.py` |
| 3 | 본문 12, 13, 17절 → **Lab 3** 발열, 색 띠, 연습 문제 | worksheet 3번, `led_exercises.py` |
| 4 | 본문 14~16, 19~21절 → **Lab 4** 측정과 브레드보드 → 본문 20, 22, 23절 정리 | worksheet 4·5번, `measurement_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-ohms-law`](lab1-ohms-law/) | 세 숫자는 어떻게 이어지고, 단위 하나를 놓치면 얼마나 틀리는가? | `ohm_lab.py`, `check_ohm_exercises.py` |
| 2 | [`lab2-series-parallel`](lab2-series-parallel/) | 직렬에서 나뉘는 것은 무엇이고, 병렬에서 나뉘는 것은 무엇인가? | `network_lab.py`, `check_network_exercises.py` |
| 3 | [`lab3-led-and-power`](lab3-led-and-power/) | LED 앞의 저항은 얼마여야 하고, 저항은 얼마나 뜨거워지는가? | `led_lab.py`, `check_led_exercises.py` |
| 4 | [`lab4-measure-and-breadboard`](lab4-measure-and-breadboard/) | 계산과 측정이 다를 때 무엇부터 보고, 안 켜지는 브레드보드는 어디가 끊겼는가? | `measurement_lab.py`, `breadboard_lab.py`, `check_measurement_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)은 저장소에 올리지 않는다. 필요하면 worksheet에 숫자와 함께 설명한다.

### 그림 한눈에 보기

```bash
python3 lab1-ohms-law/ohm_lab.py draw all
python3 lab2-series-parallel/network_lab.py draw all
python3 lab3-led-and-power/led_lab.py draw all
python3 lab4-measure-and-breadboard/measurement_lab.py draw all
python3 lab4-measure-and-breadboard/breadboard_lab.py draw all
```

그림은 각 Lab 폴더의 `figures/`에 저장되고, 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, Matplotlib | `python3 -c "import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)"` | 1~4 |
| 그림 보기 (파일 탐색기, VS Code, 이미지 뷰어) | — | 1~4 |
| 1장 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../../../01-computing-foundations/03-code-has-physical-cost/01-python-control-flow/) | 저장소에 함께 있는지 확인 (`practice/01-computing-foundations/...`) | 1~4 점검기 |

**검증한 환경:** Windows 11 PC의 Python 3.12.16, NumPy 2.5.5, Matplotlib 3.11.2. Raspberry Pi OS·Jetson Linux에서는 아직 실행하지 않았다. 실물 회로·멀티미터 측정은 이 저장소의 검증 범위에 없다.

`import matplotlib`이 `ModuleNotFoundError`로 끝나면 패키지가 설치되지 않은 것이다. 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../../01-computing-foundations/README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-ohms-law -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-series-parallel -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-led-and-power -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-measure-and-breadboard -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 코드는 맞는데 LED가 켜지지 않는 이유 | Lab 4 `breadboard_lab.py`의 배치 6개 |
| 02 닫힌 회로, 단락 | Lab 4 `diagnose` (OPEN CIRCUIT, SUPPLY SHORT) |
| 03 전압은 두 점의 차이 | Lab 2 `series-ladder` (GND 기준 전압) |
| 04 전류, 직렬 경로의 같은 전류 | Lab 2 `series-ladder` 오른쪽 |
| 05 저항이 두 배면 전류는 절반 | Lab 1 `same-voltage` |
| 06 단위 | Lab 1 `unit-slips`, `parse_quantity` |
| 07 옴의 법칙, 사례 A·B·C | Lab 1 `calc`, 계산 함수 3개. 표준 저항값은 Lab 3 `--target-milliamperes` |
| 08 그래프 | Lab 1 `iv-lines` |
| 09 직렬 | Lab 2 `calc series`, `series-ladder`, `drop-share` |
| 10 병렬 | Lab 2 `calc parallel`, `parallel-branches`, `add-resistors` |
| 11 LED와 전류 제한 저항 | Lab 3 `calc`, `led-vs-resistor`, `led-vs-supply`, `no-resistor` |
| 12 전력 | Lab 1 `resistor-power`, Lab 3 `power-map`, `resistor_power_watts` |
| 13 색 띠 | Lab 3 `color-bands`, `bands`, `decode_four_bands`, Lab 4 `resistance_range_ohms` |
| 14 멀티미터 | Lab 4 `meter-connections`, `judge_meter_setup` |
| 15 브레드보드 | Lab 4 `breadboard_lab.py` |
| 16 공통 GND | worksheet 5번 Q3 |
| 17 Raspberry Pi 3.3V | Lab 3 `no-resistor`, worksheet 5번 Q3 |
| 18 코드로 계산 | Lab 1~3 `calc` (계산만 한다. GPIO를 켜지 않는다) |
| 19 점검 순서 | Lab 4 `diagnose`, `compare`의 확인 순서, worksheet 4번 |
| 20 오해 여섯 가지 | worksheet 5번 Q2 |
| 21 계산과 측정의 차이 | Lab 4 `tolerance-spread`, `supply-sag`, `compare` |
| 22 개념 확인 | Lab 1 `quiz`, worksheet 5번 Q1 |
| 23 정리 | worksheet 5번 Q4 |

## 이전·다음 차시와의 연결

- **1장 모듈 3 · 9차시 ["비트 하나가 하드웨어를 움직인다"](../../../01-computing-foundations/03-code-has-physical-cost/09-bits-move-hardware/README.md)** 에서 가상으로만 다룬 GPIO의 1과 0이, 이번 차시에서 3.3V와 0V, 그리고 그 사이를 흐르는 전류로 바뀐다. 그 차시 Lab 4 README의 "3.3V, 전류 제한 저항" 주의가 이번 Lab 3의 계산이다.
- **1장 모듈 3 · 5차시**의 "그림은 확인할 지점을 찾아 주지만 원인을 판정하지는 않는다"가 이번 차시의 모든 그림에도 해당한다. 그림은 이론값이다.
- **다음 차시 ["회로에는 반드시 이유가 있다"](../02-series-parallel-divider/README.md)** 에서는 직렬·병렬 회로, 분압, 회로 해석을 더 깊게 다룬다. Lab 2 `series-ladder`의 가운데 점 전압(1.98V)이 분압의 첫 예다.
