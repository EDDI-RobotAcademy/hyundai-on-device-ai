# Lab 3 — 추론 시간과 입력→결과 전체 시간

**본문 06, 07, 08, 13, 16절 · Python · 1시수**

본문 07절의 표는 각 구간 시간을 더해 70 ms를 얻었다. 그러나 실제 시스템에는 **기다리는 시간**이 있고, 처리가 늦으면 **프레임을 버린다**. 이 Lab은 가상 카메라와 5단계 파이프라인으로 구간별 시간, E2E 지연, 처리량, 버린 프레임을 함께 잰다.

```
가상 카메라 (정해진 FPS로 프레임 도착)
  → capture (프레임 복사) → preprocess (32x32 흑백) → inference (대체 계산) → postprocess → transmit (JSON+압축)
```

- **inference는 실제 AI 모델이 아니다.** 고정 가중치의 완전연결층 하나를 `--inference-repeat`번 계산하는 대체 계산이다. 반복 횟수를 늘리면 "더 무거운 모델"처럼 느려진다. 실제 모델과 GPU 추론은 3장에서 다룬다.
- transmit은 네트워크로 보내지 않고 보낼 데이터를 만드는 데까지만 잰다.
- 처리 정책은 **가장 최근 프레임**: 처리하는 동안 도착한 프레임 중 마지막 것만 처리하고 나머지는 버린다.
- **E2E 지연** = 전송 준비가 끝난 시각 − 그 프레임이 카메라에 **도착한** 시각. 처리를 기다린 시간이 포함된다.

## 1단계: 예측

| 질문 | 내 예측 |
| --- | --- |
| `--camera-fps 30`, 처리에 약 1 ms가 걸리면 처리량은 몇 FPS일까? 1000 FPS일까? | |
| 처리에 약 27 ms가 걸리고 카메라가 60 FPS면 처리량은? E2E p50은 27 ms보다 클까 작을까? | |
| 구간별 p95를 모두 더한 값과 E2E p95는 같을까? | |

## 2단계: 기본 실행

```bash
python3 pipeline_benchmark.py --camera-fps 30 --duration 20
```

구간별 p50/p95/max/mean과 E2E, 처리한·버린 프레임 수, 처리량, 5초 구간별 처리량이 나온다. 맨 위 **결과 해시**는 고정 입력 8프레임의 대체 추론 결과다. 두 장비에서 같아야 한다.

## 3단계: 추론을 무겁게

`--inference-repeat`를 늘려 가며 추론 구간이 프레임 간격(30 FPS → 33.3 ms)을 넘는 지점을 찾는다.

```bash
python3 pipeline_benchmark.py --camera-fps 30 --duration 20 --inference-repeat 8
python3 pipeline_benchmark.py --camera-fps 30 --duration 20 --inference-repeat 20
python3 pipeline_benchmark.py --camera-fps 60 --duration 20 --inference-repeat 20
```

| 카메라 FPS | repeat | inference p50 | E2E p50 | E2E p95 | 처리량 FPS | 버린 비율 |
| --- | --- | --- | --- | --- | --- | --- |
| 30 | 1 | | | | | |
| 30 | 8 | | | | | |
| 30 | 20 | | | | | |
| 60 | 20 | | | | | |

## 4단계: 기록 남기기

장비마다 **같은 인자**로 실행해 기록을 만든다. 한 번 실행하면 두 파일이 생긴다: `-end_to_end.json`(E2E 지연, 처리량, 전력)과 `-inference_only.json`(추론 구간만).

```bash
python3 pipeline_benchmark.py --camera-fps 30 --duration 60 --inference-repeat 8 \
    --device-label pi4-team3 --output-prefix pi4-pipeline --cooling "방열판"
```

전력계가 있다면 측정하는 60초 동안의 평균 전력을 읽어 **범위와 방법을 함께** 넣는다. 셋 중 하나라도 빠지면 거부된다.

```bash
    --power-watts 6.4 --power-scope board_input --power-method "USB-C 전력계 (보드 입력)"
```

| `--power-scope` | 의미 (본문 12절) |
| --- | --- |
| `module_sensor` | 모듈 내부 센서가 보고한 값 (예: Jetson `tegrastats`의 입력 전력 항목) |
| `board_input` | 보드 전원 입력을 외부 계측기로 잰 값 |
| `system_total` | 카메라·USB 장치 등을 포함한 시스템 전체 |

위 `6.4`는 명령 형식을 보여 주는 자리 표시 값이다. **측정하지 않았다면 전력 옵션을 빼고 실행한다.** 사양표의 전원 어댑터 용량이나 전력 모드 이름(예: "15W 모드")은 측정한 전력이 아니다.

## 해석 질문

1. 2단계에서 처리에 1 ms밖에 안 걸리는데 처리량이 카메라 FPS를 넘지 않은 이유는? "20 ms면 50 FPS"(본문 06절)가 성립하려면 무엇이 필요한가?
2. 3단계 60 FPS에서 E2E p50이 inference p50보다 얼마나 컸는가? 그 차이는 어느 구간에서 생겼는가? (힌트: 표에 없는 구간)
3. "추론 시간만 잰 기록"과 "E2E 기록" 중 사용자가 경험하는 것은 무엇인가? 두 기록을 Lab 4로 비교하면 어떤 판정이 나오는가?
4. 5초 구간별 처리량이 시간이 지나며 떨어졌는가? 그렇다면 그때의 온도·클록은? (본문 13절, 4차시 Lab 4-B)

## Windows PC에서

`python3` 대신 `python`을 쓴다. 이 PC(Ryzen 7 9800X3D, Python 3.12)에서 실제로 측정한 결과:

| 카메라 FPS | repeat | inference p50 | E2E p50 | E2E p95 | 처리량 | 버린 프레임 |
| --- | --- | --- | --- | --- | --- | --- |
| 30 | 1 | 0.68 ms | 1.27 ms | 1.82 ms | 30.0 FPS | 0% |
| 30 | 50 | 26.5 ms | 27.0 ms | 27.9 ms | 30.0 FPS | 0% |
| 60 | 50 | 26.4 ms | 34.7 ms | 42.5 ms | 37.5 FPS | 37.3% |

마지막 줄에서 처리는 약 27 ms인데 E2E p50은 약 35 ms다. 처리 중에 도착한 프레임은 다음 처리 차례까지 **기다린다**. 장비마다 같은 `--inference-repeat`라도 추론 시간이 다르므로, 장비에서 3단계 표를 직접 채운다. `--duration 10`의 10초 측정은 장시간 지속 성능을 말해 주지 않는다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 가장 최근 프레임 정책: 아직 도착 안 함 → 대기, 하나 도착 → 버림 0, 여러 개 도착 → 마지막만 처리하고 나머지는 버림
- 모의 시계에서 처리가 프레임 간격보다 길면 프레임을 버리고, **모든 프레임의 E2E ≥ 구간 합**
- 전처리 크기·범위, 대체 추론의 반복이 결과를 바꾸지 않음, 결과 해시의 재현성
- 기록 두 개(end_to_end, inference_only)의 해시가 같고 처리량·전력은 end_to_end에만 있음
- 전력 값만 있고 범위·방법이 없으면 거부, 범위 밖 인자 거부
