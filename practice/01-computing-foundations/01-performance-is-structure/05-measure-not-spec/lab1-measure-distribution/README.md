# Lab 1 — 한 번 잰 숫자와 분포

**본문 04, 05, 08, 14절 · Python · 1시수**

본문 04절의 `perf_counter()` 예제는 한 번만 잰다. 이 Lab에서는 같은 작업을 **warm-up 후 여러 번** 재고, 평균 하나 대신 **분포**(p50, p95, max, 히스토그램)로 본다. 그리고 숫자와 함께 **측정 조건**을 파일로 남긴다. 이 파일을 Lab 4에서 다른 장비의 기록과 비교한다.

## 파일

| 파일 | 내용 |
| --- | --- |
| `measurement.py` | 분포 요약(nearest-rank 백분위수), 반복 측정, 측정 조건 수집, 기록 JSON 쓰기·검증해 읽기. Lab 3, 4도 쓴다 |
| `cpu_workloads.py` | 고정 입력 CPU 작업 3개를 반복 측정 |
| `test_measurement.py` | 단위 테스트 (합성 값) |

| 작업 | 하는 일 | 보려는 것 |
| --- | --- | --- |
| `sum_squares` | 0~199999의 제곱 합 | 인터프리터가 반복문을 실행하는 비용 |
| `sort_numbers` | 고정 시드 정수 10만 개 정렬 | 비교·메모리 이동 비용 |
| `table_lookup` | **처음 호출할 때만** 조회표(약 100만 항목)를 만들고 5만 번 조회 | 첫 실행이 왜 다른가 (warm-up) |

모든 작업은 입력이 고정되어 있어서 어느 장비에서나 **결과 해시**가 같아야 한다. 해시가 다르면 같은 작업을 잰 것이 아니다.

## 1단계: 본문 예시 다시 계산

```bash
python3 cpu_workloads.py lecture
```

본문 05절 표(24, 23, 25, 24, 48 ms)의 평균 28.8 ms, 중앙값(p50) 24 ms가 나오는지 확인한다. 값이 5개뿐이면 p95와 max가 같다: **p95를 말하려면 측정값이 충분히 많아야 한다.**

> 백분위수 계산법: 이 도구는 nearest-rank 방식(작은 값부터 정렬해 ceil(p/100 × n)번째 값)을 쓴다. NumPy 기본값처럼 값 사이를 보간하는 도구는 표본이 적을 때 조금 다른 값을 낸다. 두 장비를 비교할 때는 같은 도구로 계산한다.

## 2단계: 예측

| 질문 | 내 예측 |
| --- | --- |
| `table_lookup`의 첫 warm-up 측정값은 본 측정 p50의 몇 배일까? | |
| 30번 반복하면 p50과 평균 중 어느 쪽이 더 크게 나올까? 왜? | |
| 다른 프로그램을 실행하면서 재면 p50과 p95 중 무엇이 더 많이 변할까? | |

## 3단계: 반복 측정

```bash
python3 cpu_workloads.py run table_lookup --repetitions 30 --warm-up 3
python3 cpu_workloads.py run sort_numbers --repetitions 30 --warm-up 3
python3 cpu_workloads.py run sum_squares --repetitions 30 --warm-up 3
```

출력:

- `warm-up 측정값`: 본 측정에 넣지 않은 처음 실행들. `table_lookup`의 첫 값에는 조회표를 만드는 시간이 들어 있다.
- `n= mean= min= p50= p95= p99= max= stdev=`: 본 측정의 분포 요약 (ms)
- 히스토그램: 값이 한 덩어리인지, 느린 값이 따로 떨어져 있는지
- `측정 시작 시 조건`: CPU, 클록, 온도, governor. 읽지 못하면 `보고되지 않음`

`--warm-up 0`으로 `table_lookup`을 다시 재 보고 max와 평균이 어떻게 변하는지 본다.

## 4단계: 방해가 있을 때

다른 터미널에서 4차시 `sustained_load`를 실행한 채로(또는 웹 브라우저로 동영상을 재생한 채로) 3단계를 다시 잰다.

```bash
# 터미널 2 (4차시 Lab 4-B 안전 수칙을 따른다)
../../04-same-arm-different-performance/lab4-bottleneck-and-sustained/sustained_load 60 4
```

p50, p95, max 중 무엇이 가장 많이 변했는가? "한 번 잰 숫자"로 장비 순위를 매기면 어떤 일이 생기는가?

## 5단계: 측정 기록 남기기

Lab 4에서 비교할 기록을 만든다. 장비마다 실행한다.

```bash
# Raspberry Pi
python3 cpu_workloads.py run sort_numbers --repetitions 50 --warm-up 3 \
    --device-label pi4-team3 --output pi4-sort.json --cooling "방열판, 팬 없음"

# Jetson: 전력 모드를 먼저 읽어서 적는다 (바꾸지 않는다)
sudo nvpmodel -q
python3 cpu_workloads.py run sort_numbers --repetitions 50 --warm-up 3 \
    --device-label orin-team3 --output orin-sort.json --power-mode "<nvpmodel -q 결과>" --cooling "기본 팬"
```

`--device-label`에는 호스트 이름이나 이름을 쓰지 않는다. 기록 JSON을 열어 `environment`에 무엇이 들어갔는지 확인한다: 시리얼 번호, 호스트 이름, 사용자 이름은 들어가지 않는다.

## 해석 질문

1. `table_lookup`의 첫 측정은 왜 다른가? 실제 제품(모델 로딩, TensorRT 엔진 준비)에서는 무엇이 여기에 해당하는가?
2. 본문 05절처럼 느린 값 하나가 평균을 끌어올린 경우를 내 측정에서 찾았는가? 없다면 4단계에서는?
3. 측정 시작 시 클록·온도가 `보고되지 않음`이 아니라면, 두 장비의 값이 사양표의 클록과 같은가? (본문 02절)

## Windows PC에서

- `python3` 대신 `python`을 쓴다. 한글이 깨지면 `$env:PYTHONUTF8 = '1'`.
- 클록·온도·governor는 Linux 파일(`/sys/...`)에서 읽으므로 Windows에서는 `보고되지 않음`이다. 현재 클록은 1장 README의 "현재 클록 확인"으로 따로 읽어 worksheet에 적는다.
- 4단계의 배경 부하는 4차시 `sustained_load.exe`(MSYS2로 빌드)로 할 수 있다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 본문 05절 예시(평균 28.8, p50 24), nearest-rank 정의, 느린 값 하나가 평균만 움직이는지
- warm-up이 본 측정과 따로 기록되는지(모의 시계), 시계가 뒤로 가면 오류인지
- 기록 JSON 왕복, 깨진·과대·형식이 틀린 JSON 거부, 잘못된 `device_label` 거부
- 합성 `/proc/cpuinfo`의 `Serial` 값이 기록에 들어가지 않는지
