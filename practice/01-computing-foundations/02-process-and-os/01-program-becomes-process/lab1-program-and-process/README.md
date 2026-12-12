# Lab 1 — 파일 하나, 프로세스 여러 개

**본문 01, 02, 04, 05, 09~12, 14, 19절 · Python + 명령줄 · 1시수**

저장장치에 있는 프로그램 파일은 **설계도**다. 운영체제가 그 파일을 메모리에 올리고, PID를 붙이고, 관리 정보(PCB)를 만들어 실행을 맡긴 것이 **프로세스**다. 같은 파일을 세 번 실행하면 프로세스 세 개가 생긴다.

`process_inspector.py`는 세 가지 일을 한다.

| 명령 | 하는 일 | 보는 것 |
| --- | --- | --- |
| `instances --count 3` | 이 파일을 자식 프로세스로 3번 동시에 실행. 각 자식은 전역 변수 `process_local_value`를 자기 번호 × 100으로 바꾼다 | PID가 모두 다른가, PPID는 누구인가, 부모의 값은 바뀌었는가 |
| `self` | 지금 프로세스의 PID, PPID, 스레드 수, native TID. Linux에서는 `/proc/self/status` 일부까지 | PCB에 해당하는 정보 |
| `inspect PID` (Linux) | 다른 프로세스의 `/proc/<PID>/status`와 스레드별 `/proc/<PID>/task/<TID>/status` | TCB에 해당하는 정보, 상태 문자 `R/S/D/T/Z` |

`/proc`의 내용은 커널 `task_struct`를 그대로 보여 주는 것이 아니라 커널이 내보낸 일부다(본문 11절). 개인정보가 섞일 수 있는 항목(사용자 ID, 명령줄, 작업 폴더)은 읽지 않는다.

## 1단계: 예측

| 질문 | 예측 |
| --- | --- |
| `instances --count 3`에서 PID 종류는 몇 개? | |
| 자식의 PPID는 누구의 PID인가? | |
| 자식이 값을 100, 200, 300으로 바꾼 뒤 부모의 `process_local_value`는? | |
| `python3`이 하나 실행 중일 때 그 프로세스의 `Threads` 값은? | |

## 2단계: 같은 프로그램, 여러 프로세스

```bash
python3 process_inspector.py instances --count 3
ps -e -o pid,ppid,stat,comm | head -20     # 본문 19절
```

출력 표의 PID·PPID와 "PPID=부모?" 열을 worksheet에 옮긴다. 부모 값이 0 그대로인 이유를 본문 05절(프로세스마다 독립된 주소 공간)로 설명한다.

## 3단계: 관리 정보 읽기

```bash
python3 process_inspector.py self
python3 process_inspector.py inspect 1          # PID 1: 부팅 후 첫 사용자 공간 프로세스
python3 process_inspector.py inspect $$         # 지금 셸
```

`State` 옆에 본문 14절 교육 모델 상태가 같이 나온다. 대부분의 프로세스가 `S`(Waiting)인 이유를 적는다. 스레드 표의 `TID(Pid)`와 `Tgid`를 보고 "Linux에서 스레드도 task이고, 같은 프로세스의 스레드는 TGID를 공유한다"(본문 11절)를 확인한다.

여러 스레드를 가진 프로세스를 보려면 Lab 3의 `thread_anatomy 4 30`을 실행해 둔 채 그 PID로 `inspect`한다.

## 해석 질문

1. 같은 실행 파일을 세 번 실행했을 때 공유되는 것과 공유되지 않는 것은 각각 무엇인가?
2. `ps`의 `R`이 교육 모델의 Running과 Ready를 모두 포함하는 이유는?
3. 자발적 문맥 교환(`voluntary_ctxt_switches`)이 많은 스레드와 비자발적 교환이 많은 스레드는 각각 무엇을 하고 있을 가능성이 큰가? (다음 차시 "문맥 교환"과 연결)

## Windows PC에서

- `python3` 대신 `python`. `/proc`이 없어 `self`는 이식 가능한 값만 보여 주고, `inspect`는 "Linux 전용"으로 실패한다(의도한 동작).
- **이 PC에서 본 것:** `instances --count 4`의 PID는 모두 달랐지만 **PPID가 부모 PID와 모두 달랐다.** 이 PC의 `python`은 가상환경(venv)의 `python.exe`인데, 이것은 실제 인터프리터를 자식으로 다시 실행하는 **런처**다. 그래서 "부모 → 런처 → 실제 인터프리터"로 프로세스가 한 단계 더 끼어 있다. 프로그램은 이 경우 안내 문장을 출력한다. **실행 요청 한 번이 프로세스 하나라는 보장은 없다.**
- `ps` 대신 PowerShell:

```powershell
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Select-Object ProcessId, ParentProcessId, ThreadCount
```

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 합성 `/proc` 폴더로 허용 항목만 읽는지(`Uid`·`Umask` 제외), 스레드 목록·TGID, 상태 설명
- 없는 PID, 범위 밖 PID 거부, 자식 보고 파싱 실패 처리
- 실제 자식 프로세스 3개의 PID가 서로 다르고 부모 값이 0 그대로인지
- Linux에서만: 실제 `/proc/self` 읽기 (Windows에서는 skip)
