# Lab 1 · 캐시 시뮬레이터로 히트와 미스 추적하기

**핵심 질문: 캐시는 어떤 규칙으로 "있다/없다"를 판정하고, 무엇을 내보내는가?**

[`cache_simulator.py`](cache_simulator.py)는 주소를 하나씩 받아 캐시 히트/미스를 판정하는 교육용 모델이다. 실제 CPU 캐시와 같은 규칙이라고 보장하지 않는다(본문 10절 마지막 문단). 대신 본문의 표와 계산을 **직접 손으로 예측하고 기계로 확인**할 수 있다.

| 본문 개념 | 코드에서 찾을 곳 |
| --- | --- |
| 캐시 라인 (05절) | `CacheGeometry.line_number_of()` — 주소 ÷ 라인 크기 |
| 세트, 결합도 (10절) | `CacheGeometry.set_number_of()`, `way_count` |
| LRU 교체 (10절) | `SetAssociativeLruCache.access_line()` |
| 최초 접근·용량·충돌 미스 (10절) | `CacheSimulator.access()` |
| 히트율, 평균 접근 시간 (04절, 11절) | `CacheStatistics.hit_rate`, `average_access_time_ns()` |
| 행 방향·열 방향 순회 (09절) | `matrix_traversal_addresses()` |

## 1단계 · 본문 10절 표를 손으로 → 기계로 (worksheet 1번)

worksheet의 빈 표를 **먼저 손으로** 채운다(2칸 캐시, LRU, `A → B → A → C → B`). 그다음 실행해 비교한다.

```bash
python3 cache_simulator.py lecture
```

- 출력의 "요청 후 캐시" 열은 **오래된 것 → 최근 것** 순서다. 3번째 요청 뒤 `B, A`가 되는 이유는?
- 5번째 요청 B는 "용량 미스"로 분류된다. 한 번 들어왔던 B가 왜 미스인가?

## 2단계 · 캐시 라인: 이웃 주소는 공짜로 따라온다 (본문 05절)

`python3` 대화형 셸에서:

```python
from cache_simulator import CacheSimulator, EXAMPLE_L1_GEOMETRY
simulator = CacheSimulator(EXAMPLE_L1_GEOMETRY)      # 32 KiB, 64 B 라인, 8 way
for address in (0x1018, 0x1019, 0x103F, 0x1040):
    record = simulator.access(address)
    print(hex(address), record.line_number, record.outcome.value)
```

실행 전에 각 주소가 히트인지 미스인지 예측한다. `0x103F`와 `0x1040`은 1바이트 차이인데 결과가 왜 다른가?

## 3단계 · 충돌 미스: 자리가 남아도 쫓겨난다

```bash
python3 cache_simulator.py conflict
```

라인 2개짜리 캐시인데 A와 B 두 개만 번갈아 읽어도 모두 미스다. 출력의 "세트" 열을 보고 이유를 설명한다. 같은 용량이라도 **어디에 놓일 수 있는가**(배치 규칙)가 성능을 바꾼다.

## 4단계 · 행 방향 vs 열 방향 (본문 09절)

```bash
python3 cache_simulator.py matrix                       # 32, 64, 128, 256
python3 cache_simulator.py matrix --sizes 128 129       # 한 칸 차이
```

실행 전에 예측한다.

- 행 방향 히트율은 행렬 크기와 상관없이 일정할까? 그 값은? (힌트: int32 4 B, 라인 64 B)
- 열 방향은 어떤 크기부터 나빠질까?

실행 후 확인한다.

- 128×128 열 방향의 미스는 대부분 **어떤 종류**인가? 행렬 전체(64 KiB)는 캐시(32 KiB)보다 크지만, 한 열이 쓰는 라인 128개(8 KiB)는 캐시보다 작다. 그런데도 왜 미스가 나는가?
  - 힌트: 한 행은 512 B = 8라인이다. 같은 열의 원소들은 라인 번호가 8씩 차이 나고, 세트 번호는 라인 번호 % 64다. 세트 64개 중 **몇 개만** 쓰이는가?
- 129×129에서는 왜 해결되는가? 행 길이가 2의 거듭제곱이 아니게 되면 세트 번호가 어떻게 바뀌는가?
- 이 예측은 **Lab 3에서 실제 하드웨어로 검증**한다.

## 5단계 · 히트율 몇 %p의 무게 (본문 11절)

```bash
python3 cache_simulator.py average
python3 cache_simulator.py average --hit-rates 0.99 0.95 0.90 --miss-ns 100
```

- 본문의 3.45 ns / 5.90 ns가 나오는지 확인한다.
- 미스 비용을 100 ns로 올리면 95%와 90%의 차이는 어떻게 되는가? Lab 2에서 측정할 실제 RAM 지연과 비교해 본다.

## 확장 과제 (선택)

- `--ways 1`(직접 사상)과 `--ways 64 --sets 1`(완전 결합, 같은 32 KiB)로 `matrix --sizes 128`을 실행해 충돌 미스가 어떻게 바뀌는지 비교한다.
- 교체 정책을 FIFO로 바꾸려면 `access_line()`에서 무엇을 지우면 될까? 바꾼 뒤 테스트를 실행하면 어떤 테스트가 실패하는가? 왜 그 테스트가 실패해야 맞는가? (실험 후 원래대로 되돌린다)

## 검증

차시 폴더(`03-why-cache-exists`)에서:

```bash
python3 -m unittest discover -s lab1-cache-simulator -v
```

테스트는 본문 10절 표, 캐시 라인 이웃 히트, 세 가지 미스 분류, 행/열 순회 주소, 패딩 효과, 본문 11절 계산, 잘못된 설정 거부를 검증한다.
