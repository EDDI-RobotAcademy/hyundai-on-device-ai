# Lab 3 — 시간 조각의 길이와 전환의 비용

**본문 05~10, 12절 · C (pthread) · 1시수**

## A. `time_slice_observer`: 한 번에 얼마나 달리게 해 주는가

스레드 N개가 계속 시계만 읽는다. 이웃한 두 번의 읽기 사이가 문턱값(기본 200 µs)보다 벌어지면 "그 사이 CPU를 빼앗겼다"고 본다.

| 출력 | 뜻 |
| --- | --- |
| 실행 구간 중앙값 | 한 번 CPU를 잡고 연속으로 달린 시간 ≈ 이 조건에서 받은 시간 조각 |
| 공백 중앙값 | 빼앗겨 있던 시간 (그동안 다른 스레드가 달렸다) |
| 몫 | 실행 / (실행 + 공백) |
| 빼앗김 | 공백이 생긴 횟수 ≈ 비자발적 문맥 교환 |

```bash
make
./time_slice_observer 1 2000             # 혼자 한 코어
./time_slice_observer 3 2000             # 셋이 한 코어 (기본 pin)
./time_slice_observer 3 2000 200 free    # 운영체제가 코어를 고른다
```

`pin`에서 공백 중앙값이 대략 `(스레드 수 − 1) × 실행 구간`이 되는지 본다. 이것이 "번갈아 실행"(동시성)이다. `free`에서 공백이 거의 사라지면 그것이 "여러 코어에서 실제로 동시에"(병렬성)이다(본문 12절).

Linux에서는 실행 중에 다른 터미널에서 본다.

```bash
grep ctxt /proc/$(pgrep time_slice)/task/*/status
uname -r        # 6.6 이상이면 EEVDF, 그 전이면 CFS (본문 15절. 배포판 커널 설정도 확인)
```

혼자 달릴 때(`1`)도 짧은 공백이 몇 번 생긴다. 그것은 인터럽트 처리나 커널 작업 때문이며, 본문 07절 "인터럽트가 나도 원래 스레드가 계속 실행될 수 있다"와 이어진다. 문턱값을 50 µs, 1000 µs로 바꿔 몇 번 세어지는지 비교한다.

## B. `thread_handoff`: 전환 한 번에 드는 시간

스레드 두 개가 "차례"를 주고받는다. 차례가 아니면 잠들고(Waiting), 차례를 넘길 때 상대를 깨운다.

```bash
./thread_handoff 100000 pin     # 같은 코어: 넘길 때마다 문맥 교환
./thread_handoff 100000 free    # 다른 코어에 있는 상대를 깨운다
```

출력된 "넘겨주기 1번 평균"은 잠금, 깨우기(시스템 콜), 스케줄러 선택, 문맥 저장·복원을 **모두 합친** 직접 비용이다(본문 10절). 캐시가 다시 채워지는 간접 비용은 이 실험에서 거의 보이지 않는다: 두 스레드가 쓰는 데이터가 아주 작기 때문이다.

## 1단계: 예측

| 질문 | 예측 |
| --- | --- |
| `time_slice_observer 3 2000`의 실행 구간 중앙값 | |
| 같은 조건의 공백 중앙값 | |
| `free`의 몫 | |
| `thread_handoff pin`의 넘겨주기 1번 (ns) | |
| `pin`과 `free` 중 빠른 쪽 | |

## 해석 질문

1. Lab 1 시뮬레이터에서 가정한 할당량·전환 비용과 이 Lab에서 잰 값을 비교한다. Lab 1의 `sweep`을 이 값으로 다시 돌리면 전환 비율은 몇 %인가?
2. 넘겨주기 1번이 약 2 µs라면, 초당 몇 번의 전환까지는 CPU 시간의 1% 미만인가? 그래도 "전환 횟수가 많으면 무조건 나쁘다"고 할 수 없는 이유는?
3. 카메라 프레임이 도착할 때마다 처리 스레드를 깨우는 구조(30 FPS)와, 매 픽셀 줄마다 스레드를 깨우는 구조의 전환 비용을 비교한다.

## Windows PC에서

같은 소스가 MSYS2 UCRT64로 빌드된다. CPU 고정은 `SetProcessAffinityMask`로 한다.

```powershell
$env:PATH = "C:\msys64\ucrt64\bin;C:\msys64\usr\bin;" + $env:PATH
make
.\time_slice_observer.exe 3 2000
.\thread_handoff.exe 100000 pin
```

이 PC(Ryzen 7 9800X3D, Windows 11)에서 본 값:

| 실행 | 결과 |
| --- | --- |
| `time_slice_observer 1 1000` | 몫 96.7%, 짧은 공백 20회 (중앙값 0.21 ms) |
| `time_slice_observer 2 1000` | 몫 52% / 48%, 실행 구간 p95 약 33 ms, 공백 중앙값 약 32 ms |
| `time_slice_observer 3 2000` | 몫 각 약 33%, 실행 구간 p95 약 33 ms, 공백 중앙값 약 65 ms |
| `time_slice_observer 4 2000` | 몫 각 약 25%, 실행 구간 p95 약 33 ms, 공백 중앙값 약 98 ms |
| `time_slice_observer 3 1000 200 free` | 몫 각 100%, 빼앗김 0회 |
| `thread_handoff 100000 pin` | 넘겨주기 1번 약 2,460 ns |
| `thread_handoff 100000 free` | 넘겨주기 1번 약 5,670 ns |

Windows의 시간 조각(p95 약 33 ms)은 Linux 일반 작업의 시간 조각(커널 버전에 따라 보통 수 ms)보다 길다. Raspberry Pi·Jetson에서 잰 값과 비교한다. **이 PC 값을 장비 값으로 옮겨 적지 않는다.**

## 검증

| 검증 | 명령 | 통과 기준 |
| --- | --- | --- |
| 경고 없는 빌드 | `make clean all`, `make clean all CC=clang` | 경고·오류 0 |
| 한 코어 나눠 쓰기 | `./time_slice_observer 3 2000` | 몫이 각각 약 1/3, 합 약 100% |
| 병렬 실행 | `./time_slice_observer 3 1000 200 free` (코어 3개 이상) | 몫 각각 약 100% |
| 넘겨주기 | `./thread_handoff 100000 pin` | 종료 코드 0, 평균 ns 출력 |
| 잘못된 인자 | `./time_slice_observer 9`, `... 3 100`, `... 3 1000 5`, `... 3 1000 200 x`, `./thread_handoff 999` | 사용법 출력, 종료 코드 1 |
