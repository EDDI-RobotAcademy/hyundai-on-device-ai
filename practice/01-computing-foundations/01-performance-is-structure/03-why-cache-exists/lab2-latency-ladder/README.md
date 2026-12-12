# Lab 2 · 지연의 계단: L1 → L2 → L3 → RAM

**핵심 질문: 데이터가 캐시에 없으면 CPU는 실제로 얼마나 기다리는가?**

본문 11절의 1 ns / 50 ns는 가상의 숫자였다. 이번에는 **내 장비의 실제 값**을 잰다.

## 1단계 · 내 장비의 캐시 구조 확인

```bash
lscpu -C                                                       # 캐시 단계별 크기, way, 라인 크기 (util-linux 2.34+)
grep . /sys/devices/system/cpu/cpu0/cache/index*/level \
       /sys/devices/system/cpu/cpu0/cache/index*/type \
       /sys/devices/system/cpu/cpu0/cache/index*/size \
       /sys/devices/system/cpu/cpu0/cache/index*/coherency_line_size \
       /sys/devices/system/cpu/cpu0/cache/index*/shared_cpu_list
```

**Windows에서는** 같은 정보를 Windows API로 읽는 도구를 쓴다.

```powershell
python windows_cache_info.py
```

| 열 | 의미 | Linux에서 대응하는 값 |
| --- | --- | --- |
| `ONE-SIZE` / `ALL-SIZE` | 캐시 하나의 크기 / 같은 캐시를 모두 합한 크기 | `lscpu -C`의 `ONE-SIZE` / `ALL-SIZE` |
| `WAYS`, `SETS`, `LINE` | 세트당 라인 수, 세트 수(= 크기 ÷ (way × 라인)), 라인 크기 | `WAYS`, `SETS`, `coherency_line_size` |
| `SHARED-BY` | 캐시 하나를 함께 쓰는 논리 CPU 수 | `shared_cpu_list`의 CPU 개수 |

`Get-CimInstance Win32_CacheMemory`는 L1 명령어·데이터 캐시를 하나로 합쳐 보여 주고 라인 크기도 비어 있을 수 있어 이 실습에 쓰지 않는다. `WAYS`, `SETS`, `LINE`은 Lab 1 시뮬레이터의 `--ways`, `--sets`, `--line-size`에 그대로 넣을 수 있다.

worksheet 2번 표에 단계(L1d, L1i, L2, L3)별 **크기, 라인 크기, 공유하는 CPU 목록**을 적는다. 값이 보이지 않는 항목은 "표시 안 됨"으로 적는다(지어내지 않는다).

- L1이 명령어(Instruction)와 데이터(Data)로 나뉘어 있는가? (본문 03절)
- L2, L3는 코어 하나 전용인가, 여러 코어가 공유하는가? (`shared_cpu_list`)
- 장비에 따라 L3가 없을 수도 있다. 그렇다면 L2 다음은 무엇인가?

## 2단계 · 예측

1단계 결과를 보고, 버퍼 크기 4 KiB ~ 64 MiB 중 **어느 크기에서 지연이 뛸지** 예측해 worksheet에 적는다.

## 3단계 · 측정

```bash
make
./memory_latency                          # 4 KiB ~ 64 MiB, 2배씩 (크기마다 진행 상황이 출력된다)
./memory_latency 24 40 48 64 96 128       # 경계 근처를 자세히 (KiB)
```

[`memory_latency.c`](memory_latency.c)는 크기마다 두 가지를 잰다.

| 측정 | 방법 | 무엇이 드러나는가 |
| --- | --- | --- |
| `latency_ns` | **포인터 추적**: 버퍼의 캐시 라인들을 무작위 순서의 고리로 잇고, 읽은 값을 다음 주소로 쓰며 따라간다 | 앞 읽기가 끝나야 다음 주소를 알 수 있으므로 **한 번 기다리는 시간(지연)** 이 그대로 보인다 |
| `read_GB/s` | 같은 버퍼를 처음부터 끝까지 연속으로 읽는다 | 다음 주소를 미리 알 수 있으므로 CPU가 여러 읽기를 **겹쳐서** 진행한다. **대역폭** |

`64B/latency`는 "읽기 한 번마다 지연을 그대로 기다린다면" 낼 수 있는 대역폭이다.

## 4단계 · 해석

### 4-A. 계단 찾기

- `latency_ns`가 평평하게 유지되다가 뛰는 지점을 표시한다. 1단계의 L1d, L2, L3 크기와 맞는가?
- 계단이 정확히 캐시 크기에서 뛰지 않고 조금 일찍 또는 완만하게 오른다면 왜일까? (힌트: 버퍼 외에도 캐시를 쓰는 것들이 있다. 프로그램 코드, Stack, 운영체제. 또 L2/L3를 다른 코어와 나눠 쓸 수도 있다)
- 가장 큰 크기에서의 지연이 이 장비의 **RAM 접근 지연**에 가깝다. 본문 11절의 가상 숫자(히트 1 ns, 미스 50 ns)와 비교한다.

> 💡 큰 L3를 가진 PC(수십 MB 이상)에서는 64 MiB도 L3 안에 들어가 RAM 지연이 보이지 않을 수 있다. `./memory_latency 131072 262144`로 더 큰 크기를 잰다. Raspberry Pi와 Jetson은 기본 범위에서 RAM까지 도달한다.

### 4-B. Latency vs Bandwidth (본문 13절)

| 크기 | latency_ns | 64B/latency (GB/s) | read_GB/s | 둘의 비 |
| --- | --- | --- | --- | --- |
| 가장 작은 크기 | | | | |
| 가장 큰 크기 | | | | |

- 가장 큰 크기에서 `read_GB/s`는 `64B/latency`의 몇 배인가?
- 같은 메모리에서 읽는데 왜 이렇게 다른가? "택배 한 건을 받는 시간"과 "하루에 옮기는 상자 수"의 비유로 설명한다.
- 연속 읽기는 어떻게 지연을 "숨길" 수 있었을까? (힌트: 다음 주소를 미리 알 수 있다 → 여러 요청을 동시에 보내고, 하드웨어가 미리 가져온다. 본문 11절 끝 "데이터 선인출(Prefetch), 메모리 지연 숨기기")

### 4-C. 내 프로그램은 어느 쪽인가?

다음 작업이 지연과 대역폭 중 어느 쪽에 더 민감할지 고르고 근거를 적는다.

1. 연결 리스트(linked list)를 처음부터 끝까지 따라가기
2. 카메라 이미지 전체에 밝기 보정 적용하기
3. 트리 구조에서 키 하나 찾기
4. 센서 샘플 10만 개의 평균 계산

## 측정의 한계

- 큰 버퍼에서는 캐시 미스와 함께 **주소 변환(TLB) 미스**도 섞여 지연이 커진다. 여기서 잰 "RAM 지연"은 둘을 합친 값이다.
- 측정 중 CPU 클록이 바뀌면 ns 값이 달라진다. 1차시 Lab 3의 `scaling_cur_freq`를 함께 기록한다. Windows에서는 [1장 README의 "Windows에서 실행하기"](../../../README.md#windows에서-실행하기)에 있는 현재 클록 계산 방법을 쓴다.

## 검증

```bash
python3 -m unittest discover -s . -v      # Windows: python -m unittest discover -s . -v
```

`windows_cache_info.py`의 묶기·세트 수 계산은 모든 OS에서, 실제 Windows API 호출은 Windows에서만 테스트한다.
- 이 프로그램은 캐시 라인을 64 B로 가정한다. 1단계에서 확인한 `coherency_line_size`가 다르면 worksheet에 적고 강사에게 알린다.
