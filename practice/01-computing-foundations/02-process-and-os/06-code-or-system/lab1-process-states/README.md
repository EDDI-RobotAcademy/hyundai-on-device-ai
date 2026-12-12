# Lab 1 — 프로세스의 상태와 %CPU가 말하는 것

**본문 03~05, 07절 · Python + `ps`, `top` · 1시수**

## 1단계: 상태 문자를 만들어 보기 (본문 03절)

예측부터 적는다. 아래 네 자식 프로세스는 `ps`의 STAT 열에 어떤 글자로 보일까?

| 자식 | 하는 일 | 예측 |
| --- | --- | --- |
| 계산 | 쉬지 않고 해시 계산 | |
| 대기 | `time.sleep(60)` | |
| 정지 | 위와 같지만 시작하자마자 `SIGSTOP`을 받음 | |
| 종료, 회수 전 | 바로 끝나지만 부모가 `wait()`를 아직 안 함 | |

```bash
python3 process_states.py states
python3 process_states.py states --hold 20        # 20초 동안 다른 터미널에서 아래 명령
ps -o pid,ppid,stat,%cpu,rss,comm --ppid <출력된 부모 PID>
```

- `ps`의 STAT 열에는 `S+`, `Sl`처럼 덧붙은 글자가 있다(`+` 터미널 앞단 프로세스 그룹, `l` 다중 스레드, `s` 세션 리더 등). 첫 글자가 상태다.
- `Z`는 이미 끝났다. CPU도 메모리도 거의 쓰지 않지만 부모가 회수할 때까지 PID와 종료 상태가 남는다. 회수한 뒤에는 목록에서 사라진다(출력 두 번째 표).
- `D`는 일부러 만들지 않았다. 느린 저장장치에 동기 쓰기를 할 때 잠깐 보일 수 있다(Lab 2 `--writers`, Lab 4 사례). **D라고 장치 고장은 아니다.**

## 2단계: 시스템 전체를 사진처럼 보기 (본문 04절)

```bash
ps -eo pid,ppid,stat,%cpu,%mem,rss,comm --sort=-%cpu | head -n 8
ps -eo stat | cut -c1 | sort | uniq -c        # 상태별 프로세스 수
```

지금 장비에서 R은 몇 개이고 S는 몇 개인가? "프로세스가 많다"와 "CPU가 바쁘다"는 같은 말인가?

## 3단계: ps의 %CPU와 top의 %CPU (본문 04, 05절)

자식이 3초 계산하고 5초 쉰다. 0.5초마다 같은 자식을 두 방식으로 계산한다.

```bash
python3 process_states.py cpu-percent
python3 process_states.py cpu-percent --threads 4 --busy-seconds 3 --idle-seconds 2
```

| 방식 | 식 | 쉬기 시작한 뒤 |
| --- | --- | --- |
| ps | 시작 이후 쓴 CPU 시간 ÷ 시작 이후 지난 시간 | 천천히 내려간다 |
| top | 최근 구간에 쓴 CPU 시간 ÷ 구간 길이 | 바로 0 근처 |

같은 순간 다른 터미널에서 `top -p <자식 PID>`와 `ps -o %cpu -p <자식 PID>`를 비교해도 된다. `top`에서 `1`을 누르면 코어별로 보인다. 스레드 4개면 프로세스 %CPU가 400% 근처다(top 기본 설정, Irix 모드). `Shift+I`로 Solaris 모드로 바꾸면 코어 수로 나눈 값이 된다. **같은 숫자라도 기준을 확인해야 한다.**

## 4단계: real과 CPU 시간 (본문 07절)

모듈 1 · 6차시 Lab 1에서 자세히 했다. 여기서는 한 줄만 확인한다.

```bash
/usr/bin/time -p python3 -c 'import time; time.sleep(2)'
/usr/bin/time -p python3 process_states.py worker --busy-seconds 2 --idle-seconds 0 --threads 4
```

두 번째에서 `user`가 `real`보다 큰 이유를 3단계의 400%와 연결해 적는다.

## 해석 질문

1. `S` 상태 프로세스가 수백 개인데 장비는 느리지 않다. 왜 정상인가?
2. 카메라 서비스가 10분 전에 잠깐 100%를 쓰고 지금은 멈춰 있다. `ps`와 `top`은 각각 어떻게 보이겠는가?
3. 좀비가 계속 늘어나는 서비스가 있다. 고쳐야 할 쪽은 좀비 자신인가, 부모인가?

## Windows PC에서

`python3` 대신 `python`. Windows에는 R/S/D/Z 같은 상태 문자도, 좀비도, `SIGSTOP`도 없어서 `states`의 상태 열은 "보고되지 않음"이다. 대신 CPU 시간은 보인다. 이 PC에서 1초 뒤에 계산 자식은 1.02 s, 대기 자식은 0.02 s였다.

`cpu-percent`는 Windows에서도 된다(`GetProcessTimes`). 이 PC(논리 CPU 16개)에서 관찰한 값:

| 구성 | 계산 중 top 방식 | 경과 3.0초(쉬기 시작 약 1초 뒤) ps 방식 / top 방식 |
| --- | --- | --- |
| 스레드 1개, 2초 계산 | 94~100% | 68% / 0% |
| 스레드 4개, 2초 계산 | 348~400% | 266% / 0% |

작업 관리자의 CPU 열은 전체 CPU 대비(코어 수로 나눈) 값이라 같은 프로세스가 25%로 보인다. 기준이 다른 예다.

이 Lab에서 하나 더 배운 것: Windows 가상환경의 `python.exe`는 진짜 인터프리터를 손자 프로세스로 다시 띄우는 실행기다. 그 PID를 관찰하면 CPU 시간이 0.02 s로 보였다. 그래서 자식은 기반 인터프리터로 직접 띄운다(`child_interpreter`). **관찰하는 PID가 정말 일하는 프로세스인지** 확인하는 것도 진단의 일부다.

Linux의 상태 문자, `ps`, `top` 비교는 **NOT RUN (Windows 호스트)**.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- `/proc/<PID>/stat`: 이름에 공백과 괄호가 있어도 마지막 `)` 기준으로 필드를 읽음, 잘못된 형식 거부
- ps 방식(시작 이후 평균)과 top 방식(구간 차이), 100% 초과 가능
- **실제 자식 프로세스:** 계산 중 60% 초과, 쉬기 시작하면 top 방식은 20% 미만인데 ps 방식은 25% 초과
- 코어 2개 이상: 스레드 2개가 130% 초과
- 끝난 프로세스는 "없음"으로 판단 (Windows는 종료 코드로 판단)
- Linux에서만: 네 자식이 R, S, T, Z이고 부모 PID가 이 프로세스, 회수한 뒤에는 모두 사라짐
