# 아날로그를 숫자로 바꾸는 대가 — 실습

**2장 Embedded Systems & Hardware Control · 모듈 1 0과 1 사이에는 잡음이 산다 · 4시수**

> 본문에서 "현실을 숫자로 바꾸는 순간 일부 정보를 포기한다. 중요한 것은 무엇을 잃고 있는지 아는 것"이라고 배웠다.
> 실습에서는 ADC가 포기하는 것을 하나씩 숫자와 그림으로 확인한다. **언제** 읽는가(샘플링, Lab 1), **얼마나 세밀하게** 나누는가(양자화, Lab 2), 실제 ADC는 이상적인 계단과 **얼마나 다른가**(포화·잡음·오차·보정, Lab 3), 코드를 **물리량과 데이터량**으로 어떻게 해석하는가(Lab 4).

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. Tₛ = 1/fₛ를 계산하고, 10Hz 샘플링에서 2Hz와 8Hz가 같은 샘플을 남기는 것을 숫자로 보일 수 있다. fₛ > 2f_max의 뜻과, 샘플링 뒤에는 접힌 잡음을 되돌릴 수 없어 ADC **앞**에서 줄여야 하는 이유를 설명할 수 있다. (Lab 1)
2. 비트 수에서 코드 개수·최대 코드·LSB를 구하고, 1.65V가 12비트 0~3.3V 모델에서 2048이 되는 과정을 계산할 수 있다. 양자화 오차가 ±0.5 LSB인 이유, SAR의 비교 과정, 기준 전압이 바뀌면 같은 전압의 코드가 달라지는 이유를 설명할 수 있다. (Lab 2)
3. 포화, 반복 측정의 흔들림, 오프셋·이득·비선형 오차를 구분하고, 분해능과 정확도가 다르다는 것을 그림으로 보일 수 있다. 2점 보정이 무엇을 고치고 무엇을 남기는지, 평균이 무엇을 줄이고 무엇을 남기는지 말할 수 있다. (Lab 3)
4. 코드 → 전압 → 온도 환산의 단계별 가정을 구분하고, 기준 전압을 잘못 알면 온도가 얼마나 틀리는지 계산할 수 있다. 샘플링 속도·채널·저장 형식으로 데이터량을 계산하고, 측정 대상에 맞는 샘플링 속도를 근거로 고를 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (ADC·샘플링·양자화의 계산·시뮬레이션·시각화) |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·Matplotlib. Windows·macOS PC에서도 같게 동작한다 |
| 외부 패키지 | NumPy, Matplotlib (1~3차시와 같다). 새 패키지는 없다 |
| 물리 장비 구동 | **없음.** 모든 도구는 계산과 그림만 한다. ESP32·외부 ADC(MCP3008 등)·GPIO·SPI·계측기에 접근하지 않는다 |
| 숫자의 출처 | ADC는 0~기준 전압을 2^비트개의 같은 구간으로 나눈 **이상적 모델**이다(본문 12절의 내림 규칙). Lab 3의 오프셋 30mV·이득 0.97·휨 20mV·잡음 2mV는 그림을 읽기 쉽게 고른 **설명용 가정**이며 특정 칩의 사양이 아니다. 신호·반복 측정 값·배터리 전압 강하는 고정된 seed로 만든 **합성 데이터**다. 온도 센서(0°C에서 0.50V, 1°C마다 0.01V)는 본문 21절의 **교육용 가상 센서**다. 어느 것도 측정값이 아니다 |
| ESP32 예제 (본문 24절) | 본문의 Arduino-ESP32 코드는 이 저장소에 넣지 않았고 실행하지 않았다. 실물로 해 볼 때는 강사 안내에 따라 보드의 회로도·핀·SDK 버전·감쇠·보정 설정을 먼저 확인한다 |
| 실물 회로 | 강사가 진행할 때만 한다. ADC·GPIO 핀의 정격 전압을 넘는 신호를 직접 연결하지 않는다. Raspberry Pi 4의 GPIO는 3.3V 로직이고 아날로그 입력이 없다 (본문 15, 20절) |
| 화면 | 그림은 창을 띄우지 않고 PNG 파일로 저장한다. 모니터 없는 장비에서도 실행된다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`*_exercises.py`)을 실제로 실행한다. 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기가 기대값을 확인한다 |
| 이전 차시 도구 재사용 | 1차시 Lab 1의 `circuit_check.py`(점검 틀)·`figure_tool.py`(그림 저장), 3차시 Lab 1의 `rc_model.py`(RC 식)를 그대로 불러 쓴다. 이번 차시에서 바꾸지 않았다. 이상적 ADC 식은 Lab 1의 `adc_model.py` 한 곳에 두고 Lab 2~4 도구가 불러 쓴다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~08, 23절 → **Lab 1** 샘플링과 에일리어싱 | worksheet 1번, `sampling_exercises.py` |
| 2 | 본문 09~14, 16, 22절 → **Lab 2** 양자화와 LSB | worksheet 2번, `quantization_exercises.py` |
| 3 | 본문 15, 17~19절 → **Lab 3** 실제 ADC의 오차 | worksheet 3번, `adc_error_exercises.py` |
| 4 | 본문 05, 20, 21, 24~28절 → **Lab 4** 코드에서 측정값으로 → 정리 | worksheet 4·5번, `measurement_exercises.py` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-sampling-and-aliasing`](lab1-sampling-and-aliasing/) | 언제, 얼마나 자주 읽어야 하는가? | `sampling_lab.py`, `check_sampling_exercises.py` |
| 2 | [`lab2-quantization-and-lsb`](lab2-quantization-and-lsb/) | 전압은 어떤 정수가 되고, 무엇을 잃는가? | `quantization_lab.py`, `check_quantization_exercises.py` |
| 3 | [`lab3-real-adc-errors`](lab3-real-adc-errors/) | 12비트라면 정확도도 12비트인가? | `adc_error_lab.py`, `check_adc_error_exercises.py` |
| 4 | [`lab4-code-to-measurement`](lab4-code-to-measurement/) | 코드를 온도와 데이터량으로 어떻게 해석하는가? | `measurement_lab.py`, `check_measurement_exercises.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 4개와 worksheet를 제출한다. 그림(`figures/`)은 저장소에 올리지 않는다.

