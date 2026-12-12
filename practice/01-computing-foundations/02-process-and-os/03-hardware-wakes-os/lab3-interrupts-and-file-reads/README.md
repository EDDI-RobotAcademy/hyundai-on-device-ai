# Lab 3 — 인터럽트 세기, 그리고 read()는 언제 장치까지 가는가

**본문 05, 07, 10, 13, 15~17절 · Python + 명령줄 · 1시수**

## A. `/proc/interrupts`: 누가 CPU를 두드리고 있나

```bash
cat /proc/interrupts | head -20
python3 interrupt_counters.py watch --seconds 5 --top 10
```

`watch`는 `/proc/interrupts`를 5초 간격으로 두 번 읽어 늘어난 줄을 많은 순서로 보여 준다. 다음 상황에서 각각 실행하고, 어떤 줄이 늘어나는지 적는다.

| 상황 | 함께 할 일 (다른 터미널) |
| --- | --- |
| 가만히 | 아무것도 하지 않는다 |
| 네트워크 | `ping -c 50 -i 0.1 <게이트웨이 주소>` |
| 저장장치 | 아래 B단계 `file_read_paths.py` |
| 키보드·마우스 (데스크톱 환경) | 마우스를 계속 움직인다 |

설명 칸의 이름(`arch_timer`, `mmc`, `eth`, `usb`, `IPI` 등)으로 장치를 추측한다. 타이머 인터럽트는 가만히 있어도 늘어나지만 매 순간 모든 코어에서 같은 속도는 아니다(본문 07절 틱 없는 동작). **그 사이에 다른 프로세스와 장치도 인터럽트를 만들므로, 늘어난 수만으로 특정 프로그램이 원인이라고 단정할 수 없다**(본문 17절).

## B. `file_read_paths.py`: 페이지 캐시 vs 저장장치 (본문 13절)

임시 파일(기본 64 MiB)을 만들고 같은 파일을 두 번 읽는다.

| 회차 | 준비 | 기대 |
| --- | --- | --- |
| cold | `posix_fadvise(DONTNEED)`로 **이 파일의** 캐시를 버린다 | 실제 저장장치 I/O (경우 B) |
| warm | 바로 다시 읽는다 | 페이지 캐시에서 (경우 A) |

```bash
python3 file_read_paths.py                       # 지금 폴더(저장장치 위)
python3 file_read_paths.py --chunk-kib 4         # 같은 파일을 작은 청크로
```

| 출력 | 뜻 |
| --- | --- |
| `read()` 횟수 | 이 프로그램이 부른 시스템 콜 수 (청크 크기로 정해진다) |
| `rchar` | read 계열 시스템 콜이 돌려준 바이트 (캐시든 장치든) |
| `read_bytes` | **실제로 저장장치에서** 가져온 바이트 |
| 인터럽트 증가 | 그동안 시스템 전체의 증가 (mmc, nvme 줄을 찾아본다) |

cold와 warm에서 **`read()` 횟수와 `rchar`는 같지만 `read_bytes`와 시간은 크게 다르다.** "시스템 콜 1번 = 디스크 I/O 1번"이 아니다. 청크를 4 KiB로 줄이면 시스템 콜 수가 256배 늘어난다. 그만큼 느려지는지 Lab 2의 시스템 콜 비용으로 예측해 본다.

주의:
- 시스템 전체 캐시 비우기(`/proc/sys/vm/drop_caches`)와 `sudo`는 쓰지 않는다. `posix_fadvise`는 이 파일에만 적용되고 권한이 필요 없다.
- `/tmp`가 `tmpfs`(메모리)인 배포판에서는 저장장치 I/O가 일어나지 않는다. 프로그램이 경고하면 `--directory`로 홈 폴더 아래를 고른다.
- 파일 크기의 2배 이상 여유 공간이 있어야 만든다. 임시 파일은 끝나면 지운다.
- Raspberry Pi의 SD 카드는 쓰기 수명이 있다. 반복 실행은 몇 번으로 제한한다.

## 1단계: 예측

| 질문 | 예측 |
| --- | --- |
| 가만히 있을 때 가장 많이 늘어나는 인터럽트 | |
| cold `read_bytes` / warm `read_bytes` | |
| cold와 warm의 시간 비 | |
| cold 읽기 동안 늘어날 인터럽트 줄 | |

## 해석 질문

1. warm 읽기에서 `read_bytes`가 0인데도 데이터가 정확히 같았다(결과 해시). 데이터는 어디서 왔는가?
2. cold 읽기 동안 mmc(SD 카드) 인터럽트가 몇 번 늘었나? 64 MiB를 읽는 데 인터럽트가 수백만 번이 아니라 그보다 훨씬 적은 이유는? (DMA, 본문 15절)
3. 카메라 프레임 1장이 도착할 때 인터럽트가 픽셀마다 오지 않는 이유를 같은 원리로 설명한다.

## Windows PC에서

- `/proc`이 없어 `interrupt_counters.py`는 "읽을 수 없다"로 끝나고(의도한 동작), `file_read_paths.py`는 **cold 회차를 NOT RUN으로** 표시한 뒤 warm 회차만 잰다(`posix_fadvise` 없음). 이 PC: warm 64 MiB 70.2 ms, read() 65번.
- 시스템 전체 인터럽트 비율은 성능 카운터로 본다.

```powershell
Get-Counter '\Processor(_Total)\Interrupts/sec','\Processor(_Total)\% Interrupt Time','\Processor(_Total)\DPCs Queued/sec' -SampleInterval 1 -MaxSamples 5
```

  이 PC는 가만히 있을 때 초당 약 11,500~12,000번, DPC(후속 처리, 본문 06절) 초당 약 1,100번이었다. 출력 경로에 컴퓨터 이름이 들어가므로 worksheet에는 숫자만 옮겨 적는다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 합성 `/proc/interrupts`: CPU 머리글, 장치 줄, `IPI`, 숫자가 하나뿐인 `Err` 줄 파싱, 늘어난 순서, 새 줄, 음수 없음(한 CPU의 값이 줄어도 0), 잘못된 머리글 거부
- `/proc/self/io` 파싱, 마운트 목록에서 가장 긴 마운트 지점 찾기 (`/tmp` → tmpfs, `/tmpdata` → ext4)
- 임시 파일 크기, 두 번 읽은 내용 같음, `read()` 횟수 = 청크 수 + EOF 1, 실행 후 임시 파일 없음
- Linux에서만: `rchar`가 읽은 바이트 이상
