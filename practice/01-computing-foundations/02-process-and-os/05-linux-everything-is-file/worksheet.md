# Worksheet · 리눅스는 모든 것을 어떻게 다루는가

이 파일을 복사해 `worksheet-<이름>.md`로 작성한다.
**예측 칸은 실행 전에 채운다.** 예측이 틀린 것은 감점 대상이 아니라 학습 기록이다.
실행하지 못한 항목은 비워 두지 말고 `NOT RUN (사유)`로 적는다. Windows PC 결과는 "호스트"로 표시해 장비 결과와 구분한다.

## 0. 실행 조건

| 항목 | 값 |
| --- | --- |
| 장비 / 배포판 (`cat /etc/os-release`의 PRETTY_NAME) | |
| 커널 버전 (`uname -r`) | |
| 쉘 (`echo $SHELL`) | |
| 홈 디렉터리의 파일시스템 (`df -hT ~`의 Type) | |

---

## 1. Lab 1 · 경로와 쉘

`type` 결과:

| 명령 | 내장(builtin)인가 / 파일 경로 |
| --- | --- |
| `cd` | |
| `pwd` | |
| `ls` | |
| `printf` | |

경로 해석 (현재 `/home/student/course`, 홈 `/home/student`):

| 입력 | 내 답 | `lecture` 결과 | 틀렸다면 이유 |
| --- | --- | --- | --- |
| `../..` | | | |
| `~/course/notes.txt` | | | |
| `../../../..` | | | |
| `course/./../course//notes.txt` | | | |

`pwd; bash -c 'cd /tmp; pwd'; pwd`의 세 줄과 그 이유:

```
```

>

---

## 2. Lab 2 · 파일과 스트림

| 명령 | 예측: 화면 | 예측: `app.log` | 관찰 |
| --- | --- | --- | --- |
| `emit > app.log` | | | |
| `emit > app.log 2> emit-summary.txt` | | | |
| `emit > app.log 2>&1` | | | |

| 값 | 결과 |
| --- | --- |
| `wc -l app.log` | |
| `grep -c ERROR app.log` | |
| `emit \| count --level ERROR` | |
| `grep ERROR missing.log`의 종료 코드 | |
| `df -h ~`의 Use% / `du -sh ~/linux-foundations-demo` | |

`camera_log.py check` 결과 (FAIL이 있었다면 원인과 고친 방법):

```
```

---

## 3. Lab 3 · 권한

| 숫자 | 문자열 | 문자열 | 숫자 |
| --- | --- | --- | --- |
| 755 | | `rwxr-x---` | |
| 644 | | `rw-rw-r--` | |
| 600 | | `r--r--r--` | |

`scenarios` 예측과 결과가 달랐던 줄:

| 상황 | 예측 | 결과 | 이유 (규칙 번호) |
| --- | --- | --- | --- |
| | | | |
| | | | |

실제 커널 (Lab 3-C):

| 명령 | 예측 | 결과 |
| --- | --- | --- |
| `./hello.sh` (644) | | |
| `./hello.sh` (u+x 뒤) | | |
| `ls list-only` (400) | | |
| `cat list-only/inside.txt` (400) | | |
| `rm -i readonly.txt` (444) | | |
| `cat /etc/shadow` | | |

`id`에 보인 그룹 중 장치 접근과 관련된 것 (video, gpio, i2c, dialout 등):

>

---

## 4. Lab 4 · 파일 종류와 fd

| 경로 | 종류 | stat 크기 | 실제 읽힘 | 가상 파일인가 |
| --- | --- | --- | --- | --- |
| `/etc/os-release` | | | | |
| `/proc/meminfo` | | | | |
| `/dev/null` | | | | |
| `/bin` | | | | |

`fds`: 처음 받은 번호 ____, ____ / 닫고 다시 연 번호 ____

`ls -l /proc/self/fd`를 파이프 뒤에서 실행했을 때 0번이 가리킨 것:

```
```

장치 (`devices`):

| 장치 | 권한 | 그룹 | 내가 그룹에? | 읽기/쓰기 |
| --- | --- | --- | --- | --- |
| | | | | |

---

## 5. 정리

### Q1. 개념 확인 (본문 22절)

리눅스의 파일·디렉터리와 권한에 대한 설명으로 가장 올바른 것은?