### 그림 한눈에 보기

```bash
python3 lab1-sampling-and-aliasing/sampling_lab.py draw all
python3 lab2-quantization-and-lsb/quantization_lab.py draw all
python3 lab3-real-adc-errors/adc_error_lab.py draw all
python3 lab4-code-to-measurement/measurement_lab.py draw all
```

그림 18장이 각 Lab 폴더의 `figures/`에 저장되고, 화면에는 그림을 숫자로 확인할 수 있는 문장이 함께 나온다. 그림 안의 글자는 영어다(한글 글꼴이 없는 장비가 많다).

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, Matplotlib | `python3 -c "import numpy, matplotlib; print(numpy.__version__, matplotlib.__version__)"` | 1~4 |
| 1차시 폴더 [`01-voltage-current-resistance`](../01-voltage-current-resistance/) | 저장소에 함께 있는지 확인 | 1~4 점검기·그림 |
| 3차시 폴더 [`03-rc-time-constant-filtering`](../03-rc-time-constant-filtering/) | 저장소에 함께 있는지 확인 | Lab 1 `folding-and-filter` |
| 1장 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../../../01-computing-foundations/03-code-has-physical-cost/01-python-control-flow/) | 1차시 점검기가 불러 쓴다 | 1~4 점검기 |

**검증한 환경:** Windows 11 PC의 Python 3.12.16, NumPy 2.5.5, Matplotlib 3.11.2. Raspberry Pi OS·Jetson Linux에서는 아직 실행하지 않았다. ESP32·외부 ADC·실물 센서 측정은 이 저장소의 검증 범위에 없다.

