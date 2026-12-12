# Lab 4 — 최적화했다는 것을 증명하기

**본문 07, 15, 16, 17, 18절 · Python · 1시수 (worksheet 4~6번 포함)**

"더 빨라진 것 같다"는 증거가 아니다. 본문 16절의 다섯 단계 중 이 Lab은 **예측**(어느 구간을 얼마나 줄이면 전체가 얼마나 줄어드는가)과 **판정**(같은 조건에서 반복 측정해 정말 줄었는가)을 맡는다.

| 명령 | 하는 일 |
| --- | --- |
| `lecture` | 본문 07절(10% 개선의 차이), 15절(80%를 4배 → 2.5배), 18절(전처리 310 → 110 ms) 계산 |
| `predict --stage 이름=ms ... --speed-up 이름=배수` | 순차 처리 가정으로 개선 후 전체 시간 예측 |
| `verify before.json after.json [--predicted-speedup 배수]` | 개선 전·후 기록 판정 |

## verify 판정 규칙

1. **같은 일을 같은 조건에서 쟀는가.** 작업·입력·정밀도·실행 장치·측정 범위, 그리고 보드·CPU·OS·Python·governor·전력 모드·냉각이 같아야 한다. 코드 버전만 달라야 한다.
2. **결과가 같은가.** 결과 해시가 다르면 빨라진 것이 아니라 다른 계산이다. 성능을 비교하지 않는다(본문 17절).
3. **분포가 갈라졌는가.** 실습용 규칙이며 통계 검정이 아니다.

| 판정 | 조건 |
| --- | --- |
| 개선 확인 | 개선 후 p95 < 개선 전 p50 |
| 악화 | 개선 후 p50 > 개선 전 p95 |
| 판단 보류 | 그 밖 (두 분포가 겹친다) |
| 비교하지 않음 | 1, 2번을 통과하지 못함 |

## 1단계: 본문 계산

```bash
python3 optimization_check.py lecture
```

800 → 760 ms vs 800 → 791 ms, 2.50배, 500 → 300 ms가 나오는지 확인한다(모두 가상 수치).

## 2단계: 예측 먼저

Lab 2의 `baseline` 결과(구간별 mean)를 넣고, preprocess를 몇 배 줄이면 전체가 얼마나 빨라질지 예측한다. 배수는 Lab 2 `single-pass` 결과의 preprocess mean으로 계산한다(baseline mean ÷ single-pass mean).

```bash
python3 optimization_check.py predict \
    --stage capture=<ms> --stage preprocess=<ms> --stage inference=<ms> --stage alarm_decision=<ms> \
    --speed-up preprocess=<배수>
```

같은 표에 **inference만 2배** 빠르게 한 예측도 해 본다(`--speed-up inference=2`). 1단계 예측 표의 "inference를 2배 빠르게 하면?"과 비교한다.

## 3단계: 판정

Lab 2 6단계에서 만든 기록을 쓴다.

```bash
python3 optimization_check.py verify ../lab2-profile-the-pipeline/before.json ../lab2-profile-the-pipeline/after.json --predicted-speedup <2단계 예측>
python3 optimization_check.py verify ../lab2-profile-the-pipeline/before.json ../lab2-profile-the-pipeline/before-again.json
```

두 번째는 **같은 코드를 두 번** 잰 비교다. 판정이 "판단 보류"로 나오고 속도 향상이 1배 근처면, 측정 잡음이 어느 정도인지 알 수 있다. 개선 효과가 이 잡음보다 충분히 커야 개선을 주장할 수 있다.

## 4단계: 일부러 틀린 비교

판정 도구가 무엇을 막는지 확인한다. 각각 기록을 하나 더 만들어 `before.json`과 비교한다.

| 바꾼 것 | 만드는 방법 | 예상 판정 |
| --- | --- | --- |
| 냉각 조건 기록 | `run ... --cooling "팬 끔"` (설정을 실제로 바꾸지 않고 기록만 다르게) | |
| 측정 범위 | 5차시 Lab 3의 `-end_to_end.json` | |
| 결과 | 실습 도구로는 만들지 않는다. 단위 테스트 `test_changed_result_blocks_speedup_claim`을 읽고 판정을 적는다 | |

## 해석 질문

1. 예측 배수와 측정 배수가 달랐다면 왜인가? (예측은 "다른 구간 시간은 그대로"를 가정한다. 정말 그대로였는가?)
2. 본문 07절 예시에서 입력·디코드 10% 개선이 추론 10% 개선보다 더 가치 있을 수 있는 경우는? (구현 비용, 본문 07절 마지막 문단)
3. Lab 2의 변경은 본문 17절 표의 어떤 "잃을 수 있는 것"과도 관계없다. 왜 그렇게 말할 수 있는가? 반대로 "해상도 축소"로 같은 시간을 줄였다면 이 도구는 어떤 판정을 냈을까?

## Windows PC에서

`python3` 대신 `python`. 이 PC에서 Lab 2 기록(각 40프레임)으로 실행한 결과:

- `baseline` vs `single-pass`: **개선 확인**, p50 기준 30.22배 (13.890 → 0.460 ms). 구간 mean으로 예측한 배수는 약 28배였다.
- `baseline` vs `baseline`(다시 측정): **판단 보류**, p50 기준 0.99배, 주의 "코드 버전이 같다"

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 개선 확인 / 악화 / 판단 보류 / 경계(같은 분포) 판정
- 결과 해시·전력 모드·냉각·측정 범위·입력·정밀도가 다르면 비교하지 않고 배수도 계산하지 않음
- 본문 07·15·18절 수치, 암달의 법칙 경계값, 잘못된 예측 입력 거부
- 같은 코드 버전·warm-up 차이·적은 표본 주의, CLI 입력 오류와 없는 파일
