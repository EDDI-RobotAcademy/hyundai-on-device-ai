# Lab 2 — Load Average, vmstat, free가 각각 세는 것

**본문 08~13절 · Python + `uptime`, `vmstat`, `free`, `ss` · 1시수**

`system_load.py watch`는 배경 작업을 일부러 만들고, `vmstat`과 같은 열을 `/proc/stat`, `/proc/vmstat`, `/proc/loadavg`에서 직접 계산한다. 같은 순간 실제 `vmstat`과 나란히 보면 각 열이 어디서 오는지 알 수 있다.

## 1단계: 기준선 (본문 08, 11절)

```bash
nproc
uptime
vmstat 1 5
python3 system_load.py watch --count 5
```

`vmstat`의 첫 줄은 부팅 이후 평균이다. `watch`는 처음부터 구간 차이만 출력한다. 두 번째 줄부터 비교한다.

## 2단계: 세 가지 배경 작업 (본문 08, 11절)

각 줄을 실행하기 전에 r, b, us, wa, load1이 오를지 예측한다. load1은 1분 평균이라 천천히 오른다. `--count 30`으로 30초를 본다.

```bash
python3 system_load.py watch --count 30 --busy $(nproc)          # 코어 수만큼 계산
python3 system_load.py watch --count 30 --busy $(( $(nproc) * 2 ))  # 코어 수의 두 배
python3 system_load.py watch --count 30 --sleepers 32            # 잠만 자는 32개
python3 system_load.py watch --count 30 --writers 2              # 쓰고 fsync
```

| 배경 작업 | r | b | us | wa | load1 (30초 뒤) | 예측과 다른 점 |
| --- | --- | --- | --- | --- | --- | --- |
| 계산 × 코어 수 | | | | | | |
| 계산 × 코어 수 × 2 | | | | | | |
| 대기 × 32 | | | | | | |
| 쓰기+fsync × 2 | | | | | | |

보면서 확인할 것:
- 코어 수의 두 배를 돌려도 us는 100%를 넘지 않는다. 대신 r과 load가 커진다. **사용률은 포화되면 멈추고, 대기열 길이는 계속 늘어난다.**
- 잠자는 프로세스 32개는 load에 거의 더해지지 않는다. 프로세스가 "있는 것"과 "CPU를 원하는 것"은 다르다(Lab 1).
- 쓰기+fsync는 장비의 저장장치에 따라 다르다. SD 카드라면 b, wa, load가 오를 수 있다. CPU는 놀고 있는데 load가 오르는 경우다. 결과가 0에 가까워도 그대로 적는다.

writer는 임시 폴더의 16 MiB 파일 하나를 덮어쓰고 끝나면 지운다. 저장장치 수명을 생각해 `--writers`는 최대 4개, 시간은 최대 120초다.

## 3단계: free와 available (본문 09, 10절)

```bash
free -h
python3 ../../04-virtual-memory/lab4-memory-reports-and-pipeline/memory_report.py system
```

이전 차시 Lab 4의 `system`이 `free`의 각 열을 `/proc/meminfo`에서 다시 계산한다. free가 작고 available이 큰 이유를 buff/cache로 설명한다. Swap used가 0보다 큰데 `vmstat`의 si·so가 계속 0이라면 지금 병목인가?

## 4단계: 저장장치와 네트워크 (본문 12, 13절)

```bash
iostat -xz 1 5 2>/dev/null || echo "iostat 없음 (설치하지 않는다)"
ss -tuna | awk 'NR>1 {print $1, $2}' | sort | uniq -c     # 프로토콜·상태별 개수만
```

- `iostat`(`sysstat` 패키지)이 없으면 **NOT RUN**으로 적는다. 이 과정에서는 `sudo apt install`을 하지 않는다. 있다면 2단계 `--writers 2`와 동시에 실행해 `w/s`, `w_await`, `%util`을 본다.
- `ss` 출력에는 접속한 장비의 주소가 들어 있다. worksheet에는 **상태별 개수만** 적고 주소는 적지 않는다.
- `ss`는 연결 상태와 큐를 보여 줄 뿐 지연이나 대역폭을 재지 않는다.

## 해석 질문

1. 4코어 Raspberry Pi에서 load1이 4.0이다. "CPU 사용률 400%"가 아닌 이유와, 이것만으로 CPU가 원인이라고 할 수 없는 이유를 2단계 관찰로 설명한다.
2. `wa`가 30%다. 저장장치가 고장 났다고 말하기 전에 무엇을 더 보겠는가?
3. 카메라 영상을 서버로 보내는 동안 CPU는 20%인데 화면이 끊긴다. 이 Lab의 도구 중 무엇이 답을 주고, 무엇이 답을 주지 못하는가?

## Windows PC에서

`python3` 대신 `python`. Windows에는 Load Average, 실행 대기 수(r), I/O 대기 수(b), iowait, 스왑 페이지 수 카운터가 이 형태로 없다. `watch`는 `GetSystemTimes`로 us·sy·id만 보여 주고 나머지는 `-`다.

이 PC(논리 CPU 16개)에서 3초씩 본 결과:

| 배경 작업 | us | sy | id |
| --- | --- | --- | --- |
| 없음 | 1 | 1~2 | 96~98 |
| 계산 × 8 | 51 | 2~5 | 44~48 |
| 대기 × 32 | 첫 구간 11, 이후 2~3 | 첫 구간 9, 이후 2~3 | 80 → 96 |
| 쓰기+fsync × 2 | 0~3 | 2~4 | 94~97 |

- 계산 8개 = 16개 중 절반이라 us가 51%다. 사용률은 "몇 개가 CPU를 원하는가"를 코어 수로 나눈 비율의 상한이다.
- 대기 32개의 첫 구간은 인터프리터 32개가 뜨는 비용이다. 그 뒤로는 거의 0이다.
- 쓰기+fsync는 이 PC의 NVMe SSD에서 CPU에 거의 흔적이 없었다. Windows에서는 "I/O를 기다리느라 놀고 있는 CPU"가 따로 집계되지 않는다.

비슷한 Windows 도구는 작업 관리자 → 성능, `Get-Counter '\System\Processor Queue Length'`(실행 대기열), `Get-Counter '\PhysicalDisk(_Total)\Avg. Disk sec/Write'`다(읽기만 한다). Load Average, r, b, wa, si/so, `free`, `iostat`, `ss`를 Linux에서 보는 것은 **NOT RUN (Windows 호스트)**.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- `/proc/loadavg`, `/proc/stat`(vmstat과 같은 묶음: us = user + nice, sy = system + irq + softirq), 짧은 옛 형식, `/proc/vmstat` 스왑 카운터
- 구간 비율은 누적값의 **차이**로 계산, 보고되지 않는 항목은 `-`로 남김, 빈 구간 거부
- Load를 코어당으로 나누고 "사용률이 아니다"를 명시
- **실제 배경 작업:** 논리 CPU의 절반만큼 계산하면 us가 기대값의 절반 이상, 배경 작업은 시간이 지나면 스스로 끝남, 중간에 멈춰도 모두 회수
- 인자 범위(writer 4개, 계산 작업 코어 수 × 2, 120초)
