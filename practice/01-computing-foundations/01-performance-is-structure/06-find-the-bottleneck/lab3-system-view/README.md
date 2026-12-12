# Lab 3 — 시스템 전체를 보는 도구

**본문 04, 06, 10, 11, 12, 14절 · Linux 명령 + Python · 1시수**

Lab 1, 2는 프로그램 하나 안을 봤다. 이 Lab은 **장치 전체**를 본다. 도구마다 보는 대상이 다르므로, 먼저 "무엇을 확인하려는가"를 정하고 도구를 고른다(본문 10절).

| 확인하려는 것 | 도구 | 이 Lab 단계 |
| --- | --- | --- |
| 어느 프로세스·코어가 바쁜가 | `top` (`1` 키: 코어별), `htop` | 1 |
| CPU·메모리·I/O 대기가 시간에 따라 어떻게 변하는가 | `vmstat 1`, `free -h` | 1 |
| 명령 하나의 경과·CPU 시간 | `/usr/bin/time -p` | Lab 1 |
| CPU 내부에서 무슨 일이 있었나 (사이클, 명령어, 캐시 미스) | `perf stat` | 2 |
| 어느 함수에서 CPU 시간을 썼나 | `perf record`, `perf report` | 3 |
| 온도·클록 제한 (Pi) | `vcgencmd`, `throttled_flags.py` | 4 |
| CPU·GPU·RAM·온도·클록 (Jetson) | `tegrastats` | 5 |

**안전·권한 규칙**
- 설치되지 않은 도구(`perf`, `htop`)는 직접 설치하지 않는다. 강사에게 알리고 worksheet에 `NOT RUN (perf 없음)`처럼 적는다.
- `perf`가 권한 때문에 실패해도 `sudo`나 커널 설정(`perf_event_paranoid`)을 바꾸지 않는다. 오류 메시지를 그대로 적는다.
- 전력 모드·클록 설정은 읽기만 한다. 부하 프로그램을 돌리는 동안 기판을 만지지 않는다(4차시 Lab 4-B 안전 수칙).

## 1단계: 한 코어 100%와 전체 평균 (본문 04절)

```bash
# 터미널 1
top            # 실행 후 1 키: 코어별 사용률

# 터미널 2: 단일 스레드 계산
python3 ../lab1-wall-and-cpu-time/wall_and_cpu_time.py run compute --repetitions 50
```

| 관찰 | 값 |
| --- | --- |
| `top` 맨 위 `%Cpu(s)` 의 `us` (전체 평균) | |
| python3 프로세스의 `%CPU` | |
| 가장 바쁜 코어 하나의 사용률 | |

전체 평균만 보면 "CPU가 여유롭다"고 말할 수 있다. 이 프로그램에서 그 말은 맞는가?

## 2단계: `perf stat` — 같은 계산, 다른 접근 순서 (3차시와 연결)

3차시 Lab 3의 `matrix_order`로 행 우선·열 우선 접근의 차이를 하드웨어 카운터로 본다.

```bash
make -C ../../03-why-cache-exists/lab3-access-order
perf stat -e task-clock,cycles,instructions,cache-references,cache-misses -- \
    ../../03-why-cache-exists/lab3-access-order/matrix_order 1024
```

| 이벤트 | 값 | 지원 여부 |
| --- | --- | --- |
| task-clock | | |
| cycles | | |
| instructions | | |
| IPC (= instructions ÷ cycles) | | |
| cache-references / cache-misses | | |

- `<not supported>` 또는 `<not counted>`로 나오는 이벤트는 그대로 적는다. **ARM 보드마다 지원 이벤트가 다르다**(본문 10절). Pi 4와 Jetson의 결과를 비교한다.
- `perf`가 없거나 권한 오류가 나면 `NOT RUN (사유)`로 적고 3단계로 넘어간다.

## 3단계: `perf record` — 어느 함수에서 CPU를 썼나

```bash
perf record -g -o matrix.perf.data -- ../../03-why-cache-exists/lab3-access-order/matrix_order 1024
perf report -i matrix.perf.data --stdio --sort symbol | head -40
```

`perf report`의 비율 상위 함수가 `matrix_order`의 어느 루프(행 우선 / 열 우선)인가? 이 CPU 샘플링 결과는 Lab 2 `sample`(경과 시간 샘플러)과 무엇이 다른가?

