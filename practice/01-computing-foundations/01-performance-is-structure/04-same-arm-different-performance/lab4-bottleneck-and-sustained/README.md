# Lab 4 · 병목은 어디에 있고, 성능은 계속 유지되는가

**핵심 질문: AI 추론을 2배 빠르게 하면 시스템이 2배 빨라지는가? 처음 10초의 성능이 10분 뒤에도 그대로인가?**

| 실습 | 도구 | 본문 |
| --- | --- | --- |
| 4-A | [`pipeline_model.py`](pipeline_model.py) | 10절 병목, Latency vs Throughput |
| 4-B | [`sustained_load.c`](sustained_load.c) | 11절 순간 최고 기록 vs 유지 성능 |

---

## 4-A · 파이프라인의 병목

본문 10절의 네 단계 **카메라 입력 → 전처리 → AI 추론 → 결과 전송**을 모델로 계산한다.

| 계산 | 의미 |
| --- | --- |
| 한 프레임 지연 | 네 단계 시간의 합. 장면이 결과로 나오기까지 걸리는 시간 (Latency) |
| 순차 처리 처리량 | 한 프레임을 끝까지 처리한 뒤 다음 프레임을 시작할 때의 FPS |
| 파이프라인 처리 처리량 | 단계마다 다른 자원(카메라·CPU·GPU·네트워크)이 동시에 일할 때의 FPS. **가장 느린 단계가 정한다** (Throughput) |

### 예측 후 실행

`lecture` 예시의 단계 시간은 **설명용 가상 값**이다(카메라 33.3 ms, 전처리 8 ms, 추론 40 ms, 전송 12 ms). 추론을 2배 빠르게 하면 지연과 FPS가 각각 몇 배 좋아질지 먼저 예측한다.

```bash
python3 pipeline_model.py lecture
```

- 지연은 2배 좋아졌는가? 왜 아닌가?
- 추론 단계는 2배 빨라졌는데 파이프라인 처리량은 왜 1.20배만 좋아졌는가? 병목이 어디로 옮겨 갔는가?
- 이제 FPS를 더 올리려면 어느 단계를 바꿔야 하는가? 그 단계는 AI 모델과 관계가 있는가?

### 직접 바꿔 보기

```bash
python3 pipeline_model.py custom --stage camera=33.3 --stage preprocess=8 --stage inference=40 --stage transmit=12 --speed-up transmit=3
python3 pipeline_model.py custom --stage camera=16.7 --stage preprocess=8 --stage inference=40 --stage transmit=12 --speed-up inference=4
```

worksheet 4번 표를 채운다. **Latency와 Throughput 중 하나만 좋아지는 경우**를 찾아 설명한다. 실시간 감시 제품이라면 어느 쪽이 더 중요한가(본문 10절 마지막 문단)?

> 이후 모듈에서 실제 카메라·추론 단계 시간을 측정하면, 그 값을 `custom`에 넣어 병목을 다시 찾는다.

---

## 4-B · 처음 성능이 계속 유지되는가

`sustained_load`는 모든 스레드로 계산을 쉬지 않고 반복하며, 1초마다 처리량과 온도·클록을 출력한다.

### 안전 수칙

- 방열판·팬이 장착되어 있는지 확인한다. **실행 중 기판과 방열판을 만지지 않는다.**
- 실행 시간은 프로그램이 최대 600초로 제한한다. 이상하면 `Ctrl+C`로 멈추고 강사에게 알린다.
- 전력 모드(`nvpmodel -m`), 클록 설정, 냉각 설정은 **바꾸지 않는다.** 현재 값을 읽어서 기록만 한다.

### 1단계 · 측정 조건 기록 (worksheet 4번)

```bash
cat /sys/class/thermal/thermal_zone*/type        # 온도 센서 목록: 몇 번째가 CPU인가
vcgencmd measure_temp ; vcgencmd get_throttled   # Raspberry Pi: 온도, 제한 이력 (0x0 = 이력 없음)
nvpmodel -q                                      # Jetson: 현재 전력 모드 (읽기만)
```

### 2단계 · 측정

```bash
make
./sustained_load 120 4 0     # 120초, 스레드 4개, thermal_zone0. Jetson은 스레드 6, CPU 센서 번호로
```

Jetson은 다른 터미널에서 `tegrastats`로 CPU·GPU 사용률과 온도를 함께 볼 수 있다.

### 3단계 · 해석

- `vs_first`가 시간이 지나며 떨어지는가? 떨어지기 시작할 때 `temperature`와 `cpu0_clock`은 어떻게 변했는가?
- 마지막 줄의 **유지율**(마지막 5초 평균 ÷ 처음 5초 평균)은 몇 %인가?
- 실행 후 `vcgencmd get_throttled` 값이 바뀌었는가?
- 처음 10초만 측정해 "이 장비는 초당 X"라고 발표하면 무엇이 문제인가? 본문 11절 "같은 조건으로 맞춰야 할 것" 목록에 오늘 측정에서 기록한 조건을 대응시킨다.
- 다음 차시 "사양표를 믿지 말고 측정하라"에서 공정한 비교 조건을 정할 때 이 결과를 근거로 쓴다.

## Windows PC에서

4-A는 그대로 실행한다(`python pipeline_model.py lecture`). 4-B는 실행되지만 온도와 클록이 `n/a`로 나온다. Windows는 이 파일들을 제공하지 않기 때문이다. 다른 PowerShell 창에서 [1장 README](../../../README.md#windows에서-실행하기)의 "현재 클록 확인" 명령을 반복 실행해 함께 기록한다. 데스크톱 PC는 냉각이 커서 SBC와 다른 양상일 수 있다. 그 차이도 관찰 대상이다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

`pipeline_model` 테스트는 지연·처리량 계산, 병목 이동, 암달의 법칙, 잘못된 입력 거부를 확인한다.
