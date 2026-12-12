# Lab 2 — 경보가 늦다. 어디가 느린가?

**본문 03, 07, 08, 09, 16, 18절 · Python · 1시수**

본문 18절 시나리오를 작게 만든 **위험 구역 경보 파이프라인**이다. 처음 개발자는 "AI 모델이 느리다"고 생각했다. 이 Lab에서는 추측 대신 **벤치마크 → 프로파일링 → 가설 → 한 가지 변경 → 재측정** 순서로 원인을 찾는다.

```
capture (프레임 복사) → preprocess (32x32 흑백) → inference (대체 계산) → alarm_decision (위험 클래스면 경보)
```

- 프레임은 320×240 RGB **합성 데이터**이고, inference는 **실제 AI 모델이 아닌 대체 계산**(완전연결층 하나)이다.
- preprocess에는 두 구현이 있다. `baseline`이 기본이고, `single-pass`는 이 Lab의 5단계에서 쓴다. **코드를 먼저 읽지 말고** 측정으로 찾아본다.
- 모든 명령은 같은 입력에 대한 **결과 해시**를 출력한다. 구현을 바꿔도 해시가 같아야 한다.

## 1단계: 예측

| 질문 | 내 예측 |
| --- | --- |
| 네 구간 중 가장 오래 걸리는 구간은? | |
| inference를 2배 빠르게 하면 프레임 전체는 몇 배 빨라질까? | |
| cProfile을 켜면 실행 시간이 얼마나 늘어날까? | |

## 2단계: 벤치마크 (얼마나 느린가, 어디가 큰가)

```bash
python3 alarm_pipeline.py run --frames 60
```

구간별 p50, p95, mean, **비중**(구간 mean ÷ 구간 mean 합)이 나온다. 가장 비중이 큰 구간이 이 작업의 병목 후보다.

## 3단계: 계측 기반 프로파일링 (cProfile)

```bash
python3 alarm_pipeline.py profile --frames 20
```

`cumtime 순`과 `tottime 순` 두 표를 본다.

| 항목 | 의미 (본문 09절) |
| --- | --- |
| `ncalls` | 호출 횟수. 한 프레임에 몇 번 불리는지 계산해 본다 |
| `tottime` | 그 함수 자체에서 쓴 시간 (부른 함수 제외) |
| `cumtime` | 그 함수와 그 함수가 부른 함수 전체 |

- `run_frames`의 cumtime과 그 아래 함수들의 cumtime을 **더하면** 전체 시간보다 커진다. 왜인가?
- 마지막 줄의 "프로파일러 없이 / cProfile을 켜고" 시간 비율을 적는다. 함수 호출이 많을수록 계측 부담이 크다. **cProfile 아래에서 잰 시간으로 최종 성능을 비교하지 않는다.**

> 표준 명령 `python3 -m cProfile -s cumulative alarm_pipeline.py run --frames 20`으로도 같은 정보를 볼 수 있다(본문 09절 형식). 이때는 시작 비용(import 등)까지 함께 나온다.

## 4단계: 샘플링 기반 프로파일링 (글자 Flame Graph)

```bash
python3 alarm_pipeline.py sample --frames 200
```

`stack_sampler.py`가 일정 간격으로 호출 스택을 들여다보고 같은 경로가 관찰된 횟수를 센다. 출력은 Flame Graph를 옆으로 눕힌 모양이다: **들여쓰기 = 호출 깊이, 막대 길이 = 표본 비율**(본문 08절: 높이는 시간이 아니다).

- 첫 줄의 "요청한 간격"과 "실제 평균 간격"을 비교한다. 샘플러 스레드도 파이썬 GIL을 얻어야 스택을 볼 수 있어서, 요청보다 드물게 표본을 얻는다.
- cProfile과 비중이 같은 순서로 나오는가? 표본 수가 적을 때 2% 미만 구간은 숨겨지거나 놓친다(샘플링의 한계).
- 이 샘플러는 **경과 시간 샘플러**라 잠자는 함수도 센다(Lab 1 `sleep_wait`로 확인 가능). Linux `perf record` 같은 CPU 샘플러는 기다리는 시간을 보여 주지 않을 수 있다.

## 5단계: 가설 → 한 가지 변경 → 재측정

3·4단계 결과로 **가설을 한 문장으로** 적는다(예: "preprocess가 ○○를 해서 느리다"). 그다음 `alarm_pipeline.py`의 `preprocess_baseline`과 `preprocess_single_pass`를 읽고 가설이 맞는지 확인한다.

```bash
python3 alarm_pipeline.py run --frames 60 --variant single-pass
```

- 결과 해시가 2단계와 같은가? (같지 않으면 최적화가 아니다)
- 구간 비중이 어떻게 바뀌었는가? **새 병목은 어디인가?**

## 6단계: 기록 남기기 (Lab 4에서 판정)

```bash
python3 alarm_pipeline.py run --frames 60 --device-label pi4-team3 --output before.json
python3 alarm_pipeline.py run --frames 60 --device-label pi4-team3 --output before-again.json
python3 alarm_pipeline.py run --frames 60 --variant single-pass --device-label pi4-team3 --output after.json
```

기록에는 프레임 전체 시간(capture부터 alarm_decision까지) 분포와 코드 버전(`baseline`/`single-pass`), 결과 해시가 들어간다. 기록 형식은 5차시 Lab 1과 같다.

## 해석 질문

1. "AI 모델이 느리다"는 처음 가정은 이 파이프라인에서 맞았는가? 측정값으로 답한다.
2. `baseline` preprocess가 한 프레임에 `to_grayscale`을 몇 번 부르는가? 실제로 쓰이는 값은 몇 개인가?
3. 최적화 후 가장 큰 구간이 된 곳을 또 줄인다면 전체는 최대 몇 배까지 빨라질 수 있을까? (Lab 4 `predict`)
4. 실제 카메라 시스템이라면 preprocess를 바꿀 때 무엇을 추가로 확인해야 하는가? (본문 17절: 해상도를 줄이는 "최적화"와 이 Lab의 변경은 무엇이 다른가)

## Windows PC에서

`python3` 대신 `python`. 이 PC(Ryzen 7 9800X3D, Python 3.12)에서 실제로 측정한 결과:

| 측정 | baseline | single-pass |
| --- | --- | --- |
| 프레임 p50 | 약 14 ms | 약 0.47 ms |
| preprocess 비중 | 97.7% | 40.9% (inference 약 58%가 새 병목) |
| 결과 해시 | 같음 | 같음 |
| cProfile 부담 (`profile --frames 10`) | 1.8배 | |
| 샘플링 실제 평균 간격 (요청 2 ms) | 약 29 ms | |

샘플링 간격이 요청보다 훨씬 긴 것은 GIL과 함께 Windows의 대기 해상도(5차시 Lab 2) 영향이다. Linux 장비에서는 다르게 나올 수 있으니 직접 적는다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 두 preprocess 구현이 기준 프레임 4개에서 **같은 특징값**을 내고 결과 해시가 같은지
- 모의 시계로 구간별 시간이 정확히 나뉘는지, 경보 판정, 잘못된 프레임 크기 거부
- cProfile 보고서에 함수가 나오는지, 기록 JSON(버전·해시·측정 범위)
- 샘플러: 스택 순서, 글자 Flame Graph의 비율·생략·시작 함수 자르기, 잠자는 스레드도 관찰, 잘못된 사용 거부
