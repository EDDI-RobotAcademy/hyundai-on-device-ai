# Lab 4 — 같은 "파일"이라도 정체가 다르다

**본문 01, 16~20절 · Python + bash · 1시수**

모두 **읽기만** 한다. 장치 파일은 열지 않는다. `/sys`에 쓰지 않는다(본문 18절).

## A. 종류와 메타데이터 (본문 16, 18절)

```bash
python3 file_kinds.py inspect
python3 file_kinds.py inspect ~/linux-foundations-demo/notes.txt ~/linux-foundations-demo/shortcut.txt
ls -l /dev/null /dev/tty /proc/meminfo
ls -li ~/linux-foundations-demo
stat ~/linux-foundations-demo/notes.txt
```

기본 목록(`/`, `/root`, `/home`, `/bin`, `/etc/os-release`, `/proc/meminfo`, `/proc/self/status`, `/sys/class`, `/dev/null`, `/dev/tty`, `/tmp`)의 종류를 먼저 예측한다.

| 경로 | 예측 종류 | 관찰 종류 | stat 크기 | 실제 읽힘 |
| --- | --- | --- | --- | --- |
| `/etc/os-release` | | | | |
| `/proc/meminfo` | | | | |
| `/dev/null` | | | | |
| `/bin` | | | | |
| `/tmp` | | | | |

`/proc/meminfo`는 stat 크기가 0인데 읽으면 수 KB가 나온다. 디스크에 저장된 내용이 아니라 읽는 순간 커널이 만들어 주는 내용이기 때문이다. 프로그램은 이 차이를 "stat 크기와 읽힌 크기가 다르다"로 알려 준다. 장치 파일은 크기 대신 장치 번호(`ls -l`의 `1, 3` 같은 두 숫자)를 가진다.

## B. 파일 디스크립터 (본문 19절)

```bash
python3 file_kinds.py fds
ls -l /proc/$$/fd                       # 지금 쉘의 0, 1, 2는 어디를 가리키는가
ls -l /proc/self/fd                     # ls 자신의 fd (3은 ls가 이 디렉터리를 읽으려고 연 것)
python3 "$LAB2/camera_log.py" emit 2>/dev/null | ls -l /proc/self/fd   # 0번이 pipe:[...]로 바뀐다
```

(`LAB2`는 Lab 2 폴더 경로)

`fds`는 파일 두 개를 열어 받은 번호(보통 3, 4)를 보여 주고, 첫 번째를 닫은 뒤 다시 열면 **비어 있는 가장 작은 번호**(3)가 돌아오는 것을 보여 준다. 번호가 반드시 3부터라는 뜻이 아니다. 이미 열린 번호가 있으면 그다음 빈 번호를 받는다.

Lab 2의 `>`는 쉘이 프로그램을 실행하기 전에 fd 1을 파일로 바꿔 둔 것이고, `|`는 fd 1과 다음 프로그램의 fd 0을 파이프로 이은 것이다. 위 마지막 명령에서 `ls`의 0번이 `pipe:[번호]`로 보이는 것으로 확인한다.

## C. 장치 파일과 권한 (본문 18, 20절)

```bash
python3 file_kinds.py devices
id
ls -l /dev/video* /dev/media* 2>/dev/null
v4l2-ctl --list-devices 2>/dev/null || echo "v4l2-ctl 없음 (설치하지 않는다)"
```

| 장치 | 권한 | 그룹 | 내가 그룹에 있나 | 읽기 / 쓰기 |
| --- | --- | --- | --- | --- |
| | | | | |

- Raspberry Pi Camera Module V2는 libcamera 스택에서 `/dev/video*` 여러 개와 `/dev/media*`로 나타날 수 있다. `/dev/video0` 하나라고 가정하지 않는다(본문 20절).
- Jetson CSI 카메라도 드라이버 구성에 따라 경로가 다르다. 장비마다 실제 결과를 적는다.
- "열 수 있다"는 권한 판단(`os.access`)만 뜻한다. 다른 프로세스가 장치를 쓰는 중이면 실제로 열 때 `Device or resource busy`가 날 수 있다.

## 해석 질문

1. `cat /proc/meminfo`를 두 번 실행하면 내용이 다르다. 일반 파일이라면 무엇이 바뀌어야 내용이 달라지는가?
2. 프로그램이 파일을 열고 닫지 않으면 fd 번호가 계속 늘어난다. 하루 종일 도는 카메라 서비스에서 무엇이 문제가 되는가? (`ulimit -n`, "Too many open files")
3. Python에서 카메라를 못 연다. 장치 파일 존재 → 권한·그룹 → 다른 프로세스의 사용 → 드라이버 순서로 확인할 명령을 적는다.

## Windows PC에서

`python3` 대신 `python`.

- `inspect`: `/proc`, `/sys`, `/dev`가 없어 기본 목록은 대부분 "보고되지 않음"이다. 일반 파일과 폴더는 설명된다. 이 PC에서 본 권한 문자열은 `-rw-rw-rw-`, `drwxrwxrwx`, 소유 `0:0`이었는데, NTFS ACL을 Python이 흉내 낸 값이라 의미가 없다.
- `fds`: Windows C 런타임도 같은 규칙을 따른다. 이 PC에서 3, 4를 받았고 닫은 뒤 다시 열자 3이 돌아왔다. `/proc/self/fd`는 없다.
- `devices`: 장치 파일이 없다. Windows의 카메라는 장치 관리자 → 카메라에서 본다.
- 이 PC에서는 심볼릭 링크를 만들 권한이 없어 링크 테스트를 건너뛴다.

따라서 B의 `/proc/.../fd` 관찰과 C의 장치 권한은 **NOT RUN (Windows 호스트)** 이다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 7가지 파일 종류 판별, stat 크기와 읽힌 크기 비교(`/proc` 형태, `/sys` 형태, 보통 파일, 못 읽음, 큰 파일)
- 임시 일반 파일·디렉터리 설명, 링크는 따라가지 않음(대상이 없어도 링크 자체를 설명, 권한이 있을 때만)
- Linux에서만: `/proc/meminfo`는 stat 크기 0, 읽으면 내용 있음. `/dev/null`은 문자 장치이고 읽지 않음
- fd: 3 이상, 서로 다름, 닫은 번호 재사용, 반복해도 번호가 늘지 않음(누수 없음)
- 장치 점검은 열지 않고 권한만 판단, 장치가 없을 때 안내
