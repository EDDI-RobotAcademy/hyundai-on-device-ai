# Lab 4 — 메모리 숫자 읽기와 영상 파이프라인의 실제 메모리

**본문 12~15, 17, 18절 · Python + 명령줄 · 1시수**

이 Lab은 **읽기만 한다.** 스왑, overcommit, cgroup 설정은 바꾸지 않고, OOM을 일부러 일으키지 않는다. 메모리 압박 실험(스래싱, OOM Killer)은 장비 전체를 멈추게 할 수 있어 수업에서 하지 않는다. 본문 14·15절은 지표를 읽는 방법으로만 다룬다.

## A. 전체 메모리: `free`와 `available` (본문 12, 18절)

```bash
free -h
python3 memory_report.py system
vmstat 1 5
```

`system`은 `/proc/meminfo`에서 `free`, `buff/cache`, `available`, 스왑을 읽고, 이 프로세스가 속한 **cgroup v2의 메모리 한도**(`memory.max`)도 찾는다. 자기 그룹에 한도가 없으면 위쪽 그룹에서 가장 가까운 한도를 쓴다.

확인할 것:
- `available − free`: `free`만 보면 놓치는, 회수해서 쓸 수 있는 메모리
- cgroup 한도: Docker 컨테이너나 systemd 서비스는 시스템 RAM보다 작은 한도를 가질 수 있다. 한도가 `available`보다 작으면 "RAM이 남아도 OOM"이 가능하다(본문 15절)
- `vmstat`의 `si`, `so`: 0이면 지금 스왑 입출력이 없다

이전 차시 Lab 3-B의 파일 읽기를 한 번 실행한 뒤 다시 `free -h`를 보면 `buff/cache`가 늘고 `available`은 거의 그대로다.

## B. 한 프로세스: VSZ, RSS, PSS (본문 13절)

```bash
python3 memory_report.py process            # 자기 자신
python3 memory_report.py process $$         # 지금 셸
ps -o pid,comm,vsz,rss -p $$
```

| 항목 | 뜻 |
| --- | --- |
| VmSize (VSZ) | 가상 주소 공간 크기 |
| VmRSS (RSS) | RAM에 상주하는 페이지. 아래 셋의 합 |
| RssAnon / RssFile / RssShmem | 익명(Heap, Stack) / 파일 매핑(코드, 공유 라이브러리) / 공유 메모리 |
| VmSwap | 스왑으로 나간 양 |
| Pss | 공유 페이지를 공유한 프로세스 수로 나눠 계산한 몫 (`smaps_rollup`, 권한이 없으면 보고되지 않음) |

셸 두 개의 `RssFile`과 `Pss`를 비교한다. 같은 `bash` 코드와 `libc`를 공유하므로 Pss가 RSS보다 작다. 모든 프로세스의 RSS를 더하면 실제 사용량보다 커지는 이유다.

## C. 영상 파이프라인의 메모리 (본문 17절)

```bash
python3 memory_report.py pipeline                                   # 640×480, 복사본 2개, 큐 1·4·16·64
python3 memory_report.py pipeline --width 1920 --height 1080 --queue-lengths 1,8,32 --copies 3
```

프레임 큐에 대기 중인 프레임 수(`--queue-lengths`)와 프레임마다 만드는 전처리 복사본 수(`--copies`: 크기 변경, 색 변환 결과 등)를 바꾸며 RSS 증가를 잰다. 계산값은 `큐 길이 × (1 + 복사본) × 가로 × 세로 × 3바이트`다. 사용 가능한 메모리의 절반과 1 GiB 중 작은 값을 넘는 설정은 실행 전에 거부한다.

Raspberry Pi 4(4 GB)에서 1080p 프레임 큐가 32개 쌓이면 RSS 증가가 얼마인가? AI 모델 파일 크기보다 큰가? 큐 길이를 제한해야 하는 이유(느린 소비자, 이전 모듈의 backpressure)와 연결한다.

## 1단계: 예측

| 질문 | 예측 |
| --- | --- |
| 이 장비의 `free` / `available` | |
| 셸의 VSZ / RSS | |
| 640×480, 복사본 2개, 큐 64의 RSS 증가 | |
| 1080p, 복사본 3개, 큐 32의 RSS 증가 | |

## 해석 질문

1. `free`가 150 MiB밖에 없고 `available`이 2.8 GiB인 Pi는 메모리가 부족한가? 무엇을 더 봐야 하는가?
2. RSS가 가장 큰 프로세스가 OOM Killer에게 반드시 종료되는가? (본문 15절, `oom_score`를 찾아본다: `cat /proc/<PID>/oom_score`)
3. 같은 모델로 Jetson(8 GB, CPU·GPU 통합 메모리)에서 파이프라인을 돌릴 때 이 Lab의 RSS만으로 충분히 설명되는가? GPU 쪽 할당은 어디서 보는가? (`tegrastats`)

## Windows PC에서

`python3` 대신 `python`. `process`는 이 프로그램 자신만 볼 수 있다(다른 프로세스는 작업 관리자 → 세부 정보). Windows는 `free`와 `available`을 따로 주지 않는다. `system`은 `GlobalMemoryStatusEx`의 사용 가능 메모리(대기 캐시 포함)와 커밋 한도를 보여 준다. cgroup·`vmstat`·`/proc`은 없다.

이 PC(RAM 64 GB, Python 3.12)에서 `pipeline`:

| 설정 | 계산값 | RSS(작업 집합) 증가 |
| --- | --- | --- |
| 640×480, 복사본 2, 큐 1 | 2.6 MiB | 2.6 MiB |
| 640×480, 복사본 2, 큐 64 | 168.8 MiB | 168.8 MiB |
| 1080p, 복사본 3, 큐 8 | 189.8 MiB | 189.9 MiB |
| 1080p, 복사본 3, 큐 32 | 759.4 MiB | 759.5 MiB |

`bytearray`는 만들 때 0으로 채우고 복사본은 내용을 복사하므로, 잡은 만큼 바로 상주했다. 4096×4096, 큐 256, 복사본 8(약 108 GiB)은 실행 전에 거부되었다. `process`는 VSZ 4,210.1 MiB, RSS 18.7 MiB(약 225배)였다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 합성 `/proc/meminfo`: free 146.5 MiB, available 2,832.0 MiB, 차이, buff/cache, 스왑 계산
- cgroup v2 경로 파싱(v1만 있으면 없음), `max`와 숫자, 위쪽 그룹의 한도 찾기, 루트 밖 경로 거부, 한도 < available이면 경고
- `smaps_rollup`의 Pss, VSZ/RSS 비율
- 파이프라인 계산값, 실제 RSS 증가가 계산값의 0.7~1.5배, 예산 초과 거부, 잘못된 인자 거부