`import matplotlib`이 `ModuleNotFoundError`로 끝나면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../../01-computing-foundations/README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-sampling-and-aliasing -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-quantization-and-lsb -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-real-adc-errors -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-code-to-measurement -v` | 모든 테스트 OK |
| 연습 문제 점검 | 각 Lab 폴더에서 `python3 check_*.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다. 테스트는 본문 22절(전압 → 코드)과 23절(2Hz·8Hz 표)의 실행 결과를 그대로 재현하는지, SAR 탐색 결과가 내림 계산과 같은지도 확인한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 ADC가 하는 일 | Lab 1 `three-views` |
| 02 센서에서 프로그램까지 | Lab 4 `temperature` (단계 ①②③) |
| 03 연속 파형·샘플·계단 | Lab 1 `three-views` |
| 04 샘플링 속도, Tₛ = 1/fₛ | Lab 1 `rate`, `sampling-rates`, `sample_period_seconds` |
| 05 대상마다 다른 속도 | Lab 4 `battery-dip`, worksheet 4번 |
| 06 에일리어싱 | Lab 1 `aliasing-2-8hz`, `compare` |
| 07 나이퀴스트 기준 | Lab 1 `rate`, `satisfies_nyquist`, `folding-and-filter` |
| 08 ADC 앞의 RC 필터 | Lab 1 `folding-and-filter` |
| 09 양자화, 비트와 단계 | Lab 2 `staircase-3-vs-8` |
| 10 최대 코드 4095 | Lab 2 `lsb-by-bits`, `adc_code` |
| 11 LSB | Lab 2 `lsb-by-bits`, `lsb_volts` |
| 12 1.65V → 2048 | Lab 2 `convert`, `adc_code` |
| 13 양자화 오차 ±0.5 LSB | Lab 2 `quantization-error`, `code_midpoint_volts` |
| 14 SAR | Lab 2 `sar-search`, `convert --sar`, `successive_approximation_codes` |
| 15 포화 | Lab 3 `saturation`, `classify_code` |
| 16 기준 전압과 설정 | Lab 2 `reference-changes-code`, Lab 4 `reference-mismatch` |
| 17 같은 전압을 읽어도 흔들린다 | Lab 3 `repeat`, `repeated-readings`, `reading_statistics` |
| 18 분해능 ≠ 정확도 | Lab 3 `error-types`, `averaging-limits` |
| 19 보정 | Lab 3 `calibrate`, `two-point-calibration`, `two_point_calibration` |
| 20 ESP32와 Raspberry Pi 4 | worksheet 5번 Q3 |
| 21 온도로 바꾸기 | Lab 4 `temperature`, `temperature-chain`, `volts_to_celsius` |
| 22 Python 이상적 ADC | Lab 2 `convert` (같은 출력) |
| 23 Python 에일리어싱 | Lab 1 `compare` (같은 출력), `cosine_samples` |
| 24 ESP32 예제 | worksheet 5번 Q4 (읽고 해석만) |
| 25 데이터량 | Lab 4 `budget`, `data-budget`, `raw_bits_per_second`, `stored_bytes` |
| 26 숫자가 이상할 때 | worksheet 4번 진단 표 |
| 27 오해 | worksheet 5번 Q2 |
| 28 개념 확인 | worksheet 5번 Q1 |
| 29 결론 | worksheet 5번 Q5 |

## 이전·다음 차시와의 연결

- **2차시 ["회로에는 반드시 이유가 있다"](../02-series-parallel-divider/README.md)** Lab 3에서 서미스터 분압 전압을 ADC 코드로 바꿔 보았다. 이번 차시는 그 코드가 무엇을 잃는지 본다.
- **3차시 ["신호를 그대로 믿으면 안 되는 이유"](../03-rc-time-constant-filtering/README.md)** Lab 4에서 본 에일리어싱과 ADC 앞 RC 필터가 이번 Lab 1 `folding-and-filter`에서 이어진다. Lab 3 `averaging-limits`는 3차시 이동평균의 지연과 같은 대가를 다시 보여 준다.
- **다음 차시 ["켜고 끄는 것만으로 제어가 된다"](../05-pwm-duty-signal-analysis/README.md) (PWM·듀티비·신호 분석)** 에서는 반대 방향, 디지털 출력이 물리적 출력으로 바뀌는 과정을 다룬다. 3차시 Lab 3의 `pwm-smoothing`이 그 미리 보기다.