> Python 프로그램에 `perf record`를 쓰면 대부분 인터프리터 내부 함수(`_PyEval_EvalFrameDefault` 등)만 보인다. Python 코드의 위치를 보려면 Lab 2의 cProfile이나 샘플러를 쓴다. **관찰 범위에 맞는 도구**를 고르는 것이 이 단계의 요점이다.

## 4단계: Raspberry Pi — 온도와 클록 제한 (본문 11절)

```bash
vcgencmd measure_temp
vcgencmd measure_clock arm
python3 throttled_flags.py --read
```

부하 전과 4차시 `sustained_load 120 4`를 실행한 직후에 각각 기록한다.

| 시점 | 온도 | ARM 클록 | get_throttled | 지금 제한? | 과거 기록? |
| --- | --- | --- | --- | --- | --- |
| 부하 전 | | | | | |
| 부하 직후 | | | | | |

`throttled_flags.py`는 비트를 **지금(0~3번)** 과 **부팅 이후 발생(16~19번)** 으로 나눠 보여 준다. 예를 들어 `0x50000`은 "부팅 이후 저전압과 스로틀링이 있었지만 지금은 아니다"다. 0이 아니라고 "지금 온도 때문에 느리다"고 결론 내리지 않는다. 장비 없이도 값으로 연습할 수 있다:

```bash
python3 throttled_flags.py 0x50000
python3 throttled_flags.py 0x80008
```

## 5단계: Jetson — tegrastats (본문 12절)

```bash
# 터미널 1
tegrastats --interval 1000 | tee tegrastats-lab2.log

# 터미널 2
python3 ../lab2-profile-the-pipeline/alarm_pipeline.py run --frames 300
```

`tegrastats` 출력 항목은 JetPack 버전마다 다르다. 실제 출력 한 줄을 worksheet에 붙이고, 그 줄에서 다음을 찾아 적는다: RAM 사용량, 코어별 CPU 사용률·클록, GPU 사용률(`GR3D` 등), 온도 항목, 전력 항목. 찾지 못한 항목은 "출력에 없음"으로 둔다.

- Lab 2는 CPU만 쓰는 프로그램이다. GPU 사용률은 어떻게 나오는가? "Jetson이니까 GPU가 일한다"는 가정은 맞는가?
- 코어 6개 중 몇 개가 바쁜가? 이 프로그램에서 코어를 늘리면 빨라질까?

## 해석 질문

1. 1단계에서 "전체 CPU 25%"와 "프로세스 100%"는 모순인가? 4코어 장비에서 설명한다.
2. 2단계에서 IPC가 낮게 나왔다면 "CPU가 느리다"와 "CPU가 데이터를 기다린다" 중 무엇에 가까운가? (본문 06절)
3. `get_throttled` 값만 보고 성능 측정 결과를 버려야 하는 경우와 그렇지 않은 경우를 구분한다.

## Windows PC에서

`perf`, `vmstat`, `vcgencmd`, `tegrastats`는 Windows에 없다. 같은 역할을 하는 방법:

| Linux | Windows |
| --- | --- |
| `top` + `1` | 작업 관리자 → 성능 → CPU → 그래프를 "논리 프로세서"로 변경, 세부 정보 탭의 CPU 열 |
| `vmstat 1` | `Get-Counter '\Processor(_Total)\% Processor Time','\PhysicalDisk(_Total)\% Disk Time' -SampleInterval 1 -MaxSamples 10` |
| `perf stat`, `perf record` | 대체 없음 (AMD uProf, Intel VTune, Windows Performance Recorder 같은 별도 도구가 필요하며 이 과정에서 설치하지 않는다) → `NOT RUN (Windows 호스트)` |
| `vcgencmd get_throttled` | 대체 없음. `throttled_flags.py <값>`으로 해석 연습만 한다 |

## 검증

```bash
python3 -m unittest discover -s . -v
```

- `throttled=0x...`, `0x...`, 10진수 입력 해석과 잘못된 입력·32비트 초과 거부
- 문서화된 8개 비트 각각, 과거 기록만 있는 `0x50000`이 "지금은 제한 없음"으로, `0x60004`가 "지금 제한"으로 해석되는지
- 표에 없는 비트는 의미를 추측하지 않는지, `vcgencmd`가 없을 때 오류 종료