① 디렉터리에 `x` 권한이 있으면 그 디렉터리 자체가 실행 프로그램이 된다.
② `chmod 755`는 소유자에게 `rwx`, 그룹과 기타 사용자에게 `r-x`를 부여한다.
③ `sudo`를 실행하면 모든 파일의 접근 권한이 영구적으로 해제된다.
④ `/proc/meminfo`는 언제나 사용자가 작성한 일반 문서 파일이다.

내 답: ___ / 실습 중 근거가 된 관찰:

<details>
<summary>정답과 해설</summary>

**②.** Lab 3 `convert 755`에서 소유자 `7 = 4+2+1 → rwx`, 그룹·기타 `5 = 4+1 → r-x`였다. Python `stat.filemode`와도 일치했다.

- ① 오답: Lab 3-C에서 `chmod 400 list-only`(x 없음)로 바꾸자 `ls`(r)는 되지만 `cat list-only/inside.txt`는 거부되었다. 디렉터리의 x는 실행이 아니라 그 안으로 들어가는 탐색 권한이다.
- ③ 오답: 이 과정에서는 `sudo`를 쓰지 않았지만 `cat /etc/shadow`의 거부는 그대로 남아 있다. `sudo`는 허용된 명령 하나를 다른 사용자 권한으로 실행할 뿐 파일 권한을 바꾸지 않는다. 모형의 root도 x가 없는 파일은 실행하지 못했다.
- ④ 오답: Lab 4-A에서 `/proc/meminfo`는 stat 크기 0인데 읽으면 수 KB가 나왔다. 읽는 순간 커널이 만들어 주는 가상 파일이다.

</details>

### Q2. 오해 바로잡기 (본문 21절)

| 오해 | 반박하는 관찰 (Lab, 결과) |
| --- | --- |
| `root`는 최상위 폴더 하나를 의미한다 | |
| `cd`는 외부 프로그램이다 | |
| `ls`를 실행하면 파일의 내용이 보인다 | |
| 모든 파일은 디스크에 저장된 문서다 | |
| 디렉터리의 `x`는 프로그램 실행이다 | |
| `chmod 777`은 가장 쉬운 해결책이다 | |
| `sudo`를 쓰면 어떤 명령도 항상 성공한다 | |
| `/dev/video0`은 모든 카메라에 항상 존재한다 | |

<details>
<summary>예시 답</summary>

| 오해 | 반박하는 관찰 |
| --- | --- |
| root = 최상위 폴더 | Lab 4-A: `/`와 `/root`는 서로 다른 디렉터리(inode가 다르다). `/root`는 일반 사용자에게 읽기 거부 |
| `cd`는 외부 프로그램 | Lab 1-A `type cd` → builtin. Lab 1-C: 자식 프로세스의 `chdir`은 부모를 바꾸지 못한다 |
| `ls`가 내용을 보여 준다 | Lab 3-C: `ls list-only`는 이름을 보여 주지만 `cat`은 거부. `ls`는 디렉터리 목록(r)만 읽는다 |
| 모두 디스크 문서 | Lab 4-A: `/proc/meminfo` stat 크기 0, `/dev/null` 문자 장치, Lab 4-B: fd 0이 `pipe:[...]` |
| 디렉터리 `x` = 실행 | Lab 3 모형: guest는 644 파일을 `/home/student`(750)의 x가 없어서 못 읽었다 |
| `chmod 777`이 쉬운 해결 | Lab 3-C: 실행 문제는 `chmod u+x` 하나로 해결됐다. 777은 기타 사용자에게 쓰기까지 준다 |
| `sudo`면 항상 성공 | Lab 3 모형: root도 x가 하나도 없는 파일은 실행하지 못한다. 그 외 읽기 전용 마운트, 장치가 없는 경우 등 |
| 카메라 = `/dev/video0` | Lab 4-C: 장비에서 본 `/dev/video*`, `/dev/media*` 목록 (강사 PC에는 `/dev` 자체가 없다) |

</details>

### Q3. 다음 차시 준비

프로그램이 느릴 때 `/proc/<PID>/status`, `/proc/meminfo`, `ps`, `df` 중 무엇을 먼저 보겠는가? CPU·메모리·저장장치 중 어느 쪽이 원인인지 가르는 기준을 한 문장으로 적는다.

>
