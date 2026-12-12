# Lab 4 — 두 숫자는 같은 질문에 대한 답인가

**본문 10, 11, 12, 14, 15, 17절 · Python · 1시수 (worksheet 4~6번 포함)**

Lab 1, 3에서 장비마다 측정 기록 JSON을 만들었다. 이 Lab에서는 두 기록을 나란히 놓기 **전에** 무엇이 같고 무엇이 다른지 확인한다. 본문 14절의 결론은 "공정함은 모든 조건을 똑같이 만드는 것이 아니라, 다른 조건을 숨기지 않고 질문에 맞게 해석하는 것"이었다. `fair_comparison.py`는 그 확인을 자동으로 해 준다.

| 명령 | 하는 일 |
| --- | --- |
| `compare A.json B.json` | 작업 조건·환경 차이 표, **비교 종류 판정**, 분포 나란히 보기, FPS/W |
| `table A.json B.json …` | 본문 15절 형식의 비교표 (Markdown). 기록이 없는 칸은 `미측정` |
| `lecture-efficiency` | 본문 12절 가상 예시 FPS/W 계산 |

## 비교 종류 판정 (본문 10절)

| 두 기록의 차이 | 판정 | 의미 |
| --- | --- | --- |
| 작업 이름·코드 버전·입력이 다름 | 비교할 수 없음 | 다른 일을 쟀다 |
| 측정 범위가 다름 (`inference_only` vs `end_to_end`) | 비교할 수 없음 | 본문 16절: 추론 엔진 속도 ≠ 제품 반응 속도 |
| 정밀도 또는 실행 장치가 다름 (FP32 CPU vs INT8 GPU) | 제품 솔루션 비교 ② | 유효한 비교지만 정확도·전력을 함께 보고해야 한다 |
| 같은 작업·정밀도인데 결과 해시가 다름 | 비교할 수 없음 | 코드나 입력이 실제로는 다르다 |
| 위 차이가 없음 | 하드웨어·실행 환경 비교 ① | OS, 전력 모드, 냉각 등 환경 차이는 함께 적는다 |

**FPS/W**는 두 기록 모두 같은 `power.scope`로 잰 전력과 처리량이 있을 때만 계산한다. 이 도구는 TOPS, 코어 수, 사양표 클록을 입력으로 받지 않는다.

## 1단계: 본문 예시

```bash
python3 fair_comparison.py lecture-efficiency
```

장치 A(20 FPS, 10 W) 2.0 FPS/W, 장치 B(30 FPS, 20 W) 1.5 FPS/W와 프레임당 에너지(J = W × s, 한 프레임에 1/FPS 초)를 확인한다. 가상 값이다.

## 2단계: 한 장비에서 판정 연습

장비가 하나뿐이어도 판정 규칙을 확인할 수 있다. Lab 1, 3에서 만든 파일로 실행해 보고 판정을 예측과 비교한다.

| 비교 | 내 예측 판정 | 도구 판정 |
| --- | --- | --- |
| `sort_numbers` 기록 두 개 (한쪽은 `--warm-up 0`) | | |
| `sort_numbers` vs `sum_squares` | | |
| Lab 3의 `-end_to_end.json` vs `-inference_only.json` | | |

```bash
cd ../lab1-measure-distribution
python3 cpu_workloads.py run sort_numbers --warm-up 3 --device-label run-warm --output warm-sort.json
python3 cpu_workloads.py run sort_numbers --warm-up 0 --device-label run-cold --output cold-sort.json
python3 cpu_workloads.py run sum_squares --device-label run-squares --output squares.json
cd ../lab4-fair-comparison
python3 fair_comparison.py compare ../lab1-measure-distribution/warm-sort.json ../lab1-measure-distribution/cold-sort.json
python3 fair_comparison.py compare ../lab1-measure-distribution/warm-sort.json ../lab1-measure-distribution/squares.json
```

## 3단계: 두 장비 비교

Raspberry Pi와 Jetson의 기록을 한 컴퓨터에 모은다(USB 메모리, `scp` 등). **다른 팀에게 받은 파일도 그대로 믿지 않는다**: 도구는 5 MB가 넘거나 형식이 틀린 파일을 거부한다.

```bash
python3 fair_comparison.py compare pi4-sort.json orin-sort.json
python3 fair_comparison.py compare pi4-pipeline-end_to_end.json orin-pipeline-end_to_end.json
python3 fair_comparison.py table pi4-sort.json orin-sort.json \
    pi4-pipeline-end_to_end.json orin-pipeline-end_to_end.json \
    pi4-pipeline-inference_only.json orin-pipeline-inference_only.json > comparison-table.md
```

`compare` 출력에서 확인한다.

- 판정과 그 이유
- `[다름]`으로 표시된 작업 조건
- 환경 차이: 보드, CPU, OS, Python, 전력 모드, 냉각, 시작 클록·온도
- 주의: warm-up 횟수 차이, 기록되지 않은 전력 모드·냉각, 측정값 20개 미만
- p50·p95 비율 (비교할 수 없는 기록이면 계산하지 않는다)
- FPS/W 또는 계산하지 않은 이유

## 4단계: 일부러 불공정하게

한쪽 장비에서만 조건을 바꿔 기록을 하나 더 만들고 판정이 어떻게 바뀌는지 본다.

- Lab 3을 `--inference-repeat 1`로 실행한 기록 vs `--inference-repeat 8` 기록
- 한쪽만 전력을 `module_sensor`로, 다른 쪽은 `board_input`으로 넣은 기록 (FPS/W를 비교하지 않는지 확인)

## 해석 질문

1. `table`의 `미측정` 칸을 채울 방법은 무엇인가? 사양표에서 가져오면 왜 안 되는가? (본문 15절)
2. 두 장비 `sort_numbers`의 p50 비율과 4차시에 확인한 클록·코어 차이를 비교한다. 비율이 클록 비율과 같은가? 다르다면 왜?
3. Jetson에서 GPU·INT8로 추론한 기록과 Pi에서 CPU·FP32로 추론한 기록을 비교하면 판정은? 이 비교로 답할 수 있는 질문과 답할 수 없는 질문을 하나씩 적는다.

## Windows PC에서

`python3` 대신 `python`을 쓴다. 한글이 깨지면 `$env:PYTHONUTF8 = '1'`. 이 PC에서 Lab 1, 3 기록으로 실행해 다음을 확인했다.

- warm-up 3과 0의 `sort_numbers` 기록: **하드웨어·실행 환경 비교** 판정, 주의에 `warm-up 횟수가 다르다 (3 vs 0)`
- Lab 3의 `end_to_end` vs `inference_only`: **비교할 수 없음**, 이유는 `측정 범위가 다르다`
- `table`: 측정하지 않은 칸과 `최대 메모리 사용량`·`지속 처리량` 행이 모두 `미측정`으로 남음

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 판정 규칙 네 가지와 주의 항목
- 본문 12절 예시, 같은 전력 범위에서만 FPS/W 비교, 전력·처리량이 없으면 계산하지 않음
- 비교할 수 없는 기록은 비율을 계산하지 않음, 비교표는 측정한 칸만 채우고 중복 칸은 거부
- 깨진 파일·없는 파일·너무 많은 파일 거부
