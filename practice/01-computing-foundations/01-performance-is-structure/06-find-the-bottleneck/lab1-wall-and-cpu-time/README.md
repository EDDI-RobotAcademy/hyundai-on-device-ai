# Lab 1 — CPU가 일한 시간과 우리가 기다린 시간

**본문 04, 05, 06, 09, 10절 · Python + 명령줄 · 1시수**

"느리다"는 증상이다. 첫 질문은 **"CPU가 계산하느라 느린가, 무언가를 기다리느라 느린가?"** 다. 이 Lab은 Wall Time(실제 경과 시간)과 CPU Time(이 프로세스가 CPU를 쓴 시간)을 함께 재서 그 질문에 답한다.

| 작업 | 하는 일 | 기다리는 대상 |
| --- | --- | --- |
| `compute` | 정수 제곱 합 300만 번 | 없음 (계산) |
| `sleep_wait` | 0.2초 잠자기 (본문 05절 예제) | 타이머. **실제 I/O가 아닌 모형** |
| `file_sync` | 1 MiB × 8 블록을 임시 파일에 쓰고 블록마다 `fsync` | 저장장치 (SD 카드, NVMe 등). 파일은 끝나면 지워진다 |
| `lecture_demo` | 본문 09절 `profile_demo.py`와 같은 일 (계산 + 0.15초 잠자기) | 섞임 |

판정 기준(실습용 경계, 표준이 아님): CPU/Wall ≥ 0.9 → CPU 계산 위주, ≤ 0.5 → 기다림 위주, 그 사이 → 섞임, > 1.1 → 여러 코어 병렬.

## 1단계: 예측

| 작업 | CPU/Wall 예측 | 이유 |
| --- | --- | --- |
| `compute` | | |
| `sleep_wait` | | |
| `file_sync` | | |
| `lecture_demo` | | |
| 4차시 `core_scaling compute 4 0` (4스레드) | | |

## 2단계: Python 작업

```bash
python3 wall_and_cpu_time.py all --repetitions 5
```

회차별 Wall ms, CPU ms, CPU/Wall과 중앙값 기준 판정이 나온다. **`file_sync`는 장비마다 크게 다르다**: SD 카드를 쓰는 Pi 4와 eMMC/NVMe를 쓰는 Jetson을 비교해 본다. CPU 클록을 올려도 이 시간은 거의 줄지 않는다(본문 06절 I/O 병목).

## 3단계: 프로그램 전체를 `/usr/bin/time`으로

```bash
/usr/bin/time -p python3 wall_and_cpu_time.py run file_sync --repetitions 3
/usr/bin/time -p ../../04-same-arm-different-performance/lab3-core-scaling/core_scaling compute 4 0
```

`real`(경과), `user`(사용자 공간 CPU), `sys`(커널 CPU)를 적는다. `core_scaling`처럼 여러 스레드가 동시에 계산하면 **user + sys가 real보다 크다**(여러 코어의 CPU 시간이 합산된다). `file_sync`에서는 sys가 얼마나 되는지 본다.

## 4단계: 기다리는 동안 시스템은 어떻게 보이나

터미널 두 개를 연다.

```bash
# 터미널 1
vmstat 1

# 터미널 2
python3 wall_and_cpu_time.py run file_sync --repetitions 20
python3 wall_and_cpu_time.py run compute --repetitions 20
```

`vmstat`의 `us`(사용자 CPU %), `sy`(커널 CPU %), `id`(유휴 %), `wa`(I/O 대기 %), `bi`/`bo`(블록 입출력)가 두 작업에서 어떻게 다른지 적는다. 4코어 Pi에서 `compute`(단일 스레드)를 돌릴 때 `us`가 약 25% 근처라면 무엇을 뜻하는가? `top`에서 `1`을 누르면 코어별 사용률이 보인다(본문 04절: 한 코어 100% vs 전체 평균).

## 해석 질문

1. `sleep_wait`와 `file_sync`는 둘 다 "기다림 위주"로 나온다. 두 작업을 빠르게 하는 방법은 같은가?
2. `lecture_demo`의 CPU/Wall은 얼마였는가? 이 프로그램에서 CPU를 두 배 빠른 것으로 바꾸면 Wall Time은 얼마나 줄어들까?
3. CPU 사용률이 낮게 보이는데도 사용자가 "느리다"고 하는 경우를 이 Lab의 작업으로 설명한다(본문 19절 두 번째 오해).

## Windows PC에서

- `python3` 대신 `python`. `/usr/bin/time`, `vmstat`은 없다.
- **CPU Time 해상도가 거칠다.** 이 PC(Windows 11)에서 `time.process_time`은 약 15.6 ms 단위로 올라갔다. `compute` 3회 중 한 번은 Wall 82.6 ms, CPU 93.8 ms(비율 1.13)로 나왔다. 짧은 작업의 CPU Time은 믿기 어렵다. 그래서 판정은 중앙값으로 하고, `lecture_demo`의 계산 부분(약 8 ms)은 CPU Time 0으로 보이기도 한다. **측정 도구의 해상도도 측정 조건이다.**
- 3단계 대신 PowerShell에서 프로세스의 경과 시간과 CPU 시간을 읽는다.

```powershell
$process = Start-Process -FilePath .\core_scaling.exe -ArgumentList 'compute','4','0' -NoNewWindow -PassThru -Wait
"wall {0:N2} s, cpu {1:N2} s (user {2:N2}, kernel {3:N2})" -f ($process.ExitTime - $process.StartTime).TotalSeconds,
    $process.TotalProcessorTime.TotalSeconds, $process.UserProcessorTime.TotalSeconds, $process.PrivilegedProcessorTime.TotalSeconds
```

  이 PC에서 4차시 `core_scaling compute 4 0`은 wall 0.59 s, cpu 1.05 s였다(CPU Time > Wall Time).
- 4단계 대신 작업 관리자 → 성능 → CPU(그래프를 논리 프로세서로 변경), 디스크 그래프를 본다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- CPU/Wall 판정 경계값 9개, 모의 시계로 두 시계를 각각 쓰는지, 시계가 뒤로 가면 오류
- 실제 `sleep`이 "기다림 위주"로, 실제 계산이 CPU/Wall 0.5 초과로 나오는지
- `file_sync`가 오류 없이 끝나는지, 범위 밖 반복 횟수 거부
