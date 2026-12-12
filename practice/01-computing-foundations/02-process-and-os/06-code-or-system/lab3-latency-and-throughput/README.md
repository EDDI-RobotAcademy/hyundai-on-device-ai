# Lab 3 — FPS가 높아도 늦을 수 있다

**본문 15, 16, 21절 · Python · 1시수**

## 1단계: 본문 표 다시 계산 (본문 16절)

```bash
python3 pipeline_latency.py lecture
```

100 ms → 74 ms(26% 감소)는 모듈 1 · 6차시의 암달의 법칙과 같은 계산이다. 이번에는 아래 줄들에 집중한다. 같은 단계 시간인데 **처리 방식만 바꾸면** FPS와 지연이 어떻게 갈리는가?

| 처리 방식 | 예측 FPS | 예측 지연 p50 | 관찰 FPS | 관찰 p50 | 버린 프레임 |
| --- | --- | --- | --- | --- | --- |
| 순차 (한 루프) | | | | | |
| 단계 병렬, 동시 2프레임 | | | | | |
| 단계 병렬, 동시 16프레임 | | | | | |

모형의 가정은 `pipeline_latency.py` 맨 위에 있다. 단계마다 담당 자원(카메라, CPU, 가속기, 네트워크)이 따로 있어서 서로 다른 프레임을 동시에 처리할 수 있다. 파이프라인 안의 프레임 수가 한도를 넘으면 새 프레임을 버린다.

생각할 것:
- 단계 병렬은 처리량을 가장 긴 단계(52 ms → 19.2 FPS)까지 올린다. 하지만 한 프레임의 지연은 다섯 단계 합 100 ms보다 짧아질 수 없다.
- 카메라(30 FPS)가 가장 긴 단계보다 빠르면 프레임이 쌓인다. 쌓아 둘 자리가 많을수록 버림은 줄지만 **줄 서서 기다린 시간**이 지연에 더해진다. 동시 16프레임은 FPS가 같은데 지연이 800 ms를 넘는다.

## 2단계: 가끔 느린 프레임 (본문 15절)

20프레임마다 한 번 추론이 250 ms 걸린다고 하자.

```bash
python3 pipeline_latency.py simulate --mode sequential --spike-every 20
python3 pipeline_latency.py simulate --mode pipelined --spike-every 20
python3 pipeline_latency.py simulate --mode pipelined --spike-every 20 --max-in-flight 2
```

평균, p50, p95, max를 비교한다. p50은 거의 그대로인데 평균, p95, max가 움직인다. 순차 처리에서는 느린 프레임 자신만 늦다(p50 100 ms, p95·max 298 ms). 단계 병렬에서는 느린 한 프레임 뒤의 프레임들도 추론 단계 앞에 줄을 서서 함께 늦어진다. **느린 한 번이 뒤의 몇 프레임까지 늦게 만드는가**와, 완료된 프레임 중 몇 %가 느렸기에 p95에 보였는지 적는다(nearest-rank: 5% 넘게 느려야 p95에 보인다).

## 3단계: 계산과 실제 시간 비교

```bash
python3 pipeline_latency.py measure
python3 pipeline_latency.py measure --max-in-flight 16
python3 pipeline_latency.py measure --mode sequential
```

`measure`는 단계마다 스레드를 하나 두고 `time.sleep`으로 단계 시간을 흉내 낸다. 장비의 sleep 정밀도와 스케줄링이 결과에 섞인다. simulate와 measure가 얼마나 같은가?

순차 모드는 특별하다. 100 ms 처리는 카메라 간격 33.3 ms의 정확히 3배다. 계산에서는 처리가 끝나는 순간 다음 프레임이 도착해 바로 받는다. 실제로는 처리가 몇 ms라도 늦으면 그 프레임을 놓치고 한 간격을 더 기다린다. 10 FPS가 7.5 FPS로 떨어진다. **처리 시간이 카메라 간격의 배수 근처면 아주 작은 지연이 FPS를 크게 바꾼다.** `--inference-ms 45`처럼 여유를 주면 어떻게 되는가?

## 4단계: 같은 조건에서 비교 (본문 21절)

"추론을 52 → 40 ms로 줄이면 좋아지는가?"를 같은 조건에서 비교한다. 카메라 FPS, 프레임 수, 동시 프레임 한도, 스파이크 설정을 바꾸지 않고 `--inference-ms`만 바꾼다.

```bash
python3 pipeline_latency.py simulate --inference-ms 52 --max-in-flight 4
python3 pipeline_latency.py simulate --inference-ms 40 --max-in-flight 4
python3 pipeline_latency.py simulate --inference-ms 40 --max-in-flight 4 --camera-fps 15   # 조건을 바꾸면?
```

마지막 줄의 결과를 앞 두 줄과 비교하면 왜 안 되는지 적는다.

## 해석 질문

1. "우리 시스템은 19 FPS라서 실시간이다"라는 주장에 어떤 숫자를 더 요구하겠는가?
2. 사용자가 "화면이 한 박자 늦다"고 한다. FPS는 충분하다. 1단계 결과 중 어떤 설정이 이 증상을 만들까? 무엇을 바꾸겠는가?
3. 평균 지연만 보고하는 보고서에서 2단계의 스파이크는 어떻게 보이는가?

## Windows PC에서

`python3` 대신 `python`. simulate는 계산이라 장비와 무관하게 같다. measure는 이 PC에서:

| 구성 | simulate FPS / p50 / p95 | measure FPS / p50 / p95 |
| --- | --- | --- |
| 단계 병렬, 동시 4, 60프레임 | 18.8 / 189.3 / 205.3 ms | 18.7 / 190.0 / 207.8 ms |
| 단계 병렬, 동시 16, 60프레임 | 18.9 / 566.7 / 828.0 ms | 18.8 / 575.4 / 828.7 ms |
| 순차, 60프레임 | 10.0 / 100.0 / 100.0 ms | **7.6** / 100.3 / 100.6 ms |

순차 모드의 0.3 ms 늦음이 FPS를 10에서 7.6으로 떨어뜨렸다(3단계 설명). 장비에서는 결과가 다를 수 있으니 직접 적는다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- nearest-rank 백분위수: 20개 중 1개가 느리면 p95에 보이지 않고, 2개면 보인다
- 스파이크 프레임 생성, 순차 = 단계 합치기
- 본문 표: 순차 100 ms·10 FPS, 단계 병렬 처리량 = 가장 긴 단계(19.2 FPS), 동시 프레임이 많으면 지연 3배 이상·버림 감소
- 카메라가 병목보다 느리면 버림 0, 지연 = 단계 합
- 두 단계 두 프레임의 완료 시각을 손으로 계산한 값과 일치(40, 70 ms)
- **실제 스레드:** 경계가 맞아떨어지지 않는 구성에서 measure가 simulate와 처리량 15%, p50 20 ms 안
- `lecture` 출력(100 → 74 ms, 26%, 19.2 FPS), 인자 범위
